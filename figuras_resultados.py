"""Figuras do capitulo de Resultados, geradas a partir das capturas.

Uso (na pasta tcc):  python figuras_resultados.py
Saida: figuras/res_*.png e numeros_resultados.txt, com os numeros citados no texto,
para que o texto possa ser conferido contra os dados.
"""
import csv
import glob
import locale
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.linalg import expm  # noqa: E402

from captura_ondulacao import analisa as analisa_ond  # noqa: E402
from validar_outro_motor import MOTORES, V_ALIM, analisa  # noqa: E402

for nome_loc in ("Portuguese_Brazil.1252", "pt_BR.UTF-8"):
    try:
        locale.setlocale(locale.LC_NUMERIC, nome_loc)
        break
    except locale.Error:
        pass

OUT = "figuras"
W = 6.3
plt.rcParams.update({
    "font.size": 10, "axes.labelsize": 10, "xtick.labelsize": 9, "ytick.labelsize": 9, "legend.fontsize": 9,
    "axes.linewidth": 0.7, "lines.linewidth": 1.2, "legend.frameon": False,
    "axes.formatter.use_locale": True, "savefig.pad_inches": 0.05,
})
AZ, LA, CZ = "#1f4e79", "#c55a11", "#555555"
NUM = []


def nota(txt):
    print(txt)
    NUM.append(txt)


def salva(fig, nome):
    fig.savefig(os.path.join(OUT, nome + ".png"), dpi=200, bbox_inches="tight")
    fig.savefig(os.path.join(OUT, nome + ".pdf"), bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------- resposta ao degrau e modo em lote
def fig_resposta_degrau():
    Jm, Bm, Kb, Kt, Ra, La = 0.093, 0.008, 0.6, 0.7274, 0.6, 0.006
    V, TS, N = 12.0, 1e-3, 5000
    A = np.array([[-Ra / La, 0, -Kb / La], [0, 0, 1], [Kt / Jm, 0, -Bm / Jm]])
    B = np.array([[1 / La], [0], [0]])

    def recorrencia(dt, n):
        M = expm(np.block([[A, B], [np.zeros((1, 4))]]) * dt)
        ad, bd = M[:3, :3], M[:3, 3]
        x = np.zeros((n, 3))
        for k in range(n - 1):
            x[k + 1] = ad @ x[k] + bd * V
        return x

    disc = recorrencia(TS, N)                 # simulacao discreta, Ts = 1 ms
    cont = recorrencia(TS / 20, N * 20)       # modelo continuo em grade 20 vezes mais fina
    dev = np.loadtxt("dispositivo_hil_capturado.csv", delimiter=",", skiprows=1)[:N, 3:6]
    ref = np.loadtxt("referencia_dispositivo_hil.csv", delimiter=",", skiprows=1)[:N, 3:6]
    om_ss = V / (Kb + Ra * Bm / Kt)
    nota(f"[degrau] regime analitico: omega {om_ss:.4f} rad/s, Ia {Bm * om_ss / Kt:.4f} A | "
         f"simulacao em 5 s: omega {disc[-1, 2]:.4f}, Ia {disc[-1, 0]:.4f} | pico de Ia {disc[:, 0].max():.2f} A "
         f"em t = {1e3 * TS * disc[:, 0].argmax():.0f} ms")
    nota(f"[degrau] continuo x discreto nos instantes de amostragem: max |dif| = "
         f"{np.abs(cont[::20] - disc).max(axis=0)} (Ia, theta, omega)")
    nota(f"[degrau] arquivo de referencia x recorrencia recalculada: max |dif| = {np.abs(ref - disc).max(axis=0)}")
    for i, nome in enumerate(("Ia", "theta", "omega")):
        e = dev[:, i] - ref[:, i]
        nota(f"[lote] {nome}: Emax {np.abs(e).max():.3e} RMSE {np.sqrt(np.mean(e ** 2)):.3e} "
             f"E% {100 * np.abs(e).max() / (ref[:, i].max() - ref[:, i].min()):.4f}%")
    nota(f"[lote] omega final: dispositivo {dev[-1, 2]:.4f} | simulacao {ref[-1, 2]:.4f}")

    t = np.arange(N) * TS
    tc = np.arange(N * 20) * TS / 20
    fig, ax = plt.subplots(3, 1, figsize=(W, 6.2), sharex=True, gridspec_kw={"hspace": 0.12})
    rotulos = (r"$I_a$ (A)", r"$\theta$ (rad)", r"$\omega$ (rad/s)")
    for i in range(3):
        ax[i].plot(tc, cont[:, i], color="k", lw=3.2, alpha=0.25, label="Modelo contínuo")
        ax[i].plot(t, disc[:, i], color=LA, lw=1.3, label=r"Simulação discreta ($T_s$ = 1 ms)")
        ax[i].plot(t[::25], dev[::25, i], "o", ms=3.2, color=AZ, mfc="none", mew=0.9,
                   label="Dispositivo (1 a cada 25 passos)")
        ax[i].set_ylabel(rotulos[i])
        ax[i].grid(alpha=0.3, lw=0.5)
    ax[0].legend(loc="upper right")
    ax[2].set_xlabel("Tempo (s)")
    ax[2].set_xlim(0, 1.5)
    ax[1].set_ylim(0, 30)
    salva(fig, "res_resposta_degrau")


# ---------------------------------------------------------------- tempo real
def _hist(pasta, ts_us=30):
    h = np.loadtxt(f"{pasta}/hist_{ts_us}us.csv", delimiter=",", skiprows=1)
    largura = 32 / 125.0   # faixas de 32 ciclos a 125 MHz
    return h[:, 2] + largura / 2, h[:, 3], largura


PIOR_CASO = "capturas/motor_p205/pior_caso"   # motor de Bitria e Palacin desde 14/11/2026


def fig_tempo_execucao():
    """Histograma do tempo de execucao de cada passo no firmware final (motor de Bitria e Palacin
    girando a ~428 rad/s, PWM de 20 kHz, telemetria a cada 2 ms, Ts = 30 us, 20 s), com os quatro
    tipos de passo indicados nos quatro maiores picos."""
    from scipy.signal import find_peaks
    fig, ax = plt.subplots(figsize=(W, 3.0))
    x, n, w = _hist(f"{PIOR_CASO}/gira")
    ax.bar(x, n, width=w, color=AZ, alpha=0.85, linewidth=0)
    with open(f"{PIOR_CASO}/gira/resumo.csv") as fh:
        pior = float([r for r in csv.DictReader(fh) if r["ts_us"] == "30"][0]["exec_max_us"])
    nota(f"[tempo de execucao] versao final: {int(n.sum())} passos, max {pior:.2f} us, "
         f"acima de 30 us {int(n[x - w / 2 >= 30].sum())}")
    # Os quatro tipos de passo formam grupos separados por faixas vazias do histograma; em ordem
    # de tempo: comuns, com telemetria, com atualizacao do encoder e com as duas coisas.
    ocupadas = np.where(n >= 50)[0]
    grupos, atual = [], [ocupadas[0]]
    for i in ocupadas[1:]:
        if x[i] - x[atual[-1]] > 0.5:
            grupos.append(atual)
            atual = [i]
        else:
            atual.append(i)
    grupos.append(atual)
    rotulos = ("comum", "com telemetria", "com atualização\ndo encoder", "encoder e\ntelemetria")
    for g, rot in zip(grupos, rotulos):
        g = np.array(g)
        media = np.sum(x[g] * n[g]) / np.sum(n[g])
        topo = g[np.argmax(n[g])]
        nota(f"[tempo de execucao] grupo '{rot.replace(chr(10), ' ')}': media {media:.2f} us, {int(n[g].sum())} passos")
        ax.annotate(rot, (x[topo], n[topo]), textcoords="offset points", xytext=(0, 6), ha="center",
                    va="bottom", fontsize=8.5)
    ax.axvline(30, color="k", lw=0.9, ls="--")
    ax.text(29.8, 3e6, r"$T_s$ = 30 $\mu$s", fontsize=9, va="center", ha="right")
    ax.axvline(pior, color=LA, lw=0.9, ls=":")
    ax.text(pior + 0.2, 3e6, f"maior tempo\n{pior:.1f} ".replace(".", ",") + r"$\mu$s",
            fontsize=8.5, va="center", ha="left", color=LA)
    ax.set_yscale("log")
    ax.set_ylim(0.5, 2e7)
    ax.set_xlim(17, 31)
    ax.set_xlabel(r"Tempo de execução do passo ($\mu$s)")
    ax.set_ylabel("Número de passos")
    ax.grid(alpha=0.3, lw=0.5, which="major")
    salva(fig, "res_tempo_execucao")


def numeros_tempo_real():
    for arq in ("diag_parado_tel2", "diag_gira_tel2", "enc200_parado_tel2", "enc200_gira_tel2", "ram2_gira",
                "../firmware_usb1/limite_ts/usb1_gira", "../firmware_usb1/limite_ts/usb1_parado"):
        with open(f"capturas/limite_ts/{arq}.csv") as fh:
            for r in csv.DictReader(fh):
                custo = f"{float(r['us_por_iteracao']):.1f} us/passo" if r["us_por_iteracao"] else ""
                nota(f"[tempo real] {arq}: Ts {r['ts_us']} us razao {float(r['razao_modelo_pico']):.4f} "
                     f"|omega| {float(r['omega_abs_medio']):.0f} rad/s {r['situacao']} {custo}")
    for arq in sorted(glob.glob("capturas/firmware_usb1/ondulacao/rajada_30us_*Hz.csv")) + \
            sorted(glob.glob("capturas/firmware_ciclo3/ondulacao/rajada_30us_*Hz.csv")):
        d = np.loadtxt(arq, delimiter=",", skiprows=1)
        at = d[:, 4]   # em us; no firmware final vem de ciclos (8 ns), nos anteriores e inteiro
        reg = at[1000:]
        nota(f"[atraso] {arq}: {len(at)} passos | maximo {at.max():.2f} us | "
             f"apos 1000 passos: maximo {reg.max():.2f} us, com 1 us ou mais {int(np.sum(reg >= 1))}")
    for arq in sorted(glob.glob("capturas/motor_p205/ondulacao/rajada_30us_*Hz.csv")):
        d = np.loadtxt(arq, delimiter=",", skiprows=1)
        nota(f"[atraso] {arq}: {len(d)} passos | maximo {d[:, 4].max():.2f} us | apos 1000 passos {d[1000:, 4].max():.2f} us")
    # pior caso: WCET1 (antes das otimizacoes, motor de catalogo antigo) e o firmware final com o
    # motor de Bitria e Palacin
    for pasta in ("capturas/pior_caso/wcet1_gira", "capturas/pior_caso/wcet1_parado",
                  f"{PIOR_CASO}/gira", f"{PIOR_CASO}/parado"):
        with open(f"{pasta}/resumo.csv") as fh:
            for r in csv.DictReader(fh):
                nota(f"[pior caso] {pasta.split('/')[-1]} Ts {r['ts_us']} us: rho {float(r['rho']):.4f} | passos {r['passos']} | "
                     f"exec media {float(r['exec_media_us']):.2f} p99,99 {float(r['exec_p9999_us']):.2f} "
                     f"max {float(r['exec_max_us']):.2f} us | acima de Ts {r['estouros']} | "
                     f"captura: max {float(r['captura_exec_max_us']):.2f} us, acima de Ts {r['captura_estouros']}")


# -------------------------------------------------------------- tensao media
def fig_tensao_media():
    linhas = []
    for f in ("matriz_chaveamento", "matriz_altas", "matriz_baixas"):
        with open(f"capturas/firmware_ciclo3/{f}.csv") as fh:
            linhas += [r for r in csv.DictReader(fh) if r["valido"] == "True"]
    fig, ax = plt.subplots(figsize=(W, 3.4))
    for modo, cor, mk, rot in (("chaveado", LA, "x", "Leitura do nível (modo chaveado)"),
                               ("fracao", AZ, "o", "Fração do passo")):
        x = np.array([float(r["freq"]) for r in linhas if r["modo"] == modo])
        y = np.array([abs(float(r["erro_pct"])) for r in linhas if r["modo"] == modo])
        ax.scatter(x, np.maximum(y, 1e-3), s=22, marker=mk, color=cor, linewidths=1.0,
                   facecolors="none" if mk == "o" else cor, label=rot, alpha=0.85)
        nota(f"[tensao media] {modo}: n={len(y)} | erro min {y.min():.3f}% max {y.max():.2f}% media {y.mean():.2f}%")
        for lo, hi in ((90, 300), (400, 6000), (9000, 60000)):
            m = (x >= lo) & (x <= hi)
            if m.any():
                nota(f"       {modo} {lo}-{hi} Hz: n={m.sum()} max {y[m].max():.2f}% media {y[m].mean():.3f}%")
    nota("[tensao media] duties %s | Ts %s | freqs %s" % (
        sorted({int(r["duty"]) for r in linhas}), sorted({int(r["ts"]) for r in linhas}),
        sorted({int(float(r["freq"])) for r in linhas})))
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Frequência do PWM (Hz)")
    ax.set_ylabel("Erro da velocidade em regime (%)")
    ax.set_ylim(8e-4, 200)
    ax.set_yticks([1e-3, 1e-2, 1e-1, 1, 10, 100])
    ax.set_yticklabels(["0,001", "0,01", "0,1", "1", "10", "100"])
    ax.set_xticks([100, 1000, 10000, 50000])
    ax.set_xticklabels(["100", "1 k", "10 k", "50 k"])
    ax.grid(alpha=0.3, lw=0.5, which="both")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    salva(fig, "res_tensao_media")
    with open("capturas/firmware_ciclo3/matriz_extremos.csv") as fh:
        ex = list(csv.DictReader(fh))
    nota("[extremos] erro absoluto maximo %.4f rad/s nos duties %s" % (
        max(abs(float(r["erro"])) for r in ex), sorted({int(r["duty"]) for r in ex})))


# ----------------------------------------------------------------- ondulacao
def ref_amostrada(p, ts, dd, freq, duty256=180):
    """Referencia amostrada: a mesma recorrencia do dispositivo (ZOH em Ts), alimentada pela fracao exata
    de cada passo de um PWM ideal, com a fase e a frequencia (diferenca de alguns ppm entre os osciladores)
    que melhor explicam a tensao gravada. Devolve a corrente nos passos dd[1000:], o desvio RMS de tensao
    e a diferenca de frequencia (ppm)."""
    from captura_ondulacao import disc
    from validar_outro_motor import matrizes
    ad, bd = disc(*matrizes(p), ts)
    k_all = np.arange(len(dd))
    ea = dd[1000:, 3]

    def fracao(k, T, ph):
        on = duty256 / 256.0 * T
        H = lambda t: np.floor(t / T) * on + np.minimum(t - np.floor(t / T) * T, on)  # noqa: E731
        return (H((k + 1) * ts + ph) - H(k * ts + ph)) / ts

    T = 1.0 / freq
    melhor = (np.inf, 0.0, 1.0)
    for esc in np.linspace(1 - 40e-6, 1 + 40e-6, 41):
        for ph in np.linspace(0, T, 400, endpoint=False):
            v = np.sqrt(np.mean((ea - V_ALIM * fracao(k_all[1000:], T * esc, ph)) ** 2))
            if v < melhor[0]:
                melhor = (v, ph, esc)
    for ph in np.linspace(melhor[1] - T / 400, melhor[1] + T / 400, 81):
        v = np.sqrt(np.mean((ea - V_ALIM * fracao(k_all[1000:], T * melhor[2], ph)) ** 2))
        if v < melhor[0]:
            melhor = (v, ph, melhor[2])
    v_err, ph, esc = melhor
    u = V_ALIM * fracao(k_all, T * esc, ph)
    x = np.array([dd[0, 1], dd[0, 2]])
    for _ in range(40):                      # regime periodico
        for kk in range(1000):
            x = ad @ x + bd * u[kk]
    ref = np.empty(len(dd))
    for kk in range(len(dd)):
        x = ad @ x + bd * u[kk]
        ref[kk] = x[0]
    return ref[1000:], np.abs(ea - u[1000:]), v_err, 1e6 * (esc - 1)


ONDULACAO = "motor_p205/ondulacao"   # motor de Bitria e Palacin desde 14/11/2026


def fig_ondulacao():
    p = dict(MOTORES["p205"])
    fig, ax = plt.subplots(2, 1, figsize=(W, 5.6), gridspec_kw={"height_ratios": [1.15, 1], "hspace": 0.5})
    f0, ts = 2000, 30e-6
    d = np.loadtxt(f"capturas/{ONDULACAO}/rajada_30us_{f0}Hz.csv", delimiter=",", skiprows=1)
    ia, om, ea = d[1000:, 1], d[1000:, 2], d[1000:, 3]
    r, ideal, _ = analisa_ond(p, ts, d[999, 1], d[999, 2], ia, om, ea, f0, 180)
    T = 1.0 / f0
    n = int(3 * T / ts) + 2
    tt = np.arange(n) * ts
    tf = np.linspace(0, tt[-1], 1200)
    ref = np.interp(np.mod(tf + r["fase"], T), np.linspace(0, T, 256, endpoint=False), ideal, period=T)
    ax[0].plot(tf * 1e3, ref + (ia.mean() - ideal.mean()), color="k", lw=1.0, ls="--", label="PWM ideal (solução exata)")
    ax[0].plot(tt * 1e3, ia[:n], ".", ms=4.5, color=AZ, label="Dispositivo (todos os passos)")
    ax[0].set_xlabel("Tempo (ms)")
    ax[0].set_ylabel("Corrente de armadura (A)")
    ax[0].grid(alpha=0.3, lw=0.5)
    faixa = ia[:n].max() - ia[:n].min()
    ax[0].set_ylim(ia[:n].min() - 0.25 * faixa, ia[:n].max() + 0.75 * faixa)
    ax[0].legend(loc="upper center", ncol=2)
    ax[0].set_title(r"(a) PWM de 2 kHz, $T_s$ = 30 $\mu$s (16,7 passos por período)", fontsize=10, pad=5)
    pastas = ((ONDULACAO, "s", "Firmware final (laco em ciclos)", AZ),)
    for pasta, mk, rot, cor in pastas:
        ms, rs, rr = [], [], []
        for f in (1000, 2000, 5000, 10000, 20000):
            arq = f"capturas/{pasta}/rajada_30us_{f}Hz.csv"
            if not os.path.exists(arq):
                continue
            dd = np.loadtxt(arq, delimiter=",", skiprows=1)
            if len(dd) < 2000:
                continue
            i2, o2, e2 = dd[1000:, 1], dd[1000:, 2], dd[1000:, 3]
            if abs(e2.mean() / (V_ALIM * 180 / 256) - 1) > 0.02:
                nota(f"[ondulacao] {pasta} {f} Hz DESCARTADA: tensao media {e2.mean():.2f} V")
                continue
            r2, id2, _ = analisa_ond(p, ts, dd[999, 1], dd[999, 2], i2, o2, e2, f, 180)
            rpp = (i2.max() - i2.min()) / (id2.max() - id2.min())
            ms.append(1.0 / f / ts)
            rs.append(rpp)
            nota(f"[ondulacao] {pasta} {f} Hz T/Ts={1.0 / f / ts:.1f}: razao pp {rpp:.3f} | pp disp {i2.max() - i2.min():.2f} A "
                 f"ideal {id2.max() - id2.min():.2f} A | Ia media {i2.mean():.3f} A | passo float32 x double {r2['passo_ia']:.1e} A | "
                 f"V media/esperada {e2.mean() / (V_ALIM * 180 / 256):.4f} | Ia max {np.abs(i2).max():.1f} A")
            pass
            ref_s, err_v, v_err, ppm = ref_amostrada(p, ts, dd, f)
            lo, hi = np.percentile(i2, [0.5, 99.5])
            lo_s, hi_s = np.percentile(ref_s, [0.5, 99.5])
            rr.append((hi - lo) / (hi_s - lo_s))
            dif = i2 - ref_s
            at = dd[1000:, 4]
            nota(f"[ondulacao amostrada] {f} Hz T/Ts={1.0 / f / ts:.1f}: razao pp (max-min) {(i2.max() - i2.min()) / (ref_s.max() - ref_s.min()):.3f} "
                 f"| razao faixa de 99% {rr[-1]:.3f} | Ia RMS da dif {np.sqrt(np.mean(dif ** 2)):.3f} A, max {np.abs(dif).max():.2f} A "
                 f"| tensao: RMS {v_err:.3f} V, max {err_v.max():.2f} V, passos com erro > 1 V: {int(np.sum(err_v > 1))} "
                 f"(atrasados 1 us ou mais entre eles: {int(np.sum((err_v > 1) & (at >= 1)))}) | osciladores {ppm:+.0f} ppm")
        # No grafico entra so o firmware final; as execucoes anteriores ficam no arquivo de
        # numeros (o firmware delas pulava um passo do modelo ao receber um comando).
        if ms and pasta == ONDULACAO:
            ax[1].plot(ms, rs, mk + "-", ms=6, lw=1.0, color=cor, mfc="none",
                       label="Pico a pico, em relação ao PWM ideal contínuo")
            ax[1].plot(ms, rr, "o:", ms=5, lw=1.0, color=LA,
                       label="Faixa de 99% das amostras, em relação à referência amostrada")
            for xm, yr in zip(ms, rs):
                ax[1].annotate(f"{yr:.2f}".replace(".", ","), (xm, yr), textcoords="offset points",
                               xytext=(0, -14), ha="center", fontsize=8.5)
            for xm, yr in zip(ms, rr):
                ax[1].annotate(f"{yr:.2f}".replace(".", ","), (xm, yr), textcoords="offset points",
                               xytext=(0, 8), ha="center", fontsize=8.5, color=LA)
    ax[1].axhline(1.0, color="k", lw=0.7, ls="--")
    ax[1].legend(loc="upper right", fontsize=8.5)
    ax[1].set_xscale("log")
    ax[1].set_xticks([1.7, 3.3, 6.7, 16.7, 33.3])
    ax[1].set_xticklabels(["1,7", "3,3", "6,7", "16,7", "33,3"])
    ax[1].minorticks_off()
    ax[1].set_xlabel(r"Passos do modelo por período do PWM ($T_{pwm}/T_s$)")
    ax[1].set_ylabel("Razão entre as ondulações")
    ax[1].set_ylim(0.7, 1.35)
    ax[1].set_yticks([0.7, 0.8, 0.9, 1.0, 1.1, 1.2])
    ax[1].grid(alpha=0.3, lw=0.5)
    ax[1].set_title("(b) Ondulação do dispositivo em relação às referências", fontsize=10, pad=5)
    salva(fig, "res_ondulacao")


# ----------------------------------------------------------------- tres motores
def fig_tres_motores():
    """Degraus de tensao nos motores de Rahman e Yahya (firmware final, 23/10/2026) e de Bitria e
    Palacin (14/11/2026). Desde 14/11/2026 os motores sao identificados pelo artigo de origem."""
    base = "capturas/firmware_ciclo3/outros_motores"
    p205 = "capturas/motor_p205/outros_motores"
    casos = (("base", f"{base}/base", "Rahman e Yahya (2021)"),
             ("p205", f"{p205}/exec1/p205", "Bitriá e Palacín (2022)"))
    fig, ax = plt.subplots(2, 2, figsize=(W, 4.2), sharex="col", gridspec_kw={"hspace": 0.1, "wspace": 0.3})
    for j, (chave, pref, titulo) in enumerate(casos):
        p = dict(MOTORES[chave])
        d = np.loadtxt(pref + "_telemetria.csv", delimiter=",", skiprows=1)
        ev = np.loadtxt(pref + "_eventos.csv", delimiter=",", skiprows=1)
        tpc, tmod, ia, om, _ = d.T
        r, (s_ia, s_om, lim) = analisa(p, tpc, tmod - tmod[0], ia, om, [(e[0], e[1]) for e in ev])
        reg = [100 * (a - b) / max(abs(b), 0.05 * r["om_fs"]) for a, b in r["regimes"]]
        nota(f"[motores] {titulo} ({chave}) Ts {p['ts']} us: n={len(d)} razao {r['razao_relogio']:.4f} | omega RMS {r['rms_om_pct']:.2f}% "
             f"max {r['max_om']:.3f} rad/s | Ia RMS {r['rms_ia_pct']:.2f}% max {r['max_ia']:.2f} A | "
             f"pico Ia {r['pico_ia_disp']:.3f} x {r['pico_ia_sim']:.3f} A | regimes (+V, -V, 0) "
             + ", ".join(f"{x:+.2f}%" for x in reg) + f" | latencia {r['delta_ms']:.1f} ms")
        t = tmod - tmod[0]
        ax[0, j].plot(t, s_om, color="k", lw=2.6, alpha=0.3, label="Solução exata do modelo")
        ax[0, j].plot(t, om, color=AZ, lw=1.0, label="Dispositivo de Interface HIL")
        ax[1, j].plot(t, s_ia, color="k", lw=2.6, alpha=0.3)
        ax[1, j].plot(t, ia, color=AZ, lw=1.0)
        ax[0, j].set_title(f"{titulo} ($T_s$ = {p['ts'] // 1000} ms)" if p["ts"] >= 1000
                           else rf"{titulo} ($T_s$ = {p['ts']} $\mu$s)", fontsize=10, pad=4)
        ax[1, j].set_xlabel("Tempo (s)")
        for i in (0, 1):
            ax[i, j].grid(alpha=0.3, lw=0.5)
    for pasta in ("exec1", "exec2", "exec3"):
        with open(f"{p205}/{pasta}/resumo.csv") as fh:
            for r_ in csv.DictReader(fh):
                nota(f"[motores] Bitria, {pasta} (saida original): omega RMS {r_['rms_omega_pct']}% Ia RMS {r_['rms_ia_pct']}% "
                     f"max omega {float(r_['max_omega']):.2f} rad/s pico Ia {r_['pico_ia_disp']} x {r_['pico_ia_exato']} A")
    ax[0, 0].set_ylabel("Velocidade (rad/s)")
    ax[1, 0].set_ylabel("Corrente de armadura (A)")
    ax[0, 0].legend(loc="lower center", bbox_to_anchor=(1.15, 1.16), ncol=2)
    salva(fig, "res_tres_motores")


# -------------------------------------------------------------- malha fechada
def _simula_pi(ref, ad, bd, tc, passos, kp, ki, n_pwm):
    """Simula o PI da ESP32 (encoder de 1600 contagens por volta, filtro 0,4/0,6) com o motor
    discretizado; n_pwm e o numero de niveis do PWM (256 ou 1024)."""
    cont = 1600.0
    lim = n_pwm - 1
    x = np.zeros((3, 1))
    integ = om = 0.0
    c_ant = 0
    om_s, u_s = [], []
    for rf in ref:
        c = int(np.floor(x[1, 0] * cont / (2 * np.pi)))
        om = 0.4 * om + 0.6 * (c - c_ant) * (2 * np.pi / cont) / tc
        c_ant = c
        e = rf - om
        integ = float(np.clip(integ + ki * e * tc, -lim, lim))
        u = float(np.clip(kp * e + integ, -lim, lim))
        duty = min(int(abs(u) + 0.5), lim)
        v = np.sign(u) * (V_ALIM if (n_pwm == 256 and duty >= 255) else duty / n_pwm * V_ALIM)
        for _ in range(passos):
            x = ad @ x + bd * v
        om_s.append(om)
        u_s.append(u)
    return np.array(om_s), np.array(u_s)


def _matrizes3(p, dt):
    A = np.array([[-p["Ra"] / p["La"], 0, -p["Kb"] / p["La"]], [0, 0, 1], [p["Kt"] / p["Jm"], 0, -p["Bm"] / p["Jm"]]])
    B = np.array([[1 / p["La"]], [0], [0]])
    M = expm(np.block([[A, B], [np.zeros((1, 4))]]) * dt)
    return M[:3, :3], M[:3, 3:]


def fig_malha_fechada():
    mf = "capturas/firmware_ciclo3/malha_fechada"
    casos = (
        # arquivo, rotulo, motor, Tc, passos por Tc, Kp, Ki, niveis do PWM, inicio da estatistica
        (f"{mf}/final_20khz_media_pi.csv", "A, 20 kHz, modo media, Ts 1 ms", "base", 20e-3, 20, 20.0, 180.0, 256, 1.0),
        (f"{mf}/final_20khz_fracao_pi.csv", "A, 20 kHz, fracao, Ts 1 ms", "base", 20e-3, 20, 20.0, 180.0, 256, 1.0),
        (f"{mf}/final_1khz_fracao_pi.csv", "A, 1 kHz, fracao, Ts 50 us", "base", 20e-3, 20, 20.0, 180.0, 256, 1.0),
        # A malha fechada com o motor de catalogo antigo saiu em 14/11/2026; a do motor de Bitria e
        # Palacin e a do proprio artigo (analisa_bitria.py).
    )
    guarda = {}
    for arq, rot, motor, tc, passos, kp, ki, n_pwm, t_ini in casos:
        with open(arq) as fh:
            L = list(csv.DictReader(fh))
        t = np.array([float(l["t_esp_ms"]) * 1e-3 for l in L])
        ref = np.array([float(l["ref"]) for l in L])
        om_r = np.array([float(l["omega"]) for l in L])
        u_r = np.array([float(l["u"]) for l in L])
        ad, bd = _matrizes3(MOTORES[motor], tc / passos)
        om_s, u_s = _simula_pi(ref, ad, bd, tc, passos, kp, ki, n_pwm)
        m = t > t_ini
        nota(f"[malha fechada] {rot}: omega RMS {np.sqrt(np.mean((om_r - om_s)[m] ** 2)):.3f} max {np.abs(om_r - om_s)[m].max():.3f} rad/s | "
             f"comando RMS {np.sqrt(np.mean((u_r - u_s)[m] ** 2)):.2f} max {np.abs(u_r - u_s)[m].max():.1f} de {n_pwm - 1} | "
             f"referencias {sorted(set(ref.tolist()))}")
        bordas = [i for i in range(1, len(ref)) if ref[i] != ref[i - 1]] + [len(ref)]
        sob = []
        for a, b in zip(bordas[:-1], bordas[1:]):
            amp = ref[a] - ref[a - 1]
            for serie in (om_r, om_s):
                sob.append(100 * np.max((serie[a:b] - ref[a]) * np.sign(amp)) / abs(amp))
        nota("       sobressinal por degrau (dispositivo x simulacao): " +
             " | ".join(f"{sob[i]:.1f}% x {sob[i + 1]:.1f}%" for i in range(0, len(sob), 2)) +
             f" | maior diferenca {max(abs(sob[i] - sob[i + 1]) for i in range(0, len(sob), 2)):.1f} ponto")
        guarda[rot[0] + ("1" if "1 kHz" in rot else "")] = (t, ref, om_r, om_s, u_r, u_s)
    fig, ax = plt.subplots(2, 1, figsize=(W, 4.4), sharex="col", gridspec_kw={"hspace": 0.1})
    t, ref, om_r, om_s, u_r, u_s = guarda["A1"]
    ax[0].plot(t, ref, color=CZ, lw=0.9, ls="--", label="Referência")
    ax[0].plot(t, om_s, color="k", lw=2.6, alpha=0.3, label="Simulação")
    ax[0].plot(t, om_r, color=AZ, lw=1.0, label="Dispositivo de Interface HIL")
    ax[1].plot(t, u_s, color="k", lw=2.6, alpha=0.3)
    ax[1].plot(t, u_r, color=AZ, lw=1.0)
    ax[0].set_title(r"Motor de Rahman e Yahya (2021), PWM de 1 kHz, $T_s$ = 50 $\mu$s", fontsize=10, pad=4)
    ax[1].set_xlabel("Tempo (s)")
    ax[1].set_ylabel("Comando do controlador\n(contagens, até ±255)")
    for i in (0, 1):
        ax[i].grid(alpha=0.3, lw=0.5)
    ax[0].set_ylabel("Velocidade (rad/s)")
    ax[0].legend(loc="lower left", bbox_to_anchor=(0.0, 1.14), ncol=3)
    salva(fig, "res_malha_fechada")


# ------------------------------------------------- encoder no analisador logico
def fig_encoder_analisador():
    """Monta a figura com duas telas do analisador logico (prints feitos em 11 e 14/09/2026)."""
    from PIL import Image

    pasta = "prints_analisador_logico"
    a = Image.open(f"{pasta}/2026-09-14_quadratura_alto_397us_periodo_794us_1259Hz.png").convert("RGB")
    b = Image.open(f"{pasta}/2026-09-11_defasagem_entre_canais_375,687us.png").convert("RGB")
    a = a.crop((0, 18, a.width, 262))          # so a regua de tempo e os dois canais do encoder
    b = b.crop((0, 0, b.width, 262))
    nota(f"[analisador] (a) meio periodo 397 us, periodo 794 us -> {1e6 / 794:.1f} Hz, duty {100 * 397 / 794:.1f}% "
         f"(esperado no regime do motor A: {400 * 19.7824 / (2 * np.pi):.1f} Hz)")
    nota(f"[analisador] (b) defasagem 375,687 us; periodo 1,50025 ms -> {1e3 / 1.50025:.2f} Hz "
         f"(esperado a 100 RPM: {400 * 100 / 60:.2f} Hz), fase {360 * 375.687 / 1500.25:.1f} graus")
    fig, ax = plt.subplots(2, 1, figsize=(W, 4.3), gridspec_kw={"height_ratios": [a.height / a.width, b.height / b.width],
                                                               "hspace": 0.28})
    rot = dict(color="white", fontsize=9, fontweight="bold", ha="left", va="center",
               bbox=dict(boxstyle="round,pad=0.25", fc="#1f4e79", ec="none"))
    ax[0].imshow(a)
    ax[0].text(12, 108, "Canal A", **rot)
    ax[0].text(12, 222, "Canal B", **rot)
    ax[0].set_title(r"(a) Motor de Rahman e Yahya em regime sob 12 V: período de 794 $\mu$s (1259 Hz)", fontsize=10, pad=5)
    ax[1].imshow(b)
    ax[1].text(52, 100, "Canal A", **rot)
    ax[1].text(12, 160, "Canal B", **rot)
    ax[1].set_title(r"(b) Defasagem entre os canais a 100 RPM: 375,7 $\mu$s (um quarto do período)", fontsize=10, pad=5)
    for x in ax:
        x.set_xticks([])
        x.set_yticks([])
        for s in x.spines.values():
            s.set_color("#555555")
    salva(fig, "res_encoder_analisador")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fig_encoder_analisador()
    fig_resposta_degrau()
    numeros_tempo_real()
    fig_tempo_execucao()
    fig_tensao_media()
    fig_ondulacao()
    fig_tres_motores()
    fig_malha_fechada()
    with open("numeros_resultados.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(NUM) + "\n")
    print("ok")
