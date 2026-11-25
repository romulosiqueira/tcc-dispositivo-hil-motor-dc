"""Ensaios complementares da reproducao de Bitria e Palacin: degrau de 30 rpm com o PID de
referencia (Fig. 22), tres repeticoes. Mesma configuracao de reproducao_bitria.py."""
import os
import threading
import time

import serial

from reproducao_bitria import PID_REFERENCIA, TS_MODELO, ensaio, le_pico, parametros_dispositivo

SAIDA = "capturas/reproducao_bitria_ciclo5"

p = parametros_dispositivo()
params = " ".join(f"{p[k]:.9g}" for k in ("Jm", "Bm", "Kb", "Kt", "Ra", "La"))
t0 = time.perf_counter()
parar = threading.Event()
pico = serial.Serial("COM5", 115200, timeout=0.2)
th = threading.Thread(target=le_pico, args=(pico, os.path.join(SAIDA, "pico_extra.csv"), parar, t0), daemon=True)
th.start()
for cmd in ("STOP", f"PARAMS {params} {TS_MODELO}", "MODO FRACAO", "TELEM 0.002", "RUN"):
    pico.write((cmd + "\n").encode())
    time.sleep(0.4)
esp = serial.Serial("COM4", 115200, timeout=0.5)
fim = time.time() + 4
while time.time() < fim:
    esp.readline()
with open(os.path.join(SAIDA, "log_extra.txt"), "w") as log:
    kp, ki, kd = PID_REFERENCIA
    for rep in (1, 2, 3):
        ensaio(esp, f"P 30 {kp} {ki} {kd} 1000", os.path.join(SAIDA, f"fechada_ref_30rpm_r{rep}.csv"), t0, log)
pico.write(b"STOP\n")
time.sleep(0.3)
parar.set()
th.join()
