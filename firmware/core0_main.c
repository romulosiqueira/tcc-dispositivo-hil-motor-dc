#include "motor_model.h"
#include "pico/time.h"
#include "hardware/gpio.h"
#include "hardware/structs/systick.h"
#include "hardware/regs/m0plus.h"
#include <stdbool.h>
#include <stdint.h>

static const int PINO_ENCODER_A = 4;
static const int PINO_ENCODER_B = 5;
static const int PINO_DIRECAO = 6;
static const int PINO_DEBUG_TEMPO_REAL = 7;
static const float PPR_INICIAL = 400.0f;

#define MASCARA_24 0x00FFFFFFu
#define ATRASO_RESSINCRONIZA (1 << 22)   // ciclos (~33 ms a 125 MHz)

// Contador crescente de ciclos, a partir do SysTick (que conta para baixo).
static inline uint32_t ciclos_agora(void) {
    return MASCARA_24 - systick_hw->cvr;
}

// a - b, com sinal, para instantes de 24 bits que dao a volta.
static inline int32_t diferenca_24(uint32_t a, uint32_t b) {
    return ((int32_t)((a - b) << 8)) >> 8;
}

// Executivo ciclico do Core0. Chamar a partir de core1_entry() depois de
// queue_init(&fila_comandos, ...) e antes de multicore_launch_core1(...)
// terem sido feitos no main() (ver command.c).
void core0_entry(void) {
    motor_model_iniciar(PINO_ENCODER_A, PINO_ENCODER_B, PINO_DIRECAO, PPR_INICIAL);

    gpio_init(PINO_DEBUG_TEMPO_REAL);
    gpio_set_dir(PINO_DEBUG_TEMPO_REAL, GPIO_OUT);
    gpio_put(PINO_DEBUG_TEMPO_REAL, 0);

    // SysTick do Core0 contando ciclos do processador (24 bits, sem interrupcao).
    // E a base de tempo do laco: os instantes dos passos, o atraso de inicio e o
    // tempo de execucao sao contados em ciclos (8 ns a 125 MHz). O contador da a
    // volta a cada ~134 ms; as diferencas sao feitas modulo 2^24, o que vale para
    // intervalos de ate ~67 ms, muito mais que qualquer Ts usado.
    systick_hw->rvr = 0x00FFFFFFu;
    systick_hw->cvr = 0;
    systick_hw->csr = M0PLUS_SYST_CSR_CLKSOURCE_BITS | M0PLUS_SYST_CSR_ENABLE_BITS;

    uint32_t proximo = ciclos_agora();
    uint32_t ciclo_inicio = 0;
    bool primeiro = true;

    while (true) {
        proximo = (proximo + motor_model_obter_ts_ciclos()) & MASCARA_24;
        // Tempo de execucao do passo anterior: do fim da espera ate aqui, ou seja,
        // tudo o que o laco faz por passo, inclusive o calculo do proximo instante.
        uint32_t ciclo_fim = ciclos_agora();
        if (!primeiro) {
            motor_model_registrar_execucao((ciclo_fim - ciclo_inicio) & MASCARA_24);
        }
        primeiro = false;
        while (diferenca_24(ciclos_agora(), proximo) < 0) {
            // busy-wait ate completar Ts; ver Metodologia sobre garantia de tempo real
        }
        ciclo_inicio = ciclos_agora();
        // Atraso do passo: quanto ele comecou depois do instante previsto, em ciclos.
        int32_t atraso = diferenca_24(ciclo_inicio, proximo);
        motor_model_definir_atraso((uint32_t)atraso);
        // Com Ts menor que o passo, o atraso cresce sem parar; antes de chegar a
        // metade da volta do contador (~67 ms), quando a diferenca trocaria de
        // sinal, o laco desiste do tempo perdido e se ressincroniza. Em operacao
        // normal o atraso nunca chega perto disso.
        if (atraso > ATRASO_RESSINCRONIZA) {
            proximo = ciclo_inicio;
        }
        gpio_xor_mask(1u << PINO_DEBUG_TEMPO_REAL);

        motor_model_passo();
    }
}
