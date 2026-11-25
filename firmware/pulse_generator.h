#ifndef PULSE_GENERATOR_H
#define PULSE_GENERATOR_H

// Inicializa a geracao de pulsos de encoder em quadratura via PIO.
// pino_a e pino_b devem ser GPIOs consecutivos (pino_b = pino_a + 1),
// exigencia do side-set de 2 bits do programa PIO. pino_direcao e um
// GPIO auxiliar, lido pelo PIO (jmp pin) para escolher a sequencia.
void pulse_generator_iniciar(int pino_a, int pino_b, int pino_direcao, float ppr);

// Atualiza a frequencia/sentido de saida a partir da velocidade angular (rad/s).
void pulse_generator_definir_omega(float omega);

// Atualiza o parametro PPR (pulsos por revolucao) em tempo de execucao,
// usado pelo comando COMANDO_ALTERA_MODELO.
void pulse_generator_definir_ppr(float ppr);

float pulse_generator_obter_frequencia_hz(void);
int pulse_generator_direcao_reversa(void);

#endif
