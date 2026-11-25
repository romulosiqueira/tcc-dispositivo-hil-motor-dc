"""Ondulacao da corrente com chaveamento: captura em rajada (firmware RAJADA) x ideal.

Para cada combinacao (Ts, frequencia do PWM), a Pico grava Ia, omega e a tensao
aplicada de CADA passo na RAM (comando CAPTURA) e so depois despeja pela USB, entao
a captura nao depende de o PC acompanhar o fluxo. O script compara:

 1. Passo a passo: o que o firmware calculou x a recursao do modelo em dupla
    precisao, alimentada com a mesma tensao gravada. Mede a fidelidade numerica da
    implementacao do modelo (float32), independente do PWM e do tempo do PC.
 2. Ondulacao: a variacao de Ia em um periodo do PWM no dispositivo x a de um PWM
    ideal retangular simulado de forma exata. Mede o que a leitura do PWM por
    fracao do passo consegue reproduzir, em funcao de T/Ts.

Uso (Serial Monitor fechado; Pico com o firmware RAJADA; ESP32 com esp32_pwm_serial):
    python captura_ondulacao.py --pico COM5 --esp COM4
    python captura_ondulacao.py --pico COM5 --esp COM4 --freqs 1000 5000 --ts 30 100
"""
import argparse
import csv
import os
import re
import time

import matplotlib
import numpy as np
import serial
from scipy.linalg import expm

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from validar_outro_motor import MOTORES, V_ALIM, matrizes  # noqa: E402

# a partir do firmware CICLO1 o atraso de cada passo vem em ciclos, e o cabecalho traz ciclos_por_us
RE_INI = re.compile(r"CAPTURA_INI n (\d+) Ts (\S+) Ia0 (\S+) omega0 (\S+)(?: fw (\S+))?(?: ciclos_por_us (\d+))?")
RE_C = re.compile(r"^C (\d+) (\S+) (\S+) (\S+)(?: (\d+))?")


def disc(a2, b2, dt):
    m = np.zeros((3, 3))
    m[:2, :2] = a2
    m[:2, 2] = b2
    e = expm(m * dt)
    return e[:2, :2], e[:2, 2]


def envia(ser, comando, espera=0.3):
    ser.write((comando + "\n").encode())
    time.sleep(espera)


def captura(pico, p, ts_us, n, assenta):
    """Roda, espera o regime, grava n passos e le o despejo. Devolve (ts, ia0, om0, ia, om, ea)."""
    params = " ".join(f"{p[k]:.9g}" for k in ("Jm", "Bm", "Kb", "Kt", "Ra", "La"))
    envia(pico, "STOP")
    pico.reset_input_buffer()
    envia(pico, f"PARAMS {params} {ts_us * 1e-6:.9f}")
    envia(pico, "MODO FRACAO")
    envia(pico, "TELEM 1")
    envia(pico, "RUN", 0.0)
    time.sleep(assenta)
    pico.reset_input_buffer()
    envia(pico, f"CAPTURA {n}", 0.0)

    buf, cab, ia, om, ea, at = b"", None, [], [], [], []
    ciclos_por_us = None
    t0 = time.time()
    limite = 5 + n * 0.004
    while time.time() - t0 < limite:
        buf += pico.read(max(1, pico.in_waiting))
        fim = False
        while b"\n" in buf:
            linha, buf = buf.split(b"\n", 1)
            s = linha.decode(errors="ignore").strip()
            m = RE_INI.match(s)
            if m:
                cab = (float(m.group(2)), float(m.group(3)), float(m.group(4)))
                if not m.group(5):
                    raise SystemExit("O firmware gravado e antigo (sem identificacao e sem o atraso por passo). "
                                     "Grave dispositivo_hil_baremetal_RAM2.uf2.")
                print(f"  firmware {m.group(5)}", end="")
                ciclos_por_us = int(m.group(6)) if m.group(6) else None
                continue
            m = RE_C.match(s)
            if m:
                ia.append(float(m.group(2)))
                om.append(float(m.group(3)))
                ea.append(float(m.group(4)))
                a = int(m.group(5)) if m.group(5) else 0
                at.append(a / ciclos_por_us if ciclos_por_us else float(a))   # sempre em us
            elif s.startswith("CAPTURA_FIM"):
                fim = True
            elif s.startswith("ERRO CAPTURA"):
                raise SystemExit(s)
        if fim:
            break
    envia(pico, "STOP")
    if cab is None or len(ia) != n:
        return None
    return cab[0], cab[1], cab[2], np.array(ia), np.array(om), np.array(ea), np.array(at)


def periodo_ideal(a2, b2, freq, duty256, v_alim, n_per=600, n_sub=256):
    """Ondulacao de Ia (um periodo) para PWM retangular ideal, em regime periodico.
    Cada periodo e dividido em 256 subpassos, entao o duty de d/256 cai exatamente na grade."""
    dt = 1.0 / freq / n_sub
    ad, bd = disc(a2, b2, dt)
    x = np.zeros(2)
    v = np.r_[np.full(duty256, v_alim), np.zeros(n_sub - duty256)]
    for _ in range(n_per):
        for k in range(n_sub):
            x = ad @ x + bd * v[k]
    ia = np.empty(n_sub)
    for k in range(n_sub):
        x = ad @ x + bd * v[k]
        ia[k] = x[0]
    return ia


def ruido_tensao(ea, ts, freq, duty256, k0):
    """RMS (V) da diferenca entre a tensao por passo gravada e a de um PWM ideal na mesma
    frequencia e duty, com a fase de melhor ajuste. Mede o erro de leitura do PWM por passo."""
    T = 1.0 / freq
    on = duty256 / 256.0 * T
    k = np.arange(k0, k0 + len(ea))

    def H(t):
        per = np.floor(t / T)
        return per * on + np.minimum(t - per * T, on)

    melhor = np.inf
    for ph in np.linspace(0, 1, 400, endpoint=False):
        ideal = V_ALIM * (H((k + 1) * ts + ph * T) - H(k * ts + ph * T)) / ts
        melhor = min(melhor, float(np.sqrt(np.mean((ea - ideal) ** 2))))
    return melhor


def analisa(p, ts, ia0, om0, ia, om, ea, freq, duty256):
    a2, b2 = matrizes(p)
    ad, bd = disc(a2, b2, ts)
    # 1) recursao em dupla precisao com a tensao gravada
    xa = np.array([ia0, om0])
    prev = np.empty((len(ia), 2))
    for k in range(len(ia)):
        prev[k] = xa
        xa = np.array([ia[k], om[k]])
    pred = (ad @ prev.T).T + np.outer(ea, bd)
    e_ia = ia - pred[:, 0]
    e_om = om - pred[:, 1]
    x = np.array([ia0, om0])
    livre = np.empty(len(ia))
    for k in range(len(ia)):
        x = ad @ x + bd * ea[k]
        livre[k] = x[0]
    r = dict(
        passo_ia=np.abs(e_ia).max(), passo_om=np.abs(e_om).max(),
        livre_ia=np.abs(ia - livre).max(), ia_max=np.abs(ia).max(),
    )
    # 2) ondulacao contra o PWM ideal
    ideal = periodo_ideal(a2, b2, freq, duty256, V_ALIM)
    T = 1.0 / freq
    t = np.arange(len(ia)) * ts
    fases = np.linspace(0, T, 256, endpoint=False)
    grade = np.linspace(0, T, 256, endpoint=False)
    melhor = (np.inf, 0.0)
    for ph in fases:
        ref = np.interp(np.mod(t + ph, T), grade, ideal, period=T)
        d = ia - ref
        d = d - d.mean()
        res = np.sqrt(np.mean(d ** 2))
        if res < melhor[0]:
            melhor = (res, ph)
    pp_ideal = ideal.max() - ideal.min()
    r.update(
        pp_disp=ia.max() - ia.min(), pp_ideal=pp_ideal,
        media_disp=ia.mean(), media_ideal=ideal.mean(),
        res_rms=melhor[0], fase=melhor[1], v_medio=ea.mean(), t_ts=T / ts,
    )
    return r, ideal, t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", required=True)
    ap.add_argument("--esp", required=True)
    ap.add_argument("--motor", default="faulhaber3257", choices=list(MOTORES))
    ap.add_argument("--ts", type=int, nargs="+", default=[30], help="Ts em us inteiros")
    ap.add_argument("--freqs", type=int, nargs="+", default=[1000, 2000, 5000, 10000, 20000])
    ap.add_argument("--duty", type=int, default=180, help="0 a 254 (efetivo duty/256)")
    ap.add_argument("--n", type=int, default=6000, help="passos gravados por captura (max 6000)")
    ap.add_argument("--assenta", type=float, default=0.8, help="espera ate o regime (s)")
    ap.add_argument("--saida", default="capturas/ondulacao")
    args = ap.parse_args()

    p = dict(MOTORES[args.motor])
    os.makedirs(args.saida, exist_ok=True)
    linhas = []
    print(f"Motor '{args.motor}', duty {args.duty}/256 ({V_ALIM * args.duty / 256:.2f} V efetivos), {args.n} passos por captura\n")
    print(f"{'Ts':>4}{'PWM':>8}{'T/Ts':>7} | {'passo Ia':>9}{'(%)':>7} | {'p-p disp':>9}{'p-p ideal':>10}{'razao':>7}{'razao>1000':>9}{'res/pp':>8} | {'Ia med disp':>11}{'ideal':>8}{'Vmed/duty':>10} | {'ruidoV':>6} | {'atr.max':>5}{'n>2us':>6}")
    with serial.Serial(args.pico, 115200, timeout=0.2) as pico, \
            serial.Serial(args.esp, 115200, timeout=0.2) as esp:
        try:
            pico.set_buffer_size(rx_size=1 << 20)
        except Exception:
            pass
        time.sleep(2.5)
        esp.reset_input_buffer()
        for ts_us in args.ts:
            for f in args.freqs:
                esp.write(f"PWM {f} {args.duty}\n".encode())
                f_real, t0, confirmou = f, time.time(), False
                while time.time() - t0 < 3:
                    l = esp.readline().decode(errors="ignore").strip()
                    if l.startswith("OK PWM"):
                        c = l.split()
                        f_real = int(c[4]) if len(c) >= 5 and int(c[4]) > 0 else f
                        confirmou = True
                        break
                if not confirmou:
                    raise SystemExit("A ESP32 nao confirmou o comando PWM. Ela esta com o sketch "
                                     "esp32_pwm_serial gravado? (outro sketch ignora o comando e o "
                                     "motor fica sem o PWM esperado)")
                time.sleep(0.2)
                res = captura(pico, p, ts_us, args.n, args.assenta)
                if res is None:
                    print(f"{ts_us:>4}{f:>8}   captura incompleta")
                    continue
                ts, ia0, om0, ia, om, ea, atraso = res
                v_esp = V_ALIM * args.duty / 256.0
                if abs(ea.mean()) < 0.9 * v_esp or abs(ea.mean()) > 1.1 * v_esp:
                    print(f"{ts_us:>4}{f:>8}   DESCARTADA: tensao media {ea.mean():.2f} V, esperado {v_esp:.2f} V "
                          "(PWM nao chegou ao Pico ou DIR invertido)")
                    continue
                r, ideal, t = analisa(p, ts, ia0, om0, ia, om, ea, f_real, args.duty)
                pp_rob = ia[1000:].max() - ia[1000:].min()   # depois dos primeiros 1000 passos (30 ms)
                n_atr = int((atraso > 2).sum())
                ruido = ruido_tensao(ea[1000:], ts, f_real, args.duty, 1000)
                print(f"{ts_us:>4}{f:>8}{r['t_ts']:>7.1f} | {r['passo_ia']:>9.2e}{100 * r['passo_ia'] / r['ia_max']:>7.4f} | "
                      f"{r['pp_disp']:>9.3f}{r['pp_ideal']:>10.3f}{r['pp_disp'] / r['pp_ideal']:>7.2f}"
                      f"{pp_rob / r['pp_ideal']:>9.2f}{r['res_rms'] / r['pp_ideal']:>8.3f} | {r['media_disp']:>11.3f}{r['media_ideal']:>8.3f}"
                      f"{r['v_medio'] / (V_ALIM * args.duty / 256):>10.4f} | {ruido:>6.3f} | {atraso.max():>5.2f}{n_atr:>6d}")
                linhas.append(dict(ts_us=ts_us, pwm_hz=f_real, t_sobre_ts=r["t_ts"], duty=args.duty,
                                   passo_ia_max=r["passo_ia"], passo_omega_max=r["passo_om"],
                                   livre_ia_max=r["livre_ia"], ia_max=r["ia_max"],
                                   pp_disp=r["pp_disp"], pp_ideal=r["pp_ideal"], res_rms=r["res_rms"],
                                   media_disp=r["media_disp"], media_ideal=r["media_ideal"],
                                   v_medio=r["v_medio"], pp_apos_1000=pp_rob, ruido_tensao_rms=ruido,
                                   atraso_max_us=float(atraso.max()), passos_atrasados_2us=n_atr))
                # figura: alguns periodos
                tt = np.arange(len(ia)) * ts
                nper = min(len(ia), int(6 * (1.0 / f_real) / ts) + 2)
                fig, ax = plt.subplots(figsize=(9, 3.6))
                ax.plot(tt[:nper] * 1e3, ia[:nper], ".-", ms=4, lw=0.8, label="Dispositivo de HIL (cada passo)")
                T = 1.0 / f_real
                tf = np.linspace(0, tt[nper - 1], 1500)
                ref = np.interp(np.mod(tf + r["fase"], T), np.linspace(0, T, 256, endpoint=False), ideal, period=T)
                ax.plot(tf * 1e3, ref + (ia.mean() - ideal.mean()), "k--", lw=1, label="PWM ideal (referência exata)")
                ax.set_xlabel("Tempo (ms)")
                ax.set_ylabel("Ia (A)")
                ax.set_title(f"PWM {f_real} Hz, Ts {ts_us} µs (T/Ts = {r['t_ts']:.1f})")
                ax.grid(alpha=0.3)
                ax.legend(fontsize=8)
                fig.tight_layout()
                fig.savefig(os.path.join(args.saida, f"ondulacao_{ts_us}us_{f_real}Hz.png"), dpi=130)
                plt.close(fig)
                np.savetxt(os.path.join(args.saida, f"rajada_{ts_us}us_{f_real}Hz.csv"),
                           np.column_stack([tt, ia, om, ea, atraso]), delimiter=",",
                           header="t,Ia,omega,Ea,atraso_us", comments="")
        envia(esp, f"PWM {args.freqs[0]} 0", 0.2)

    if linhas:
        with open(os.path.join(args.saida, "resumo.csv"), "w", newline="") as fcsv:
            w = csv.DictWriter(fcsv, fieldnames=list(linhas[0].keys()))
            w.writeheader()
            w.writerows(linhas)
        print(f"\nSalvo em {args.saida}: resumo.csv, rajada_*.csv e ondulacao_*.png")


if __name__ == "__main__":
    main()
