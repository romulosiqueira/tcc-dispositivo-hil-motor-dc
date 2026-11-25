#ifndef MOTOR_MODEL_H
#define MOTOR_MODEL_H

#include "command.h"

// Inicializa o modelo do motor, a entrada e o gerador de pulsos.
// pino_a/pino_b/pino_direcao: mesmos GPIOs ja validados (canal A, canal B,
// direcao interna do PIO).
void motor_model_iniciar(int pino_a, int pino_b, int pino_direcao, float ppr);

// Executa uma iteracao do executivo ciclico (ver diagrama de estados):
// checa a fila de comandos; se vazia, roda um passo do modelo apenas se
// o estado atual for ESTADO_RUNNING. Deve ser chamada a cada Ts.
void motor_model_passo(void);

// Captura em rajada: grava, a cada passo do modelo, Ia, omega e a tensao
// aplicada (Ea), sem passar pela telemetria. O Core0 grava; o Core1 despeja pela
// USB quando o estado vira "pronta". Estados: 0 ociosa, 1 gravando, 2 pronta.
#include <stdint.h>
#define CAPTURA_MAX_AMOSTRAS 6000
typedef struct {
    float Ia;
    float omega;
    float Ea;
    uint16_t atraso_ciclos; // quanto o passo comecou depois do instante previsto, em ciclos (satura em 65535)
    uint16_t exec_ciclos; // tempo de execucao do passo em ciclos de clock (satura em 65535)
} AmostraCaptura;

// O laco do Core0 informa, a cada iteracao, o atraso do passo atual.
void motor_model_definir_atraso(uint32_t atraso_ciclos);

// Pior caso do tempo de execucao: o laco do Core0 mede cada passo em ciclos de
// clock (SysTick) e informa aqui, depois do passo. Guarda o maximo, um
// histograma e quantos passos passaram de Ts, desde o ultimo COMANDO_ZERA_WCET.
// Passos que aplicaram um comando ficam num maximo separado (recalcular as
// matrizes, por exemplo, e feito entre ensaios).
void motor_model_registrar_execucao(uint32_t ciclos);
#define WCET_HIST_N 256
#define WCET_HIST_DESLOC 5   // faixas de 32 ciclos (0,256 us a 125 MHz)
typedef struct {
    uint32_t n;              // passos do modelo medidos (sem comando)
    uint32_t max_ciclos;     // maior tempo de execucao, passos sem comando
    uint32_t max_cmd_ciclos; // maior tempo de execucao, passos que aplicaram comando
    uint32_t estouros;       // passos sem comando com execucao maior que Ts
    uint32_t atraso_max_ciclos;  // maior atraso de inicio observado, em ciclos
    uint32_t ts_ciclos;      // Ts atual em ciclos
    uint32_t ciclos_por_us;
} EstatisticaWcet;
void motor_model_wcet_obter(EstatisticaWcet *e, const volatile uint32_t **hist);
int motor_model_captura_estado(void);
// Devolve as amostras e o estado inicial (antes do primeiro passo gravado).
const AmostraCaptura *motor_model_captura_dados(uint32_t *n, float *ia0, float *omega0);
void motor_model_captura_liberar(void);

// Estado atual (util para telemetria/depuracao).
EstadoMotor motor_model_obter_estado(void);
float motor_model_obter_x(int indice);
float motor_model_obter_ts(void);
// Ts em ciclos de clock: a base de tempo do laco do Core0.
uint32_t motor_model_obter_ts_ciclos(void);

#endif
