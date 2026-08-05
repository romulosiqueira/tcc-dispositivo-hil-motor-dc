#include "encoder.h"

const float PPR = 400.0f;
const int PINO_ENCODER_A = 4;
const int PINO_ENCODER_B = 5;
const int PINO_DIRECAO = 6;

uint32_t contadorPrints = 0;
const uint32_t PRINTS_POR_CABECALHO = 3;

void imprimirCabecalho() {
  Serial.println();
  Serial.println(" rpm_entrada | freq_saida_Hz | direcao");
  Serial.println("-------------+---------------+---------");
}

void setup() {
  Serial.begin(115200);
  unsigned long inicio = millis();
  while (!Serial && millis() - inicio < 3000) {
    delay(10);
  }

  Serial.println();
  Serial.println("=====================================");
  Serial.println(" Teste do encoder (desacoplado do modelo do motor)");
  Serial.println(" Comando: RPM <valor>   ex: RPM 189");
  Serial.println("=====================================");
  imprimirCabecalho();

  encoderIniciar(PINO_ENCODER_A, PINO_ENCODER_B, PINO_DIRECAO, PPR);
}

void processarComando() { 
  String cmd = Serial.readStringUntil('\n');
  cmd.trim();

  if (cmd.length() > 4 && cmd.substring(0, 4).equalsIgnoreCase("RPM ")) {
    float rpm = cmd.substring(4).toFloat();
    encoderDefinirRPM(rpm);

    char buf[48];
    snprintf(buf, sizeof(buf), "%12.2f | %13.2f | %s",
             rpm, encoderObterFrequenciaHz(), encoderDirecaoReversa() ? "TRAS" : "FRENTE");
    Serial.println(buf);

    contadorPrints++;
    if (contadorPrints % PRINTS_POR_CABECALHO == 0) {
      imprimirCabecalho();
    }
  } else if (cmd.length() > 0) {
    Serial.print("Comando desconhecido: ");
    Serial.println(cmd);
  }
}

void loop() {
  if (Serial.available() > 0) {
    processarComando();
  }
}
