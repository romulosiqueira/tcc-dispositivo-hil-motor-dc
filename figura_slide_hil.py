"""Figura do slide da Fundamentacao: o que e um ensaio HIL (so para a apresentacao).

Uso (na pasta tcc):  python figura_slide_hil.py
Saida: figuras/fund_hil_geral.pdf e .png (copiar para apresentacao/img/)
"""
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from figuras_fundamentacao import caixa, salva


def seta(ax, p0, p1, estilo="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle=estilo, mutation_scale=11, lw=1.1, color="#222222",
                                 shrinkA=1, shrinkB=1, linestyle=ls))


def fig_hil_geral():
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 6.4)
    ax.axis("off")

    # controlador real
    caixa(ax, 0.1, 1.6, 2.9, 2.6, "Controlador\nreal\n(hardware\nem teste)", "#dbe9f6", 10, bold=True)

    # simulador em tempo real
    ax.add_patch(FancyBboxPatch((6.4, 0.7), 7.5, 4.4, boxstyle="round,pad=0.02,rounding_size=0.1", fc="#fff7ea",
                                ec="#333333", lw=0.9, ls="--"))
    ax.text(10.15, 4.72, "Simulador em tempo real", ha="center", fontsize=10, style="italic")
    caixa(ax, 6.7, 1.1, 1.9, 3.3, "Entradas\ne saídas\nelétricas", "#ffffff", 9)
    caixa(ax, 9.2, 1.1, 4.4, 3.3, "Modelo da planta\n(motor, acionamento,\nsensores)\n\num passo a cada $T_s$", "#ffffff", 9)
    seta(ax, (8.6, 3.2), (9.2, 3.2))
    seta(ax, (9.2, 2.2), (8.6, 2.2))

    # sinais entre controlador e simulador
    seta(ax, (3.0, 3.5), (6.7, 3.5))
    ax.text(4.75, 3.85, "atuação (PWM)", ha="center", fontsize=9)
    seta(ax, (6.7, 2.3), (3.0, 2.3))
    ax.text(4.75, 1.85, "sensores (encoder)", ha="center", fontsize=9)

    # computador
    caixa(ax, 8.6, 5.5, 5.3, 0.8, "Computador: configura e registra", "#eeeeee", 8)
    seta(ax, (13.0, 5.5), (13.0, 4.4), estilo="<|-|>", ls="--")

    ax.text(7.0, 0.2, "malha fechada, no ritmo do tempo real", ha="center", fontsize=9.5, color="#1f4e79",
            fontweight="bold")
    salva(fig, "fund_hil_geral")


if __name__ == "__main__":
    fig_hil_geral()
    print("ok")
