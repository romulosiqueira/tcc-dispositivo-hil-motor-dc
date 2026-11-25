#ifndef INPUT_DRIVER_H
#define INPUT_DRIVER_H

#include <stdint.h>

// Le os sinais eletricos reais de PWM e DIR entregues pelo DUT (o
// controlador/ponte H sob teste), exatamente como um motor real os
// receberia. Nao ha comando serial de acionamento: o nivel logico dos
// dois pinos e que determina a tensao aplicada ao modelo.
void input_driver_iniciar(void);

// Modo de entrada do modelo: 0 = chaveado (le o nivel do pino a cada
// passo e reproduz a comutacao), 1 = tensao media (usa o duty medio do
// PWM na janela desde o passo anterior, como uma tensao constante por
// passo, hipotese do ZOH), 2 = fracao (fracao do passo em que o PWM ficou
// alto, medida por contador de hardware, sem interrupcao).
void input_driver_definir_modo(int modo);

// Informa o periodo de amostragem do modelo (s); usado pelo modo fracao
// para dimensionar o divisor dos contadores.
void input_driver_definir_ts(float ts_s);

// Retorna a tensao de armadura para o passo atual, conforme o modo:
// chaveado: +V_ALIMENTACAO, -V_ALIMENTACAO ou 0 conforme o pino nesse
// instante; media: duty medio da janela x V_ALIMENTACAO, com o sinal do
// DIR. Chamada a cada passo do modelo.
float input_driver_ler_ea(void);

// Duty cycle (%) e frequencia (Hz) do PWM recebido do DUT, calculados a
// partir das bordas do sinal (o DUT nao informa esses valores, apenas
// o sinal eletrico). Usados so para telemetria/monitoramento.
float input_driver_obter_duty(void);
float input_driver_obter_frequencia(void);

// Tensao media equivalente, derivada do duty cycle medido e do sentido
// atual (DIR). Usada so para telemetria.
float input_driver_obter_tensao_media(void);

#endif
