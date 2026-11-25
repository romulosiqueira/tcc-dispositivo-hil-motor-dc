"""Compara a malha fechada real (ESP32 + dispositivo) com a simulacao Python.

Uso: python simular_malha_fechada.py captura_usuario_pi.csv
Simula o MESMO controlador PI (ganhos, filtro, quantizacao do PWM de 8 bits e
do encoder) com o motor discretizado em Ts = 1 ms.
"""
import csv, sys
import numpy as np
from scipy.linalg import expm
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ARQ = sys.argv[1] if len(sys.argv) > 1 else "captura_usuario_pi.csv"
Jm, Bm, Kb, Kt, Ra, La = 0.093, 0.008, 0.6, 0.7274, 0.6, 0.006
TS, TS_CTRL, KP, KI, V = 1e-3, 20e-3, 20.0, 180.0, 12.0
CONT = 1600.0

A = np.array([[-Ra/La, 0, -Kb/La], [0, 0, 1], [Kt/Jm, 0, -Bm/Jm]])
B = np.array([[1/La], [0], [0]])
M = expm(np.block([[A, B], [np.zeros((1, 4))]]) * TS)
Ad, Bd = M[:3, :3], M[:3, 3:]

t_r, ref_r, om_r, u_r = [], [], [], []
with open(ARQ) as f:
    for l in csv.DictReader(f):
        t_r.append(float(l["t_esp_ms"]) * 1e-3); ref_r.append(float(l["ref"]))
        om_r.append(float(l["omega"])); u_r.append(float(l["u"]))
t_r, ref_r, om_r, u_r = map(np.array, (t_r, ref_r, om_r, u_r))

x = np.zeros((3, 1)); integ = om = 0.0; cont_ant = 0
passos = int(round(TS_CTRL / TS))
t_s, om_s, u_s = [], [], []
u = 0.0
for k, ref in enumerate(ref_r):
    c = int(np.floor(x[1, 0] * CONT / (2 * np.pi)))
    om = 0.4 * om + 0.6 * (c - cont_ant) * (2 * np.pi / CONT) / TS_CTRL
    cont_ant = c
    e = ref - om
    integ = np.clip(integ + KI * e * TS_CTRL, -255, 255)
    u = float(np.clip(KP * e + integ, -255, 255))
    duty = min(int(abs(u) + 0.5), 255)
    tensao = np.sign(u) * (V if duty >= 255 else duty / 256 * V)
    for _ in range(passos):
        x = Ad @ x + Bd * tensao
    t_s.append(t_r[k]); om_s.append(om); u_s.append(u)
om_s, u_s = np.array(om_s), np.array(u_s)

m = t_r > 1.0
err = om_r - om_s
print(f"omega real x simulado: RMS {np.sqrt(np.mean(err[m]**2)):.3f} rad/s, max {np.abs(err[m]).max():.3f} rad/s")
print(f"u real x simulado:     RMS {np.sqrt(np.mean((u_r-u_s)[m]**2)):.2f}, max {np.abs(u_r-u_s)[m].max():.1f} (de 255)")
print("\nSobressinal por degrau (% do tamanho do degrau)")
print(f"{'t degrau':>9}{'ref':>7}{'real':>9}{'simulado':>10}")
mudancas = [k for k in range(1, len(ref_r)) if ref_r[k] != ref_r[k-1]]
for i, k in enumerate(mudancas):
    fim_k = mudancas[i+1] if i+1 < len(mudancas) else len(ref_r)
    d = ref_r[k] - ref_r[k-1]
    if d == 0:
        continue
    def sob(sig):
        seg = sig[k:fim_k]
        pico = seg.max() if d > 0 else seg.min()
        return 100 * (pico - ref_r[k]) / d
    print(f"{t_r[k]:>8.1f}s{ref_r[k]:>7.1f}{sob(om_r):>8.1f}%{sob(om_s):>9.1f}%")
i = np.argmax(np.abs(err) * m)
print(f"\nMaior diferenca de omega: {err[i]:.2f} rad/s em t = {t_r[i]:.2f} s")

fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
ax[0].plot(t_r, ref_r, "k--", label="Referência do controlador")
ax[0].plot(t_r, om_s, label="Simulação (Python)")
ax[0].plot(t_r, om_r, label="Dispositivo de HIL + ESP32 (PI)")
ax[0].set_ylabel("ω (rad/s)"); ax[0].legend(); ax[0].grid(alpha=.3)
ax[1].plot(t_r, u_s, label="Simulação"); ax[1].plot(t_r, u_r, label="Real")
ax[1].set_ylabel("Comando u (PWM, ±255)"); ax[1].set_xlabel("Tempo (s)")
ax[1].legend(); ax[1].grid(alpha=.3)
fig.tight_layout(); fig.savefig(ARQ.replace(".csv", "_comparacao.png"), dpi=150)
print("Figura:", ARQ.replace(".csv", "_comparacao.png"))
