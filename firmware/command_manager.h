#ifndef COMMAND_MANAGER_H
#define COMMAND_MANAGER_H

void command_manager_iniciar(void);

// Chamar em laco no Core1: processa uma linha recebida (se houver) e
// encaminha para fila_comandos; processa uma amostra de telemetria (se
// houver) e envia formatada pelo UART.
void command_manager_processar(void);

#endif
