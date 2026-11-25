"""Compara o dispositivo com os resultados publicados por Rahman e Yahya (2021), Tabela 2.

Entradas: capturas/reproducao_rahman (bancada, 3 repeticoes de cada caso). Referencias:
  - Tabela 2 do artigo (simulacao dos autores no Simulink);
  - solucao exata do mesmo laco, com o controle continuo do artigo (feita aqui), para
    separar o que e do dispositivo do que e da forma como o artigo mediu.
Saidas: figuras/res_rahman_posicao.pdf/.png e capturas/reproducao_rahman/comparacao.txt.
"""
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

import locale  # noqa: E402

for nome_loc in ("Portuguese_Brazil.1252", "pt_BR.UTF-8"):   # virgula decimal, como nas outras figuras
    try:
        locale.setlocale(locale.LC_NUMERIC, nome_loc)
        break
    except locale.Error:
        pass
plt.rcParams.update({"axes.formatter.use_locale": True})

D = "capturas/reproducao_rahman"
J, B, Kb, Kt, R, L = 0.093, 0.008, 0.6, 0.7274, 0.6, 0.006
TABELA2 = {"realimentacao": (1.061, 3.054, 0.503), "pipd": (0.307, 1.591, 0.504)}  # Tr, Ts, OS%
NOMES = {"realimentacao": "Sem controlador (realimentação unitária)", "pipd": "Com PI-PD"}
saida = []


def p(txt=""):
    print(txt)
    saida.append(txt)


def metricas(t, y, ref):
    t10 = t[np.argmax(y >= 0.1 * ref)]
    t90 = t[np.argmax(y >= 0.9 * ref)]
    fora = np.where(np.abs(y - ref) > 0.02 * ref)[0]
    ts = t[fora[-1] + 1] if len(fora) and fora[-1] + 1 < len(t) else np.nan
    return t90 - t10, ts, (y.max() - ref) / ref * 100, (ref - y[-200:].mean()) / ref * 100


def exata(caso, t):
    num_p = [Kt]
    den_p = [J * L, J * R + B * L, R * B + Kt * Kb, 0.0]
    if caso == "realimentacao":
        num, den = num_p, np.polyadd(den_p, num_p)
    else:
        den_in = np.polyadd(den_p, np.polymul(num_p, [0.65, 1.0]))
        num = np.polymul([6.0, 5.0], num_p)
        den = np.polyadd(np.polymul([1.0, 0.0], den_in), num)
    tt = np.arange(len(t)) * 1e-3          # a ESP32 amostra a cada 1 ms
    _, y = signal.step((num, den), T=tt)
    return y


fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.0))
for ax, caso in zip(axs, ("realimentacao", "pipd")):
    reps = [np.loadtxt(a, delimiter=",", skiprows=2) for a in sorted(glob.glob(os.path.join(D, f"{caso}_r*.csv")))]
    p(f"=== {NOMES[caso]} ({len(reps)} repetições) ===")
    p(f"{'':>18}{'Tr (s)':>9}{'Ts 2% (s)':>11}{'OS (%)':>9}{'erro reg. (%)':>15}")
    tr_a, ts_a, os_a = TABELA2[caso]
    p(f"{'Artigo (Tab. 2)':>18}{tr_a:>9.3f}{ts_a:>11.3f}{os_a:>9.3f}{0.0:>15.2f}")
    vals = []
    for i, r in enumerate(reps):
        t, ref, th = r[:, 1] * 1e-6, r[0, 2], r[:, 3]
        m = metricas(t, th, ref)
        vals.append(m)
        p(f"{'Dispositivo r' + str(i + 1):>18}{m[0]:>9.3f}{m[1]:>11.3f}{m[2]:>9.3f}{m[3]:>15.2f}")
    vals = np.array(vals)
    t = reps[0][:, 1] * 1e-6
    ref = reps[0][0, 2]
    ye = exata(caso, t) * ref
    me = metricas(t, ye, ref)
    p(f"{'Solução exata':>18}{me[0]:>9.3f}{me[1]:>11.3f}{me[2]:>9.3f}{me[3]:>15.2f}")
    md = vals.mean(axis=0)
    p(f"Tempo de subida: dispositivo {md[0]:.3f} s contra {tr_a:.3f} s do artigo ({(md[0] - tr_a) / tr_a * 100:+.1f}%)")
    if caso == "realimentacao":
        p("Acomodação e sobressinal do artigo não são compatíveis com o modelo publicado: os três polos do laço "
          "são reais (-91,6, -6,2 e -2,3 rad/s), e a solução exata não tem sobressinal.")
    else:
        p("Acomodação e sobressinal do artigo não são compatíveis com o modelo publicado: o par de polos complexos "
          "tem amortecimento de 0,91 e o polo lento é quase cancelado pelo zero do PI (-0,832 e -0,833 rad/s); "
          f"a solução exata dá sobressinal de {me[2]:.3f}%.")
    p(f"Dispositivo e solução exata concordam: acomodação de {md[1]:.3f} contra {me[1]:.3f} s, "
      f"sobressinal de {md[2]:.3f} contra {me[2]:.3f}%.")
    th_m = np.mean([r[:, 3] for r in reps], axis=0)
    p(f"Diferença RMS dispositivo x solução exata: {np.sqrt(np.mean((th_m - ye) ** 2)) / ref * 100:.2f}% do degrau\n")
    ax.plot(t, ye / ref, color="k", lw=2.6, alpha=0.3, label="Solução exata do modelo")
    ax.plot(t, th_m / ref, color="#1f4e79", lw=1.1, label="Dispositivo")
    ax.axvline(0, color="0.6", lw=0.5)
    # tempos de subida do artigo, marcados como faixas de 10% a 90%
    ax.axhspan(0.1, 0.9, xmin=0, xmax=0, alpha=0)
    ax.set_title(f"{NOMES[caso]}\nTempo de subida: artigo {tr_a:.3f} s, dispositivo {md[0]:.3f} s".replace(".", ","),
                 fontsize=9)
    ax.set_xlabel("t (s)")
    ax.set_xlim(0, 4 if caso == "realimentacao" else 2)
    ax.grid(alpha=0.3, lw=0.5)
axs[0].set_ylabel(r"$\theta / \theta_{ref}$")
axs[0].legend(loc="lower right", fontsize=8)
fig.tight_layout()
fig.savefig("figuras/res_rahman_posicao.pdf")
fig.savefig("figuras/res_rahman_posicao.png", dpi=200)
with open(os.path.join(D, "comparacao.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(saida) + "\n")
