#include "encoder.h"
#include "hardware/clocks.h"
#include "pulso_encoder_quad.pio.h"

namespace {
  const uint32_t Y_CONST = 298;
  const float CICLOS_POR_PERIODO = 4.0f * ((float)Y_CONST + 2.0f) + 2.0f;

  PIO pio = pio0;
  int sm = -1;
  uint offset;

  int pinoDirecaoInterno;
  float pprInterno;
  float frequenciaAtualHz = 0.0f;
  bool reversoAtual = false;
}

void encoderIniciar(int pinoA, int pinoB, int pinoDirecao, float ppr) {
  pinoDirecaoInterno = pinoDirecao;
  pprInterno = ppr;

  pinMode(pinoDirecao, OUTPUT);
  digitalWrite(pinoDirecao, LOW);

  offset = pio_add_program(pio, &pulso_encoder_quad_program);
  sm = pio_claim_unused_sm(pio, true);

  pio_sm_config c = pulso_encoder_quad_program_get_default_config(offset);
  sm_config_set_sideset_pins(&c, pinoA);
  sm_config_set_jmp_pin(&c, pinoDirecao);
  sm_config_set_clkdiv(&c, 1.0f);

  pio_gpio_init(pio, pinoA);
  pio_gpio_init(pio, pinoB);
  pio_sm_set_consecutive_pindirs(pio, sm, pinoA, 2, true);

  pio_sm_init(pio, sm, offset, &c);
  pio_sm_set_enabled(pio, sm, true);

  pio_sm_put_blocking(pio, sm, Y_CONST);
}

void encoderDefinirRPM(float rpm) {
  reversoAtual = (rpm < 0.0f);
  digitalWrite(pinoDirecaoInterno, reversoAtual ? HIGH : LOW);

  float freqCalc = pprInterno * fabsf(rpm) / 60.0f;
  if (freqCalc < 1.0f) {
    freqCalc = 1.0f;
  }
  frequenciaAtualHz = freqCalc;

  float clkSysHz = (float)clock_get_hz(clk_sys);
  float divisor = clkSysHz / (CICLOS_POR_PERIODO * freqCalc);

  if (divisor < 1.0f) {
    divisor = 1.0f;
  }
  if (divisor > 65536.0f) {
    divisor = 65536.0f;
  }

  pio_sm_set_clkdiv(pio, sm, divisor);
}

float encoderObterFrequenciaHz() {
  return frequenciaAtualHz;
}

bool encoderDirecaoReversa() {
  return reversoAtual;
}
