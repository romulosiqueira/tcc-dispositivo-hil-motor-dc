"""Compara a malha fechada real (ESP32 + dispositivo emulando o Faulhaber) com a simulacao.

Uso:  python simular_malha_fechada_faulhaber.py capturas/malha_fechada/faulhaber_20khz_pi.csv
Simula o MESMO PI do sketch esp32_controle_faulhaber (Tc 10 ms, Kp 0,4, Ki 64, PWM de 10 bits,
filtro 0,4/0,6, encoder de 1600 contagens/volta), com o motor Faulhaber discretizado de forma
exata no periodo de controle (PWM representado por sua tensao media). A sequencia de
referencias e a lida do proprio arquivo capturado.
"""
import csv
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from projeta_pi_faulhaber import CONT, V, discretiza  # noqa: E402

ARQ = sys.argv[1]
TC, KP, KI, BITS = 0.010, 0.4, 64.0, 10
N = 2 ** BITS

t_r, ref_r, om_r, u_r = [], [], [], []
with open(ARQ) as f:
    for l in csv.DictReader(f):
        t_r.append(float(l["t_esp_ms"]) * 1e-3)
        ref_r.append(float(l["ref"]))
        om_r.append(float(l["omega"]))
        u_r.append(float(l["u"]))
t_r, ref_r, om_r, u_r = map(np.array, (t_r, ref_r, om_r, u_r))

Ad, Bd = discretiza(TC)
x = np.zeros((3, 1))
integ = om = 0.0
c_ant = 0
om_s, u_s = [], []
for ref in ref_r:
    c = int(np.floor(x[1, 0] * CONT / (2 * np.pi)))
    om = 0.4 * om + 0.6 * (c - c_ant) * (2 * np.pi / CONT) / TC
    c_ant = c
    e = ref - om
    integ = float(np.clip(integ + KI * e * TC, -(N - 1), N - 1))
    u = float(np.clip(KP * e + integ, -(N - 1), N - 1))
    duty = min(int(abs(u) + 0.5), N - 1)
    x = Ad @ x + Bd * (np.sign(u) * duty / N * V)
    om_s.append(om)
    u_s.append(u)
om_s, u_s = np.array(om_s), np.array(u_s)

m = t_r > 0.5
err = om_r - om_s
print(f"{len(t_r)} amostras de controle, {t_r[-1]:.1f} s")
print(f"omega real x simulado: RMS {np.sqrt(np.mean(err[m] ** 2)):.3f} rad/s, max {np.abs(err[m]).max():.3f} rad/s")
print(f"u real x simulado:     RMS {np.sqrt(np.mean((u_r - u_s)[m] ** 2)):.2f}, max {np.abs(u_r - u_s)[m].max():.1f} (de {N - 1})")
print(f"omega real: RMS do erro de rastreio em regime = {np.sqrt(np.mean((ref_r - om_r)[m & (np.abs(np.gradient(ref_r)) < 1e-9)] ** 2)):.3f} rad/s (inclui transitorios)")
print("\nSobressinal por degrau (% do tamanho do degrau)")
print(f"{'t degrau':>9}{'ref':>8}{'real':>9}{'simulado':>10}")
mud = [k for k in range(1, len(ref_r)) if ref_r[k] != ref_r[k - 1]]
for i, k in enumerate(mud):
    fim = mud[i + 1] if i + 1 < len(mud) else len(ref_r)
    d = ref_r[k] - ref_r[k - 1]
    if d == 0:
        continue

    def sob(sig):
        seg = sig[k:fim]
        pico = seg.max() if d > 0 else seg.min()
        return 100 * (pico - ref_r[k]) / d

    print(f"{t_r[k]:>8.2f}s{ref_r[k]:>8.1f}{sob(om_r):>8.1f}%{sob(om_s):>9.1f}%")
i = np.argmax(np.abs(err) * m)
print(f"\nMaior diferenca de omega: {err[i]:.2f} rad/s em t = {t_r[i]:.2f} s")

fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
ax[0].plot(t_r, ref_r, "k--", label="Referência do controlador")
ax[0].plot(t_r, om_s, label="Simulação (Python)")
ax[0].plot(t_r, om_r, label="Dispositivo de HIL + ESP32 (PI), motor Faulhaber")
ax[0].set_ylabel("ω (rad/s)")
ax[0].legend()
ax[0].grid(alpha=0.3)
ax[1].plot(t_r, u_s, label="Simulação")
ax[1].plot(t_r, u_r, label="Real")
ax[1].set_ylabel(f"Comando u (PWM, ±{N - 1})")
ax[1].set_xlabel("Tempo (s)")
ax[1].legend()
ax[1].grid(alpha=0.3)
fig.tight_layout()
saida = ARQ.replace(".csv", "_comparacao.png")
fig.savefig(saida, dpi=150)
print("Figura:", saida)
