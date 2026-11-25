"""Reproduz na bancada os ensaios de Bitria e Palacin (Sensors 22(20), 7817, 2022).

O dispositivo emula o motor do artigo e a ESP32 executa o controlador do artigo
(esp32_reproducao_bitria). Os resultados sao comparados depois com os dados MEDIDOS no
motor real publicados no artigo (analisa_bitria.py).

Motor do artigo: G(s) = 1858880 / (s^2 + 2080 s + 51762) rad/s/V (eq. 5), identificado
por eles a partir de medicoes. Qualquer conjunto (R, L, J, B, K) com a mesma funcao de
transferencia da a mesma velocidade; aqui B = 0 e R = 2 ohms (a corrente nao e comparada).

Encoder: o firmware gera 400 pulsos por volta do modelo. Para gerar os 3 pulsos por volta
do motor do artigo sem mudar o firmware, o modelo e escalado: omega_modelo = s * omega_motor,
com s = 3/400, multiplicando Kt por s e dividindo Kb por s. Os polos e a corrente ficam
iguais, e a frequencia dos pulsos e 3 * omega_motor / (2 pi), como no motor real.

Uso: python reproducao_bitria.py [--saida capturas/reproducao_bitria] [--repeticoes 3]
"""
import argparse
import csv
import os
import threading
import time

import numpy as np
import serial

# Funcao de transferencia do artigo (eq. 5): a / (s^2 + b s + c)
A_TF, B_TF, C_TF = 1858880.0, 2080.0, 51762.0
R = 2.0
ESCALA = 3.0 / 400.0
TS_MODELO = 30e-6

PID_REFERENCIA = (1.5054, 27.7177, 0.0182)   # FRB PID tuner (secao 3.7)
PID_OTIMO = (1.5054, 65.0, 0.0)              # minimo NIAE (secao 3.10)


def parametros_dispositivo():
    L = R / B_TF
    K = C_TF / A_TF
    J = K / (A_TF * L)
    return {"Jm": J, "Bm": 0.0, "Kb": K / ESCALA, "Kt": K * ESCALA, "Ra": R, "La": L, "K_real": K}


def le_pico(ser, arq, parar, t0):
    with open(arq, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_pc", "linha"])
        while not parar.is_set():
            linha = ser.readline().decode(errors="ignore").strip()
            if linha:
                w.writerow([f"{time.perf_counter() - t0:.4f}", linha])


def ensaio(esp, comando, arq, t0, log, colunas=("k", "t_us", "ref", "omega_rpm", "u_rpm", "pwm")):
    esp.reset_input_buffer()
    esp.write((comando + "\n").encode())
    t_cmd = time.perf_counter() - t0
    cab, linhas = None, []
    limite = time.time() + 30
    while time.time() < limite:
        linha = esp.readline().decode(errors="ignore").strip()
        if not linha:
            continue
        if linha.startswith("INI"):
            cab = linha
        elif linha.startswith("S ") and cab:
            linhas.append(linha.split()[1:])
        elif linha == "FIM" and cab:
            break
        elif linha.startswith("ERRO"):
            raise RuntimeError(f"ESP32: {linha} ({comando})")
    if not cab:
        raise RuntimeError(f"sem resposta da ESP32 para '{comando}'")
    with open(arq, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["# " + cab, f"t_pc_comando={t_cmd:.4f}"])
        w.writerow(list(colunas))
        w.writerows(linhas)
    log.write(f"{comando} -> {os.path.basename(arq)} ({len(linhas)} amostras)\n")
    print(f"  {comando:42s} {len(linhas)} amostras")
    return np.array(linhas, dtype=float)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", default="COM5")
    ap.add_argument("--esp", default="COM4")
    ap.add_argument("--saida", default="capturas/reproducao_bitria")
    ap.add_argument("--repeticoes", type=int, default=3)
    args = ap.parse_args()
    os.makedirs(args.saida, exist_ok=True)

    p = parametros_dispositivo()
    params = " ".join(f"{p[k]:.9g}" for k in ("Jm", "Bm", "Kb", "Kt", "Ra", "La"))
    print("PARAMS", params, TS_MODELO)

    t0 = time.perf_counter()
    parar = threading.Event()
    pico = serial.Serial(args.pico, 115200, timeout=0.2)
    th = threading.Thread(target=le_pico, args=(pico, os.path.join(args.saida, "pico.csv"), parar, t0), daemon=True)
    th.start()
    for cmd in ("STOP", f"PARAMS {params} {TS_MODELO}", "MODO FRACAO", "TELEM 0.002", "RUN"):
        pico.write((cmd + "\n").encode())
        time.sleep(0.4)

    # Abrir a porta pode ou nao reiniciar a ESP32; espera o boot terminar, se houver.
    esp = serial.Serial(args.esp, 115200, timeout=0.5)
    fim = time.time() + 4
    while time.time() < fim:
        esp.readline()

    with open(os.path.join(args.saida, "log.txt"), "w") as log:
        log.write(f"PARAMS {params} {TS_MODELO}\nK_real {p['K_real']:.9g} escala {ESCALA}\n")
        print("Malha aberta, PWM constante (Tabela 2):")
        for pwm in range(10, 101, 10):
            ensaio(esp, f"A {pwm} 2000", os.path.join(args.saida, f"aberta_pwm{pwm:03d}.csv"), t0, log)
        print("Malha aberta, degrau de 100% (Figs. 11 e 14):")
        ensaio(esp, "A 100 600", os.path.join(args.saida, "degrau_aberta_100.csv"), t0, log)
        for rep in range(1, args.repeticoes + 1):
            print(f"Malha fechada, repeticao {rep}:")
            kp, ki, kd = PID_REFERENCIA
            for ref in (5, 10, 20, 40, 60):
                ensaio(esp, f"P {ref} {kp} {ki} {kd} 1000",
                       os.path.join(args.saida, f"fechada_ref_{ref:02d}rpm_r{rep}.csv"), t0, log)
            kp, ki, kd = PID_OTIMO
            ensaio(esp, f"P 30 {kp} {ki} {kd} 1000", os.path.join(args.saida, f"fechada_otimo_30rpm_r{rep}.csv"), t0, log)

    pico.write(b"STOP\n")
    time.sleep(0.3)
    parar.set()
    th.join()
    pico.close()
    esp.close()
    print("Salvo em", args.saida)


if __name__ == "__main__":
    main()
