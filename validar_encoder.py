"""Regressao da cadeia do encoder: velocidade lida pela ESP32 x velocidade do modelo.

Uso:
    python validar_encoder.py capturas/validacao_encoder/enc200 [--ppr 400] [--motor faulhaber3257]

Entrada: <prefixo>_pico.csv e <prefixo>_enc.csv gerados por captura_serial.py com o
sketch esp32_validacao_encoder. Para cada degrau (linhas STEP), compara em regime a
velocidade media que a ESP32 calcula pela contagem do encoder (x4) com a velocidade
do modelo na telemetria da Pico, e a velocidade esperada pela solucao exata em regime.
Tambem confere o sentido e a regularidade dos pulsos (desvio dentro do degrau).
"""
import argparse
import csv

import numpy as np


def le(arq):
    with open(arq, newline="") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefixo")
    ap.add_argument("--ppr", type=float, default=400.0)
    ap.add_argument("--motor", default=None)
    ap.add_argument("--assenta", type=float, default=1.0, help="segundos descartados apos cada degrau")
    args = ap.parse_args()

    pico = le(args.prefixo + "_pico.csv")
    enc = le(args.prefixo + "_enc.csv")
    t_p = np.array([float(r["t_pc"]) for r in pico])
    om_p = np.array([float(r["omega"]) for r in pico])

    passos = [(float(r["t_pc"]), int(float(r["v1"])), int(float(r["v2"]))) for r in enc if r["tipo"] == "STEP"]
    ev = [(float(r["t_pc"]), float(r["t_us"]), float(r["v1"])) for r in enc if r["tipo"] == "ENC"]
    t_e = np.array([e[0] for e in ev])
    t_us = np.array([e[1] for e in ev]) * 1e-6
    cont = np.array([e[2] for e in ev])
    cont_por_volta = 4.0 * args.ppr
    om_e = np.diff(cont) * 2 * np.pi / cont_por_volta / np.diff(t_us)
    t_om_e = t_e[1:]

    gan = None
    if args.motor:
        from validar_outro_motor import MOTORES
        m = MOTORES[args.motor]
        gan = m["Kt"] / (m["Ra"] * m["Bm"] + m["Kt"] * m["Kb"])   # rad/s por volt em regime

    print(f"{'degrau':>7}{'duty':>6}{'dir':>5}{'omega Pico':>13}{'omega ESP32':>13}{'dif':>10}{'dif %':>8}{'desvio ESP32':>14}")
    pior = 0.0
    fim_total = max(t_p.max(), t_e.max())
    for i, (t0, duty, d) in enumerate(passos):
        t1 = passos[i + 1][0] if i + 1 < len(passos) else fim_total
        a, b = t0 + args.assenta, t1 - 0.2
        if duty == 0 or b - a < 0.5:
            continue
        mp = (t_p >= a) & (t_p <= b)
        me = (t_om_e >= a) & (t_om_e <= b)
        if mp.sum() < 3 or me.sum() < 3:
            continue
        wp, we = om_p[mp].mean(), om_e[me].mean()
        sinal = -1 if d else 1
        dif = abs(we) - abs(wp)
        pior = max(pior, abs(dif) / abs(wp) * 100)
        print(f"{i:>7}{duty:>6}{d:>5}{wp:>13.3f}{we:>13.3f}{dif:>10.3f}{dif / abs(wp) * 100:>8.2f}{om_e[me].std():>14.3f}"
              f"{'' if np.sign(we) == sinal and np.sign(wp) == sinal else '   SENTIDO DIFERENTE'}")
        if gan:
            esperado = gan * 12.0 * duty / 256.0
            print(f"{'':>7}  esperado em regime pela solucao exata: {esperado:.3f} rad/s "
                  f"(Pico {abs(wp) - esperado:+.3f}, ESP32 {abs(we) - esperado:+.3f})")
    print(f"\nPior diferenca entre a velocidade do encoder e a do modelo: {pior:.3f}%")


if __name__ == "__main__":
    main()
