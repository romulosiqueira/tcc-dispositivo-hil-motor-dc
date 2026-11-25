"""Figuras do Capitulo 2 (Fundamentacao Teorica): esquemas conceituais, sem dados de ensaio.

Uso (na pasta tcc):  python figuras_fundamentacao.py
Saida: figuras/fund_*.pdf e .png
"""
import locale
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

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
AZ, LA, VE, CZ = "#1f4e79", "#c55a11", "#2e7d32", "#555555"


def salva(fig, nome):
    fig.savefig(os.path.join(OUT, nome + ".png"), dpi=200, bbox_inches="tight")
    fig.savefig(os.path.join(OUT, nome + ".pdf"), bbox_inches="tight")
    plt.close(fig)


def caixa(ax, x, y, w, h, texto, cor="#f2f2f2", fs=9, bold=False, ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=cor, ec="#333333",
                                lw=0.8, ls=ls))
    ax.text(x + w / 2, y + h / 2, texto, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.2)


def seta(ax, p0, p1, texto=None, off=(0, 0.18), fs=8.5, estilo="-|>"):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle=estilo, mutation_scale=9, lw=0.9, color="#222222",
                                 shrinkA=1, shrinkB=1))
    if texto:
        ax.text((p0[0] + p1[0]) / 2 + off[0], (p0[1] + p1[1]) / 2 + off[1], texto, ha="center", va="center",
                fontsize=fs)


# ------------------------------------------------------------- HIL x planta real
def fig_hil():
    fig, ax = plt.subplots(figsize=(W, 3.6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 7.4)
    ax.axis("off")
    ax.text(0.1, 7.15, "(a) Ensaio com a planta física", fontsize=9.5, fontweight="bold")
    caixa(ax, 0.2, 4.6, 2.6, 1.9, "Controlador\nem teste", "#dbe9f6", bold=True)
    caixa(ax, 4.0, 4.6, 2.4, 1.9, "Acionamento\n(ponte H)", "#fde9c9")
    caixa(ax, 7.4, 4.6, 1.9, 1.9, "Motor", "#fde9c9")
    caixa(ax, 10.1, 4.6, 1.7, 1.9, "Encoder", "#fde9c9")
    seta(ax, (2.8, 5.85), (4.0, 5.85), "PWM", (0, 0.25))
    seta(ax, (2.8, 5.25), (4.0, 5.25), "sentido", (0, -0.25))
    seta(ax, (6.4, 5.55), (7.4, 5.55), "tensão", (0, 0.32))
    seta(ax, (9.3, 5.55), (10.1, 5.55), "eixo", (0, 0.25))
    ax.plot([10.95, 10.95, 1.5, 1.5], [4.6, 4.05, 4.05, 4.6], color="#222222", lw=0.9)
    ax.text(6.2, 3.8, "pulsos A e B", ha="center", fontsize=8.5)
    ax.add_patch(FancyArrowPatch((1.5, 4.3), (1.5, 4.6), arrowstyle="-|>", mutation_scale=9, lw=0.9, color="#222222"))

    ax.text(0.1, 3.2, "(b) Ensaio HIL", fontsize=9.5, fontweight="bold")
    caixa(ax, 0.2, 0.6, 2.6, 1.9, "Controlador\nem teste", "#dbe9f6", bold=True)
    ax.add_patch(FancyBboxPatch((4.0, 0.25), 7.8, 2.6, boxstyle="round,pad=0.02,rounding_size=0.08", fc="#fff7ea",
                                ec="#333333", lw=0.8, ls="--"))
    ax.text(7.9, 2.62, "Simulador em tempo real", ha="center", fontsize=8.5, style="italic")
    caixa(ax, 4.3, 0.55, 2.1, 1.75, "Interface\nde entrada", "#ffffff", 8.5)
    caixa(ax, 6.85, 0.55, 2.3, 1.75, "Modelo do\nacionamento\ne do motor", "#ffffff", 8.5)
    caixa(ax, 9.6, 0.55, 2.0, 1.75, "Interface\nde saída", "#ffffff", 8.5)
    seta(ax, (2.8, 1.85), (4.3, 1.85), "PWM", (0, 0.25))
    seta(ax, (2.8, 1.25), (4.3, 1.25), "sentido", (0, -0.25))
    seta(ax, (6.4, 1.42), (6.85, 1.42))
    seta(ax, (9.15, 1.42), (9.6, 1.42))
    ax.plot([10.6, 10.6, 1.5, 1.5], [0.55, 0.05, 0.05, 0.6], color="#222222", lw=0.9)
    ax.add_patch(FancyArrowPatch((1.5, 0.3), (1.5, 0.6), arrowstyle="-|>", mutation_scale=9, lw=0.9, color="#222222"))
    ax.text(3.4, -0.2, "sinais de sensor emulados (pulsos A e B)", ha="center", fontsize=8.5)
    salva(fig, "fund_hil")


# ------------------------------------------------------------- ponte H e PWM
def fig_ponte_pwm():
    fig = plt.figure(figsize=(W, 3.0))
    a0 = fig.add_axes([0.0, 0.0, 0.36, 1.0])
    a0.set_xlim(0, 6)
    a0.set_ylim(0, 7)
    a0.axis("off")
    # trilhos
    a0.plot([1, 5], [6.3, 6.3], color="k", lw=1.0)
    a0.plot([1, 5], [0.7, 0.7], color="k", lw=1.0)
    a0.text(3, 6.55, r"$V_{cc}$", ha="center", fontsize=10)
    a0.text(3, 0.2, "GND", ha="center", fontsize=9)
    for x in (1, 5):
        a0.plot([x, x], [6.3, 5.4], color="k", lw=1.0)
        a0.plot([x, x], [4.4, 2.6], color="k", lw=1.0)
        a0.plot([x, x], [1.6, 0.7], color="k", lw=1.0)
    for (x, y, nome) in ((1, 4.9, "S1"), (5, 4.9, "S3"), (1, 2.1, "S2"), (5, 2.1, "S4")):
        a0.plot([x, x - 0.45], [y + 0.5, y - 0.35], color="k", lw=1.2)
        a0.plot(x, y + 0.5, "o", ms=2.5, color="k")
        a0.text(x + (-0.95 if x == 1 else 0.3), y, nome, fontsize=9, va="center")
    a0.plot([1, 2.2], [3.5, 3.5], color="k", lw=1.0)
    a0.plot([3.8, 5], [3.5, 3.5], color="k", lw=1.0)
    a0.add_patch(plt.Circle((3, 3.5), 0.8, fc="white", ec="k", lw=1.0))
    a0.text(3, 3.5, "M", ha="center", va="center", fontsize=11, fontweight="bold")
    a0.text(3, 2.35, r"$E_a$", ha="center", fontsize=10)

    t = np.linspace(0, 3.0, 3000)
    T, d = 1.0, 0.65
    pwm = ((t % T) < d * T).astype(float)
    # corrente de um circuito RL com f.c.e.m. constante, em regime periodico (ilustrativa)
    tau, E = 0.9, 0.45
    i = np.zeros_like(t)
    x = 0.2
    dt = t[1] - t[0]
    for _ in range(4):
        for k in range(len(t)):
            x += dt / tau * (pwm[k] - E - x)
            i[k] = x
    a1 = fig.add_axes([0.45, 0.56, 0.54, 0.38])
    a1.plot(t, pwm, color=AZ, drawstyle="steps-post")
    a1.axhline(d, color=LA, ls="--", lw=1.0)
    a1.text(3.12, d, r"$d\,V_{cc}$", color=LA, va="center", fontsize=9)
    a1.set_xlim(-0.05, 3.05)
    a1.set_yticks([0, 1])
    a1.set_yticklabels(["0", r"$V_{cc}$"])
    a1.set_xticks([])
    a1.set_ylim(-0.15, 1.3)
    a1.set_ylabel("Tensão")
    a1.annotate("", xy=(1.0, 1.15), xytext=(2.0, 1.15), arrowprops=dict(arrowstyle="<->", lw=0.8))
    a1.text(1.5, 1.2, r"$T_{pwm}$", ha="center", va="bottom", fontsize=9)
    a1.annotate("", xy=(2.0, -0.08), xytext=(2.0 + d, -0.08), arrowprops=dict(arrowstyle="<->", lw=0.8))
    a1.text(2.0 + d / 2, 0.02, r"$t_{on}$", ha="center", va="bottom", fontsize=9)
    a1.spines[["top", "right"]].set_visible(False)
    a2 = fig.add_axes([0.45, 0.1, 0.54, 0.38], sharex=a1)
    a2.plot(t, i, color=VE)
    a2.set_ylabel("Corrente")
    a2.set_yticks([])
    a2.set_xlabel("Tempo")
    a2.set_xticks([])
    a2.spines[["top", "right"]].set_visible(False)
    salva(fig, "fund_ponte_pwm")


# ------------------------------------------------------------- leitura do PWM
def fig_leitura_pwm():
    Ts, T, d = 1.0, 1.6, 0.55          # 8 passos = 5 periodos inteiros do PWM
    t = np.linspace(0, 8, 4000)
    pwm = (((t + 0.2) % T) < d * T).astype(float)
    k = np.arange(0, 8)
    nivel = (((k * Ts + 0.2) % T) < d * T).astype(float)

    def H(tt):
        per = np.floor((tt + 0.2) / T)
        return per * d * T + np.minimum((tt + 0.2) - per * T, d * T)
    fracao = (H((k + 1) * Ts) - H(k * Ts)) / Ts
    fig, ax = plt.subplots(3, 1, figsize=(W, 4.0), sharex=True, gridspec_kw={"hspace": 0.25})
    ax[0].plot(t, pwm, color=AZ, drawstyle="steps-post")
    ax[0].set_ylabel("PWM")
    for kk in k:
        for a in ax:
            a.axvline(kk, color="#aaaaaa", lw=0.6, ls="--")
    ax[1].step(np.r_[k, 8], np.r_[nivel, nivel[-1]], where="post", color=LA)
    ax[1].plot(k, nivel, "o", color=LA, ms=4)
    ax[1].axhline(d, color="k", lw=0.8, ls=":")
    ax[1].set_ylabel("Leitura\ndo nível")
    ax[1].text(8.05, nivel.mean(), f"média {nivel.mean():.3f}".replace(".", ","), color=LA, va="center", fontsize=8.5)
    ax[2].step(np.r_[k, 8], np.r_[fracao, fracao[-1]], where="post", color=VE)
    ax[2].axhline(d, color="k", lw=0.8, ls=":")
    ax[2].set_ylabel("Fração\ndo passo")
    ax[2].text(8.05, fracao.mean(), f"média {fracao.mean():.3f}".replace(".", ","), color=VE, va="center", fontsize=8.5)
    for a in ax:
        a.set_ylim(-0.15, 1.2)
        a.set_yticks([0, 1])
        a.spines[["top", "right"]].set_visible(False)
    ax[2].set_xticks(range(0, 9))
    ax[2].set_xticklabels([f"{i}" for i in range(0, 9)])
    ax[2].set_xlabel(r"Instantes de amostragem ($k\,T_s$)")
    ax[0].text(8.05, d, f"$d$ = {d:.3f}".replace(".", ","), color="k", va="center", fontsize=8.5)
    salva(fig, "fund_leitura_pwm")


# ------------------------------------------------------------- tarefa periodica
def fig_tarefa():
    fig, ax = plt.subplots(figsize=(W, 2.4))
    Tp, Te, atraso = 1.0, 0.55, 0.3
    inicios = [0.0, 1.0, 2.0 + atraso, 3.0, 4.0]
    for j, ini in enumerate(inicios):
        cor = LA if j == 2 else AZ
        ax.add_patch(Rectangle((ini, 0.3), Te, 0.6, fc=cor, ec="k", lw=0.6, alpha=0.85))
    for j in range(6):
        ax.annotate("", xy=(j * Tp, 0.95), xytext=(j * Tp, 1.55), arrowprops=dict(arrowstyle="-|>", lw=0.8))
    ax.plot([0, 5.2], [0.3, 0.3], color="k", lw=0.8)
    ax.annotate("", xy=(1.0, 1.75), xytext=(2.0, 1.75), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(1.5, 1.82, r"período $T_p$ (prazo $T_d$)", ha="center", va="bottom", fontsize=8.5)
    ax.annotate("", xy=(1.0, 0.15), xytext=(1.0 + Te, 0.15), arrowprops=dict(arrowstyle="<->", lw=0.8))
    ax.text(1.0 + Te / 2, 0.02, r"execução $T_e$", ha="center", va="top", fontsize=8.5)
    ax.annotate("", xy=(1.0 + Te, -0.3), xytext=(2.0, -0.3), arrowprops=dict(arrowstyle="<->", lw=0.8, color=VE))
    ax.text(1.0 + Te + (1.0 - Te) / 2, -0.4, "folga", ha="center", va="top", fontsize=8.5, color=VE)
    # atraso de inicio: abaixo do eixo, entre a liberacao e o inicio do passo atrasado
    ax.plot([2.0, 2.0], [0.3, 0.08], color=LA, lw=0.7, ls=":")
    ax.annotate("", xy=(2.0, 0.15), xytext=(2.0 + atraso, 0.15), arrowprops=dict(arrowstyle="<->", lw=0.8, color=LA))
    ax.text(2.0, 0.02, "atraso de início", ha="left", va="top", fontsize=8.5, color=LA)
    ax.text(5.25, 0.6, "tempo", va="center", fontsize=8.5)
    ax.text(-0.08, 1.3, "liberação\nde cada passo", ha="right", va="center", fontsize=8)
    ax.set_xlim(-1.0, 5.7)
    ax.set_ylim(-0.8, 2.2)
    ax.axis("off")
    salva(fig, "fund_tarefa_periodica")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fig_hil()
    fig_ponte_pwm()
    fig_leitura_pwm()
    fig_tarefa()
    print("ok")
