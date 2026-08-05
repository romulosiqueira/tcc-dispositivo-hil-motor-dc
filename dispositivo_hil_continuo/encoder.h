#ifndef ENCODER_H
#define ENCODER_H

#include <Arduino.h>

void encoderIniciar(int pinoA, int pinoB, int pinoDirecao, float ppr);
void encoderDefinirRPM(float rpm);
float encoderObterFrequenciaHz();
bool encoderDirecaoReversa();

#endif
