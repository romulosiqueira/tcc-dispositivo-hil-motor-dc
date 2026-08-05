#include "encoder.h"

const float PPR = 400.0f;
const int PINO_ENCODER_A = 4;
const int PINO_ENCODER_B = 5;
const int PINO_DIRECAO = 6;

const int PINO_POTENCIOMETRO = 26;
const float RPM_MINIMO = -100.0f;
const float RPM_MAXIMO = 100.0f;
const unsigned long INTERVALO_LEITURA_MS = 100;

unsigned long proximaLeitura = 0;
uint32_t contadorPrints = 0;
const uint32_t PRINTS_POR_CABECALHO = 15;

void imprimirCabecalho() {
  Serial.println();
  Serial.println("  adc_raw | rpm_entrada | freq_saida_Hz | direcao");
  Serial.println("----------+-------------+---------------+---------");
}

void setup() {
  Serial.begin(115200);
  unsigned long inicio = millis();
  while (!Serial && millis() - inicio < 3000) {
    delay(10);
  }

  analogReadResolution(12);

  Serial.println();
  Serial.println("=====================================");
  Serial.println(" Teste do encoder - entrada via potenciometro (ADC)");
  Serial.println(" Potenciometro no GPIO26 (ADC0), 0-3.3V -> -100 a +100 RPM");
  Serial.println("=====================================");
  imprimirCabecalho();

  encoderIniciar(PINO_ENCODER_A, PINO_ENCODER_B, PINO_DIRECAO, PPR);

  proximaLeitura = millis();
}

void loop() {
  if ((long)(millis() - proximaLeitura) >= 0) {
    proximaLeitura += INTERVALO_LEITURA_MS;

    int leituraAdc = analogRead(PINO_POTENCIOMETRO);
    float rpm = RPM_MINIMO + (leituraAdc / 4095.0f) * (RPM_MAXIMO - RPM_MINIMO);

    encoderDefinirRPM(rpm);

    char buf[56];
    snprintf(buf, sizeof(buf), "%9d | %11.2f | %13.2f | %s",
             leituraAdc, rpm, encoderObterFrequenciaHz(),
             encoderDirecaoReversa() ? "TRAS" : "FRENTE");
    Serial.println(buf);

    contadorPrints++;
    if (contadorPrints % PRINTS_POR_CABECALHO == 0) {
      imprimirCabecalho();
    }
  }
}
