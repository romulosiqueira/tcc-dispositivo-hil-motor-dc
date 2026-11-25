"""Gera as figuras novas da Metodologia: bancada, modo fracao e laco de tempo real.
Saida: figuras/bancada_ensaios.png, figuras/fracao_contadores.png, figuras/laco_tempo_real.png
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

COR_ESP = "#dbe9f6"
COR_PICO = "#fde9c9"
COR_PC = "#e6e6e6"
COR_BORDA = "#333333"


def caixa(ax, x, y, w, h, texto, cor, fs=10, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=cor, ec=COR_BORDA, lw=1.2))
    ax.text(x + w / 2, y + h / 2, texto, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.3)


def seta(ax, p0, p1, texto=None, off=(0, 0.12), fs=9, cor="#222222", dupla=False):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="<->" if dupla else "-|>", mutation_scale=14,
                                 lw=1.5, color=cor, shrinkA=2, shrinkB=2))
    if texto:
        ax.text((p0[0] + p1[0]) / 2 + off[0], (p0[1] + p1[1]) / 2 + off[1], texto, ha="center",
                va="center", fontsize=fs, color=cor)


def bancada():
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.4)
    ax.axis("off")
    caixa(ax, 3.2, 4.3, 3.6, 0.85, "Computador\n(Python)", COR_PC, 10.5, True)
    caixa(ax, 0.2, 0.6, 3.5, 2.8, "", COR_ESP)
    ax.text(1.95, 3.15, "Controlador externo\n(ESP32-WROVER-E)", ha="center", va="center", fontsize=10.5, fontweight="bold")
    ax.text(1.95, 1.85, "Gera o PWM e o sentido\nDecodifica o encoder (x4)\nExecuta o controlador PI", ha="center",
            va="center", fontsize=9.5, linespacing=1.5)
    caixa(ax, 6.3, 0.6, 3.5, 2.8, "", COR_PICO)
    ax.text(8.05, 3.15, "Dispositivo de Interface HIL\n(Raspberry Pi Pico, RP2040)", ha="center", va="center", fontsize=10.5, fontweight="bold")
    ax.text(8.05, 1.85, "Lê o PWM e o sentido\nExecuta o modelo do motor\nGera o encoder em quadratura", ha="center",
            va="center", fontsize=9.5, linespacing=1.5)
    seta(ax, (3.75, 2.75), (6.25, 2.75), "PWM (3,3 V)")
    seta(ax, (3.75, 2.35), (6.25, 2.35), "Sentido (DIR)")
    seta(ax, (6.25, 1.55), (3.75, 1.55), "Encoder A e B\n(estágio de dreno aberto)", off=(0, -0.3))
    ax.text(5.0, 0.35, "Terra comum", ha="center", fontsize=9, style="italic")
    seta(ax, (1.95, 3.45), (4.0, 4.3), "Serial (USB)", off=(-0.75, 0.1), dupla=True)
    seta(ax, (8.05, 3.45), (6.0, 4.3), "Serial (USB)", off=(0.75, 0.1), dupla=True)
    ax.text(5.0, 3.85, "comandos, telemetria e captura em memória", ha="center", fontsize=8.5, color="#555555", style="italic")
    fig.tight_layout()
    fig.savefig("figuras/bancada_ensaios.png", dpi=200)
    fig.savefig("figuras/bancada_ensaios.pdf")
    plt.close(fig)


def fracao():
    fig, ax = plt.subplots(3, 1, figsize=(10, 6.4), sharex=True, gridspec_kw={"height_ratios": [1, 1.2, 1.2]})
    Ts = 1.0
    Tp = 3.4
    duty = 0.62
    t = np.linspace(0, 10.2, 4000)
    pwm = ((t % Tp) < duty * Tp).astype(float)
    ax[0].step(t, pwm, where="post", color="#1f4e79", lw=2)
    ax[0].set_ylabel("PWM de\nentrada")
    ax[0].set_yticks([0, 1])
    ax[0].set_yticklabels(["baixo", "alto"])
    ax[0].set_ylim(-0.25, 1.35)
    dt = t[1] - t[0]
    alto = np.cumsum(pwm) * dt
    ax[1].plot(t, alto, color="#c55a11", lw=2)
    ax[1].set_ylabel("Contador que\nconta só com o\npino em alto")
    ax[2].plot(t, t, color="#548235", lw=2)
    ax[2].set_ylabel("Contador de\nreferência\n(sempre conta)")
    for a in ax:
        for k in range(0, 11):
            a.axvline(k * Ts, color="#999999", lw=0.8, ls="--")
        a.grid(False)
        a.spines[["top", "right"]].set_visible(False)
    k = 3
    a_k, a_k1 = alto[np.searchsorted(t, k * Ts)], alto[np.searchsorted(t, (k + 1) * Ts)]
    # guias horizontais e marcas dos incrementos no passo k
    ax[1].hlines([a_k, a_k1], k * Ts, (k + 1) * Ts + 0.5, colors="#c55a11", lw=0.9, ls=":")
    ax[1].annotate("", xy=((k + 1) * Ts + 0.4, a_k1), xytext=((k + 1) * Ts + 0.4, a_k),
                   arrowprops=dict(arrowstyle="|-|,widthA=0.25,widthB=0.25", lw=1.6, mutation_scale=9, color="black", shrinkA=0, shrinkB=0))
    ax[1].text((k + 1) * Ts + 0.55, (a_k + a_k1) / 2, "$\Delta N_{alto}[k]$", ha="left", va="center", fontsize=11)
    ax[2].hlines([k * Ts, (k + 1) * Ts], k * Ts, (k + 1) * Ts + 0.5, colors="#548235", lw=0.9, ls=":")
    ax[2].annotate("", xy=((k + 1) * Ts + 0.4, (k + 1) * Ts), xytext=((k + 1) * Ts + 0.4, k * Ts),
                   arrowprops=dict(arrowstyle="|-|,widthA=0.25,widthB=0.25", lw=1.6, mutation_scale=9, color="black", shrinkA=0, shrinkB=0))
    ax[2].text((k + 1) * Ts + 0.55, (k + 0.5) * Ts, "$\Delta N_{ref}[k]$", ha="left", va="center", fontsize=11)
    ax[2].set_xticks(range(0, 11))
    ax[2].set_xticklabels([f"$k={i}$" if i < 10 else "" for i in range(0, 11)])
    ax[2].set_xlabel("Instantes de amostragem do modelo (período $T_s$)")
    ax[0].set_title("Fração do passo em que o PWM permanece em nível alto: $E_a[k] = V_{cc}\\,\\Delta N_{alto}[k]\\,/\\,\\Delta N_{ref}[k]$", fontsize=11)
    fig.tight_layout()
    fig.savefig("figuras/fracao_contadores.png", dpi=200)
    fig.savefig("figuras/fracao_contadores.pdf")
    plt.close(fig)


def laco():
    fig, ax = plt.subplots(figsize=(7.4, 9.2))
    ax.set_xlim(0, 7.4)
    ax.set_ylim(0, 9.2)
    ax.axis("off")
    passos = [
        "Registra o tempo de execução do passo anterior\ne aguarda o instante previsto do passo $k$",
        "Registra o atraso do passo\nem relação ao instante previsto",
        "Há comando pendente?\nSe sim, aplica o comando",
        "Modelo em execução?",
        "Lê a entrada elétrica:\nfração do passo em nível alto e sentido",
        "Atualiza os estados do modelo\n($I_a$, $\\theta$, $\\omega$) com $A_d$ e $B_d$",
        "Atualiza a frequência do encoder\n(a cada cerca de 200 µs)",
        "Grava a amostra:\ntelemetria ou captura em memória",
    ]
    x0, w, h = 1.6, 4.2, 0.78
    ys = [8.3 - i * 1.1 for i in range(len(passos))]
    for y, txt in zip(ys, passos):
        caixa(ax, x0, y, w, h, txt, COR_PICO if "Modelo em" not in txt else "#ffffff", 9.5)
    for i in range(len(passos) - 1):
        seta(ax, (x0 + w / 2, ys[i]), (x0 + w / 2, ys[i + 1] + h))
    ax.text(x0 + w / 2 + 0.15, ys[3] - 0.18, "sim", fontsize=8.5, ha="left")
    ax.add_patch(FancyArrowPatch((x0 + w, ys[3] + h / 2), (6.9, ys[3] + h / 2), arrowstyle="-", lw=1.5, color="#222222"))
    ax.add_patch(FancyArrowPatch((6.9, ys[3] + h / 2), (6.9, ys[0] + h / 2), arrowstyle="-", lw=1.5, color="#222222"))
    ax.add_patch(FancyArrowPatch((6.9, ys[0] + h / 2), (x0 + w, ys[0] + h / 2), arrowstyle="-|>", mutation_scale=14, lw=1.5, color="#222222"))
    ax.text(7.02, (ys[3] + ys[0]) / 2 + 0.4, "não", fontsize=8.5, rotation=90, va="center")
    ax.add_patch(FancyArrowPatch((x0, ys[-1] + h / 2), (0.5, ys[-1] + h / 2), arrowstyle="-", lw=1.5, color="#222222"))
    ax.add_patch(FancyArrowPatch((0.5, ys[-1] + h / 2), (0.5, ys[0] + h / 2), arrowstyle="-", lw=1.5, color="#222222"))
    ax.add_patch(FancyArrowPatch((0.5, ys[0] + h / 2), (x0, ys[0] + h / 2), arrowstyle="-|>", mutation_scale=14, lw=1.5, color="#222222"))
    ax.text(0.3, (ys[-1] + ys[0]) / 2 + 0.4, "próximo passo $k+1$", fontsize=8.5, rotation=90, va="center", ha="center")
    fig.tight_layout()
    fig.savefig("figuras/laco_tempo_real.png", dpi=200)
    fig.savefig("figuras/laco_tempo_real.pdf")
    plt.close(fig)


def quadratura():
    """Canais A e B em quadratura para os dois sentidos de rotacao (A adianta B no sentido positivo)."""
    fig, axs = plt.subplots(2, 1, figsize=(10, 5.8), sharex=True)
    q = 1.0                      # duracao de um quarto de ciclo
    ciclos = 2
    t = np.arange(0, 4 * ciclos * q + 1e-9, q)
    # estados (A, B) em cada quarto de ciclo
    seq = {
        "positivo": [(0, 0), (1, 0), (1, 1), (0, 1)],
        "negativo": [(0, 0), (0, 1), (1, 1), (1, 0)],
    }
    titulos = {
        "positivo": "Sentido positivo (RPM > 0): o canal A muda de nível antes do canal B (A adianta B em 90°)",
        "negativo": "Sentido negativo (RPM < 0): o canal B muda de nível antes do canal A (B adianta A em 90°)",
    }
    for ax, chave in zip(axs, ("positivo", "negativo")):
        estados = [seq[chave][i % 4] for i in range(4 * ciclos)]
        a = [e[0] for e in estados] + [estados[-1][0]]
        b = [e[1] for e in estados] + [estados[-1][1]]
        ax.step(t, np.array(a) + 1.6, where="post", color="#1f4e79", lw=2.2)
        ax.step(t, np.array(b), where="post", color="#c55a11", lw=2.2)
        ax.text(-0.15, 2.1, "Canal A", ha="right", va="center", fontsize=11, color="#1f4e79", fontweight="bold")
        ax.text(-0.15, 0.5, "Canal B", ha="right", va="center", fontsize=11, color="#c55a11", fontweight="bold")
        for i in range(4 * ciclos + 1):
            ax.axvline(i * q, color="#bbbbbb", lw=0.8, ls="--")
        for i in range(4):
            sa, sb = seq[chave][i]
            ax.text((i + 0.5) * q, 3.05, f"{sa}{sb}", ha="center", va="center", fontsize=11,
                    bbox=dict(boxstyle="round,pad=0.2", fc="#f2f2f2", ec="#999999"))
        ax.text(-0.15, 3.05, "Estado (A B)", ha="right", va="center", fontsize=9.5)
        ax.set_title(titulos[chave], fontsize=11, loc="left", pad=6)
        ax.set_ylim(-0.3, 3.4)
        ax.set_yticks([])
        ax.spines[["top", "right", "left"]].set_visible(False)
    axs[1].set_xticks([i * q for i in range(0, 4 * ciclos + 1, 4)])
    axs[1].set_xticklabels([f"{i} ciclo" if i == 1 else (f"{i} ciclos" if i > 1 else "0") for i in range(ciclos + 1)])
    axs[1].set_xlabel("Tempo (cada divisão tracejada é um quarto de ciclo)")
    fig.subplots_adjust(left=0.13, right=0.98, top=0.93, bottom=0.12, hspace=0.35)
    fig.savefig("figuras/quadratura_sentido.png", dpi=200)
    fig.savefig("figuras/quadratura_sentido.pdf")
    plt.close(fig)


def quadratura_estados():
    """Diagrama de estados da saida em quadratura: A adianta B no sentido positivo."""
    fig, ax = plt.subplots(figsize=(8.4, 5.6))
    ax.set_xlim(0, 8.4)
    ax.set_ylim(0, 5.6)
    ax.axis("off")
    w, h = 1.9, 0.95
    pos = {"00": (1.2, 3.6), "10": (5.3, 3.6), "11": (5.3, 0.8), "01": (1.2, 0.8)}
    rotulo = {"00": "A = 0, B = 0", "10": "A = 1, B = 0", "11": "A = 1, B = 1", "01": "A = 0, B = 1"}
    for est, (x, y) in pos.items():
        caixa(ax, x, y, w, h, f"{est}\n{rotulo[est]}", "#f2f2f2", 10.5, False)
    cx = lambda e: pos[e][0] + w / 2
    cy = lambda e: pos[e][1] + h / 2
    AZ, LA = "#1f4e79", "#c55a11"
    off = 0.17
    # sentido positivo: 00 -> 10 -> 11 -> 01 -> 00 (setas por cima/direita/baixo/esquerda internas)
    seta(ax, (pos["00"][0] + w, cy("00") + off), (pos["10"][0], cy("10") + off), "A sobe", (0, 0.27), 9.5, AZ)
    seta(ax, (cx("10") + off, pos["10"][1]), (cx("11") + off, pos["11"][1] + h), "B sobe", (0.55, 0), 9.5, AZ)
    seta(ax, (pos["11"][0], cy("11") - off), (pos["01"][0] + w, cy("01") - off), "A desce", (0, -0.27), 9.5, AZ)
    seta(ax, (cx("01") - off, pos["01"][1] + h), (cx("00") - off, pos["00"][1]), "B desce", (-0.6, 0), 9.5, AZ)
    # sentido negativo: 00 -> 01 -> 11 -> 10 -> 00
    seta(ax, (cx("00") + off, pos["00"][1]), (cx("01") + off, pos["01"][1] + h), "B sobe", (0.55, 0), 9.5, LA)
    seta(ax, (pos["01"][0] + w, cy("01") + off), (pos["11"][0], cy("11") + off), "A sobe", (0, 0.27), 9.5, LA)
    seta(ax, (cx("11") - off, pos["11"][1] + h), (cx("10") - off, pos["10"][1]), "B desce", (-0.6, 0), 9.5, LA)
    seta(ax, (pos["10"][0], cy("10") - off), (pos["00"][0] + w, cy("00") - off), "A desce", (0, -0.27), 9.5, LA)
    ax.text(4.2, 5.35, "Estados da saída em quadratura: par de níveis (A, B)", ha="center", fontsize=11, fontweight="bold")
    ax.plot([0.5, 1.2], [0.1, 0.1], color=AZ, lw=2.5)
    ax.text(1.35, 0.1, "Sentido positivo (RPM > 0): 00 → 10 → 11 → 01 → 00", va="center", fontsize=9.5, color=AZ)
    ax.plot([0.5, 1.2], [-0.3, -0.3], color=LA, lw=2.5)
    ax.text(1.35, -0.3, "Sentido negativo (RPM < 0): 00 → 01 → 11 → 10 → 00", va="center", fontsize=9.5, color=LA)
    ax.set_ylim(-0.6, 5.6)
    fig.tight_layout()
    fig.savefig("figuras/quadratura_estados.png", dpi=200)
    plt.close(fig)


def estagio_dreno_aberto():
    """Esquema do estagio de saida em dreno aberto (um por canal do encoder)."""
    fig, ax = plt.subplots(figsize=(8.4, 4.9))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 6.2)
    ax.axis("off")
    PR = dict(color="#111111", lw=1.8, solid_capstyle="round")

    def fio(xs, ys):
        ax.plot(xs, ys, **PR)

    def resistor_h(x0, x1, y):
        n, amp = 6, 0.16
        xs = np.linspace(x0, x1, 2 * n + 1)
        ys = [y] + [y + (amp if i % 2 else -amp) for i in range(2 * n - 1)] + [y]
        fio(xs, ys)

    def resistor_v(x, y0, y1):
        n, amp = 6, 0.16
        ys = np.linspace(y0, y1, 2 * n + 1)
        xs = [x] + [x + (amp if i % 2 else -amp) for i in range(2 * n - 1)] + [x]
        fio(xs, ys)

    def terminal(x, y):
        ax.plot([x], [y], "o", ms=7, mfc="white", mec="#111111", mew=1.6, zorder=5)

    def no(x, y):
        ax.plot([x], [y], "o", ms=5, color="#111111", zorder=5)

    yg = 2.6
    # entrada (pino do PIO) e resistor de gate
    terminal(0.8, yg)
    fio([0.8, 1.9], [yg, yg])
    resistor_h(1.9, 3.3, yg)
    fio([3.3, 4.55], [yg, yg])
    ax.text(0.8, yg + 0.45, "Pino de saída\ndo PIO (Pico)", ha="center", va="bottom", fontsize=10)
    ax.text(2.6, yg - 0.35, "220 Ω", ha="center", va="top", fontsize=10)
    # MOSFET canal N: placa do gate, canal, dreno e source
    fio([4.55, 4.55], [yg - 0.55, yg + 0.55])
    fio([4.8, 4.8], [yg - 0.7, yg + 0.7])
    xd = 5.6
    fio([4.8, xd], [yg + 0.5, yg + 0.5])
    fio([4.8, xd], [yg - 0.5, yg - 0.5])
    ax.annotate("", xy=(4.86, yg - 0.5), xytext=(5.3, yg - 0.5), arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#111111"))
    ax.text(4.2, yg + 0.8, "G", fontsize=9, ha="center")
    ax.text(xd + 0.18, yg + 0.75, "D", fontsize=9, ha="left")
    ax.text(xd + 0.18, yg - 0.95, "S", fontsize=9, ha="left")
    ax.text(6.25, yg, "MOSFET de canal N\n(ZXMN3F30FHTA)", ha="left", va="center", fontsize=10)
    xt = 7.9                                   # coluna dos terminais VCC, OUT e GND
    # source ao terra, com o terminal GND
    yt = 1.55
    fio([xd, xd], [yg - 0.5, 0.95])
    for i, w in enumerate((0.42, 0.28, 0.14)):
        fio([xd - w, xd + w], [0.95 - 0.13 * i, 0.95 - 0.13 * i])
    no(xd, yt)
    fio([xd, xt], [yt, yt])
    terminal(xt, yt)
    ax.text(xt + 0.25, yt, "GND", ha="left", va="center", fontsize=10)
    # dreno: no de saida (OUT), pull-up e alimentacao (VCC)
    ys_ = 4.0
    yv = ys_ + 1.75
    fio([xd, xd], [yg + 0.5, ys_])
    no(xd, ys_)
    resistor_v(xd, ys_ + 0.25, ys_ + 1.35)
    fio([xd, xd], [ys_, ys_ + 0.25])
    fio([xd, xd], [ys_ + 1.35, yv])
    fio([xd, xt], [yv, yv])
    terminal(xt, yv)
    ax.text(xt + 0.25, yv, "VCC", ha="left", va="center", fontsize=10)
    ax.text(xd - 0.35, ys_ + 0.8, "1 kΩ\n(pull-up)", ha="right", va="center", fontsize=10)
    fio([xd, xt], [ys_, ys_])
    terminal(xt, ys_)
    ax.text(xt + 0.25, ys_, "OUT (saída do canal)", ha="left", va="center", fontsize=10)
    ax.text(5.25, 0.12, "Um estágio idêntico para cada canal do encoder (A e B). Pino em nível alto: MOSFET conduz e a saída vai a nível baixo.",
            ha="center", va="bottom", fontsize=8.8, style="italic", color="#444444")
    fig.tight_layout()
    fig.savefig("figuras/estagio_dreno_aberto.png", dpi=200)
    fig.savefig("figuras/estagio_dreno_aberto.pdf")
    plt.close(fig)


def fotos_componentes():
    """Recorta as fotos dos componentes (pasta fotos/), uma imagem por componente."""
    from PIL import Image

    # placas deitadas (conector USB a direita, serigrafia legivel), para ocupar menos altura na pagina
    pico = Image.open("fotos/pico_original.jpg").crop((250, 490, 520, 1110)).rotate(-90, expand=True)
    esp = Image.open("fotos/esp32_original.jpg").crop((232, 650, 568, 1280)).rotate(-90, expand=True)
    ana = Image.open("fotos/analisador_original.jpg").crop((285, 392, 605, 1018)).rotate(90, expand=True)
    mos_rgba = Image.open("fotos/mosfet_datasheet.png").convert("RGBA")
    mos = Image.new("RGB", mos_rgba.size, "white")
    mos.paste(mos_rgba, mask=mos_rgba.split()[3])
    for nome, im in (("foto_pico", pico), ("foto_esp32", esp), ("foto_analisador", ana), ("foto_mosfet", mos)):
        im.save(f"figuras/{nome}.png")
        im.convert("RGB").save(f"figuras/{nome}.jpg", quality=92)


def foto_dispositivo_setas():
    """Versao da foto do dispositivo montado com setas indicando os MOSFETs e as saidas do encoder."""
    from PIL import Image

    im = Image.open("figuras/foto_dispositivo_montado.png")
    fig, ax = plt.subplots(figsize=(7.6, 3.3))
    ax.imshow(im)
    ax.set_xlim(0, im.width + 330)
    ax.set_ylim(im.height, 0)
    ax.axis("off")
    seta_ = dict(arrowstyle="-|>", lw=1.6, color="#c00000", shrinkA=2, shrinkB=1)
    itens = (
        ("Saída de um canal do encoder\n(para o controlador)", (785, 113), 62),
        ("MOSFET", (738, 105), 175),
        ("MOSFET", (695, 407), 300),
        ("Saída do outro canal\ndo encoder", (743, 428), 410),
    )
    for texto, alvo, y in itens:
        ax.annotate(texto, xy=alvo, xytext=(im.width + 22, y), va="center", ha="left", fontsize=9.5,
                    arrowprops=seta_)
    fig.savefig("figuras/foto_dispositivo_montado_setas.png", dpi=220, bbox_inches="tight", pad_inches=0.03)
    fig.savefig("figuras/foto_dispositivo_montado_setas.jpg", dpi=220, bbox_inches="tight", pad_inches=0.03,
                pil_kwargs={"quality": 90})
    plt.close(fig)


if __name__ == "__main__":
    fotos_componentes()
    bancada()
    fracao()
    laco()
    quadratura()
    quadratura_estados()
    estagio_dreno_aberto()
    print("ok")
