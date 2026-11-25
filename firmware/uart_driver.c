#include "uart_driver.h"
#include "pico/time.h"
#include "tusb.h"
#include <string.h>

// Comunicacao com o computador pela USB-CDC (porta serial virtual), usando o
// TinyUSB diretamente. A USB e inicializada e atendida no Core1
// (core1_main.c); estas funcoes so sao chamadas pelo Core1.

// Tempo maximo esperando espaco no buffer de envio antes de descartar o resto
// da mensagem (o computador parou de ler). Mesmo valor padrao do stdio_usb.
static const uint32_t TIMEOUT_ENVIO_US = 500000;

static char buffer_atual[UART_DRIVER_TAM_LINHA];
static int posicao_buffer = 0;

void uart_driver_iniciar(void) {
}

bool uart_driver_tentar_ler_linha(char destino[UART_DRIVER_TAM_LINHA]) {
    while (tud_cdc_available() > 0) {
        int c = tud_cdc_read_char();
        if (c < 0) {
            break;
        }
        if (c == '\n' || c == '\r') {
            if (posicao_buffer > 0) {
                buffer_atual[posicao_buffer] = '\0';
                strncpy(destino, buffer_atual, UART_DRIVER_TAM_LINHA - 1);
                destino[UART_DRIVER_TAM_LINHA - 1] = '\0';
                posicao_buffer = 0;
                return true;
            }
        } else if (posicao_buffer < UART_DRIVER_TAM_LINHA - 1) {
            buffer_atual[posicao_buffer++] = (char)c;
        } else {
            // Linha maior que o buffer: descarta e reinicia.
            posicao_buffer = 0;
        }
    }
    return false;
}

void uart_driver_enviar(const char *texto) {
    // Sem terminal aberto (DTR desligado), a mensagem e descartada, como no
    // stdio_usb do SDK.
    if (!tud_cdc_connected()) {
        return;
    }
    uint32_t restante = (uint32_t)strlen(texto);
    uint32_t inicio_espera = time_us_32();
    while (restante > 0) {
        uint32_t livre = tud_cdc_write_available();
        if (livre == 0) {
            tud_task();
            if (!tud_cdc_connected() ||
                (uint32_t)(time_us_32() - inicio_espera) > TIMEOUT_ENVIO_US) {
                return;
            }
            continue;
        }
        uint32_t n = (restante < livre) ? restante : livre;
        uint32_t escritos = tud_cdc_write(texto, n);
        texto += escritos;
        restante -= escritos;
        inicio_espera = time_us_32();
    }
    tud_cdc_write_flush();
}
