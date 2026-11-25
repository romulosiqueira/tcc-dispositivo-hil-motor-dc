"""Matriz de chaveamento: varre frequencia do PWM x duty x Ts x modo, sem regravar a ESP32.

A ESP32 (esp32_pwm_serial.ino) muda o PWM por comando serial. Para cada
combinacao, o Pico roda alguns segundos e o omega medio em regime e comparado com
o esperado, omega = ganho * 12 V * duty/256. O erro mostra se o modo aplica a
tensao media correta. Combinacoes em que o laco nao acompanha (razao < 0,995)
sao descartadas das estatisticas.

Uso (Serial Monitor fechado; Pico com o build FRACAO; ESP32 com esp32_pwm_serial.ino):
    python matriz_chaveamento.py --pico COM5 --esp COM4
    python matriz_chaveamento.py --pico COM5 --esp COM4 --freqs 1000 5000 --duties 95 150   (rapido)
"""
import argparse
import csv
import re
import time

import matplotlib
import numpy as np
import serial

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RE_T = re.compile(r"^T\s+(\S+)\s+Ia\s+(\S+)\s+theta\s+(\S+)\s+omega\s+(\S+)")
PARAMS_MOTOR = "0.093 0.008 0.6 0.7274 0.6 0.006"
GANHO = 0.7274 / (0.6 * 0.008 + 0.7274 * 0.6)    # rad/s por volt em regime
V_ALIM = 12.0
RAZAO_MIN = 0.995


def envia(ser, comando, espera=0.2):
    ser.write((comando + "\n").encode())
    time.sleep(espera)


def espera_linha(ser, prefixo, limite):
    t0 = time.time()
    while time.time() - t0 < limite:
        if ser.readline().decode(errors="ignore").strip().startswith(prefixo):
            return True
    return False


def le_linha(ser, prefixo, limite):
    t0 = time.time()
    while time.time() - t0 < limite:
        l = ser.readline().decode(errors="ignore").strip()
        if l.startswith(prefixo):
            return l
    return None


def roda(ser, modo, ts_us, duracao):
    ser.reset_input_buffer()
    envia(ser, "STOP")
    envia(ser, f"PARAMS {PARAMS_MOTOR} {ts_us * 1e-6:.9f}")
    envia(ser, f"MODO {modo.upper()}")
    envia(ser, "TELEM 0.01")
    envia(ser, "RUN")
    ser.reset_input_buffer()
    pts = []
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < duracao:
        m = RE_T.match(ser.readline().decode(errors="ignore").strip())
        if m:
            pts.append((time.perf_counter() - t0, float(m.group(1)), float(m.group(4))))
    envia(ser, "STOP")
    return np.array(pts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", required=True)
    ap.add_argument("--esp", required=True)
    ap.add_argument("--freqs", type=int, nargs="+", default=[500, 1000, 2000, 5000])
    ap.add_argument("--duties", type=int, nargs="+", default=[47, 95, 150, 211],
                    help="0 a 254, efetivo = duty/256 (valores 'quebrados' de proposito)")
    ap.add_argument("--ts", type=int, nargs="+", default=[100, 60, 40])
    ap.add_argument("--modos", nargs="+", default=["chaveado", "fracao"])
    ap.add_argument("--duracao", type=float, default=6.0)
    ap.add_argument("--saida", default="capturas/limite_ts/matriz_chaveamento")
    args = ap.parse_args()

    n_total = len(args.freqs) * len(args.duties) * len(args.ts) * len(args.modos)
    print(f"{n_total} execucoes, cerca de {n_total * (args.duracao + 1.8) / 60:.0f} min.\n")

    linhas = []
    with serial.Serial(args.pico, 115200, timeout=0.2) as pico, \
            serial.Serial(args.esp, 115200, timeout=0.2) as esp:
        # Abrir a porta as vezes reinicia a ESP32 (imprime PRONTO) e as vezes nao;
        # se nao vier PRONTO, confirma que o sketch responde a um comando.
        if not espera_linha(esp, "PRONTO", 4):
            envia(esp, "DIR 0", 0.3)
            if not espera_linha(esp, "OK DIR", 2):
                print("A ESP32 nao respondeu. Confira se o sketch esp32_pwm_serial.ino "
                      "esta gravado e se o Serial Monitor esta fechado.")
                return
        time.sleep(1.0)
        feitas = 0
        for f in args.freqs:
            for d in args.duties:
                envia(esp, f"PWM {f} {d}", 0.3)
                resp = le_linha(esp, "OK PWM", 2)
                if resp is None:
                    print(f"ESP32 nao confirmou PWM {f} {d}; pulando")
                    continue
                campos = resp.split()
                if len(campos) >= 5:
                    f_real = int(campos[4])
                    if f_real == 0 or abs(f_real - f) / f > 0.03:
                        print(f"AVISO: a ESP32 gerou {f_real} Hz em vez de {f} Hz; pulando {f} Hz d={d}")
                        continue
                om_esp = GANHO * V_ALIM * d / 256.0
                for ts in args.ts:
                    for modo in args.modos:
                        feitas += 1
                        p = roda(pico, modo, ts, args.duracao)
                        if len(p) < 20:
                            print(f"[{feitas}/{n_total}] {f} Hz d={d} Ts={ts} {modo}: sem dados")
                            continue
                        razao = float(np.polyfit(p[p[:, 0] > 1.0, 0], p[p[:, 0] > 1.0, 1], 1)[0])
                        reg = p[p[:, 0] > 2.0]
                        om = float(reg[:, 2].mean())
                        erro = om - om_esp
                        linhas.append(dict(freq=f, duty=d, ts=ts, modo=modo, razao=razao,
                                           om_esp=om_esp, om=om, erro=erro,
                                           erro_pct=erro / om_esp * 100,
                                           valido=razao >= RAZAO_MIN))
                        print(f"[{feitas}/{n_total}] {f:>5} Hz d={d:>3} Ts={ts:>3} {modo:>8}  "
                              f"razao {razao:.3f}  erro {erro:+.3f} rad/s ({erro / om_esp * 100:+.2f}%)"
                              f"{'' if razao >= RAZAO_MIN else '  [descartado]'}")
        envia(esp, "PWM 1000 0", 0.2)

    with open(args.saida + ".csv", "w", newline="") as fcsv:
        w = csv.DictWriter(fcsv, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)

    ok = [r for r in linhas if r["valido"]]
    print("\n=== Pior erro de omega (%) entre os duties, por frequencia e Ts ===")
    for modo in args.modos:
        print(f"\nModo {modo}")
        print(f"{'PWM':>8}" + "".join(f"{'Ts=' + str(ts):>10}" for ts in args.ts))
        for f in args.freqs:
            linha = f"{f:>6} Hz"
            for ts in args.ts:
                v = [abs(r["erro_pct"]) for r in ok if r["modo"] == modo and r["freq"] == f and r["ts"] == ts]
                linha += f"{max(v):>9.2f}%" if v else f"{'-':>10}"
            print(linha)

    print("\n=== Resumo geral (execucoes validas) ===")
    print(f"{'modo':>9}{'Ts':>6}{'n':>5}{'erro medio %':>14}{'erro max %':>12}")
    for modo in args.modos:
        for ts in args.ts:
            v = [abs(r["erro_pct"]) for r in ok if r["modo"] == modo and r["ts"] == ts]
            if v:
                print(f"{modo:>9}{ts:>6}{len(v):>5}{np.mean(v):>14.2f}{np.max(v):>12.2f}")

    fig, ax = plt.subplots(figsize=(8, 5))
    cores = {"chaveado": "tab:red", "fracao": "tab:blue", "media": "tab:green"}
    for modo in args.modos:
        x = [(1e6 / r["freq"]) / r["ts"] for r in ok if r["modo"] == modo]
        y = [abs(r["erro_pct"]) for r in ok if r["modo"] == modo]
        ax.scatter(x, y, s=28, alpha=0.7, label=modo, color=cores.get(modo))
    ax.set_xscale("log")
    ax.set_xlabel("Período do PWM / Ts")
    ax.set_ylabel("Erro da velocidade média (%)")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(args.saida + ".png", dpi=150)
    print(f"\nSalvo: {args.saida}.csv e {args.saida}.png")


if __name__ == "__main__":
    main()
