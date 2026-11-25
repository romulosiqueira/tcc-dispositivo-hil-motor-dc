"""Arquitetura de dois nucleos (Metodologia), no estilo de quadros tracejados por nucleo, versao
enxuta: um bloco por nucleo, hardware e computador embaixo, setas rotuladas no sentido do fluxo.
- Nucleo 0: le o PWM e o sentido, calcula o modelo, gera os pulsos A e B e poe a telemetria na fila.
- Nucleo 1: USB; poe os comandos na fila e envia a telemetria tirada da fila.

Uso (na pasta tcc):  python figura_arquitetura.py
Saida: figuras/arquitetura_dois_nucleos.pdf e .png (copiar para Cap03/imgs e apresentacao/img)
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

FUNDO, BORDA, TEXTO, SETA, ROTULO = "#f1ede6", "#8a8580", "#222222", "#444444", "#555555"


def caixa(ax, x, y, w, h, txt):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=FUNDO, ec=BORDA, lw=0.9))
    ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", fontsize=10, color=TEXTO, linespacing=1.2)


def grupo(ax, x, y, w, h, txt):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.25",
                                fc="none", ec="#b5b0aa", lw=1.0, ls=(0, (4, 3))))
    ax.text(x + 0.25, y + h - 0.35, txt, ha="left", va="center", fontsize=10.5, color=TEXTO)


def seta(ax, p0, p1):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=13, lw=1.1, color=SETA,
                                 shrinkA=0, shrinkB=0))


def rotulo(ax, x, y, txt, ha="center"):
    ax.text(x, y, txt, ha=ha, va="center", fontsize=9, color=ROTULO)


fig, ax = plt.subplots(figsize=(8.0, 3.6))
ax.set_xlim(0, 16.4)
ax.set_ylim(0, 7.4)
ax.axis("off")

grupo(ax, 0.4, 2.6, 6.4, 4.6, "Núcleo 0: tempo real")
grupo(ax, 9.6, 2.6, 6.4, 4.6, "Núcleo 1: comunicação")
caixa(ax, 0.9, 3.0, 5.4, 3.2, "Modelo do motor")
caixa(ax, 10.1, 3.0, 5.4, 3.2, "USB, comandos\ne telemetria")
caixa(ax, 0.4, 0.2, 6.4, 1.0, "Hardware")
caixa(ax, 9.6, 0.2, 6.4, 1.0, "Computador")

# entre os nucleos (filas)
seta(ax, (6.3, 5.1), (10.1, 5.1))
rotulo(ax, 8.2, 5.45, "telemetria")
seta(ax, (10.1, 4.1), (6.3, 4.1))
rotulo(ax, 8.2, 3.75, "comandos")
# hardware <-> nucleo 0
seta(ax, (2.6, 1.2), (2.6, 3.0))
rotulo(ax, 2.45, 2.1, "PWM e sentido", ha="right")
seta(ax, (4.6, 3.0), (4.6, 1.2))
rotulo(ax, 4.75, 2.1, "pulsos A e B", ha="left")
# computador <-> nucleo 1
seta(ax, (11.8, 1.2), (11.8, 3.0))
rotulo(ax, 11.65, 2.1, "comandos", ha="right")
seta(ax, (13.8, 3.0), (13.8, 1.2))
rotulo(ax, 13.95, 2.1, "telemetria", ha="left")

fig.tight_layout()
fig.savefig("figuras/arquitetura_dois_nucleos.pdf", bbox_inches="tight")
fig.savefig("figuras/arquitetura_dois_nucleos.png", dpi=200, bbox_inches="tight")
print("ok")
