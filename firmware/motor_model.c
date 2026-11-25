#include "motor_model.h"
#include "input_driver.h"
#include "pulse_generator.h"
#include "matrix_expm.h"
#include "telemetry.h"
#include "pico/time.h"
#include "hardware/sync.h"
#include "hardware/clocks.h"
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// Parametros default: Rahman & Yahya (2021) -- ver Metodologia, Tabela de
// parametros do motor DC.
static const ParametrosMotor PARAMETROS_PADRAO = {
    .Jm = 0.093f,
    .Bm = 0.008f,
    .Kb = 0.6f,
    .Kt = 0.7274f,
    .Ra = 0.6f,
    .La = 0.006f,
    .Ts = 0.001f,
};

static float Ad[3][3];
static float Bd[3];
static float x[3] = {0.0f, 0.0f, 0.0f};
static float Ts_atual;
static EstadoMotor estado_atual = ESTADO_STOP;
static uint64_t tempo_total_ns = 0;
static uint32_t passo_ns = 100000;
static uint32_t contador_amostras = 0;
static float intervalo_telemetria_s = 0.1f;
static uint32_t amostras_por_telemetria = 100;

// Rajada (ver motor_model.h). 72 KB de RAM, usados so quando ha captura.
static AmostraCaptura captura[CAPTURA_MAX_AMOSTRAS];
static volatile int captura_estado = 0;
static uint32_t captura_n = 0;
static uint32_t captura_i = 0;
static uint32_t atraso_atual_ciclos = 0;
static float captura_ia0 = 0.0f;
static float captura_omega0 = 0.0f;
// A amostra e gravada durante o passo, mas o tempo de execucao so e conhecido
// depois dele: a captura so e dada como pronta em motor_model_registrar_execucao.
static bool captura_pendente = false;
static uint32_t captura_ultima = 0;

// Pior caso (ver motor_model.h).
static volatile uint32_t wcet_hist[WCET_HIST_N];
static volatile EstatisticaWcet wcet;
static bool passo_teve_comando = false;
static bool passo_rodou_modelo = false;
static bool passo_anterior_teve_comando = false;
static uint32_t ciclos_por_us = 125;

static void recalcula_amostras_por_telemetria(void) {
    amostras_por_telemetria = (uint32_t)(intervalo_telemetria_s / Ts_atual + 0.5f);
    if (amostras_por_telemetria < 1) {
        amostras_por_telemetria = 1;
    }
}

// Monta a matriz aumentada M = Ts * [[A, B], [0, 0]], calcula exp(M) e
// extrai Ad (bloco 3x3 superior esquerdo) e Bd (coluna 3x1 superior
// direita) -- discretizacao ZOH, ver Metodologia Secao 3.3.
static void recalcula_matrizes_discretas(const ParametrosMotor *p) {
    float A[3][3] = {
        {-p->Ra / p->La, 0.0f, -p->Kb / p->La},
        {0.0f,           0.0f, 1.0f},
        {p->Kt / p->Jm,  0.0f, -p->Bm / p->Jm},
    };
    float B[3] = {1.0f / p->La, 0.0f, 0.0f};

    // O laco agenda os passos em ciclos de clock: Ts e arredondado para um numero
    // inteiro de ciclos, e e esse Ts, o que o laco de fato cumpre, que entra na
    // discretizacao e no tempo do modelo.
    uint32_t ts_ciclos = (uint32_t)(p->Ts * (float)clock_get_hz(clk_sys) + 0.5f);
    if (ts_ciclos < 1u) {
        ts_ciclos = 1u;
    }
    float Ts = (float)ts_ciclos / (float)clock_get_hz(clk_sys);

    float M[4][4];
    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            M[i][j] = A[i][j] * Ts;
        }
        M[i][3] = B[i] * Ts;
    }
    M[3][0] = 0.0f;
    M[3][1] = 0.0f;
    M[3][2] = 0.0f;
    M[3][3] = 0.0f;

    float resultado[4][4];
    matrix_expm_4x4(M, resultado);

    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            Ad[i][j] = resultado[i][j];
        }
        Bd[i] = resultado[i][3];
    }

    Ts_atual = Ts;
    passo_ns = (uint32_t)((uint64_t)ts_ciclos * 1000000000ull / clock_get_hz(clk_sys));
    wcet.ts_ciclos = ts_ciclos;
    input_driver_definir_ts(Ts);
    recalcula_amostras_por_telemetria();
}

static void zera_wcet(void) {
    for (int i = 0; i < WCET_HIST_N; i++) {
        wcet_hist[i] = 0;
    }
    wcet.n = 0;
    wcet.max_ciclos = 0;
    wcet.max_cmd_ciclos = 0;
    wcet.estouros = 0;
    wcet.atraso_max_ciclos = 0;
}

void motor_model_iniciar(int pino_a, int pino_b, int pino_direcao, float ppr) {
    ciclos_por_us = clock_get_hz(clk_sys) / 1000000u;
    wcet.ciclos_por_us = ciclos_por_us;
    zera_wcet();
    input_driver_iniciar();
    pulse_generator_iniciar(pino_a, pino_b, pino_direcao, ppr);
    recalcula_matrizes_discretas(&PARAMETROS_PADRAO);
    x[0] = 0.0f;
    x[1] = 0.0f;
    x[2] = 0.0f;
    estado_atual = ESTADO_STOP;
}

static void aplica_comando(const Comando *cmd) {
    switch (cmd->tipo) {
        case COMANDO_ALTERA_ESTADO:
            estado_atual = cmd->dados.novo_estado;
            if (estado_atual == ESTADO_STOP) {
                pulse_generator_definir_omega(0.0f);
                if (captura_estado == 1) {
                    captura_estado = 0;   // captura interrompida: sem passos nao ha o que gravar
                    captura_pendente = false;
                }
            }
            break;
        case COMANDO_CAPTURA:
            if (captura_estado == 0) {
                captura_n = cmd->dados.captura_n;
                if (captura_n > CAPTURA_MAX_AMOSTRAS) {
                    captura_n = CAPTURA_MAX_AMOSTRAS;
                }
                captura_i = 0;
                captura_ia0 = x[0];
                captura_omega0 = x[2];
                captura_estado = 1;
            }
            break;
        case COMANDO_ALTERA_PARAMETROS:
            recalcula_matrizes_discretas(&cmd->dados.novos_parametros);
            break;
        case COMANDO_ALTERA_MODO:
            input_driver_definir_modo(cmd->dados.novo_modo);
            break;
        case COMANDO_ALTERA_TELEMETRIA:
            intervalo_telemetria_s = cmd->dados.intervalo_telemetria_s;
            recalcula_amostras_por_telemetria();
            break;
        case COMANDO_ZERA_WCET:
            zera_wcet();
            break;
    }
}

static void executa_passo_modelo(void) {
    float Ea = input_driver_ler_ea();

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

    if (captura_estado == 1) {
        captura[captura_i].Ia = x[0];
        captura[captura_i].omega = x[2];
        captura[captura_i].Ea = Ea;
        captura[captura_i].atraso_ciclos = (atraso_atual_ciclos > 65535u) ? 65535u : (uint16_t)atraso_atual_ciclos;
        captura[captura_i].exec_ciclos = 0;
        captura_ultima = captura_i++;
        captura_pendente = true;
    }

    pulse_generator_definir_omega(x[2]);

    tempo_total_ns += passo_ns;
    contador_amostras++;
    if (contador_amostras % amostras_por_telemetria == 0) {
        Telemetria telem;
        // o tempo vai cru, em ns: a conversao para segundos (precisao dupla, em
        // software no M0+) e feita pelo Core1, fora do laco de tempo real
        telem.t_ns = tempo_total_ns;
        telem.Ia = x[0];
        telem.theta = x[1];
        telem.omega = x[2];
        telem.tensao_media = input_driver_obter_tensao_media();
        telem.frequencia_pwm = input_driver_obter_frequencia();
        telem.estado = estado_atual;
        telem.direcao_reversa = pulse_generator_direcao_reversa();
        telem.relogio_pico_us = time_us_32();
        // Nao bloqueia: se o Core1 nao tiver lido a amostra anterior a
        // tempo, essa e descartada em vez de atrasar o laco de tempo real.
        queue_try_add(&fila_telemetria, &telem);
    }
}

void motor_model_passo(void) {
    Comando cmd;
    passo_teve_comando = false;
    passo_rodou_modelo = false;
    if (queue_try_remove(&fila_comandos, &cmd)) {
        // O passo do modelo continua no mesmo ciclo: pular o passo deslocava o
        // estado do motor 1 Ts em relacao ao PWM a cada comando recebido.
        aplica_comando(&cmd);
        passo_teve_comando = true;
    }

    if (estado_atual == ESTADO_RUNNING) {
        executa_passo_modelo();
        passo_rodou_modelo = true;
    }
}

void motor_model_definir_atraso(uint32_t atraso_ciclos) {
    atraso_atual_ciclos = atraso_ciclos;
}

void motor_model_registrar_execucao(uint32_t ciclos) {
    if (captura_pendente) {
        captura[captura_ultima].exec_ciclos = (ciclos > 65535u) ? 65535u : (uint16_t)ciclos;
        captura_pendente = false;
        if (captura_i >= captura_n) {
            __mem_fence_release();   // as amostras ficam visiveis ao Core1 antes do estado
            captura_estado = 2;
        }
    }

    // O atraso de um passo e causado pelo passo anterior: se este aplicou um
    // comando, o atraso fica fora do maximo, como o tempo do proprio comando.
    bool anterior_teve_comando = passo_anterior_teve_comando;
    passo_anterior_teve_comando = passo_teve_comando;
    if (!passo_rodou_modelo) {
        return;
    }
    if (!anterior_teve_comando && atraso_atual_ciclos > wcet.atraso_max_ciclos) {
        wcet.atraso_max_ciclos = atraso_atual_ciclos;
    }
    if (passo_teve_comando) {
        if (ciclos > wcet.max_cmd_ciclos) {
            wcet.max_cmd_ciclos = ciclos;
        }
        return;
    }
    wcet.n++;
    if (ciclos > wcet.max_ciclos) {
        wcet.max_ciclos = ciclos;
    }
    if (ciclos > wcet.ts_ciclos) {
        wcet.estouros++;
    }
    uint32_t faixa = ciclos >> WCET_HIST_DESLOC;
    wcet_hist[(faixa < WCET_HIST_N) ? faixa : (WCET_HIST_N - 1)]++;
}

void motor_model_wcet_obter(EstatisticaWcet *e, const volatile uint32_t **hist) {
    e->n = wcet.n;
    e->max_ciclos = wcet.max_ciclos;
    e->max_cmd_ciclos = wcet.max_cmd_ciclos;
    e->estouros = wcet.estouros;
    e->atraso_max_ciclos = wcet.atraso_max_ciclos;
    e->ts_ciclos = wcet.ts_ciclos;
    e->ciclos_por_us = wcet.ciclos_por_us;
    *hist = wcet_hist;
}

int motor_model_captura_estado(void) {
    return captura_estado;
}

const AmostraCaptura *motor_model_captura_dados(uint32_t *n, float *ia0, float *omega0) {
    __mem_fence_acquire();
    *n = captura_n;
    *ia0 = captura_ia0;
    *omega0 = captura_omega0;
    return captura;
}

void motor_model_captura_liberar(void) {
    captura_estado = 0;
}

EstadoMotor motor_model_obter_estado(void) {
    return estado_atual;
}

float motor_model_obter_x(int indice) {
    if (indice < 0 || indice > 2) {
        return 0.0f;
    }
    return x[indice];
}

float motor_model_obter_ts(void) {
    return Ts_atual;
}

uint32_t motor_model_obter_ts_ciclos(void) {
    return wcet.ts_ciclos;
}
