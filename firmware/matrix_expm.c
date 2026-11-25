#include "matrix_expm.h"
#include <math.h>

static const int NUM_TERMOS_SERIE = 10;

static void mat_mult_4x4(const float A[4][4], const float B[4][4], float C[4][4]) {
    for (int i = 0; i < 4; i++) {
        for (int j = 0; j < 4; j++) {
            float soma = 0.0f;
            for (int k = 0; k < 4; k++) {
                soma += A[i][k] * B[k][j];
            }
            C[i][j] = soma;
        }
    }
}

static float mat_norm_inf_4x4(const float M[4][4]) {
    float maior = 0.0f;
    for (int i = 0; i < 4; i++) {
        float soma_linha = 0.0f;
        for (int j = 0; j < 4; j++) {
            soma_linha += fabsf(M[i][j]);
        }
        if (soma_linha > maior) {
            maior = soma_linha;
        }
    }
    return maior;
}

void matrix_expm_4x4(const float M[4][4], float resultado[4][4]) {
    // Passo 1: escala M por 2^s ate a norma ficar pequena (< 0,5), para a
    // serie de Taylor convergir rapido com poucos termos.
    float norma = mat_norm_inf_4x4(M);
    int s = 0;
    float escala = 1.0f;
    while (norma / escala > 0.5f) {
        escala *= 2.0f;
        s++;
    }

    float X[4][4];
    for (int i = 0; i < 4; i++) {
        for (int j = 0; j < 4; j++) {
            X[i][j] = M[i][j] / escala;
        }
    }

    // Passo 2: serie de Taylor exp(X) = I + X + X^2/2! + ... + X^n/n!
    float soma[4][4];
    float termo[4][4];
    for (int i = 0; i < 4; i++) {
        for (int j = 0; j < 4; j++) {
            soma[i][j] = (i == j) ? 1.0f : 0.0f;
            termo[i][j] = (i == j) ? 1.0f : 0.0f;
        }
    }

    for (int k = 1; k <= NUM_TERMOS_SERIE; k++) {
        float novo_termo[4][4];
        mat_mult_4x4(termo, X, novo_termo);
        for (int i = 0; i < 4; i++) {
            for (int j = 0; j < 4; j++) {
                termo[i][j] = novo_termo[i][j] / (float)k;
                soma[i][j] += termo[i][j];
            }
        }
    }

    // Passo 3: scaling-and-squaring -- eleva o resultado a 2^s, desfazendo
    // a escala do passo 1 (exp(M) = exp(X)^(2^s)).
    float atual[4][4];
    for (int i = 0; i < 4; i++) {
        for (int j = 0; j < 4; j++) {
            atual[i][j] = soma[i][j];
        }
    }
    for (int passo = 0; passo < s; passo++) {
        float quadrado[4][4];
        mat_mult_4x4(atual, atual, quadrado);
        for (int i = 0; i < 4; i++) {
            for (int j = 0; j < 4; j++) {
                atual[i][j] = quadrado[i][j];
            }
        }
    }

    for (int i = 0; i < 4; i++) {
        for (int j = 0; j < 4; j++) {
            resultado[i][j] = atual[i][j];
        }
    }
}
