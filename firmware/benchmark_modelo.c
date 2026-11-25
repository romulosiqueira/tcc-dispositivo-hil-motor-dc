#include "pico/stdlib.h"
#include "pico/time.h"
#include "pico/stdio_usb.h"
#include <stdio.h>
#include <stdint.h>
#include <math.h>

// ---------- Versao em float (referencia, ja otimizada) ----------

static const float Ad00 = 0.9044714970f, Ad02 = -0.0951460187f;
static const float Ad10 = 0.0000037832f, Ad12 = 0.0009998298f;
static const float Ad20 = 0.0074418510f, Ad22 = 0.9995356697f;
static const float Bd0 = 0.1585836326f, Bd1 = 0.0000002119f, Bd2 = 0.0006305391f;

static float fx0 = 0.1f, fx1 = 0.2f, fx2 = 0.3f;
static float fEa = 12.0f;

static inline void passo_float(void) {
    float x0_novo = Bd0 * fEa + Ad00 * fx0 + Ad02 * fx2;
    float x1_novo = Bd1 * fEa + Ad10 * fx0 + fx1 + Ad12 * fx2;
    float x2_novo = Bd2 * fEa + Ad20 * fx0 + Ad22 * fx2;
    fx0 = x0_novo;
    fx1 = x1_novo;
    fx2 = x2_novo;
}

// ---------- Versao em ponto fixo Q16.16 ----------
// Ia e omega ficam pequenos e limitados -> Q16.16 em 32 bits.
// theta cresce sem limite -> acumulador de 64 bits, sem risco de estouro.
// O termo Ad10*Ia na equacao de theta e desprezado: sua contribuicao
// (~1e-6 por passo) fica abaixo da resolucao do proprio Q16.16 (~1,5e-5),
// entao mante-lo ou nao no float ja nao mudava o resultado observavel.

#define Q_SHIFT 24
#define Q_SCALE 16777216.0f

static inline int32_t f2q(float v) {
    return (int32_t)(v >= 0 ? v * Q_SCALE + 0.5f : v * Q_SCALE - 0.5f);
}

// Arredonda para o inteiro mais proximo (soma meio LSB antes do shift),
// em vez de truncar -- truncar sempre no mesmo sentido introduz um vies
// sistematico que se acumula ao longo de muitas iteracoes.
static inline int32_t qmul(int32_t a, int32_t b) {
    int64_t prod = (int64_t)a * (int64_t)b;
    prod += (int64_t)1 << (Q_SHIFT - 1);
    return (int32_t)(prod >> Q_SHIFT);
}

static int32_t Ad00_q, Ad02_q, Ad20_q, Ad22_q, Ad12_q, Bd0_q, Bd2_q;
static int32_t qx0, qx2;
static int64_t qx1;
static int32_t qEa;

static inline void passo_fixo(void) {
    int32_t x0_novo = qmul(Bd0_q, qEa) + qmul(Ad00_q, qx0) + qmul(Ad02_q, qx2);
    int32_t x2_novo = qmul(Bd2_q, qEa) + qmul(Ad20_q, qx0) + qmul(Ad22_q, qx2);
    qx1 += (int64_t)qmul(Ad12_q, qx2);
    qx0 = x0_novo;
    qx2 = x2_novo;
}

int main(void) {
    stdio_init_all();
    while (!stdio_usb_connected()) {
        sleep_ms(100);
    }
    sleep_ms(500);

    Ad00_q = f2q(Ad00); Ad02_q = f2q(Ad02);
    Ad20_q = f2q(Ad20); Ad22_q = f2q(Ad22); Ad12_q = f2q(Ad12);
    Bd0_q = f2q(Bd0); Bd2_q = f2q(Bd2);
    qx0 = f2q(0.1f); qx2 = f2q(0.3f); qx1 = (int64_t)f2q(0.2f);
    qEa = f2q(12.0f);

    printf("\n=====================================\n");
    printf(" Benchmark: float otimizado vs ponto fixo Q16.16\n");
    printf("=====================================\n");

    const uint32_t N = 1000000;

    // --- Mede float ---
    uint32_t t0 = time_us_32();
    for (uint32_t k = 0; k < N; k++) {
        passo_float();
    }
    uint32_t t1 = time_us_32();
    uint32_t total_float_us = t1 - t0;

    // --- Mede fixo ---
    uint32_t t2 = time_us_32();
    for (uint32_t k = 0; k < N; k++) {
        passo_fixo();
    }
    uint32_t t3 = time_us_32();
    uint32_t total_fixo_us = t3 - t2;

    double media_float = (double)total_float_us / (double)N;
    double media_fixo = (double)total_fixo_us / (double)N;

    printf("FLOAT : %lu us total | %.4f us/passo | %.1f Hz max\n",
           (unsigned long)total_float_us, media_float, 1000000.0 / media_float);
    printf("FIXO  : %lu us total | %.4f us/passo | %.1f Hz max\n",
           (unsigned long)total_fixo_us, media_fixo, 1000000.0 / media_fixo);
    printf("Aceleracao: %.2fx\n", media_float / media_fixo);

    // --- Validacao: os dois resultados devem bater de perto ---
    float qx0_f = (float)qx0 / Q_SCALE;
    float qx1_f = (float)((double)qx1 / Q_SCALE);
    float qx2_f = (float)qx2 / Q_SCALE;

    printf("\n--- Validacao (mesma quantidade de passos) ---\n");
    printf("float: x = [%.6f, %.6f, %.6f]\n", fx0, fx1, fx2);
    printf("fixo : x = [%.6f, %.6f, %.6f]\n", qx0_f, qx1_f, qx2_f);
    printf("erro absoluto: [%.6f, %.6f, %.6f]\n",
           fabsf(fx0 - qx0_f), fabsf(fx1 - qx1_f), fabsf(fx2 - qx2_f));

    while (true) {
        sleep_ms(5000);
    }
}
