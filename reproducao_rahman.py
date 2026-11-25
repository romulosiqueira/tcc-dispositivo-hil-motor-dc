"""Reproduz na bancada os ensaios de Rahman e Yahya (DAAM 2(2), 60-68, 2021), Tabela 2.

O dispositivo emula o motor do artigo (Ts = 1 ms, modo fracao, PWM de 20 kHz) e a ESP32
executa o controle de posicao do artigo (esp32_reproducao_rahman): realimentacao unitaria
("sem controlador") e PI-PD. Tres repeticoes de cada caso.

Uso: python reproducao_rahman.py [--saida capturas/reproducao_rahman]
"""
import argparse
import os
import threading
import time

import serial

from reproducao_bitria import ensaio, le_pico
from validar_outro_motor import MOTORES

TS_MODELO = 1e-3
CASOS = (("U", 5.0, 6000), ("P", 1.0, 4000))   # modo, degrau (rad), duracao (ms)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", default="COM5")
    ap.add_argument("--esp", default="COM4")
    ap.add_argument("--saida", default="capturas/reproducao_rahman")
    ap.add_argument("--repeticoes", type=int, default=3)
    args = ap.parse_args()
    os.makedirs(args.saida, exist_ok=True)

    p = MOTORES["base"]
    params = " ".join(f"{p[k]:.9g}" for k in ("Jm", "Bm", "Kb", "Kt", "Ra", "La"))
    t0 = time.perf_counter()
    parar = threading.Event()
    pico = serial.Serial(args.pico, 115200, timeout=0.2)
    th = threading.Thread(target=le_pico, args=(pico, os.path.join(args.saida, "pico.csv"), parar, t0), daemon=True)
    th.start()
    for cmd in ("STOP", f"PARAMS {params} {TS_MODELO}", "MODO FRACAO", "TELEM 0.01", "RUN"):
        pico.write((cmd + "\n").encode())
        time.sleep(0.4)
    esp = serial.Serial(args.esp, 115200, timeout=0.5)
    fim = time.time() + 4
    while time.time() < fim:
        esp.readline()
    with open(os.path.join(args.saida, "log.txt"), "w") as log:
        log.write(f"PARAMS {params} {TS_MODELO}\n")
        for rep in range(1, args.repeticoes + 1):
            for modo, amp, ms in CASOS:
                nome = "realimentacao" if modo == "U" else "pipd"
                ensaio(esp, f"{modo} {amp} {ms}", os.path.join(args.saida, f"{nome}_r{rep}.csv"), t0, log,
                       colunas=("k", "t_us", "ref_rad", "theta_rad", "u_V"))
    pico.write(b"STOP\n")
    time.sleep(0.3)
    parar.set()
    th.join()
    pico.close()
    esp.close()


if __name__ == "__main__":
    main()
