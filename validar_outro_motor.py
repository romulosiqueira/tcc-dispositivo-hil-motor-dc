"""Validacao com outros motores.

O dispositivo recebe novos parametros por PARAMS, a ESP32 aplica uma sequencia de
degraus de tensao (+V, -V, 0) por PWM e sentido, e a resposta do modelo no
dispositivo (omega e Ia da telemetria) e comparada com a solucao EXATA do mesmo
modelo (exponencial de matriz em dupla precisao, no computador).

Detalhes do metodo:
  - estado inicial: o primeiro ponto da telemetria (nao precisa partir do repouso);
  - o instante em que cada degrau chega ao modelo tem uma latencia desconhecida
    (serial, USB, passo do modelo). Ela e ajustada UMA vez, em comum para todos os
    degraus, e reportada. Um atraso de poucos ms e esperado.
  - o PWM usado e rapido (20 kHz por padrao) para isolar a dinamica do modelo;
    o PWM em si ja foi validado separadamente.

Uso (Serial Monitor fechado; Pico com o build FRACAO; ESP32 com esp32_pwm_serial.ino):
    python validar_outro_motor.py --pico COM5 --esp COM4 --motor base
    python validar_outro_motor.py --pico COM5 --esp COM4 --motor pequeno
    python validar_outro_motor.py --pico COM5 --esp COM4 --motor grande
    python validar_outro_motor.py --pico COM5 --esp COM4 --custom Jm Bm Kb Kt Ra La --ts 500 --nome meu_motor

Rode 'base' primeiro: ele mostra o erro de referencia do metodo (parametros ja validados).
Os motores 'pequeno' e 'grande' sao conjuntos REPRESENTATIVOS de parametros, nao
de um datasheet especifico; para um motor real, use --custom com os seis valores.
"""
import argparse
import csv
import os
import re
import time

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

V_ALIM = 12.0
RE_T = re.compile(r"^T\s+(\S+)\s+Ia\s+(\S+)\s+theta\s+(\S+)\s+omega\s+(\S+)\s+Vmedio\s+(\S+)(?:.*Tpico\s+(\d+))?")

MOTORES = {
    "base": dict(Jm=0.093, Bm=0.008, Kb=0.6, Kt=0.7274, Ra=0.6, La=0.006, ts=1000,
                 descr="Rahman e Yahya (2021), usado nas validacoes anteriores"),
    # Faulhaber 3257 G 012 CR, datasheet "Edition 2026 Jul. 28" (valores a 22 C, tensao nominal 12 V):
    # R = 0,407 ohm; L = 68,6 uH; J = 42 gcm2 = 4,2e-6 kg m2; kM = 19,1 mNm/A; kn = 499 rpm/V
    # (Kb = 60/(2 pi 499) = 0,01914 V/(rad/s)); I0 = 0,265 A; n0 = 5880 rpm.
    # Bm NAO consta no datasheet: Bm equivalente = kM*I0/omega0 = 0,0191*0,265/615,8 = 8,2e-6 N m s/rad
    # (atrito em vazio tratado como viscoso; o atrito real e em boa parte constante, MR = 4,9 mNm).
    "faulhaber3257": dict(Jm=4.2e-6, Bm=8.2e-6, Kb=0.01914, Kt=0.0191, Ra=0.407, La=68.6e-6, ts=30,
                          descr="Faulhaber 3257 G 012 CR (motor real, datasheet 28/07/2026; Bm derivado da corrente em vazio)"),
    # Micro Motors P205, 12 V (Bitria e Palacin, Sensors 22(20) 7817, 2022): funcao de transferencia
    # identificada pelos autores a partir de medicoes e corrente a vazio medida (0,53 A a 12 V);
    # R = 2 ohms e hipotese. Calculo em parametros_p205.py. Novo motor C desde 14/11/2026.
    "p205": dict(Jm=1.41879e-05, Bm=3.12212e-05, Kb=0.0253861, Kt=0.0253861, Ra=2.0, La=0.000962557, ts=30,
                 descr="Micro Motors P205 (Bitria e Palacin, 2022; G(s) e I0 publicados, R = 2 ohms assumido)"),
    "pequeno": dict(Jm=1e-5, Bm=1e-5, Kb=0.03, Kt=0.03, Ra=3.3, La=0.001, ts=30,
                    descr="motor pequeno e rapido (12 V, ~3700 rpm); parametros representativos"),
    "grande": dict(Jm=2.0, Bm=0.1, Kb=1.0, Kt=1.0, Ra=0.5, La=0.02, ts=2000,
                   descr="motor grande e lento (corrente alta); parametros representativos"),
}


# ---------------------------------------------------------------- modelo exato
def matrizes(p):
    a2 = np.array([[-p["Ra"] / p["La"], -p["Kb"] / p["La"]],
                   [p["Kt"] / p["Jm"], -p["Bm"] / p["Jm"]]])
    b2 = np.array([1.0 / p["La"], 0.0])
    return a2, b2


def resolve(p, t, limites, entradas, x0):
    """Solucao exata de [Ia, omega] para entrada V constante por trechos.

    limites[i] = instante em que comeca o trecho i (limites[0] = t[0]);
    entradas[i] = tensao no trecho i; x0 = estado em limites[0]."""
    a2, b2 = matrizes(p)
    w, vm = np.linalg.eig(a2)
    vinv = np.linalg.inv(vm)
    ainv = np.linalg.inv(a2)
    t = np.atleast_1d(np.asarray(t, float))
    saida = np.zeros((len(t), 2))
    x = np.asarray(x0, float)
    limites = np.asarray(limites, float)
    idx = np.clip(np.searchsorted(limites, t, side="right") - 1, 0, len(limites) - 1)
    for i, u in enumerate(entradas):
        xp = -ainv @ b2 * u
        coef = vinv @ (x - xp)

        def em(dt):
            return (xp[:, None] + (vm @ (coef[:, None] * np.exp(w[:, None] * dt[None, :]))).real)

        m = idx == i
        if m.any():
            saida[m] = em(t[m] - limites[i]).T
        if i + 1 < len(limites):
            x = em(np.array([limites[i + 1] - limites[i]]))[:, 0]
    return saida[:, 0], saida[:, 1]


def analisa(p, tpc, tmod, ia, om, eventos):
    """tpc: tempo do PC (s, relativo ao RUN); eventos: lista de (t_pc, tensao)."""
    a, b = np.polyfit(tpc, tmod, 1)
    x0 = [ia[0], om[0]]
    esc_om, esc_ia = max(np.abs(om).max(), 1e-9), max(np.abs(ia).max(), 1e-9)

    def sim(delta):
        lim = [tmod[0]] + [a * te + b + delta for te, _ in eventos]
        ent = [0.0] + [u for _, u in eventos]
        return resolve(p, tmod, lim, ent, x0), lim

    def custo(delta):
        (s_ia, s_om), _ = sim(delta)
        return (np.sum((s_om - om) ** 2) / esc_om ** 2 + np.sum((s_ia - ia) ** 2) / esc_ia ** 2)

    grade = np.arange(-0.05, 0.40, 0.001)
    d0 = grade[int(np.argmin([custo(d) for d in grade]))]
    fina = np.arange(d0 - 0.001, d0 + 0.001, 0.00005)
    delta = fina[int(np.argmin([custo(d) for d in fina]))]
    (s_ia, s_om), lim = sim(delta)

    e_om, e_ia = om - s_om, ia - s_ia
    r = dict(
        delta_ms=delta * 1e3, razao_relogio=a,
        om_fs=esc_om, ia_fs=esc_ia,
        rms_om=float(np.sqrt(np.mean(e_om ** 2))), max_om=float(np.abs(e_om).max()),
        rms_ia=float(np.sqrt(np.mean(e_ia ** 2))), max_ia=float(np.abs(e_ia).max()),
        pico_ia_sim=float(np.abs(s_ia).max()), pico_ia_disp=float(np.abs(ia).max()),
    )
    r["rms_om_pct"] = 100 * r["rms_om"] / esc_om
    r["rms_ia_pct"] = 100 * r["rms_ia"] / esc_ia
    # regime de cada trecho (ultimos 15% das amostras)
    regimes = []
    limx = list(lim) + [tmod[-1] + 1e-9]
    for i in range(1, len(limx) - 1):
        m = (tmod >= limx[i]) & (tmod < limx[i + 1])
        n = max(int(0.15 * m.sum()), 3)
        j = np.where(m)[0][-n:]
        regimes.append((float(om[j].mean()), float(s_om[j].mean())))
    r["regimes"] = regimes
    return r, (s_ia, s_om, lim)


# ------------------------------------------------------------------ bancada
def envia(ser, comando, espera=0.2):
    ser.write((comando + "\n").encode())
    time.sleep(espera)


def espera_linha(ser, prefixo, limite):
    t0 = time.time()
    while time.time() - t0 < limite:
        if ser.readline().decode(errors="ignore").strip().startswith(prefixo):
            return True
    return False


def adquire(args, p, ts_us, seg, pre, tel):
    import serial

    duty_v = V_ALIM * args.duty / 256.0
    with serial.Serial(args.pico, 115200, timeout=0.2) as pico, \
            serial.Serial(args.esp, 115200, timeout=0.2) as esp:
        try:
            # O buffer padrao do Windows (4 KB) estoura se o Python atrasar ~70 ms
            # a 500 linhas por segundo; com 1 MB o driver guarda o que o PC nao leu.
            pico.set_buffer_size(rx_size=1 << 20)
        except Exception:
            pass
        if not espera_linha(esp, "PRONTO", 4):
            envia(esp, "DIR 0", 0.3)
            if not espera_linha(esp, "OK DIR", 2):
                raise SystemExit("A ESP32 nao respondeu (sketch esp32_pwm_serial.ino gravado? monitor fechado?)")
        time.sleep(0.5)
        envia(esp, "DIR 0", 0.2)
        envia(esp, f"PWM {args.pwm_freq} 0", 0.3)

        envia(pico, "STOP", 0.3)
        envia(pico, f"PARAMS {p['Jm']:.9g} {p['Bm']:.9g} {p['Kb']:.9g} {p['Kt']:.9g} "
                    f"{p['Ra']:.9g} {p['La']:.9g} {ts_us * 1e-6:.9f}", 0.4)
        envia(pico, "MODO FRACAO", 0.3)
        envia(pico, f"TELEM {tel}", 0.3)
        pico.reset_input_buffer()
        envia(pico, "RUN", 0.0)
        t_run = time.perf_counter()

        plano = [  # (instante relativo ao RUN, comando para a ESP32, tensao resultante)
            (pre, f"PWM {args.pwm_freq} {args.duty}", +duty_v),
            (pre + seg, "DIR 1", -duty_v),
            (pre + 2 * seg, f"PWM {args.pwm_freq} 0", 0.0),
        ]
        fim = pre + 3 * seg
        eventos, pontos, k = [], [], 0
        buf = b""
        while True:
            agora = time.perf_counter() - t_run
            if k < len(plano) and agora >= plano[k][0]:
                t_cmd = time.perf_counter() - t_run
                esp.write((plano[k][1] + "\n").encode())
                eventos.append((t_cmd, plano[k][2]))
                k += 1
            if agora >= fim:
                break
            # Leitura em BLOCOS: readline() do pyserial no Windows le byte a byte e,
            # a 500 linhas por segundo (~57 kB/s), nao acompanha; o driver estoura e
            # amostras se perdem. Aqui le-se tudo o que ja chegou de uma vez.
            buf += pico.read(max(1, pico.in_waiting))
            t_bloco = time.perf_counter() - t_run
            while b"\n" in buf:
                linha, buf = buf.split(b"\n", 1)
                m = RE_T.match(linha.decode(errors="ignore").strip())
                if m:
                    t_pico = float(m.group(6)) * 1e-6 if m.group(6) else float("nan")
                    pontos.append((t_bloco, float(m.group(1)),
                                   float(m.group(2)), float(m.group(4)), t_pico))
        envia(pico, "STOP", 0.3)
        envia(esp, f"PWM {args.pwm_freq} 0", 0.2)
    return np.array(pontos), eventos


# --------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pico", required=True)
    ap.add_argument("--esp", required=True)
    ap.add_argument("--motor", choices=list(MOTORES), default=None)
    ap.add_argument("--custom", type=float, nargs=6, metavar=("Jm", "Bm", "Kb", "Kt", "Ra", "La"))
    ap.add_argument("--nome", default=None)
    ap.add_argument("--ts", type=int, default=None, help="Ts em us inteiros")
    ap.add_argument("--duty", type=int, default=180, help="0 a 254 (efetivo duty/256)")
    ap.add_argument("--pwm-freq", type=int, default=20000)
    ap.add_argument("--seg", type=float, default=None, help="duracao de cada trecho (s)")
    ap.add_argument("--telem", type=float, default=None, help="intervalo da telemetria (s)")
    ap.add_argument("--saida", default="capturas/outros_motores")
    args = ap.parse_args()

    if args.custom:
        p = dict(zip(("Jm", "Bm", "Kb", "Kt", "Ra", "La"), args.custom))
        p["ts"], p["descr"] = args.ts or 1000, "parametros informados pelo usuario"
        nome = args.nome or "custom"
    else:
        nome = args.motor or "base"
        p = dict(MOTORES[nome])
    ts_us = args.ts or p["ts"]

    a2, _ = matrizes(p)
    polos = np.linalg.eigvals(a2).real
    tau = sorted(1 / np.abs(polos))
    seg = args.seg or float(np.clip(6 * tau[-1], 0.6, 6.0))
    tel = args.telem or (0.001 if tau[-1] < 0.01 else (0.002 if tau[0] < 0.02 else 0.005))
    print(f"\nMotor '{nome}': {p['descr']}")
    print(f"  polos {np.round(polos, 2)} rad/s | tau minimo {tau[0] * 1e3:.3f} ms | tau mecanico {tau[-1] * 1e3:.1f} ms")
    print(f"  Ts = {ts_us} us (regra de 10 a 30 vezes: {tau[0] / 30 * 1e6:.0f} a {tau[0] / 10 * 1e6:.0f} us)")
    if ts_us < 24:
        print("  AVISO: Ts abaixo do minimo medido do hardware (24 us); o laco pode nao acompanhar.")
    print(f"  degraus: +{V_ALIM * args.duty / 256:.2f} V, depois -{V_ALIM * args.duty / 256:.2f} V, depois 0 V; {seg:.1f} s cada\n")

    pontos, eventos = adquire(args, p, ts_us, seg, 0.5, tel)
    if len(pontos) < 50:
        raise SystemExit("Telemetria insuficiente.")
    tpc, tmod, ia, om, tpico = pontos.T
    tpc_pc = tpc.copy()   # instantes de leitura no PC, so para diagnosticar o transporte
    if not np.isnan(tpico).any():
        # Base de tempo do proprio Pico: o instante em que o PC leu cada linha nao
        # conta. O deslocamento constante em relacao ao PC e o da chegada mais cedo.
        tp = tpico - tpico[0]
        tpc = tp + np.min(tpc - tp)
    r, (s_ia, s_om, lim) = analisa(p, tpc, tmod - tmod[0], ia, om, eventos)

    print(f"Amostras: {len(pontos)}  |  razao relogio modelo/PC: {r['razao_relogio']:.4f}  |  latencia ajustada: {r['delta_ms']:.1f} ms")
    if not np.isnan(tpico).any():
        # Relogio do proprio Pico: separa "o laco do Pico atrasou" de "o PC leu atrasado".
        tp = tpico - tpico[0]
        razao_pico = float(np.polyfit(tp, tmod - tmod[0], 1)[0])
        razao_pc_pico = float(np.polyfit(tpc_pc, tp, 1)[0])
        print(f"razao modelo/relogio do Pico: {razao_pico:.4f}  |  relogio do Pico/PC: {razao_pc_pico:.4f}")
        if razao_pico < 0.995:
            print("  -> o laco do PICO atrasou (o tempo do modelo ficou para tras do relogio do proprio Pico).")
        elif r["razao_relogio"] < 0.995:
            print("  -> o Pico acompanhou o proprio relogio; o atraso e do lado do PC/USB (leitura ou transporte).")
    dt_mod = np.diff(tmod)
    n_perdidas = int(np.sum(np.round(dt_mod / np.median(dt_mod)) - 1))   # amostras que nao chegaram
    if n_perdidas > 0:
        print(f"Amostras perdidas entre as recebidas: {n_perdidas} (maior lacuna de {dt_mod.max() * 1e3:.0f} ms)")
    laco_atrasou = (not np.isnan(tpico).any() and razao_pico < 0.995) or \
                   (np.isnan(tpico).any() and r["razao_relogio"] < 0.995)
    transporte_falhou = n_perdidas > 0.02 * len(pontos) or r["razao_relogio"] < 0.995
    if laco_atrasou:
        print("\n*** ATENCAO: o laco de tempo real do Pico NAO acompanhou. Os erros abaixo NAO medem a "
              "fidelidade do modelo: o desalinhamento no tempo os domina. Refaca com Ts maior (--ts).\n")
    elif transporte_falhou:
        print("\n*** ATENCAO: o Pico acompanhou, mas o PC/USB perdeu ou atrasou amostras. Os erros de "
              "transiente abaixo NAO sao confiaveis; os regimes continuam validos. REPITA a execucao.\n")
    print(f"omega: RMS {r['rms_om']:.4f} rad/s ({r['rms_om_pct']:.2f}% do maximo de {r['om_fs']:.2f}), erro maximo {r['max_om']:.4f} rad/s")
    print(f"Ia   : RMS {r['rms_ia']:.4f} A ({r['rms_ia_pct']:.2f}% do maximo de {r['ia_fs']:.2f}), erro maximo {r['max_ia']:.4f} A")
    print(f"Pico de Ia: dispositivo {r['pico_ia_disp']:.3f} A | exato {r['pico_ia_sim']:.3f} A")
    for nm, (d, s) in zip(("+V", "-V", "0 V"), r["regimes"]):
        ref = max(abs(s), 0.05 * r["om_fs"])
        print(f"Regime {nm:>4}: omega dispositivo {d:9.3f} | exato {s:9.3f} | dif {d - s:+.4f} rad/s ({100 * (d - s) / ref:+.2f}%)")

    os.makedirs(args.saida, exist_ok=True)
    base = os.path.join(args.saida, nome)
    np.savetxt(base + "_telemetria.csv", np.column_stack([tpc, tmod, ia, om, tpico]),
               delimiter=",", header="t_pc,t_modelo,Ia,omega,t_pico", comments="")
    # instantes em que cada degrau foi comandado e latencia ajustada, para refazer a analise depois
    np.savetxt(base + "_eventos.csv", np.array([[t, u, r["delta_ms"]] for t, u in eventos]),
               delimiter=",", header="t_comando_pc,tensao,latencia_ajustada_ms", comments="")
    novo = not os.path.exists(os.path.join(args.saida, "resumo.csv"))
    with open(os.path.join(args.saida, "resumo.csv"), "a", newline="") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(["motor", "ts_us", "duty", "pwm_hz", "latencia_ms", "rms_omega", "rms_omega_pct",
                        "max_omega", "rms_ia", "rms_ia_pct", "pico_ia_disp", "pico_ia_exato"])
        w.writerow([nome, ts_us, args.duty, args.pwm_freq, f"{r['delta_ms']:.2f}", f"{r['rms_om']:.5f}",
                    f"{r['rms_om_pct']:.3f}", f"{r['max_om']:.5f}", f"{r['rms_ia']:.5f}",
                    f"{r['rms_ia_pct']:.3f}", f"{r['pico_ia_disp']:.4f}", f"{r['pico_ia_sim']:.4f}"])

    tm = tmod - tmod[0]
    fig, ax = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
    ax[0].plot(tm, s_om, "b", lw=2.5, label="Solução exata do modelo")
    ax[0].plot(tm, om, "r", lw=1, label="Dispositivo de Interface HIL")
    ax[1].plot(tm, s_ia, "b", lw=2.5)
    ax[1].plot(tm, ia, "r", lw=1)
    for x in lim[1:]:
        ax[0].axvline(x, color="gray", ls=":", lw=1)
        ax[1].axvline(x, color="gray", ls=":", lw=1)
    ax[0].set_ylabel("ω (rad/s)")
    ax[1].set_ylabel("Ia (A)")
    ax[1].set_xlabel("Tempo (s)")
    ax[0].legend()
    ax[0].set_title(f"Motor '{nome}', Ts = {ts_us} µs, PWM {args.pwm_freq / 1000:g} kHz")
    for a_ in ax:
        a_.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(base + ".png", dpi=150)
    print(f"\nSalvo: {base}.png, {base}_telemetria.csv e {os.path.join(args.saida, 'resumo.csv')}")


if __name__ == "__main__":
    main()
