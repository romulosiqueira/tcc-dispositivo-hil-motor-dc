#include "encoder.h"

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
const int PINO_ENCODER_A = 4;
const int PINO_ENCODER_B = 5;
const int PINO_DIRECAO = 6;

uint32_t freqEncoderAtual = 0;

uint32_t contadorAmostras = 0;
const uint32_t AMOSTRAS_POR_PRINT = 100;
uint32_t contadorPrints = 0;
const uint32_t PRINTS_POR_CABECALHO = 20;

unsigned long proximo;

void imprimirCabecalho() {
  Serial.println();
  Serial.println("  tempo_ms |     Ea_V |      Ia_A |   theta_rad | omega_rad_s |      rpm |  freq_Hz | dir");
  Serial.println("-----------+----------+-----------+-------------+-------------+----------+----------+------");
}

void setup() {
  Serial.begin(115200);
  unsigned long inicio = millis();
  while (!Serial && millis() - inicio < 3000) {
    delay(10);
  }

  Serial.println();
  Serial.println("=====================================");
  Serial.println(" Dispositivo de HIL - execucao continua (encoder desacoplado, entrada em RPM)");
  Serial.println(" Comando: V <valor>   ex: V 12.0");
  Serial.println("=====================================");
  imprimirCabecalho();

  encoderIniciar(PINO_ENCODER_A, PINO_ENCODER_B, PINO_DIRECAO, PPR);

  proximo = micros();
}

float omegaParaRPM(float omega) {
  return omega * 60.0f / (2.0f * PI);
}

void imprimirLinhaDados(float rpm) {
  char buf[112];
  snprintf(buf, sizeof(buf), "%10lu | %8.4f | %9.6f | %11.6f | %11.6f | %8.2f | %8lu | %s",
           millis(), Ea, x[0], x[1], x[2], rpm, (unsigned long)freqEncoderAtual,
           encoderDirecaoReversa() ? "TRAS" : "FRENTE");
  Serial.println(buf);

  contadorPrints++;
  if (contadorPrints % PRINTS_POR_CABECALHO == 0) {
    imprimirCabecalho();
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

  float rpm = omegaParaRPM(x[2]);
  encoderDefinirRPM(rpm);
  freqEncoderAtual = (uint32_t)(encoderObterFrequenciaHz() + 0.5f);

  contadorAmostras++;
  if (contadorAmostras % AMOSTRAS_POR_PRINT == 0) {
    imprimirLinhaDados(rpm);
  }
}
