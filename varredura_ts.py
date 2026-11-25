"""Limite inferior do passo de calculo (Ts), medido no firmware real.

Para cada Ts, o dispositivo roda por alguns segundos e o tempo do modelo (campo
t da telemetria) e comparado com o relogio do PC. Se o laco de tempo real
acompanha, o tempo do modelo anda na mesma taxa do relogio (razao ~ 1). Se o Ts
e menor que o tempo de uma iteracao, o laco roda "a toda" e o tempo do modelo
anda mais devagar: razao = Ts / (tempo real por iteracao). Assim, um Ts
impossivel (ex.: 2 us) mede diretamente o custo real de uma iteracao.

Uso (Serial Monitor fechado):
    python varredura_ts.py --pico COM5 --modo chaveado --ts 200 100 50 25 20 15 10 5 2 --saida capturas/limite_ts/sem_pwm

Use Ts em microssegundos INTEIROS: o laco de tempo real pace em us inteiros.
Rode sem PWM ligado (custo minimo do laco) e depois com a ESP32 gerando PWM
(esp32_pwm_constante.ino) em 1 kHz e em 20 kHz, porque cada borda do PWM gera
uma interrupcao que consome tempo do mesmo nucleo.
"""
import argparse
import csv
import re
import time

import numpy as np
import serial

RE_T = re.compile(r"^T\s+(\S+)\s+Ia\s+(\S+)\s+theta\s+(\S+)\s+omega\s+(\S+)(?:.*Tpico\s+(\d+))?")
PARAMS_MOTOR = "0.093 0.008 0.6 0.7274 0.6 0.006"


def envia(ser, comando, espera=0.3):
    ser.write((comando + "\n").encode())
    time.sleep(espera)


def configura_pwm_esp(porta, freq, duty):
    """Abre a ESP32 (esp32_pwm_serial.ino), liga o PWM e DEVOLVE A PORTA ABERTA.
    Fechar a porta pode reiniciar a ESP32 (volta ao PWM de duty 0), por isso ela
    fica aberta ate o fim da varredura."""
    esp = serial.Serial(porta, 115200, timeout=0.2)
    time.sleep(2.5)
    esp.reset_input_buffer()
    esp.write(f"PWM {freq} {duty}\n".encode())
    t0 = time.time()
    while time.time() - t0 < 3:
        if esp.readline().decode(errors="ignore").startswith("OK PWM"):
            print(f"ESP32: PWM {freq} Hz, duty {duty}/256")
            return esp
    print("AVISO: a ESP32 nao confirmou o PWM")
    return esp


def mede(ser, ts_us, modo, duracao, params=PARAMS_MOTOR, telem=0.01):
    ser.reset_input_buffer()
    envia(ser, "STOP")
    envia(ser, f"PARAMS {params} {ts_us * 1e-6:.9f}")
    envia(ser, f"MODO {modo.upper()}")
    envia(ser, f"TELEM {telem}")
    envia(ser, "RUN")
    ser.reset_input_buffer()

    pontos = []
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < duracao:
        linha = ser.readline().decode(errors="ignore").strip()
        m = RE_T.match(linha)
        if m:
            t_pico = float(m.group(5)) * 1e-6 if m.group(5) else float("nan")
            pontos.append((time.perf_counter() - t0, float(m.group(1)), float(m.group(4)), t_pico))
    envia(ser, "STOP")

    pontos = [p for p in pontos if p[0] > 1.5]   # ignora o inicio
    if len(pontos) < 4:
        return None, None, None, len(pontos)
    t_pc, t_mod, om, t_pico = np.array(pontos).T
    razao_pc = float(np.polyfit(t_pc, t_mod, 1)[0])
    razao_pico = None if np.isnan(t_pico).any() else float(np.polyfit(t_pico, t_mod, 1)[0])
    return razao_pc, razao_pico, float(np.mean(np.abs(om))), len(pontos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", required=True)
    ap.add_argument("--modo", choices=["media", "chaveado", "fracao"], default="chaveado")
    ap.add_argument("--ts", type=int, nargs="+", required=True,
                    help="valores de Ts em microssegundos inteiros")
    ap.add_argument("--duracao", type=float, default=10.0)
    ap.add_argument("--saida", default="capturas/limite_ts/ensaio")
    ap.add_argument("--rotulo", default="", help="texto livre, ex.: 'PWM 1 kHz'")
    ap.add_argument("--telem", type=float, default=0.01, help="intervalo da telemetria (s); o custo do laco pode depender dele")
    ap.add_argument("--motor", default="base", help="parametros do motor (base, pequeno, grande, faulhaber3257)")
    ap.add_argument("--esp", default=None, help="porta da ESP32 (esp32_pwm_serial.ino)")
    ap.add_argument("--pwm", type=int, nargs=2, metavar=("FREQ_HZ", "DUTY"), default=None,
                    help="PWM a gerar na ESP32 antes de varrer, ex.: --pwm 5000 95")
    args = ap.parse_args()

    from validar_outro_motor import MOTORES
    m_ = MOTORES[args.motor]
    params = f"{m_['Jm']:.9g} {m_['Bm']:.9g} {m_['Kb']:.9g} {m_['Kt']:.9g} {m_['Ra']:.9g} {m_['La']:.9g}"
    print(f"Motor '{args.motor}', telemetria a cada {args.telem * 1e3:g} ms")
    esp = None
    if args.esp and args.pwm:
        esp = configura_pwm_esp(args.esp, args.pwm[0], args.pwm[1])

    linhas = []
    with serial.Serial(args.pico, 115200, timeout=0.2) as ser:
        time.sleep(1.0)
        print(f"\nModo {args.modo}. {args.rotulo}\n")
        print(f"{'Ts (us)':>8}{'razao PC':>10}{'razao Pico':>12}{'us/iteracao':>13}{'|omega|':>10}{'pontos':>8}  situacao")
        print("-" * 78)
        for ts_us in args.ts:
            r_pc, r_pico, om, n = mede(ser, ts_us, args.modo, args.duracao, params, args.telem)
            if r_pc is None:
                print(f"{ts_us:>8}{'-':>10}{'-':>12}{'-':>13}{'-':>10}{n:>8}  sem dados")
                linhas.append((ts_us, "", "", "", "", n, "sem dados"))
                continue
            razao = r_pico if r_pico is not None else r_pc   # o relogio do Pico nao passa pelo PC
            custo = ts_us / razao if razao < 0.999 else ""
            if razao >= 0.999:
                sit = "acompanha"
            elif razao >= 0.99:
                sit = "no limite"
            else:
                sit = "NAO acompanha"
            custo_txt = f"{custo:.1f}" if custo != "" else "<= Ts"
            rp_txt = f"{r_pico:.4f}" if r_pico is not None else "-"
            print(f"{ts_us:>8}{r_pc:>10.4f}{rp_txt:>12}{custo_txt:>13}{om:>10.1f}{n:>8}  {sit}")
            linhas.append((ts_us, f"{r_pc:.5f}", rp_txt, custo, f"{om:.2f}", n, sit))

    if esp is not None:
        esp.write(f"PWM {args.pwm[0]} 0\n".encode())
        time.sleep(0.2)
        esp.close()

    with open(args.saida + ".csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts_us", "razao_modelo_pc", "razao_modelo_pico", "us_por_iteracao", "omega_abs_medio", "pontos", "situacao"])
        w.writerows(linhas)
    print(f"\nSalvo: {args.saida}.csv")
    print("Menor Ts que acompanha, com margem de ~20%, e o limite pratico.")


if __name__ == "__main__":
    main()
