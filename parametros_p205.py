"""Parametros fisicos do motor de Bitria e Palacin (Micro Motors P205, 12 V), novo motor C.

Dados publicados (Sensors 22(20), 7817, 2022):
  - funcao de transferencia identificada a partir de medicoes (eq. 5):
        G(s) = a / (s^2 + b s + c),  a = 1 858 880, b = 2080, c = 51 762  (rad/s por V)
  - corrente a vazio medida em regime com PWM de 100% (12 V): I0 = 0,53 A (Fig. 9b)
Hipotese: R = 2 ohms (unica grandeza que os dados publicados nao determinam).

Com K = Kt = Kb, o modelo do motor da
    G(s) = K / (J L s^2 + (J R + B L) s + R B + K^2),
e a corrente em regime e I = B omega / K. Entao:
    B/K = I0 / omega0,  omega0 = 12 a / c
    R B + K^2 = (c/a) K   ->   K = c/a - R (B/K)
    J L = K / a,   R/L + B/J = b   (equacao do segundo grau em L; a raiz pequena e a fisica)
"""
import numpy as np

A_TF, B_TF, C_TF = 1858880.0, 2080.0, 51762.0
V = 12.0
I0 = 0.53
R = 2.0


def calcula(r=R, i0=I0):
    omega0 = V * A_TF / C_TF
    b_sobre_k = i0 / omega0
    k = C_TF / A_TF - r * b_sobre_k
    b = b_sobre_k * k
    jl = k / A_TF
    # r/L + b L/jl = B_TF  ->  (b/jl) L^2 - B_TF L + r = 0
    coef = [b / jl, -B_TF, r]
    l = min(np.roots(coef).real)
    j = jl / l
    return dict(Jm=j, Bm=b, Kb=k, Kt=k, Ra=r, La=l, omega0=omega0)


if __name__ == "__main__":
    p = calcula()
    for k_, v in p.items():
        print(f"{k_:>7} = {v:.6g}")
    # conferencia: a funcao de transferencia que esses parametros dao
    J, B, K, Rr, L = p["Jm"], p["Bm"], p["Kt"], p["Ra"], p["La"]
    den = np.array([J * L, J * Rr + B * L, Rr * B + K * K]) / (J * L)
    print("G(s) reconstruida: a =", f"{K / (J * L):.1f}", " b =", f"{den[1]:.2f}", " c =", f"{den[2]:.2f}")
    polos = np.roots(den)
    print("polos (rad/s):", np.round(polos, 2), " constantes de tempo (ms):", np.round(-1e3 / polos, 3))
    print(f"corrente a vazio a 12 V: {B * p['omega0'] / K:.3f} A; corrente de partida: {V / Rr:.1f} A")
