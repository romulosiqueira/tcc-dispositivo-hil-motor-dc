"""Pior caso do tempo de execucao de cada passo (firmware WCET1).

O firmware mede, em ciclos de clock (SysTick do Core0, 8 ns a 125 MHz), quanto
tempo o laco de tempo real gasta em cada passo, do fim da espera ate o inicio da
espera seguinte. Ele guarda o maximo, um histograma (faixas de 32 ciclos) e
quantos passos passaram de Ts, e a captura em memoria ganha uma coluna com o tempo
de execucao de cada passo, ao lado do atraso de inicio.

Para cada Ts, o script:
 1. configura o motor e roda ate assentar;
 2. zera as estatisticas ("WCET ZERA") e deixa rodar --duracao segundos, lendo a
    telemetria para calcular a razao rho (tempo do modelo / relogio do Pico);
 3. le as estatisticas ("WCET"): passos medidos, maximo, histograma, estouros;
 4. grava uma captura em memoria de 6000 passos (atraso e execucao passo a passo).

Uso (Serial Monitor fechado; ESP32 com esp32_pwm_serial para o motor girando):
    python pior_caso.py --pico COM5 --esp COM4 --pwm 20000 180 --saida capturas/pior_caso/gira
    python pior_caso.py --pico COM5 --saida capturas/pior_caso/parado
"""
import argparse
import csv
import os
import re
import time

import numpy as np
import serial

from validar_outro_motor import MOTORES
from varredura_ts import configura_pwm_esp, envia

# WCET1: passos agendados em us (atraso em us); CICLO1: agendados em ciclos (atraso em ciclos)
FW_ACEITOS = ("WCET1-2026-10-22", "CICLO1-2026-10-22", "CICLO2-2026-10-23", "CICLO3-2026-10-23", "CICLO4-2026-10-23", "CICLO5-2026-11-14")
RE_T = re.compile(r"^T\s+(\S+)\s+Ia\s+(\S+)\s+theta\s+(\S+)\s+omega\s+(\S+).*Tpico\s+(\d+)")
RE_WCET = re.compile(r"^WCET_INI n (\d+) max_ciclos (\d+) max_cmd_ciclos (\d+) estouros (\d+) "
                     r"atraso_max_(?:us|ciclos) (\d+) ts_ciclos (\d+) ciclos_por_us (\d+) faixa_ciclos (\d+) fw (\S+)")
RE_H = re.compile(r"^H (\d+) (\d+)")
RE_INI = re.compile(r"CAPTURA_INI n (\d+) Ts (\S+) Ia0 (\S+) omega0 (\S+)(?: fw (\S+))?")
RE_C = re.compile(r"^C (\d+) (\S+) (\S+) (\S+) (\d+) (\d+)")


def le_ate(ser, fim, limite, ao_ler):
    """Le linhas ate uma que comece com `fim` (ou ate `limite` segundos), chamando ao_ler(linha)."""
    buf, t0 = b"", time.time()
    while time.time() - t0 < limite:
        buf += ser.read(max(1, ser.in_waiting))
        while b"\n" in buf:
            linha, buf = buf.split(b"\n", 1)
            s = linha.decode(errors="ignore").strip()
            if s.startswith(fim):
                return True
            ao_ler(s)
    return False


def le_wcet(ser):
    ser.reset_input_buffer()
    ser.write(b"WCET\n")
    res = {"hist": {}}

    def ao_ler(s):
        m = RE_WCET.match(s)
        if m:
            chaves = ("n", "max_ciclos", "max_cmd_ciclos", "estouros", "atraso_max", "ts_ciclos",
                      "ciclos_por_us", "faixa_ciclos")
            res.update({k: int(m.group(i + 1)) for i, k in enumerate(chaves)})
            res["fw"] = m.group(9)
            return
        m = RE_H.match(s)
        if m and "n" in res:
            res["hist"][int(m.group(1))] = int(m.group(2))

    if not le_ate(ser, "WCET_FIM", 5, ao_ler) or "n" not in res:
        return None
    return res


def le_captura(ser, n):
    ser.reset_input_buffer()
    ser.write(f"CAPTURA {n}\n".encode())
    linhas = []

    def ao_ler(s):
        if s.startswith("ERRO CAPTURA"):
            raise SystemExit(s)
        m = RE_C.match(s)
        if m:
            linhas.append((int(m.group(1)), float(m.group(4)), int(m.group(5)), int(m.group(6))))

    le_ate(ser, "CAPTURA_FIM", 10 + n * 0.004, ao_ler)
    return np.array(linhas) if len(linhas) == n else None


def rho_robusto(t_mod, t_pico):
    """Inclinacao de t_mod contra t_pico, descartando linhas de telemetria corrompidas
    (um unico ponto absurdo estraga o ajuste por minimos quadrados)."""
    ok = np.ones(len(t_mod), bool)
    for _ in range(4):
        a, b = np.polyfit(t_pico[ok], t_mod[ok], 1)
        res = np.abs(t_mod - (a * t_pico + b))
        ok = res < max(10 * float(np.median(res[ok])), 1e-3)
    a, _ = np.polyfit(t_pico[ok], t_mod[ok], 1)
    return float(a), int((~ok).sum())


def percentil_hist(hist, faixa, q):
    """Limite superior da faixa do histograma em que a fracao acumulada atinge q."""
    total = sum(hist.values())
    acc = 0
    for b in sorted(hist):
        acc += hist[b]
        if acc >= q * total:
            return (b + 1) * faixa
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", required=True)
    ap.add_argument("--esp", default=None)
    ap.add_argument("--pwm", type=int, nargs=2, metavar=("FREQ_HZ", "DUTY"), default=None)
    ap.add_argument("--motor", default="faulhaber3257", choices=list(MOTORES))
    ap.add_argument("--modo", choices=["fracao", "media", "chaveado"], default="fracao")
    # 10 us: o laco roda sem esperar, e rho da o tempo medio do passo para comparar com
    # as medidas anteriores (sem a instrumentacao)
    ap.add_argument("--ts", type=int, nargs="+", default=[30, 28, 26, 24, 22, 10])
    ap.add_argument("--telem", type=float, default=0.002)
    ap.add_argument("--assenta", type=float, default=1.5)
    ap.add_argument("--duracao", type=float, default=20.0)
    ap.add_argument("--n", type=int, default=6000)
    ap.add_argument("--saida", default="capturas/pior_caso/ensaio")
    args = ap.parse_args()

    os.makedirs(args.saida, exist_ok=True)
    m_ = MOTORES[args.motor]
    params = " ".join(f"{m_[k]:.9g}" for k in ("Jm", "Bm", "Kb", "Kt", "Ra", "La"))
    esp = configura_pwm_esp(args.esp, *args.pwm) if args.esp and args.pwm else None

    resumo = []
    with serial.Serial(args.pico, 115200, timeout=0.2) as ser:
        try:
            ser.set_buffer_size(rx_size=1 << 20)
        except Exception:
            pass
        time.sleep(1.0)
        print(f"Motor '{args.motor}', modo {args.modo}, telemetria {args.telem * 1e3:g} ms, "
              f"{args.duracao:g} s por Ts\n")
        print(f"{'Ts':>4}{'rho':>8}{'passos':>9}{'media':>8}{'p99,99':>8}{'max':>8}{'max cmd':>9}"
              f"{'>Ts':>7}{'atraso max':>11} | captura: {'atrasados':>9}{'max exec':>9}{'>Ts':>5}")
        for ts_us in args.ts:
            envia(ser, "STOP")
            envia(ser, f"PARAMS {params} {ts_us * 1e-6:.9f}")
            envia(ser, f"MODO {args.modo.upper()}")
            envia(ser, f"TELEM {args.telem}")
            envia(ser, "RUN", args.assenta)
            envia(ser, "WCET ZERA", 0.2)
            ser.reset_input_buffer()

            pontos, buf, t0 = [], b"", time.perf_counter()
            while time.perf_counter() - t0 < args.duracao:
                buf += ser.read(max(1, ser.in_waiting))
                while b"\n" in buf:
                    linha, buf = buf.split(b"\n", 1)
                    m = RE_T.match(linha.decode(errors="ignore").strip())
                    if m:
                        pontos.append((float(m.group(1)), float(m.group(5)) * 1e-6, abs(float(m.group(4)))))
            w = le_wcet(ser)
            cap = le_captura(ser, args.n)
            envia(ser, "STOP")
            if w is None:
                print(f"{ts_us:>4}  sem resposta ao comando WCET (firmware {' ou '.join(FW_ACEITOS)} gravado?)")
                continue
            if w["fw"] not in FW_ACEITOS:
                raise SystemExit(f"Firmware {w['fw']}, esperado {' ou '.join(FW_ACEITOS)}")
            # no CICLO1 o atraso vem em ciclos; no WCET1, em us
            atraso_em_ciclos = w["fw"].startswith("CICLO")
            atraso_max_us = w["atraso_max"] / w["ciclos_por_us"] if atraso_em_ciclos else float(w["atraso_max"])

            p = np.array(pontos)
            # o relogio do Pico (32 bits, us) pode dar a volta: desenrola antes do ajuste
            t_pico = np.unwrap(p[:, 1] * 2 * np.pi / 4294.967296) * 4294.967296 / (2 * np.pi) if len(p) else p
            rho, descartados = rho_robusto(p[:, 0], t_pico) if len(p) > 4 else (float("nan"), 0)
            if len(p):
                np.savetxt(os.path.join(args.saida, f"telemetria_{ts_us}us.csv"), p, delimiter=",",
                           header="t_modelo_s,t_pico_s,omega_abs", comments="", fmt="%.7f")
            omega = float(p[:, 2].mean()) if len(p) else float("nan")
            cpu, faixa = w["ciclos_por_us"], w["faixa_ciclos"]
            hist = w["hist"]
            total = sum(hist.values())
            media_us = sum((b + 0.5) * faixa * c for b, c in hist.items()) / total / cpu if total else float("nan")
            p9999_us = percentil_hist(hist, faixa, 0.9999) / cpu if total else float("nan")
            max_us = w["max_ciclos"] / cpu
            maxcmd_us = w["max_cmd_ciclos"] / cpu

            if cap is not None:
                atraso_us = cap[:, 2] / cpu if atraso_em_ciclos else cap[:, 2]
                # com o agendamento em ciclos todo passo tem alguns ciclos de atraso (a
                # espera le o contador em laco); conta como atrasado o que passa de 1 us
                atrasados = int((atraso_us[1:] >= 1.0).sum())
                exec_us = cap[1:, 3] / cpu       # a amostra 0 inclui o comando CAPTURA
                cap_max = float(exec_us.max())
                cap_estouro = int((exec_us > ts_us).sum())
                np.savetxt(os.path.join(args.saida, f"captura_{ts_us}us.csv"),
                           np.column_stack([cap[:, 0], cap[:, 1], atraso_us, cap[:, 3], cap[:, 3] / cpu]),
                           delimiter=",", header="k,Ea,atraso_us,exec_ciclos,exec_us", comments="", fmt="%g")
                cap_txt = f"{atrasados:>9}{cap_max:>9.2f}{cap_estouro:>5}"
            else:
                atrasados, cap_max, cap_estouro = "", "", ""
                cap_txt = "  incompleta"
            with open(os.path.join(args.saida, f"hist_{ts_us}us.csv"), "w", newline="") as f:
                wr = csv.writer(f)
                wr.writerow(["faixa", "ciclos_ini", "us_ini", "passos"])
                for b in sorted(hist):
                    wr.writerow([b, b * faixa, b * faixa / cpu, hist[b]])

            print(f"{ts_us:>4}{rho:>8.4f}{w['n']:>9}{media_us:>8.2f}{p9999_us:>8.2f}{max_us:>8.2f}{maxcmd_us:>9.2f}"
                  f"{w['estouros']:>7}{atraso_max_us:>11.2f} | {cap_txt}")
            resumo.append(dict(ts_us=ts_us, rho=rho, omega_medio=omega, passos=w["n"], exec_media_us=media_us,
                               exec_p9999_us=p9999_us, exec_max_us=max_us, exec_max_cmd_us=maxcmd_us,
                               estouros=w["estouros"], atraso_max_us=atraso_max_us,
                               captura_atrasados=atrasados, captura_exec_max_us=cap_max,
                               captura_estouros=cap_estouro))

    if esp is not None:
        esp.write(f"PWM {args.pwm[0]} 0\n".encode())
        time.sleep(0.2)
        esp.close()
    if resumo:
        with open(os.path.join(args.saida, "resumo.csv"), "w", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=list(resumo[0]))
            wr.writeheader()
            wr.writerows(resumo)
        print(f"\nSalvo em {args.saida}: resumo.csv, hist_*.csv e captura_*.csv")
    print("Tempos em us. 'max' e o pior caso observado dos passos sem comando; 'max cmd', dos passos que "
          "aplicaram um comando (CAPTURA, por exemplo).")


if __name__ == "__main__":
    main()
