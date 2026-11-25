#include "command.h"

// Definicao da fila compartilhada declarada em command.h.
// queue_init(&fila_comandos, sizeof(Comando), N) deve ser chamado uma
// unica vez, a partir do main() no Core0, ANTES de multicore_launch_core1,
// para que a fila ja exista quando o Core1 comecar a empurrar comandos.
queue_t fila_comandos;
