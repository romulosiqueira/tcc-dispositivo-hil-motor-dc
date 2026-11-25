#ifndef TELEMETRY_H
#define TELEMETRY_H

#include "pico/util/queue.h"
#include "command.h"

typedef struct {
    uint64_t t_ns;              // tempo do modelo em ns (o Core1 converte para s)
    float Ia;
    float theta;
    float omega;
    float tensao_media;
    float frequencia_pwm;
    EstadoMotor estado;
    int direcao_reversa;
    uint32_t relogio_pico_us;   // time_us_32() no instante da amostra, para medir o atraso do laco sem passar pelo PC
} Telemetria;

// Fila compartilhada Core0 -> Core1 (Core0 escreve, Core1 le), simetrica
// a fila_comandos (Core1 -> Core0). Tamanho pequeno de proposito: se o
// Core1 nao ler rapido o suficiente, telemetria antiga pode ser descartada
// (nao e critico perder uma amostra de telemetria, diferente de comando).
extern queue_t fila_telemetria;

#endif
