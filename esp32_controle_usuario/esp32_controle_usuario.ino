// Frequencia do PWM enviado ao dispositivo: 20000 (modo media, Ts = 1 ms) ou 1000 (modo fracao, Ts = 50 us)
#define FREQ_PWM_HZ 20000

#define PINO_PWM   25
#define PINO_DIR   26
#define PINO_ENC_A 34
#define PINO_ENC_B 35

#define PPR          400.0
#define CONTAGENS_REV (4.0 * PPR)   // decodificacao em quadratura x4

#define TS_US   20000UL             // periodo do controle: 20 ms
#define KP      20.0f               // contagens de PWM por (rad/s)
#define KI      180.0f              // contagens de PWM por (rad/s * s)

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
  {0.0f, 1000}, {10.0f, 3000}, {15.0f, 3000}, {5.0f, 3000},
  {-10.0f, 3000}, {0.0f, 3000}
};
const int N_PASSOS = sizeof(perfil) / sizeof(perfil[0]);

void aplica(float u) {
  if (u > 255.0f) u = 255.0f;
  if (u < -255.0f) u = -255.0f;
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
  ledcAttach(PINO_PWM, FREQ_PWM_HZ, 8);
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
    if (integral > 255.0f) integral = 255.0f;
    if (integral < -255.0f) integral = -255.0f;
    float u = KP * e + integral;
    if (u > 255.0f) u = 255.0f;
    if (u < -255.0f) u = -255.0f;
    aplica(u);

    Serial.printf("PI,%lu,%.2f,%.3f,%.1f,%.4f\n", agora - t0, ref, omega, u,
                  c * (2.0f * PI / CONTAGENS_REV));
  }
  aplica(0);
  Serial.println("FIM");
}

void loop() {}
