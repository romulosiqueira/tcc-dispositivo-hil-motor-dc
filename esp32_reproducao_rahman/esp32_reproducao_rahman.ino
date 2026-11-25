// Reproducao dos ensaios de Rahman e Yahya, "A mathematical model of a brushed DC motor
// system", Data Analytics and Applied Mathematics 2(2), 60-68, 2021 (Tabela 2).
//
// O artigo controla a POSICAO do motor (theta) e publica o tempo de subida, o tempo de
// acomodacao (2%), o sobressinal e o erro em regime de dois casos:
//   "sem controlador": realimentacao unitaria de posicao, u = theta_ref - theta (V/rad);
//   PI-PD: PI no ramo direto (Kp = 6, Ki = 5) e PD na realimentacao (Kp = 1, Kd = 0,65),
//          u = 6 e + 5 integral(e) - (1 theta + 0,65 dtheta/dt).
// Aqui o controle roda com periodo de 1 ms, a posicao vem do encoder do dispositivo
// (400 pulsos por volta, 1600 contagens) e a derivada da posicao e filtrada (0,4/0,6, como
// nos outros programas). A tensao e saturada em +-12 V e aplicada por PWM de 20 kHz.
//
// Ligacoes (as mesmas dos outros programas): GPIO25 -> PWM, GPIO26 -> DIR,
// GPIO34/35 <- encoder A/B, GND comum.
//
// Comandos pela serial (115200):
//   U <amp_rad> <ms>      realimentacao unitaria, degrau de amp_rad
//   P <amp_rad> <ms>      PI-PD, degrau de amp_rad
// Saida: "INI ...", linhas "S k t_us ref theta u" e "FIM".

#define FREQ_PWM_HZ 20000
#define RESOLUCAO_PWM 10
#define PWM_MAX 1023.0f
#define V_ALIM 12.0f

#define PINO_PWM   25
#define PINO_DIR   26
#define PINO_ENC_A 34
#define PINO_ENC_B 35

#define CONTAGENS_REV 1600.0f
#define TS_US 1000UL
#define N_MAX 6000

struct Amostra { uint32_t t_us; float ref, theta, u; };
Amostra amostras[N_MAX];

volatile int32_t contagem = 0;

// A muda: +1 se A == B; B muda: +1 se A != B (sentido + = DIR em frente)
void IRAM_ATTR aoMudarA() {
  contagem += (digitalRead(PINO_ENC_A) == digitalRead(PINO_ENC_B)) ? 1 : -1;
}
void IRAM_ATTR aoMudarB() {
  contagem += (digitalRead(PINO_ENC_A) != digitalRead(PINO_ENC_B)) ? 1 : -1;
}

int32_t le_contagem() {
  noInterrupts();
  int32_t c = contagem;
  interrupts();
  return c;
}

// Tensao em volts (-12 a 12); o sinal vai para o pino DIR (alto = tras).
void aplica_tensao(float v) {
  if (v > V_ALIM) v = V_ALIM;
  if (v < -V_ALIM) v = -V_ALIM;
  digitalWrite(PINO_DIR, v < 0 ? 1 : 0);
  ledcWrite(PINO_PWM, (int)(fabsf(v) / V_ALIM * PWM_MAX + 0.5f));
}

void ensaio(char modo, float amp, int ms) {
  aplica_tensao(0);
  delay(1500);                       // repouso
  int n = min(ms, N_MAX);
  const float ts = TS_US * 1e-6f;
  const int32_t c0 = le_contagem();  // a posicao inicial vira o zero
  float integ = 0.0f, w_f = 0.0f, th_ant = 0.0f;
  uint32_t t0 = micros(), proximo = t0;
  for (int k = 0; k < n; k++) {
    while ((int32_t)(micros() - proximo) < 0) {}
    proximo += TS_US;
    float th = (le_contagem() - c0) * (2.0f * PI / CONTAGENS_REV);
    float w = (k == 0) ? 0.0f : (th - th_ant) / ts;
    th_ant = th;
    w_f = 0.4f * w_f + 0.6f * w;
    float e = amp - th;
    float u;
    if (modo == 'U') {
      u = e;                         // realimentacao unitaria (1 V/rad)
    } else {
      integ += 5.0f * e * ts;
      u = 6.0f * e + integ - (1.0f * th + 0.65f * w_f);
    }
    aplica_tensao(u);
    amostras[k] = {micros() - t0, amp, th, u};
  }
  aplica_tensao(0);
  Serial.printf("INI %c amp %.3f n %d ts_us %lu\n", modo, amp, n, TS_US);
  for (int k = 0; k < n; k++) {
    Serial.printf("S %d %lu %.4f %.6f %.4f\n", k, (unsigned long)amostras[k].t_us,
                  amostras[k].ref, amostras[k].theta, amostras[k].u);
  }
  Serial.println("FIM");
}

void setup() {
  Serial.begin(115200);
  pinMode(PINO_DIR, OUTPUT);
  pinMode(PINO_ENC_A, INPUT);
  pinMode(PINO_ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(PINO_ENC_A), aoMudarA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PINO_ENC_B), aoMudarB, CHANGE);
  ledcAttach(PINO_PWM, FREQ_PWM_HZ, RESOLUCAO_PWM);
  aplica_tensao(0);
  Serial.println("PRONTO RAHMAN");
}

void loop() {
  if (!Serial.available()) return;
  String linha = Serial.readStringUntil('\n');
  linha.trim();
  float amp;
  int ms;
  if ((linha.startsWith("U ") || linha.startsWith("P ")) &&
      sscanf(linha.c_str() + 2, "%f %d", &amp, &ms) == 2) {
    ensaio(linha[0], amp, ms);
  } else if (linha.length() > 0) {
    Serial.println("ERRO comando");
  }
}
