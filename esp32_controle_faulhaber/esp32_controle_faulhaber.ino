// Controlador PI de velocidade para o motor Faulhaber 3257 emulado pelo dispositivo.
// Ganhos projetados na simulacao (projeta_pi_faulhaber.py): Tc = 10 ms, Kp = 0,4, Ki = 64,
// em contagens de PWM de 10 bits. Pico: PARAMS do Faulhaber, Ts = 30 us, MODO FRACAO.
// Ligacoes (as mesmas do esp32_controle_usuario): GPIO25 -> PWM, GPIO26 -> DIR,
// GPIO34/35 <- encoder A/B, GND comum.

#define FREQ_PWM_HZ 20000
#define RESOLUCAO_PWM 10            // bits; 1 contagem = 12 V / 1024 (~0,6 rad/s neste motor)
#define PWM_MAX 1023.0f

#define PINO_PWM   25
#define PINO_DIR   26
#define PINO_ENC_A 34
#define PINO_ENC_B 35

#define PPR          400.0
#define CONTAGENS_REV (4.0 * PPR)   // decodificacao em quadratura x4

#define TS_US   10000UL             // periodo do controle: 10 ms
#define KP      0.4f                // contagens de PWM por (rad/s)
#define KI      64.0f               // contagens de PWM por (rad/s * s)

volatile int32_t contagem = 0;

// A muda: +1 se A == B; B muda: +1 se A != B (sentido + = DIR em frente)
void IRAM_ATTR aoMudarA() {
  contagem += (digitalRead(PINO_ENC_A) == digitalRead(PINO_ENC_B)) ? 1 : -1;
}
void IRAM_ATTR aoMudarB() {
  contagem += (digitalRead(PINO_ENC_A) != digitalRead(PINO_ENC_B)) ? 1 : -1;
}

struct Passo { float ref; uint32_t duracao_ms; };
const Passo perfil[] = {
  {0.0f, 1000}, {100.0f, 1000}, {200.0f, 1000}, {50.0f, 1000},
  {-100.0f, 1000}, {0.0f, 1000}
};
const int N_PASSOS = sizeof(perfil) / sizeof(perfil[0]);

void aplica(float u) {
  if (u > PWM_MAX) u = PWM_MAX;
  if (u < -PWM_MAX) u = -PWM_MAX;
  digitalWrite(PINO_DIR, u < 0 ? 1 : 0);
  ledcWrite(PINO_PWM, (int)(fabsf(u) + 0.5f));
}

void setup() {
  Serial.begin(115200);
  pinMode(PINO_DIR, OUTPUT);
  pinMode(PINO_ENC_A, INPUT);
  pinMode(PINO_ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(PINO_ENC_A), aoMudarA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PINO_ENC_B), aoMudarB, CHANGE);
  ledcAttach(PINO_PWM, FREQ_PWM_HZ, RESOLUCAO_PWM);
  aplica(0);

  // Espera o comando de inicio pela serial (o script de captura envia "S"
  // depois de colocar a Pico em RUN; no Serial Monitor, digite S).
  Serial.println("AGUARDANDO S");
  while (true) {
    if (Serial.available() && Serial.read() == 'S') break;
  }
  Serial.println("PI,t_ms,ref,omega,u,pos_rad");

  float integral = 0.0f, omega = 0.0f;
  int32_t anterior = contagem;
  uint32_t t0 = millis();
  uint32_t proximo = micros() + TS_US;
  int passo = 0;
  uint32_t fim_passo = t0 + perfil[0].duracao_ms;

  while (passo < N_PASSOS) {
    while ((int32_t)(micros() - proximo) < 0) {}
    proximo += TS_US;

    uint32_t agora = millis();
    if ((int32_t)(agora - fim_passo) >= 0) {
      passo++;
      if (passo >= N_PASSOS) break;
      fim_passo += perfil[passo].duracao_ms;
    }
    float ref = perfil[passo].ref;

    noInterrupts();
    int32_t c = contagem;
    interrupts();
    float bruto = (c - anterior) * (2.0f * PI / CONTAGENS_REV) / (TS_US * 1e-6f);
    anterior = c;
    omega = 0.4f * omega + 0.6f * bruto;

    float e = ref - omega;
    integral += KI * e * (TS_US * 1e-6f);
    if (integral > PWM_MAX) integral = PWM_MAX;
    if (integral < -PWM_MAX) integral = -PWM_MAX;
    float u = KP * e + integral;
    if (u > PWM_MAX) u = PWM_MAX;
    if (u < -PWM_MAX) u = -PWM_MAX;
    aplica(u);

    Serial.printf("PI,%lu,%.2f,%.3f,%.1f,%.4f\n", agora - t0, ref, omega, u,
                  c * (2.0f * PI / CONTAGENS_REV));
  }
  aplica(0);
  Serial.println("FIM");
}

void loop() {}
