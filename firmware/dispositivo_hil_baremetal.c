#include "pico/stdlib.h"
#include "pico/multicore.h"
#include "command.h"
#include "telemetry.h"

void core0_entry(void);
void core1_entry(void);

int main(void) {
    // A USB e inicializada pelo TinyUSB no Core1 (core1_entry), para que a sua
    // interrupcao rode la e nao atrase o laco de tempo real do Core0.
    queue_init(&fila_comandos, sizeof(Comando), 8);
    queue_init(&fila_telemetria, sizeof(Telemetria), 8);

    multicore_launch_core1(core1_entry);

    core0_entry();

    return 0;
}
