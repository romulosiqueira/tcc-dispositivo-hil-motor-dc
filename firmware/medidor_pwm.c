#include "pico/stdlib.h"
#include "pico/stdio_usb.h"
#include "pico/time.h"
#include "hardware/gpio.h"
#include "hardware/irq.h"
#include "hardware/sync.h"
#include <stdio.h>

#define PINO_ENTRADA_PWM 26

static volatile uint32_t tempo_subida_atual = 0;
static volatile uint32_t tempo_subida_anterior = 0;
static volatile uint32_t tempo_alto_us = 0;
static volatile uint32_t periodo_us = 0;
static volatile bool amostra_pronta = false;

static void gpio_callback(uint gpio, uint32_t eventos) {
    uint32_t agora = time_us_32();

    if (eventos & GPIO_IRQ_EDGE_RISE) {
        tempo_subida_anterior = tempo_subida_atual;
        tempo_subida_atual = agora;
        if (tempo_subida_anterior != 0) {
            periodo_us = tempo_subida_atual - tempo_subida_anterior;
        }
    }

    if (eventos & GPIO_IRQ_EDGE_FALL) {
        if (tempo_subida_atual != 0) {
            tempo_alto_us = agora - tempo_subida_atual;
            if (periodo_us > 0) {
                amostra_pronta = true;
            }
        }
    }
}

int main(void) {
    stdio_init_all();
    while (!stdio_usb_connected()) {
        sleep_ms(100);
    }
    sleep_ms(500);

    printf("\n=====================================\n");
    printf(" Medidor de PWM (duty cycle e frequencia)\n");
    printf(" Entrada: GPIO%d\n", PINO_ENTRADA_PWM);
    printf("=====================================\n");

    gpio_init(PINO_ENTRADA_PWM);
    gpio_set_dir(PINO_ENTRADA_PWM, GPIO_IN);
    gpio_set_irq_enabled_with_callback(PINO_ENTRADA_PWM,
                                        GPIO_IRQ_EDGE_RISE | GPIO_IRQ_EDGE_FALL,
                                        true, &gpio_callback);

    while (true) {
        if (amostra_pronta) {
            uint32_t alto_local;
            uint32_t periodo_local;

            uint32_t estado_irq = save_and_disable_interrupts();
            alto_local = tempo_alto_us;
            periodo_local = periodo_us;
            amostra_pronta = false;
            restore_interrupts(estado_irq);

            float duty = (float)alto_local / (float)periodo_local * 100.0f;
            float freq = 1000000.0f / (float)periodo_local;

            printf("Periodo: %lu us | Alto: %lu us | Duty: %.2f%% | Freq: %.2f Hz\n",
                   (unsigned long)periodo_local, (unsigned long)alto_local, duty, freq);
        }
        sleep_ms(200);
    }
}
