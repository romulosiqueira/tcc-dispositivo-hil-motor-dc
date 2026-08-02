const float Ts = 0.001f;

float Ad[3][3] = {
  {0.9044714970f, 0.0000000000f, -0.0951460187f},
  {0.0000037832f, 1.0000000000f,  0.0009998298f},
  {0.0074418510f, 0.0000000000f,  0.9995356697f},
};
float Bd[3] = {0.1585836326f, 0.0000002119f, 0.0006305391f};

float x[3] = {0.0f, 0.0f, 0.0f};
float Ea = 0.0f;

const float PPR = 400.0f;
const int PINO_ENCODER = 4;
const float FREQ_MINIMA_HZ = 2.0f;

unsigned long semiPeriodoPulso_us = 0;
unsigned long proximoPulso = 0;
bool pulsoEstado = false;
uint32_t freqEncoderAtual = 0;

uint32_t contadorAmostras = 0;
const uint32_t AMOSTRAS_POR_PRINT = 100;

unsigned long proximo;

void setup() {
  Serial.begin(115200);
  unsigned long inicio = millis();
  while (!Serial && millis() - inicio < 3000) {
    delay(10);
  }

  Serial.println();
  Serial.println("=====================================");
  Serial.println(" Dispositivo de HIL - execucao continua");
  Serial.println(" Comando: V <valor>   ex: V 12.0");
  Serial.println("=====================================");
  Serial.println("millis_ms,Ea_V,Ia_A,theta_rad,omega_rad_s,freq_encoder_hz");

  pinMode(PINO_ENCODER, OUTPUT);
  digitalWrite(PINO_ENCODER, LOW);

  proximo = micros();
  proximoPulso = proximo;
}

void atualizarFrequenciaEncoder(float omega) {
  float freqCalc = (PPR * fabsf(omega)) / (2.0f * PI);
  freqEncoderAtual = (uint32_t)(freqCalc + 0.5f);

  if (freqEncoderAtual < (uint32_t)FREQ_MINIMA_HZ) {
    semiPeriodoPulso_us = 0;
    if (pulsoEstado) {
      pulsoEstado = false;
      digitalWrite(PINO_ENCODER, LOW);
    }
  } else {
    semiPeriodoPulso_us = (unsigned long)(500000.0f / (float)freqEncoderAtual);
  }
}

void verificarPulsoEncoder() {
  if (semiPeriodoPulso_us == 0) {
    return;
  }
  if ((long)(micros() - proximoPulso) >= 0) {
    pulsoEstado = !pulsoEstado;
    digitalWrite(PINO_ENCODER, pulsoEstado ? HIGH : LOW);
    proximoPulso += semiPeriodoPulso_us;
  }
}

void processarComando() {
  String cmd = Serial.readStringUntil('\n');
  cmd.trim();

  if (cmd.length() > 2 && (cmd[0] == 'V' || cmd[0] == 'v') && cmd[1] == ' ') {
    Ea = cmd.substring(2).toFloat();
    Serial.print("Tensao ajustada para ");
    Serial.print(Ea, 4);
    Serial.println(" V");
  } else if (cmd.length() > 0) {
    Serial.print("Comando desconhecido: ");
    Serial.println(cmd);
  }
}

void loop() {
  proximo += (unsigned long)(Ts * 1e6f);
  while ((long)(micros() - proximo) < 0) {
    verificarPulsoEncoder();
    if (Serial.available() > 0) {
      processarComando();
    }
  }

  float x_novo[3];
  for (int i = 0; i < 3; i++) {
    x_novo[i] = Bd[i] * Ea;
    for (int j = 0; j < 3; j++) {
      x_novo[i] += Ad[i][j] * x[j];
    }
  }
  x[0] = x_novo[0];
  x[1] = x_novo[1];
  x[2] = x_novo[2];

  atualizarFrequenciaEncoder(x[2]);

  contadorAmostras++;
  if (contadorAmostras % AMOSTRAS_POR_PRINT == 0) {
    Serial.print(millis());
    Serial.print(",");
    Serial.print(Ea, 4);
    Serial.print(",");
    Serial.print(x[0], 6);
    Serial.print(",");
    Serial.print(x[1], 6);
    Serial.print(",");
    Serial.print(x[2], 6);
    Serial.print(",");
    Serial.println(freqEncoderAtual);
  }
}
