#include "command_manager.h"
#include "tusb.h"

// Laco do Core1: sem restricao de tempo real como o Core0. Aqui ficam a USB
// e o tratamento de comandos e telemetria.
//
// A USB e inicializada diretamente pelo TinyUSB neste nucleo, e nao por
// stdio_init_all(): o stdio_usb do SDK so aceita ser iniciado no nucleo do
// alarm pool padrao (Core0) e depende de um alarme que dispara no Core0. Com
// tusb_init() aqui, a interrupcao da USB e instalada no Core1, e o tud_task()
// e chamado neste laco; o Core0 fica sem nenhuma interrupcao da USB.
// O laco nao usa sleep_ms(), que tambem dependeria de alarmes do Core0.
void core1_entry(void) {
    tusb_init();
    command_manager_iniciar();

    while (true) {
        tud_task();
        command_manager_processar();
    }
}
