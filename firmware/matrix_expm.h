#ifndef MATRIX_EXPM_H
#define MATRIX_EXPM_H

// Calcula exp(M) para uma matriz 4x4, por scaling-and-squaring com serie
// de Taylor truncada. Usado para obter Ad/Bd via ZOH a partir da matriz
// aumentada M = Ts * [[A, B], [0, 0]] (ver motor_model.c).
void matrix_expm_4x4(const float M[4][4], float resultado[4][4]);

#endif
