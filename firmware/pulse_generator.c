#include "pulse_generator.h"
#include "hardware/clocks.h"
#include "hardware/gpio.h"
#include "hardware/pio.h"
#include "pico/time.h"
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include "pulso_encoder_quad.pio.h"

static const uint32_t Y_CONST = 298;

static PIO pio = pio0;
static int sm = -1;
static uint offset;

static int pino_direcao_interno;
static float ppr_interna;
static int reverso_atual = 0;
static void recalcula_constantes(void);

// Abaixo de FREQ_PARADA_HZ os pulsos param; so voltam acima de FREQ_RETOMA_HZ
// (o divisor do PIO limita a frequencia minima gerada a ~1,6 Hz).
static const float FREQ_PARADA_HZ = 1.0f;
static const float FREQ_RETOMA_HZ = 1.6f;
static bool sm_ativa = false;
static bool sm_ja_rodou = false;
static const uint32_t INTERVALO_ATUALIZACAO_US = 200;
static uint32_t ultima_atualizacao_us = 0;
static int pino_a_interno;
static int pino_b_interno;

// Ao religar depois de uma parada no meio de um ciclo de quadratura, o PIO
// continuaria o ciclo no sentido antigo. Pula direto para a instrucao que
// gera a proxima fase no sentido novo (indices das instrucoes em
// pulso_encoder_quad.pio; a fase e A | B<<1, A = LSB). O salto leva o side-set
// da fase atual: sem ele, o JMP saia com side-set 00 e os dois canais caiam a
// zero por um ciclo do PIO, gerando duas bordas espurias a cada retomada.
static void posiciona_sm_na_fase_atual(bool reverso) {
    static const uint8_t entrada_frente[4] = {5, 7, 3, 9};
    static const uint8_t entrada_reverso[4] = {14, 12, 16, 18};
    uint fase = (gpio_get(pino_a_interno) ? 1u : 0u) | (gpio_get(pino_b_interno) ? 2u : 0u);
    uint destino = reverso ? entrada_reverso[fase] : entrada_frente[fase];
    pio_sm_exec(pio, sm, pio_encode_jmp(offset + destino) | pio_encode_sideset(2, fase));
}

static float ciclos_por_periodo(void) {
    return 4.0f * ((float)Y_CONST + 2.0f) + 2.0f;
}

void pulse_generator_iniciar(int pino_a, int pino_b, int pino_direcao, float ppr) {
    pino_direcao_interno = pino_direcao;
    pino_a_interno = pino_a;
    pino_b_interno = pino_b;
    ppr_interna = ppr;
    recalcula_constantes();

    gpio_init(pino_direcao);
    gpio_set_dir(pino_direcao, GPIO_OUT);
    gpio_put(pino_direcao, 0);

    offset = pio_add_program(pio, &pulso_encoder_quad_program);
    sm = pio_claim_unused_sm(pio, true);

    pio_sm_config c = pulso_encoder_quad_program_get_default_config(offset);
    sm_config_set_sideset_pins(&c, pino_a);
    sm_config_set_jmp_pin(&c, pino_direcao);
    sm_config_set_clkdiv(&c, 1.0f);

    pio_gpio_init(pio, pino_a);
    pio_gpio_init(pio, pino_b);
    pio_sm_set_consecutive_pindirs(pio, sm, pino_a, 2, true);

    pio_sm_init(pio, sm, offset, &c);
    pio_sm_put_blocking(pio, sm, Y_CONST);

    // Parada ate a primeira velocidade nao nula: sem pulsos com o motor parado.
    pio_sm_set_enabled(pio, sm, false);
    sm_ativa = false;
}

// Constantes que convertem |omega| (rad/s) direto no divisor do PIO, recalculadas
// so quando o PPR muda: divisor = clk / (ciclos_por_periodo * f) e
// f = PPR * |omega| / (2 pi), entao divisor * 256 = k_div256 / |omega|.
static float k_div256;
static float omega_parada;   // |omega| que corresponde a FREQ_PARADA_HZ
static float omega_retoma;   // |omega| que corresponde a FREQ_RETOMA_HZ
static float omega_abs_atual = 0.0f;

static void recalcula_constantes(void) {
    const float dois_pi = 6.283185307f;
    k_div256 = 256.0f * (float)clock_get_hz(clk_sys) * dois_pi / (ciclos_por_periodo() * ppr_interna);
    omega_parada = dois_pi * FREQ_PARADA_HZ / ppr_interna;
    omega_retoma = dois_pi * FREQ_RETOMA_HZ / ppr_interna;
}

void pulse_generator_definir_omega(float omega) {
    int reverso = (omega < 0.0f);
    if (reverso != reverso_atual) {
        reverso_atual = reverso;
        gpio_put(pino_direcao_interno, reverso ? 1 : 0);
    }

    // A frequencia so e atualizada a cada INTERVALO_ATUALIZACAO_US com a SM ja
    // rodando; parada, retomada e sentido continuam tratados no mesmo passo. A
    // conta e uma unica divisao em float, e o divisor (16 bits inteiros + 8 de
    // fracao) e escrito direto no registrador: antes, com a conversao para rpm,
    // varias divisoes e a funcao do SDK, o passo da atualizacao custava ~7 us.
    float w = fabsf(omega);
    uint32_t agora_us = time_us_32();
    if (sm_ativa && w != 0.0f &&
        (uint32_t)(agora_us - ultima_atualizacao_us) < INTERVALO_ATUALIZACAO_US) {
        return;
    }
    ultima_atualizacao_us = agora_us;
    omega_abs_atual = w;

    if (w < omega_parada) {
        if (sm_ativa) {
            pio_sm_set_enabled(pio, sm, false);
            sm_ativa = false;
        }
        return;
    }
    if (!sm_ativa && w < omega_retoma) {
        return;
    }

    // divisor entre 1 e 65536 (INT = 0 representa 65536 no registrador),
    // arredondado para o 1/256 mais proximo, como faz o SDK (truncar deixava a
    // frequencia sempre um pouco acima, ~0,05% a 364 rad/s)
    float d = k_div256 / w + 0.5f;
    uint32_t div256 = (d >= 16777216.0f) ? 16777216u : (d <= 256.0f ? 256u : (uint32_t)d);
    pio->sm[sm].clkdiv = (((div256 >> 8) & 0xFFFFu) << PIO_SM0_CLKDIV_INT_LSB) |
                         ((div256 & 0xFFu) << PIO_SM0_CLKDIV_FRAC_LSB);

    if (!sm_ativa) {
        if (sm_ja_rodou) {
            posiciona_sm_na_fase_atual(reverso_atual);
        }
        pio_sm_set_enabled(pio, sm, true);
        sm_ativa = true;
        sm_ja_rodou = true;
    }
}

void pulse_generator_definir_ppr(float ppr) {
    ppr_interna = ppr;
    recalcula_constantes();
}

float pulse_generator_obter_frequencia_hz(void) {
    return ppr_interna * omega_abs_atual / 6.283185307f;
}

int pulse_generator_direcao_reversa(void) {
    return reverso_atual;
}
