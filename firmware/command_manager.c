#include "command_manager.h"
#include "uart_driver.h"
#include "command.h"
#include "telemetry.h"
#include "motor_model.h"
#include "hardware/clocks.h"
#include <stdio.h>
#include <string.h>

// Identificacao do firmware, impressa no cabecalho da captura em rajada.
#define FW_VERSAO "CICLO5-2026-11-14"

// Pior caso do tempo de execucao dos passos desde o ultimo "WCET ZERA": resumo e
// as faixas nao vazias do histograma (cada faixa tem 2^WCET_HIST_DESLOC ciclos).
static void envia_wcet(void) {
    EstatisticaWcet e;
    const volatile uint32_t *hist;
    motor_model_wcet_obter(&e, &hist);
    char buf[200];
    snprintf(buf, sizeof(buf),
             "WCET_INI n %lu max_ciclos %lu max_cmd_ciclos %lu estouros %lu atraso_max_ciclos %lu "
             "ts_ciclos %lu ciclos_por_us %lu faixa_ciclos %u fw %s\n",
             (unsigned long)e.n, (unsigned long)e.max_ciclos, (unsigned long)e.max_cmd_ciclos,
             (unsigned long)e.estouros, (unsigned long)e.atraso_max_ciclos, (unsigned long)e.ts_ciclos,
             (unsigned long)e.ciclos_por_us, 1u << WCET_HIST_DESLOC, FW_VERSAO);
    uart_driver_enviar(buf);
    for (int i = 0; i < WCET_HIST_N; i++) {
        uint32_t c = hist[i];
        if (c != 0) {
            snprintf(buf, sizeof(buf), "H %d %lu\n", i, (unsigned long)c);
            uart_driver_enviar(buf);
        }
    }
    uart_driver_enviar("WCET_FIM\n");
}

static void processa_linha(const char *linha) {
    Comando cmd;

    if (strcmp(linha, "RUN") == 0) {
        cmd.tipo = COMANDO_ALTERA_ESTADO;
        cmd.dados.novo_estado = ESTADO_RUNNING;
        queue_add_blocking(&fila_comandos, &cmd);
        uart_driver_enviar("OK RUN\n");
        return;
    }

    if (strcmp(linha, "STOP") == 0) {
        cmd.tipo = COMANDO_ALTERA_ESTADO;
        cmd.dados.novo_estado = ESTADO_STOP;
        queue_add_blocking(&fila_comandos, &cmd);
        uart_driver_enviar("OK STOP\n");
        return;
    }

    if (strncmp(linha, "PARAMS ", 7) == 0) {
        ParametrosMotor p;
        int lidos = sscanf(linha + 7, "%f %f %f %f %f %f %f",
                            &p.Jm, &p.Bm, &p.Kb, &p.Kt, &p.Ra, &p.La, &p.Ts);
        if (lidos == 7) {
            cmd.tipo = COMANDO_ALTERA_PARAMETROS;
            cmd.dados.novos_parametros = p;
            queue_add_blocking(&fila_comandos, &cmd);
            uart_driver_enviar("OK PARAMS\n");
        } else {
            uart_driver_enviar("ERRO PARAMS: esperado Jm Bm Kb Kt Ra La Ts (7 valores)\n");
        }
        return;
    }

    if (strcmp(linha, "MODO MEDIA") == 0 || strcmp(linha, "MODO CHAVEADO") == 0 ||
        strcmp(linha, "MODO FRACAO") == 0) {
        cmd.tipo = COMANDO_ALTERA_MODO;
        if (strcmp(linha, "MODO MEDIA") == 0) {
            cmd.dados.novo_modo = 1;
        } else if (strcmp(linha, "MODO FRACAO") == 0) {
            cmd.dados.novo_modo = 2;
        } else {
            cmd.dados.novo_modo = 0;
        }
        queue_add_blocking(&fila_comandos, &cmd);
        uart_driver_enviar("OK MODO\n");
        return;
    }

    if (strncmp(linha, "TELEM ", 6) == 0) {
        float intervalo;
        if (sscanf(linha + 6, "%f", &intervalo) == 1 && intervalo > 0.0f) {
            cmd.tipo = COMANDO_ALTERA_TELEMETRIA;
            cmd.dados.intervalo_telemetria_s = intervalo;
            queue_add_blocking(&fila_comandos, &cmd);
            uart_driver_enviar("OK TELEM\n");
        } else {
            uart_driver_enviar("ERRO TELEM: esperado intervalo em segundos (> 0)\n");
        }
        return;
    }

    if (strncmp(linha, "CAPTURA ", 8) == 0) {
        unsigned n;
        if (sscanf(linha + 8, "%u", &n) != 1 || n < 1 || n > CAPTURA_MAX_AMOSTRAS) {
            uart_driver_enviar("ERRO CAPTURA: esperado numero de passos entre 1 e 6000\n");
        } else if (motor_model_captura_estado() != 0) {
            uart_driver_enviar("ERRO CAPTURA: ocupada\n");
        } else {
            cmd.tipo = COMANDO_CAPTURA;
            cmd.dados.captura_n = n;
            queue_add_blocking(&fila_comandos, &cmd);
            uart_driver_enviar("OK CAPTURA\n");
        }
        return;
    }

    if (strcmp(linha, "WCET ZERA") == 0) {
        cmd.tipo = COMANDO_ZERA_WCET;
        queue_add_blocking(&fila_comandos, &cmd);
        uart_driver_enviar("OK WCET ZERA\n");
        return;
    }

    if (strcmp(linha, "WCET") == 0) {
        envia_wcet();
        return;
    }

    uart_driver_enviar("ERRO: comando desconhecido\n");
}

// Despeja a rajada gravada pelo Core0. So roda quando a gravacao terminou, entao
// nao depende de o PC acompanhar o fluxo durante a captura.
static void despeja_captura(void) {
    uint32_t n;
    float ia0, omega0;
    const AmostraCaptura *d = motor_model_captura_dados(&n, &ia0, &omega0);
    char buf[160];
    // atraso e execucao de cada passo saem em ciclos; ciclos_por_us converte
    snprintf(buf, sizeof(buf), "CAPTURA_INI n %lu Ts %.9f Ia0 %.9g omega0 %.9g fw %s ciclos_por_us %lu\n",
             (unsigned long)n, motor_model_obter_ts(), ia0, omega0, FW_VERSAO,
             (unsigned long)(clock_get_hz(clk_sys) / 1000000u));
    uart_driver_enviar(buf);
    for (uint32_t k = 0; k < n; k++) {
        snprintf(buf, sizeof(buf), "C %lu %.7g %.7g %.7g %u %u\n", (unsigned long)k, d[k].Ia, d[k].omega, d[k].Ea,
                 (unsigned)d[k].atraso_ciclos, (unsigned)d[k].exec_ciclos);
        uart_driver_enviar(buf);
    }
    uart_driver_enviar("CAPTURA_FIM\n");
    motor_model_captura_liberar();
}

static void envia_telemetria(const Telemetria *t) {
    char buf[176];
    const char *estado_txt = (t->estado == ESTADO_RUNNING) ? "RUNNING" : "STOP";
    const char *direcao_txt = t->direcao_reversa ? "TRAS" : "FRENTE";
    snprintf(buf, sizeof(buf), "T %.4f Ia %.6f theta %.6f omega %.6f Vmedio %.4f FreqPWM %.2f estado %s direcao %s Tpico %lu\n",
             (double)t->t_ns * 1e-9, t->Ia, t->theta, t->omega, t->tensao_media, t->frequencia_pwm, estado_txt, direcao_txt,
             (unsigned long)t->relogio_pico_us);
    uart_driver_enviar(buf);
}

void command_manager_iniciar(void) {
    uart_driver_iniciar();
}

void command_manager_processar(void) {
    char linha[UART_DRIVER_TAM_LINHA];
    if (uart_driver_tentar_ler_linha(linha)) {
        processa_linha(linha);
    }

    if (motor_model_captura_estado() == 2) {
        despeja_captura();
        return;
    }

    Telemetria telem;
    if (queue_try_remove(&fila_telemetria, &telem)) {
        envia_telemetria(&telem);
    }
}
