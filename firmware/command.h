#ifndef COMMAND_H
#define COMMAND_H

#include "pico/util/queue.h"
#include <stdint.h>

typedef enum {
    ESTADO_STOP = 0,
    ESTADO_RUNNING = 1,
} EstadoMotor;

typedef enum {
    COMANDO_ALTERA_ESTADO = 0,
    COMANDO_ALTERA_PARAMETROS = 1,
    COMANDO_ALTERA_MODO = 2,
    COMANDO_ALTERA_TELEMETRIA = 3,
    COMANDO_CAPTURA = 4,
    COMANDO_ZERA_WCET = 5,
} ComandoTipo;

// Parametros fisicos do motor (ver Metodologia, Tabela de parametros) mais
// o periodo de amostragem. Ao chegar um COMANDO_ALTERA_PARAMETROS, o
// motor_model recalcula A, B continuos a partir daqui e depois Ad, Bd
// discretos (ZOH) via exponencial de matriz -- ver matrix_expm.h.
typedef struct {
    float Jm;
    float Bm;
    float Kb;
    float Kt;
    float Ra;
    float La;
    float Ts;
} ParametrosMotor;

typedef struct {
    ComandoTipo tipo;
    union {
        EstadoMotor novo_estado;
        ParametrosMotor novos_parametros;
        int novo_modo;               // 0 = chaveado, 1 = tensao media, 2 = fracao
        float intervalo_telemetria_s;
        uint32_t captura_n;          // numero de passos a gravar na rajada
    } dados;
} Comando;

// Fila compartilhada entre Core0 e Core1 (Core1 empurra comandos, Core0 consome).
// Implementada como queue_t (pico-sdk) porque o Comando não cabe numa palavra
// de 32 bits, que é o limite da multicore_fifo bruta do hardware.
extern queue_t fila_comandos;

#endif
