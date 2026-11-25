// Reproducao dos ensaios de Bitria e Palacin, "Optimal PID Control of a Brushed DC Motor
// with an Embedded Low-Cost Magnetic Quadrature Encoder...", Sensors 22(20), 7817, 2022.
//
// O dispositivo emula o motor do artigo (G(s) = 1858880 / (s^2 + 2080 s + 51762) rad/s/V,
// 12 V, encoder de 3 pulsos por volta, reducao 64:1). Este programa e o controlador do
// artigo, com os mesmos elementos descritos la:
//   - velocidade da roda pelo tempo entre bordas consecutivas de A e B (12 bordas por
//     volta do motor, eq. 3), mantida entre bordas e nula ate a segunda borda;
//   - PID discreto da Fig. 4: integrador de Tustin, derivada de Euler, saturacao e
//     anti-windup por realimentacao (Kw = 39,025), Ts = 1 ms, erro e saida em rpm;
//   - conversao de rpm para PWM da eq. 4: PWM[%] = 1,5667 (u + 4,2229), PWM de 20 kHz.
//
// Ligacoes (as mesmas dos outros programas): GPIO25 -> PWM, GPIO26 -> DIR,
// GPIO34/35 <- encoder A/B, GND comum.
//
// Comandos pela serial (115200), um por linha; cada ensaio parte do repouso, grava as
// amostras na RAM e so as transmite no fim:
//   A <pwm%> <ms>                         malha aberta com PWM constante
//   P <ref_rpm> <kp> <ki> <kd> <ms>       malha fechada, degrau de referencia
// Saida: "INI ...", linhas "S k t_us ref omega u pwm" e "FIM".

#define FREQ_PWM_HZ 20000
#define RESOLUCAO_PWM 11            // 80 MHz / 20 kHz = 4000 contagens: 11 bits cabem
#define PWM_CONTAGENS 2047.0f

#define PINO_PWM   25
#define PINO_DIR   26
#define PINO_ENC_A 34
#define PINO_ENC_B 35

#define BORDAS_POR_VOLTA 12.0f      // 3 pulsos por volta, bordas de subida e descida de A e B
#define REDUCAO 64.0f
#define TS_US 1000UL                // periodo do controle: 1 ms
#define KW 39.025f                  // ganho do anti-windup (artigo, eq. 1)
#define PWM_POR_RPM 1.5667f         // eq. 4
#define OFFSET_RPM 4.2229f          // eq. 4
#define SEM_BORDA_US 200000         // sem borda por 200 ms: velocidade nula

#define N_MAX 4000

struct Amostra { uint32_t t_us; float ref, omega, u, pwm; };
Amostra amostras[N_MAX];

// A interrupcao so guarda inteiros (na ESP32 nao se usa ponto flutuante em interrupcao):
// o instante da ultima borda, o intervalo entre as duas ultimas e o sentido.
volatile int64_t t_ultima_borda = 0;
volatile int32_t dt_borda_us = 0;
volatile int32_t n_bordas = 0;
volatile int8_t sentido_borda = 1;

// Sentido pela sequencia de quadratura: +1 quando A muda para igual a B ou B muda para
// diferente de A (mesma convencao dos outros programas: + = DIR em frente).
void IRAM_ATTR trata_borda(bool foi_a) {
  int64_t agora = esp_timer_get_time();
  bool a = digitalRead(PINO_ENC_A), b = digitalRead(PINO_ENC_B);
  sentido_borda = foi_a ? ((a == b) ? 1 : -1) : ((a != b) ? 1 : -1);
  if (n_bordas > 0) dt_borda_us = (int32_t)(agora - t_ultima_borda);
  t_ultima_borda = agora;
  n_bordas++;
}
void IRAM_ATTR aoMudarA() { trata_borda(true); }
void IRAM_ATTR aoMudarB() { trata_borda(false); }

// Velocidade da roda em rpm (eq. 3), a partir do intervalo entre as duas ultimas bordas.
float le_omega() {
  noInterrupts();
  int32_t dt = dt_borda_us;
  int64_t tb = t_ultima_borda;
  int32_t n = n_bordas;
  int8_t s = sentido_borda;
  interrupts();
  if (n < 2 || dt <= 0) return 0.0f;
  if (esp_timer_get_time() - tb > SEM_BORDA_US) return 0.0f;
  return s * 60.0f / (REDUCAO * BORDAS_POR_VOLTA * (dt * 1e-6f));
}

void zera_encoder() {
  noInterrupts();
  n_bordas = 0;
  dt_borda_us = 0;
  interrupts();
}

// PWM em % (-100 a 100); o sinal vai para o pino DIR (alto = tras).
void aplica_pwm(float pwm) {
  if (pwm > 100.0f) pwm = 100.0f;
  if (pwm < -100.0f) pwm = -100.0f;
  digitalWrite(PINO_DIR, pwm < 0 ? 1 : 0);
  ledcWrite(PINO_PWM, (int)(fabsf(pwm) / 100.0f * PWM_CONTAGENS + 0.5f));
}

// Eq. 4, aplicada de forma simetrica ao sentido.
float rpm_para_pwm(float u) {
  if (u == 0.0f) return 0.0f;
  return (u > 0 ? 1.0f : -1.0f) * PWM_POR_RPM * (fabsf(u) + OFFSET_RPM);
}

// Limite fisico da saida em rpm: o u que leva o PWM a 100%.
const float U_MAX = 100.0f / PWM_POR_RPM - OFFSET_RPM;

void espera_repouso() {
  aplica_pwm(0);
  delay(1500);
  zera_encoder();
}

void transmite(int n, const char *cabecalho) {
  Serial.println(cabecalho);
  for (int k = 0; k < n; k++) {
    Serial.printf("S %d %lu %.3f %.4f %.4f %.3f\n", k, (unsigned long)amostras[k].t_us,
                  amostras[k].ref, amostras[k].omega, amostras[k].u, amostras[k].pwm);
  }
  Serial.println("FIM");
}

void ensaio_aberta(float pwm, int ms) {
  espera_repouso();
  int n = min(ms, N_MAX);
  uint32_t t0 = micros(), proximo = t0;
  for (int k = 0; k < n; k++) {
    while ((int32_t)(micros() - proximo) < 0) {}
    proximo += TS_US;
    if (k == 0) aplica_pwm(pwm);
    amostras[k] = {micros() - t0, 0.0f, le_omega(), 0.0f, pwm};
  }
  aplica_pwm(0);
  char c[96];
  snprintf(c, sizeof(c), "INI A pwm %.2f n %d ts_us %lu", pwm, n, TS_US);
  transmite(n, c);
}

void ensaio_fechada(float ref, float kp, float ki, float kd, int ms) {
  espera_repouso();
  int n = min(ms, N_MAX);
  const float ts = TS_US * 1e-6f;
  float integ = 0.0f, x_ant = 0.0f, e_ant = 0.0f, w_ant = 0.0f;
  uint32_t t0 = micros(), proximo = t0;
  for (int k = 0; k < n; k++) {
    while ((int32_t)(micros() - proximo) < 0) {}
    proximo += TS_US;
    float omega = le_omega();
    float e = ref - omega;
    // Fig. 4: o integrador recebe Ki e - Kw w, com w = Uo - U do passo anterior.
    float x = ki * e - KW * w_ant;
    integ += ts * 0.5f * (x + x_ant);
    x_ant = x;
    float deriv = (k == 0) ? 0.0f : kd * (e - e_ant) / ts;
    e_ant = e;
    float uo = kp * e + integ + deriv;
    float u = uo;
    if (u > U_MAX) u = U_MAX;
    if (u < -U_MAX) u = -U_MAX;
    w_ant = uo - u;
    float pwm = rpm_para_pwm(u);
    aplica_pwm(pwm);
    amostras[k] = {micros() - t0, ref, omega, u, pwm};
  }
  aplica_pwm(0);
  char c[128];
  snprintf(c, sizeof(c), "INI P ref %.2f kp %.4f ki %.4f kd %.4f n %d ts_us %lu", ref, kp, ki, kd, n, TS_US);
  transmite(n, c);
}

void setup() {
  Serial.begin(115200);
  pinMode(PINO_DIR, OUTPUT);
  pinMode(PINO_ENC_A, INPUT);
  pinMode(PINO_ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(PINO_ENC_A), aoMudarA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PINO_ENC_B), aoMudarB, CHANGE);
  ledcAttach(PINO_PWM, FREQ_PWM_HZ, RESOLUCAO_PWM);
  aplica_pwm(0);
  Serial.println("PRONTO BITRIA");
}

void loop() {
  if (!Serial.available()) return;
  String linha = Serial.readStringUntil('\n');
  linha.trim();
  float a, b, c, d;
  int ms;
  if (linha.startsWith("A ") && sscanf(linha.c_str() + 2, "%f %d", &a, &ms) == 2) {
    ensaio_aberta(a, ms);
  } else if (linha.startsWith("P ") && sscanf(linha.c_str() + 2, "%f %f %f %f %d", &a, &b, &c, &d, &ms) == 5) {
    ensaio_fechada(a, b, c, d, ms);
  } else if (linha.length() > 0) {
    Serial.println("ERRO comando");
  }
}
