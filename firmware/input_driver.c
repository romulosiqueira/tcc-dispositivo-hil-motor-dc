#include "input_driver.h"
#include "hardware/clocks.h"
#include "hardware/gpio.h"
#include "hardware/irq.h"
#include "hardware/pwm.h"
#include "hardware/sync.h"
#include "pico/time.h"
#include <stdbool.h>

// O PWM de entrada fica num GPIO IMPAR (canal B de um slice do periferico
// PWM) para que o modo "fracao" possa medi-lo por hardware. DIR no 26.
static const int PINO_PWM = 27;
static const int PINO_DIR = 26;
static const float V_ALIMENTACAO = 12.0f;

// Modo "fracao": um contador do periferico PWM conta ciclos de clock somente
// enquanto o pino de entrada esta em nivel alto (PWM_DIV_B_HIGH); outro
// contador livre conta todos os ciclos. A razao entre as variacoes dos dois
// contadores, entre dois passos, e a fracao exata do passo em que o PWM ficou
// alto. Sem interrupcao e com resolucao de um ciclo de clock.
#define SLICE_REFERENCIA 7
static uint slice_alto;
static uint16_t cnt_alto_ant = 0;
static uint16_t cnt_ref_ant = 0;
static float ts_atual_s = 0.001f;
static bool modo_fracao = false;
static float ultima_ea_fracao = 0.0f;
static float ultima_fracao = 0.0f;

// Bordas do PWM recebido, usadas so para calcular duty/frequencia para
// telemetria (mesma tecnica validada em medidor_pwm.c). A leitura que
// alimenta o modelo (input_driver_ler_ea) nao depende disso: le o pino
// diretamente, a cada passo, para reproduzir a comutacao real.
static volatile uint32_t tempo_subida_atual = 0;
static volatile uint32_t tempo_subida_anterior = 0;
static volatile uint32_t tempo_alto_us = 0;
static volatile uint32_t periodo_us = 0;

// Acumuladores da janela do modo de tensao media (zerados a cada leitura).
static volatile uint32_t acum_alto_us = 0;
static volatile uint32_t acum_periodo_us = 0;
static bool modo_media = false;
static float ultima_ea_media = 0.0f;

static void trata_descida(uint32_t agora) {
    if (tempo_subida_atual != 0) {
        tempo_alto_us = agora - tempo_subida_atual;
    }
}

static void trata_subida(uint32_t agora) {
    tempo_subida_anterior = tempo_subida_atual;
    tempo_subida_atual = agora;
    if (tempo_subida_anterior != 0) {
        periodo_us = tempo_subida_atual - tempo_subida_anterior;
        // Ignora o "periodo" formado com uma borda muito antiga (PWM
        // que estava parado e acabou de voltar).
        if (periodo_us < 200000) {
            acum_periodo_us += periodo_us;
            acum_alto_us += tempo_alto_us;
        }
    }
}

static void gpio_callback(uint gpio, uint32_t eventos) {
    uint32_t agora = time_us_32();

    // Com duty perto de 100% (pulso baixo de ~1 us) ou perto de 0% (pulso alto
    // de ~1 us) as duas bordas podem chegar no mesmo callback, e a ordem
    // importa: descida->subida (duty alto) ou subida->descida (duty baixo). O
    // nivel do pino agora indica a ultima borda ocorrida.
    bool descida_primeiro;
    if ((eventos & GPIO_IRQ_EDGE_RISE) && (eventos & GPIO_IRQ_EDGE_FALL)) {
        descida_primeiro = gpio_get(PINO_PWM);
    } else {
        descida_primeiro = (eventos & GPIO_IRQ_EDGE_FALL) != 0;
    }

    if (descida_primeiro) {
        if (eventos & GPIO_IRQ_EDGE_FALL) trata_descida(agora);
        if (eventos & GPIO_IRQ_EDGE_RISE) trata_subida(agora);
    } else {
        if (eventos & GPIO_IRQ_EDGE_RISE) trata_subida(agora);
        if (eventos & GPIO_IRQ_EDGE_FALL) trata_descida(agora);
    }
}

void input_driver_iniciar(void) {
    gpio_init(PINO_PWM);
    gpio_set_dir(PINO_PWM, GPIO_IN);
    gpio_pull_down(PINO_PWM);
    gpio_set_irq_enabled_with_callback(PINO_PWM,
                                        GPIO_IRQ_EDGE_RISE | GPIO_IRQ_EDGE_FALL,
                                        true, &gpio_callback);

    gpio_init(PINO_DIR);
    gpio_set_dir(PINO_DIR, GPIO_IN);
    gpio_pull_down(PINO_DIR);

    slice_alto = pwm_gpio_to_slice_num(PINO_PWM);
}

// Configura os dois contadores com o divisor que impede o estouro de 16 bits
// dentro de um passo Ts, e guarda a leitura inicial.
static void configura_contadores(void) {
    float ciclos_por_passo = ts_atual_s * (float)clock_get_hz(clk_sys);
    uint div = (uint)(ciclos_por_passo / 60000.0f) + 1;
    if (div > 255) {
        div = 255;
    }

    pwm_config cfg_alto = pwm_get_default_config();
    pwm_config_set_clkdiv_int(&cfg_alto, div);
    pwm_config_set_clkdiv_mode(&cfg_alto, PWM_DIV_B_HIGH);
    pwm_config_set_wrap(&cfg_alto, 0xFFFF);
    pwm_init(slice_alto, &cfg_alto, true);

    pwm_config cfg_ref = pwm_get_default_config();
    pwm_config_set_clkdiv_int(&cfg_ref, div);
    pwm_config_set_clkdiv_mode(&cfg_ref, PWM_DIV_FREE_RUNNING);
    pwm_config_set_wrap(&cfg_ref, 0xFFFF);
    pwm_init(SLICE_REFERENCIA, &cfg_ref, true);

    cnt_alto_ant = pwm_get_counter(slice_alto);
    cnt_ref_ant = pwm_get_counter(SLICE_REFERENCIA);
}

void input_driver_definir_ts(float ts_s) {
    ts_atual_s = ts_s;
    if (modo_fracao) {
        configura_contadores();
    }
}

// Modos: 0 = chaveado, 1 = tensao media, 2 = fracao do passo em nivel alto.
void input_driver_definir_modo(int modo) {
    uint32_t estado_irq = save_and_disable_interrupts();
    acum_alto_us = 0;
    acum_periodo_us = 0;
    modo_media = (modo == 1);
    bool entra_fracao = (modo == 2);
    if (entra_fracao && !modo_fracao) {
        // O pino passa a ser entrada do periferico PWM; a interrupcao de
        // borda deixa de ser usada (sem carga de CPU por borda do PWM).
        gpio_set_irq_enabled(PINO_PWM, GPIO_IRQ_EDGE_RISE | GPIO_IRQ_EDGE_FALL, false);
        gpio_set_function(PINO_PWM, GPIO_FUNC_PWM);
        modo_fracao = true;
        configura_contadores();
    } else if (!entra_fracao && modo_fracao) {
        pwm_set_enabled(slice_alto, false);
        pwm_set_enabled(SLICE_REFERENCIA, false);
        gpio_set_function(PINO_PWM, GPIO_FUNC_SIO);
        gpio_set_dir(PINO_PWM, GPIO_IN);
        gpio_set_irq_enabled(PINO_PWM, GPIO_IRQ_EDGE_RISE | GPIO_IRQ_EDGE_FALL, true);
        modo_fracao = false;
    }
    restore_interrupts(estado_irq);
}

static float ler_ea_fracao(void) {
    uint16_t alto = pwm_get_counter(slice_alto);
    uint16_t ref = pwm_get_counter(SLICE_REFERENCIA);
    uint16_t d_alto = (uint16_t)(alto - cnt_alto_ant);
    uint16_t d_ref = (uint16_t)(ref - cnt_ref_ant);
    cnt_alto_ant = alto;
    cnt_ref_ant = ref;

    float fracao;
    if (d_ref > 0) {
        fracao = (float)d_alto / (float)d_ref;
        if (fracao > 1.0f) {
            fracao = 1.0f;
        }
    } else {
        fracao = gpio_get(PINO_PWM) ? 1.0f : 0.0f;
    }

    ultima_fracao = fracao;
    float tensao = fracao * V_ALIMENTACAO;
    ultima_ea_fracao = gpio_get(PINO_DIR) ? -tensao : tensao;
    return ultima_ea_fracao;
}

static float ler_ea_media(void) {
    uint32_t alto, periodo;
    uint32_t estado_irq = save_and_disable_interrupts();
    alto = acum_alto_us;
    periodo = acum_periodo_us;
    acum_alto_us = 0;
    acum_periodo_us = 0;
    restore_interrupts(estado_irq);

    float duty;
    if (periodo > 0) {
        duty = (float)alto / (float)periodo;
        if (duty > 1.0f) {
            duty = 1.0f;
        }
    } else {
        duty = gpio_get(PINO_PWM) ? 1.0f : 0.0f;
    }

    float tensao = duty * V_ALIMENTACAO;
    ultima_ea_media = gpio_get(PINO_DIR) ? -tensao : tensao;
    return ultima_ea_media;
}

float input_driver_ler_ea(void) {
    if (modo_fracao) {
        return ler_ea_fracao();
    }
    if (modo_media) {
        return ler_ea_media();
    }
    bool nivel_alto = gpio_get(PINO_PWM);
    if (!nivel_alto) {
        return 0.0f;
    }
    bool direcao_reversa = gpio_get(PINO_DIR);
    return direcao_reversa ? -V_ALIMENTACAO : V_ALIMENTACAO;
}

// Sem borda de subida ha mais de 3 periodos: o PWM parou (fixo em alto ou
// em baixo) e a ultima medicao nao vale mais.
static bool sinal_parado(uint32_t periodo, uint32_t ultima_subida) {
    if (periodo == 0) {
        return true;
    }
    return (uint32_t)(time_us_32() - ultima_subida) > 3u * periodo;
}

float input_driver_obter_duty(void) {
    if (modo_fracao) {
        return ultima_fracao * 100.0f;
    }
    uint32_t alto_local, periodo_local, subida_local;
    uint32_t estado_irq = save_and_disable_interrupts();
    alto_local = tempo_alto_us;
    periodo_local = periodo_us;
    subida_local = tempo_subida_atual;
    restore_interrupts(estado_irq);

    if (sinal_parado(periodo_local, subida_local)) {
        return gpio_get(PINO_PWM) ? 100.0f : 0.0f;
    }
    return (float)alto_local / (float)periodo_local * 100.0f;
}

float input_driver_obter_frequencia(void) {
    if (modo_fracao) {
        return 0.0f;   // sem interrupcao de borda, a frequencia nao e medida
    }
    uint32_t periodo_local, subida_local;
    uint32_t estado_irq = save_and_disable_interrupts();
    periodo_local = periodo_us;
    subida_local = tempo_subida_atual;
    restore_interrupts(estado_irq);

    if (sinal_parado(periodo_local, subida_local)) {
        return 0.0f;
    }
    return 1000000.0f / (float)periodo_local;
}

float input_driver_obter_tensao_media(void) {
    if (modo_fracao) {
        return ultima_ea_fracao;
    }
    if (modo_media) {
        return ultima_ea_media;
    }
    float duty = input_driver_obter_duty();
    bool direcao_reversa = gpio_get(PINO_DIR);
    float tensao = (duty / 100.0f) * V_ALIMENTACAO;
    return direcao_reversa ? -tensao : tensao;
}
