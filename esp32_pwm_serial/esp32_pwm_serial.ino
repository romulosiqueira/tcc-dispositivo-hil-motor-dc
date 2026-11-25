// PWM controlavel pela serial, para varrer frequencia e duty sem regravar a placa.
// Comandos (terminados em \n):
//   PWM <freq_hz> <duty>   duty de 0 a 254 (efetivo = duty/256); 255 e evitado
//   DIR <0|1>
// Ligacoes (build FRACAO): GPIO25 (PWM) -> Pico GPIO27, GPIO26 (DIR) -> Pico GPIO26, GND comum.

#define PINO_PWM 25
#define PINO_DIR 26

static bool aplica(uint32_t freq, int duty) {
  ledcDetach(PINO_PWM);
  bool ok = ledcAttach(PINO_PWM, freq, 8);
  if (ok) ledcWrite(PINO_PWM, duty);
  return ok;
}

void setup() {
  Serial.begin(115200);
  pinMode(PINO_DIR, OUTPUT);
  digitalWrite(PINO_DIR, 0);
  aplica(1000, 0);
  Serial.println("PRONTO");
}

void loop() {
  if (!Serial.available()) return;
  String linha = Serial.readStringUntil('\n');
  linha.trim();
  unsigned long freq;
  int duty, dir;
  if (sscanf(linha.c_str(), "PWM %lu %d", &freq, &duty) == 2 &&
      freq >= 1 && freq <= 100000 && duty >= 0 && duty <= 254) {
    bool ok = aplica(freq, duty);
    // O quarto campo e a frequencia REAL gerada (0 se o LEDC recusou).
    Serial.printf("OK PWM %lu %d %lu\n", freq, duty,
                  ok ? (unsigned long)ledcReadFreq(PINO_PWM) : 0UL);
  } else if (sscanf(linha.c_str(), "DIR %d", &dir) == 1) {
    digitalWrite(PINO_DIR, dir ? 1 : 0);
    Serial.printf("OK DIR %d\n", dir ? 1 : 0);
  } else {
    Serial.println("ERRO");
  }
}
