"""Projeto dos ganhos do PI da ESP32 para o motor Faulhaber 3257 (simulacao).

Reproduz o controlador do sketch (esp32_controle_faulhaber): velocidade pela variacao da
contagem do encoder (x4, 1600 contagens/volta), filtro 0,4/0,6, PI com saturacao em +-255
contagens de PWM de 8 bits, tensao = duty/256 * 12 V mantida durante cada periodo de
controle (tensao media do PWM). O motor e discretizado de forma exata no periodo de controle.

Uso:  python projeta_pi_faulhaber.py            (varre ganhos e imprime os melhores)
      python projeta_pi_faulhaber.py TC KP KI   (mostra a resposta de um conjunto)
"""
import sys

import numpy as np
from scipy.linalg import expm

from validar_outro_motor import MOTORES

P = MOTORES["faulhaber3257"]
V = 12.0
CONT = 1600.0
REFS = [(1.0, 100.0), (2.0, 200.0), (3.0, 50.0), (4.0, -100.0), (5.0, 0.0)]   # (instante s, ref rad/s)
T_FIM = 6.0


def discretiza(tc):
    A = np.array([[-P["Ra"] / P["La"], 0, -P["Kb"] / P["La"]],
                  [0, 0, 1],
                  [P["Kt"] / P["Jm"], 0, -P["Bm"] / P["Jm"]]])
    B = np.array([[1 / P["La"]], [0], [0]])
    M = expm(np.block([[A, B], [np.zeros((1, 4))]]) * tc)
    return M[:3, :3], M[:3, 3:]


def simula(tc, kp, ki, filtro=0.6, bits=10):
    """kp e ki em contagens de PWM (de 'bits' bits) por rad/s e por rad/s*s."""
    N = 2 ** bits
    Ad, Bd = discretiza(tc)
    n = int(round(T_FIM / tc))
    x = np.zeros((3, 1))
    integ = om = 0.0
    c_ant = 0
    t = np.arange(n) * tc
    ref = np.zeros(n)
    for t0, r in REFS:
        ref[t >= t0] = r
    oms, us, vs, ias = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    for k in range(n):
        c = int(np.floor(x[1, 0] * CONT / (2 * np.pi)))
        bruto = (c - c_ant) * (2 * np.pi / CONT) / tc
        c_ant = c
        om = (1 - filtro) * om + filtro * bruto
        e = ref[k] - om
        integ = float(np.clip(integ + ki * e * tc, -(N - 1), N - 1))
        u = float(np.clip(kp * e + integ, -(N - 1), N - 1))
        duty = min(int(abs(u) + 0.5), N - 1)
        v = np.sign(u) * duty / N * V
        x = Ad @ x + Bd * v
        oms[k], us[k], vs[k], ias[k] = x[2, 0], u, v, x[0, 0]
    return t, ref, oms, us, ias


def metricas(t, ref, om, us, ias):
    """Sobressinal e tempo de acomodacao (2%) no degrau de 0 a 100 rad/s e erro final."""
    m = (t >= 1.0) & (t < 2.0)
    degrau = 100.0
    sobre = max(0.0, (om[m].max() - degrau) / degrau * 100)
    dentro = np.abs(om[m] - degrau) <= 0.02 * degrau
    ult_fora = np.where(~dentro)[0]
    t_acom = (ult_fora[-1] + 1) * (t[1] - t[0]) if len(ult_fora) else 0.0
    fim = (t >= 1.8) & (t < 2.0)
    erro_final = abs(om[fim].mean() - degrau)
    ruido = us[(t >= 1.5) & (t < 2.0)].std()
    return sobre, t_acom, erro_final, ruido, np.abs(ias).max()


if __name__ == "__main__":
    if len(sys.argv) == 4:
        tc, kp, ki = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
        t, ref, om, us, ias = simula(tc, kp, ki)
        s, ta, ef, rn, pico = metricas(t, ref, om, us, ias)
        print(f"Tc {tc*1e3:g} ms, Kp {kp}, Ki {ki}: sobressinal {s:.1f}%, acomodacao {ta*1e3:.0f} ms, erro final {ef:.2f} rad/s, ruido u {rn:.2f}, |Ia| max {pico:.1f} A")
        for t0, r in REFS:
            i = np.searchsorted(t, t0 + 0.98)
            print(f"  ref {r:7.1f} em t={t0:.0f}s: omega no fim = {om[i]:.2f}, u = {us[i]:.1f}")
    else:
        print(f"{'Tc ms':>6}{'Kp':>8}{'Ki':>8} | {'sobre %':>8}{'acom ms':>9}{'erro fim':>10}{'ruido u':>9}{'Ia max':>8}")
        melhores = []
        for tc in (0.005, 0.010, 0.020):
            for kp in (0.05, 0.1, 0.2, 0.3, 0.4):
                for ki in (1, 2, 4, 8, 16, 32):
                    t, ref, om, us, ias = simula(tc, kp, ki)
                    s, ta, ef, rn, pico = metricas(t, ref, om, us, ias)
                    ok = s <= 15 and ef <= 1.0 and ta <= 0.5
                    melhores.append((ta if ok else 9, s, tc, kp, ki, ef, rn, pico, ok))
        melhores.sort()
        for ta, s, tc, kp, ki, ef, rn, pico, ok in melhores[:14]:
            print(f"{tc*1e3:>6g}{kp:>8}{ki:>8} | {s:>8.1f}{ta*1e3:>9.0f}{ef:>10.2f}{rn:>9.2f}{pico:>8.1f}" + ("" if ok else "  (fora do criterio)"))
