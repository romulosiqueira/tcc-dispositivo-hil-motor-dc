#define PINO_PWM   25
#define PINO_DIR   26
#define PINO_ENC_A 34
#define PINO_ENC_B 35

#define PERIODO_ENC_US 10000UL

volatile int32_t contagem = 0;

void IRAM_ATTR aoMudarA() {
  contagem += (digitalRead(PINO_ENC_A) == digitalRead(PINO_ENC_B)) ? 1 : -1;
}
void IRAM_ATTR aoMudarB() {
  contagem += (digitalRead(PINO_ENC_A) != digitalRead(PINO_ENC_B)) ? 1 : -1;
}

struct Degrau { int duty; int dir; uint32_t ms; };
const Degrau sequencia[] = {
  {80,  0, 3000},  // ~190 rad/s no Faulhaber
  {0,   0, 2500},
  {150, 0, 3000},  // ~364 rad/s
  {0,   0, 2500},
  {80,  1, 3000},
  {0,   1, 2500},
  {150, 1, 3000},
  {0,   1, 2500},
};
const int N_DEGRAUS = sizeof(sequencia) / sizeof(sequencia[0]);

void setup() {
  Serial.begin(115200);
  pinMode(PINO_DIR, OUTPUT);
  pinMode(PINO_ENC_A, INPUT);
  pinMode(PINO_ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(PINO_ENC_A), aoMudarA, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PINO_ENC_B), aoMudarB, CHANGE);
  ledcAttach(PINO_PWM, 20000, 8);  // 20 kHz, 8 bits
  ledcWrite(PINO_PWM, 0);

  delay(2000);
  Serial.println("INICIO");

  uint32_t proximo = micros();
  for (int i = 0; i < N_DEGRAUS; i++) {
    digitalWrite(PINO_DIR, sequencia[i].dir);
    ledcWrite(PINO_PWM, sequencia[i].duty);
    Serial.printf("STEP,%lu,%d,%d\n", micros(), sequencia[i].duty, sequencia[i].dir);

    uint32_t fim = millis() + sequencia[i].ms;
    while ((int32_t)(millis() - fim) < 0) {
      while ((int32_t)(micros() - proximo) < 0) {}
      proximo += PERIODO_ENC_US;
      noInterrupts();
      int32_t c = contagem;
      interrupts();
      Serial.printf("ENC,%lu,%ld\n", micros(), (long)c);
    }
  }
  ledcWrite(PINO_PWM, 0);
  Serial.println("FIM");
}

void loop() {}
