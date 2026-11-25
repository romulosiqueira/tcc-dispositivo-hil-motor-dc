#ifndef UART_DRIVER_H
#define UART_DRIVER_H

#include <stdbool.h>

#define UART_DRIVER_TAM_LINHA 96

// Interface de comandos via USB (stdio_usb do pico-sdk), pelo mesmo cabo
// ja usado para gravar/alimentar a placa -- nao precisa de adaptador
// serial externo. O nome do arquivo ficou "uart_driver" por historico,
// mas a implementacao usa USB-CDC.
void uart_driver_iniciar(void);

// Tenta obter a proxima linha completa recebida (sem bloquear). Retorna
// true e preenche destino se havia uma linha pronta; false caso contrario.
bool uart_driver_tentar_ler_linha(char destino[UART_DRIVER_TAM_LINHA]);

// Envia uma string pela USB (usado para mandar telemetria formatada).
void uart_driver_enviar(const char *texto);

#endif
