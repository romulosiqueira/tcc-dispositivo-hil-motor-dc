#include "hardware/clocks.h"
#include "pulso_encoder.pio.h"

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

const uint32_t Y_CONST = 598;
const float CICLOS_POR_PERIODO = 2.0f * ((float)Y_CONST + 2.0f);

PIO pioEncoder = pio0;
int smEncoder = -1;
uint offsetEncoder;

uint32_t freqEncoderAtual = 0;

uint32_t contadorAmostras = 0;
const uint32_t AMOSTRAS_POR_PRINT = 100;
uint32_t contadorPrints = 0;
const uint32_t PRINTS_POR_CABECALHO = 20;

unsigned long proximo;

void configurarPioEncoder() {
  offsetEncoder = pio_add_program(pioEncoder, &pulso_encoder_program);
  smEncoder = pio_claim_unused_sm(pioEncoder, true);

  pio_sm_config c = pulso_encoder_program_get_default_config(offsetEncoder);
  sm_config_set_sideset_pins(&c, PINO_ENCODER);
  sm_config_set_clkdiv(&c, 1.0f);

  pio_gpio_init(pioEncoder, PINO_ENCODER);
  pio_sm_set_consecutive_pindirs(pioEncoder, smEncoder, PINO_ENCODER, 1, true);

  pio_sm_init(pioEncoder, smEncoder, offsetEncoder, &c);
  pio_sm_set_enabled(pioEncoder, smEncoder, true);

  pio_sm_put_blocking(pioEncoder, smEncoder, Y_CONST);
}

void imprimirCabecalho() {
  Serial.println();
  Serial.println("  tempo_ms |     Ea_V |      Ia_A |   theta_rad | omega_rad_s |  freq_Hz");
  Serial.println("-----------+----------+-----------+-------------+-------------+---------");
}

void setup() {
  Serial.begin(115200);
  unsigned long inicio = millis();
  while (!Serial && millis() - inicio < 3000) {
    delay(10);
  }

  Serial.println();
  Serial.println("=====================================");
  Serial.println(" Dispositivo de HIL - execucao continua (encoder via PIO)");
  Serial.println(" Comando: V <valor>   ex: V 12.0");
  Serial.println("=====================================");
  imprimirCabecalho();

  configurarPioEncoder();

  proximo = micros();
}

void atualizarFrequenciaEncoder(float omega) {
  float freqCalc = (PPR * fabsf(omega)) / (2.0f * PI);
  if (freqCalc < 1.0f) {
    freqCalc = 1.0f;
  }
  freqEncoderAtual = (uint32_t)(freqCalc + 0.5f);

  float clkSysHz = (float)clock_get_hz(clk_sys);
  float divisor = clkSysHz / (CICLOS_POR_PERIODO * freqCalc);

  if (divisor < 1.0f) {
    divisor = 1.0f;
  }
  if (divisor > 65536.0f) {
    divisor = 65536.0f;
  }

  pio_sm_set_clkdiv(pioEncoder, smEncoder, divisor);
}

void imprimirLinhaDados() {
  char buf[96];
  snprintf(buf, sizeof(buf), "%10lu | %8.4f | %9.6f | %11.6f | %11.6f | %7lu",
           millis(), Ea, x[0], x[1], x[2], (unsigned long)freqEncoderAtual);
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

  atualizarFrequenciaEncoder(x[2]);

  contadorAmostras++;
  if (contadorAmostras % AMOSTRAS_POR_PRINT == 0) {
    imprimirLinhaDados();
  }
}
