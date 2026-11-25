"""Compara o dispositivo com os dados MEDIDOS no motor real por Bitria e Palacin (2022).

Entradas: capturas/reproducao_bitria_ciclo5 (bancada: dispositivo + ESP32 com o controlador
do artigo) e capturas/bitria_artigo (figuras do artigo e curvas extraidas por
digitaliza_bitria.py). Saidas: figuras em figuras/ e numeros em
capturas/reproducao_bitria_ciclo5/comparacao.txt.
"""
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from digitaliza_bitria import CORES, FIGURAS, mascara_cor

DISP = "capturas/reproducao_bitria_ciclo5"
ART = "capturas/bitria_artigo"
FIG = "figuras"

# Tabela 2 do artigo: velocidade da roda medida no motor real, em regime, sem carga
TABELA2 = {10: 3.7, 20: 10.8, 30: 17.6, 40: 24.5, 50: 31.5, 60: 38.6, 70: 45.5, 80: 52.8, 90: 60.0, 100: 64.4}
GANHO_MODELO = 1858880.0 / 51762.0           # rad/s por volt (eq. 5)
RPM_RODA_POR_PWM = GANHO_MODELO * 12.0 / 100.0 * 60.0 / (2 * np.pi) / 64.0

import locale  # noqa: E402

for nome_loc in ("Portuguese_Brazil.1252", "pt_BR.UTF-8"):   # virgula decimal, como nas outras figuras
    try:
        locale.setlocale(locale.LC_NUMERIC, nome_loc)
        break
    except locale.Error:
        pass
plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3, "savefig.dpi": 200,
                     "axes.formatter.use_locale": True})
saida = []


def p(txt=""):
    print(txt)
    saida.append(txt)


def le(arq):
    return np.loadtxt(arq, delimiter=",", skiprows=2)


def le_digit(nome):
    return np.loadtxt(os.path.join(ART, "digitalizado", nome + ".csv"), delimiter=",", skiprows=2)


def repeticoes(padrao):
    return [le(a) for a in sorted(glob.glob(os.path.join(DISP, padrao)))]


def media_reps(reps):
    t = reps[0][:, 1] * 1e-6
    w = np.mean([r[:, 3] for r in reps], axis=0)
    return t, w


def fundo(ax, nome):
    """Desenha a figura original do artigo como fundo, alinhada aos eixos de dados."""
    cfg = FIGURAS[nome]
    img = Image.open(os.path.join(ART, nome + ".jpg"))
    w, h = img.size
    cx0, cx1, x0, x1, ly0, ly1, y0, y1 = cfg["cal"]
    sx = (x1 - x0) / (cx1 - cx0)
    sy = (y1 - y0) / (ly1 - ly0)
    esq, dir_ = x0 - cx0 * sx, x0 + (w - cx0) * sx
    topo, base = y0 + (0 - ly0) * sy, y0 + (h - ly0) * sy
    ax.imshow(img, extent=(esq, dir_, base, topo), aspect="auto", alpha=0.55, zorder=0)
    c0, c1, l0, l1 = cfg["caixa"]
    xa, ya = (x0 + (c0 - cx0) * sx, x0 + (c1 - cx0) * sx), (y0 + (l1 - ly0) * sy, y0 + (l0 - ly0) * sy)
    ax.set_xlim(*xa)
    ax.set_ylim(*ya)
    ax.grid(False)


def camada(ax, nome, cor_original, cor_desenho, cor_por_cima=None, legenda=None, t_max=None, grosso=False,
           lacuna=0):
    """Desenha so os pixels de uma cor da figura do artigo (uma das curvas), na escala dos eixos,
    com outra cor. Sao os proprios pixels da figura publicada, sem extracao de pontos.

    cor_por_cima: cor de uma curva desenhada POR CIMA desta no artigo. Onde ela cobre esta curva,
    numa mesma linha de pixels entre dois pixels desta cor a ate 40 pixels um do outro, com a curva
    de cima a ate 2 pixels de distancia em todo o trecho, o trecho e completado (e por onde a curva
    escondida passa).
    legenda: regiao (col0, col1, lin0, lin1) da caixa de legenda do artigo a apagar."""
    cfg = FIGURAS[nome]
    rgb = np.asarray(Image.open(os.path.join(ART, nome + ".jpg")).convert("RGB"))
    h, w = rgb.shape[:2]
    m = mascara_cor(rgb, CORES[cor_original])
    if cor_por_cima:
        cobre = mascara_cor(rgb, CORES[cor_por_cima])
        # a curva de cima tem 1 a 2 pixels de espessura e pode estar deslocada da de baixo
        cobre = cobre | np.roll(cobre, 1, 0) | np.roll(cobre, -1, 0) | np.roll(cobre, 2, 0) | np.roll(cobre, -2, 0)
        for lin in range(h):
            cols = np.where(m[lin])[0]
            for a, b in zip(cols[:-1], cols[1:]):
                if 1 < b - a <= 40 and cobre[lin, a + 1:b].all():
                    m[lin, a + 1:b] = True
    if lacuna:   # buracos curtos na mesma linha de pixels (cor mais clara na imagem do artigo)
        for lin in range(h):
            cols = np.where(m[lin])[0]
            for a, b in zip(cols[:-1], cols[1:]):
                if 1 < b - a <= lacuna:
                    m[lin, a + 1:b] = True
    c0, c1, l0, l1 = cfg["caixa"]
    lc0, lc1, ll0, ll1 = legenda or cfg["legenda"]
    m[:l0 + 1, :] = False
    m[l1:, :] = False
    m[:, :c0 + 1] = False
    m[:, c1:] = False
    m[ll0:ll1 + 1, lc0:lc1 + 1] = False
    cx0, cx1, x0, x1, ly0, ly1, y0, y1 = cfg["cal"]
    # linha pontilhada vertical do grafico original, perto de t = 0 (acima de 1,5 rpm)
    col_ini = int(round(cx0 + 0.004 / (x1 - x0) * (cx1 - cx0)))
    lin_15 = int(round(ly0 + (1.5 - y0) / (y1 - y0) * (ly1 - ly0)))
    m[:lin_15, :col_ini] = False
    if t_max is not None:   # so os pixels ate t_max (depois disso a curva e desenhada de outra forma)
        m[:, int(round(cx0 + (t_max - x0) / (x1 - x0) * (cx1 - cx0))) + 1:] = False
    # traco um pouco mais grosso: cada pixel vale tambem para os vizinhos de cima e de baixo
    m = m | np.roll(m, 1, axis=0) | np.roll(m, -1, axis=0)
    if grosso:   # versao dos slides, que e reduzida: traco ainda mais grosso
        m = m | np.roll(m, 1, axis=1)
    rgba = np.zeros((h, w, 4))
    rgba[m] = matplotlib.colors.to_rgba(cor_desenho)
    sx = (x1 - x0) / (cx1 - cx0)
    sy = (y1 - y0) / (ly1 - ly0)
    esq, dir_ = x0 - cx0 * sx, x0 + (w - cx0) * sx
    topo, base = y0 + (0 - ly0) * sy, y0 + (h - ly0) * sy
    ax.imshow(rgba, extent=(esq, dir_, base, topo), aspect="auto", interpolation="antialiased", zorder=2)


T_FAIXAS = 0.07   # ate aqui, pixels originais; depois, cada curva da Fig. 18 na sua faixa de velocidade
# faixa de cada degrau (rpm) e instante a partir do qual a curva so passa por ela
FAIXAS18 = {5: (2.6, 7.4, 0.06), 10: (7.6, 12.4, 0.06), 20: (15.0, 24.0, 0.06),
            40: (30.0, 44.0, 0.07), 60: (45.5, 62.0, 0.07)}


def simuladas_por_faixa(legenda):
    """Curvas simuladas da Fig. 18 a partir de T_FAIXAS: em cada coluna, a mediana dos pixels
    amarelos dentro da faixa de cada degrau; onde a curva simulada fica toda escondida sob a
    medida, liga-se os trechos por interpolacao linear (e mantem-se o ultimo valor ate o fim)."""
    cfg = FIGURAS["g018"]
    rgb = np.asarray(Image.open(os.path.join(ART, "g018.jpg")).convert("RGB"))
    m = mascara_cor(rgb, CORES["amarelo"])
    c0, c1, l0, l1 = cfg["caixa"]
    lc0, lc1, ll0, ll1 = legenda
    m[ll0:ll1 + 1, lc0:lc1 + 1] = False
    cx0, cx1, x0, x1, ly0, ly1, y0, y1 = cfg["cal"]
    linhas = np.arange(rgb.shape[0])
    valores = y0 + (linhas - ly0) / (ly1 - ly0) * (y1 - y0)
    curvas = {}
    for ref, (lo, hi, t_ini) in FAIXAS18.items():
        ts, vs = [], []
        for c in range(c0 + 1, c1):
            t = x0 + (c - cx0) / (cx1 - cx0) * (x1 - x0)
            if t < t_ini:
                continue
            sel = m[:, c] & (valores >= lo) & (valores <= hi) & (linhas > l0) & (linhas < l1)
            if sel.any():
                ts.append(t)
                vs.append(np.median(valores[sel]))
        tt = np.arange(ts[0], 0.2501, 0.0005)   # comeca no primeiro ponto encontrado
        curvas[ref] = (tt, np.interp(tt, ts, vs))
    return curvas


def simuladas_completas(legenda):
    """Curvas simuladas inteiras (0 a 0,25 s): antes de T_FAIXAS, os pontos da extracao que segue
    cada curva (digitaliza_bitria_degraus.py); depois, as faixas (simuladas_por_faixa). Toda curva
    parte do repouso: tudo antes do ultimo ponto em zero (<= 1,5 rpm) vira zero; se a extracao nao
    chega ao zero, descartam-se os primeiros pontos que ficam mais de 1,5 rpm acima dos 10 seguintes
    (pulos para a curva vizinha) e, antes do primeiro ponto valido, usa-se a curva de referencia
    maior, sobreposta a esta no inicio da figura. Os trechos sem ponto sao ligados por retas."""
    faixas = simuladas_por_faixa(legenda)
    curvas = {}
    for ref in sorted(FAIXAS18, reverse=True):   # da maior para a menor (ver o caso sem zero abaixo)
        d = le_digit(f"g018_simulado_{ref:02d}rpm")
        d = d[np.argsort(d[:, 0])]
        ini = d[d[:, 0] < T_FAIXAS]
        zeros = np.where(ini[:, 1] <= 1.5)[0]
        if len(zeros):
            i0 = zeros[-1]
            ini = np.vstack([[0.0, 0.0], [ini[i0, 0], 0.0], ini[i0 + 1:]])
        else:
            while len(ini) > 10 and ini[0, 1] > ini[1:11, 1].min() + 1.5:
                ini = ini[1:]
            maiores = [r for r in curvas if r > ref]
            if maiores:
                # no inicio, esta curva fica sobreposta a de referencia maior (o controlador satura
                # igual nas duas) e so a de cima aparece na figura: usa-se esse trecho visivel
                t_sup, v_sup = curvas[min(maiores)]
                pre = np.column_stack([t_sup, v_sup])
                pre = pre[pre[:, 0] < ini[0, 0]]
                ini = np.vstack([pre, ini])
            else:
                ini = np.vstack([[0.0, 0.0], [ini[0, 0], 0.0], ini])
        tf, vf = faixas[ref]
        t = np.concatenate([ini[:, 0], tf[tf >= T_FAIXAS]])
        v = np.concatenate([ini[:, 1], vf[tf >= T_FAIXAS]])
        curvas[ref] = (t, v)
    return curvas


# --------------------------------------------------------------------------------------
# 1) Regime em malha aberta x Tabela 2
p("=== Malha aberta em regime: dispositivo x Tabela 2 (motor real) ===")
p(f"{'PWM %':>6}{'medido':>9}{'dispositivo':>13}{'modelo':>9}{'disp-med':>10}{'disp-mod':>10}")
pwms, med, disp, mod = [], [], [], []
for pwm in range(10, 101, 10):
    d = le(os.path.join(DISP, f"aberta_pwm{pwm:03d}.csv"))
    wd = d[-500:, 3].mean()
    wm = pwm * RPM_RODA_POR_PWM
    pwms.append(pwm); med.append(TABELA2[pwm]); disp.append(wd); mod.append(wm)
    p(f"{pwm:>6}{TABELA2[pwm]:>9.1f}{wd:>13.2f}{wm:>9.2f}{wd - TABELA2[pwm]:>+10.2f}{wd - wm:>+10.3f}")
pwms, med, disp, mod = map(np.array, (pwms, med, disp, mod))
alta = pwms >= 50
p(f"Dispositivo x modelo publicado: diferenca maxima {np.max(np.abs(disp - mod) / mod) * 100:.2f}%")
p(f"Dispositivo x motor real, PWM >= 50%: diferenca de {np.min((disp - med)[alta] / med[alta]) * 100:+.1f}% "
  f"a {np.max((disp - med)[alta] / med[alta]) * 100:+.1f}%")
p(f"Dispositivo x motor real, PWM 100%: {disp[-1]:.2f} contra {med[-1]:.1f} rpm "
  f"({(disp[-1] - med[-1]) / med[-1] * 100:+.2f}%)")

fig, ax = plt.subplots(figsize=(6.2, 3.4))
ax.plot(pwms, med, "o-", color="tab:blue", label="Motor real (Tabela 2 do artigo)")
ax.plot(pwms, disp, "s--", color="tab:orange", mfc="none", label="Dispositivo")
ax.set_xlabel("PWM (%)")
ax.set_ylabel("Velocidade da roda (rpm)")
ax.legend(loc="upper left")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "res_bitria_regime.pdf"))
fig.savefig(os.path.join(FIG, "res_bitria_regime.png"))
plt.close(fig)

# --------------------------------------------------------------------------------------
# 2) Degrau de 30 rpm (Fig. 22): curvas medidas no motor real x dispositivo
p("\n=== Degrau de 30 rpm (Fig. 22): motor real (medido) x dispositivo ===")


def caracteristicas(t, w, ref=30.0):
    i_lei = np.argmax(w > 0.5)
    janela = (t > 0.005) & (t < 0.12)
    i_pico = np.argmax(np.where(janela, w, -1))
    apos = t > t[i_pico]
    jan_vale = apos & (t < 0.2)
    vale = w[jan_vale].min() if jan_vale.any() else np.nan
    fora = np.where(np.abs(w - ref) > 0.05 * ref)[0]
    t_ac = t[fora[-1] + 1] if len(fora) and fora[-1] + 1 < len(t) else np.nan
    return {"primeira": t[i_lei], "pico": w[i_pico], "t_pico": t[i_pico], "vale": vale, "t5": t_ac}


resumo22 = {}
COR_DISP, COR_REAL, COR_SIM = "#c0392b", "#1f6fb4", "#2e8b57"   # dispositivo, motor real, simulacao
fig, eixos = plt.subplots(2, 1, figsize=(7.2, 4.8), sharex=True, sharey=True)
for ax, (rotulo, padrao, nome_art, cor) in zip(eixos, (
        ("ótimo", "fechada_otimo_30rpm_r*.csv", "g022_medido_otimo", None),
        ("de referência", "fechada_ref_30rpm_r*.csv", "g022_medido_referencia", None))):
    reps = repeticoes(padrao)
    t, w = media_reps(reps)
    dig = le_digit(nome_art)
    cd, cm = caracteristicas(t, w), caracteristicas(dig[:, 0], dig[:, 1])
    # diferenca RMS no intervalo em que as duas curvas existem, depois da primeira leitura
    tt = np.arange(0.02, 0.49, 0.001)
    dif = np.interp(tt, t, w) - np.interp(tt, dig[:, 0], dig[:, 1])
    tt2 = np.arange(0.15, 0.49, 0.001)
    dif2 = np.interp(tt2, t, w) - np.interp(tt2, dig[:, 0], dig[:, 1])
    resumo22[rotulo] = (cd, cm, np.sqrt(np.mean(dif ** 2)), np.sqrt(np.mean(dif2 ** 2)))
    p(f"PID {rotulo}: {len(reps)} repeticoes no dispositivo")
    p(f"   primeira leitura do encoder: medido {cm['primeira'] * 1e3:.1f} ms, dispositivo {cd['primeira'] * 1e3:.1f} ms")
    p(f"   pico: medido {cm['pico']:.2f} rpm em {cm['t_pico'] * 1e3:.0f} ms; dispositivo {cd['pico']:.2f} rpm em {cd['t_pico'] * 1e3:.0f} ms")
    p(f"   vale depois do pico: medido {cm['vale']:.2f} rpm; dispositivo {cd['vale']:.2f} rpm")
    p(f"   entra na faixa de 5%: medido {cm['t5'] * 1e3:.0f} ms; dispositivo {cd['t5'] * 1e3:.0f} ms")
    p(f"   diferenca RMS 20-490 ms: {resumo22[rotulo][2]:.2f} rpm; 150-490 ms: {resumo22[rotulo][3]:.2f} rpm")
    ax.axhline(30, color="0.55", lw=0.8, ls=":", zorder=1)
    ax.step(dig[:, 0], dig[:, 1], where="post", color=COR_REAL, lw=1.4, label="Motor real (medido no artigo)")
    ax.step(t, w, where="post", color=COR_DISP, lw=1.4, label="Dispositivo")
    ax.set_title(f"PID {rotulo}", fontsize=10, loc="left")
    ax.set_ylabel("Velocidade da roda (rpm)")
    ax.legend(loc="lower right", fontsize=8)
eixos[-1].set_xlabel("t (s)")
eixos[-1].set_xlim(0, 0.5)
eixos[-1].set_ylim(0, 36)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "res_bitria_30rpm.pdf"))
fig.savefig(os.path.join(FIG, "res_bitria_30rpm.png"))
plt.close(fig)

fig, eixos2 = plt.subplots(1, 2, figsize=(8.6, 3.2), sharex=True, sharey=True)
for ax, (rotulo, padrao, nome_art) in zip(eixos2, (
        ("ótimo", "fechada_otimo_30rpm_r*.csv", "g022_medido_otimo"),
        ("de referência", "fechada_ref_30rpm_r*.csv", "g022_medido_referencia"))):
    t, w = media_reps(repeticoes(padrao))
    dig = le_digit(nome_art)
    ax.axhline(30, color="0.55", lw=0.8, ls=":", zorder=1)
    ax.step(dig[:, 0], dig[:, 1], where="post", color=COR_REAL, lw=1.4, label="Motor real (artigo)")
    ax.step(t, w, where="post", color=COR_DISP, lw=1.4, label="Dispositivo")
    ax.set_title(f"PID {rotulo}", fontsize=12)
    ax.set_xlabel("t (s)")
    ax.legend(loc="lower right", fontsize=9)
eixos2[0].set_ylabel("Velocidade da roda (rpm)")
eixos2[0].set_xlim(0, 0.5)
eixos2[0].set_ylim(0, 36)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "res_bitria_30rpm_slide.pdf"))
fig.savefig(os.path.join(FIG, "res_bitria_30rpm_slide.png"))
plt.close(fig)

# NIAE (eq. 2): integral do erro absoluto normalizado, como no artigo; compara-se a razao
# entre os dois PIDs, que nao depende da janela usada.
p("\nNIAE (integral de |1 - w/wr| dt), janela de 0 a 1 s:")
niae = {}
for rotulo, padrao in (("referência", "fechada_ref_30rpm_r*.csv"), ("ótimo", "fechada_otimo_30rpm_r*.csv")):
    vals = [np.sum(np.abs(1 - r[:, 3] / 30.0)) * 1e-3 for r in repeticoes(padrao)]
    niae[rotulo] = np.mean(vals)
    p(f"   {rotulo}: {np.mean(vals):.4f} s (repeticoes {', '.join(f'{v:.4f}' for v in vals)})")
red_disp = (1 - niae["ótimo"] / niae["referência"]) * 100
p(f"   reducao do NIAE com o PID otimo: dispositivo {red_disp:.1f}%; artigo (motor real) 53,6% (0,996 -> 0,462)")

# --------------------------------------------------------------------------------------
# 3) Degraus de 5 a 60 rpm (Fig. 18)
p("\n=== Degraus de 5 a 60 rpm com o PID de referencia (Fig. 18) ===")
# caixa da legenda do artigo so abaixo da curva de 60 rpm (linhas 21 a 50), para nao cortar a curva
leg18 = (665, 784, 21, 50)
disp18 = {}
for ref in (5, 10, 20, 40, 60):
    reps = repeticoes(f"fechada_ref_{ref:02d}rpm_r*.csv")
    t, w = media_reps(reps)
    disp18[ref] = (t, w)
    reg = w[(t > 0.2) & (t < 0.25)].mean()
    pico = w[t < 0.25].max()
    p(f"   {ref:>2} rpm: dispositivo em 0,20-0,25 s {reg:6.2f} rpm, maximo ate 0,25 s {pico:6.2f} rpm")
sim18 = simuladas_completas(leg18)
for ref, (tt, vv) in sim18.items():
    p(f"   simulacao dos autores, {ref:>2} rpm: em 0,25 s {vv[-1]:5.2f} rpm (curva extraida da Fig. 18)")

# Dois paineis, sempre com o dispositivo: (a) x motor real; (b) x simulacao dos autores.
# Cada curva e um ensaio, com uma referencia (5, 10, 20, 40 e 60 rpm), como na Fig. 18 do artigo.
# TCC: paineis empilhados; slides: lado a lado.
for sufixo, (nl, nc, tam, tits) in {
        "": (2, 1, (7.2, 5.6), ("(a) Dispositivo e motor real, medido por Bitriá e Palacín (2022)",
                                "(b) Dispositivo e simulação de Bitriá e Palacín (2022)")),
        "_slide": (1, 2, (8.6, 3.4), ("Dispositivo × motor real (artigo)",
                                      "Dispositivo × simulação dos autores"))}.items():
    fig, eixos = plt.subplots(nl, nc, figsize=tam, sharex=True, sharey=True)
    lw = 1.5 if sufixo else 1.2
    camada(eixos[0], "g018", "azul", COR_REAL, legenda=leg18, grosso=bool(sufixo), lacuna=3)
    for ref, (tt, vv) in sim18.items():
        eixos[1].plot(tt, vv, color=COR_SIM, lw=lw, zorder=3)
    for ax in eixos:
        for ref, (t, w) in disp18.items():
            ax.step(t, w, where="post", color=COR_DISP, lw=lw, zorder=4)
        for ref in (5, 10, 20, 40, 60):
            ax.axhline(ref, color="0.6", lw=0.7, ls=":", zorder=1)
            ax.text(1.01, ref, f"{ref} rpm", transform=ax.get_yaxis_transform(), va="center",
                    ha="left", fontsize=7.5 if not sufixo else 8, color="0.3", clip_on=False)
        ax.set_xlim(0, 0.25)
        ax.set_ylim(-5, 64)
    eixos[0].plot([], [], color=COR_REAL, lw=2, label="Motor real (artigo)")
    eixos[1].plot([], [], color=COR_SIM, lw=2, label="Simulação dos autores")
    for ax, tit in zip(eixos, tits):
        ax.plot([], [], color=COR_DISP, lw=2, label="Dispositivo")
        ax.set_title(tit, fontsize=10 if nl > 1 else 11, loc="left" if nl > 1 else "center")
        ax.legend(loc="center right", fontsize=8, framealpha=0.95)   # faixa vazia entre 20 e 40 rpm
    if nl > 1:
        for ax in eixos:
            ax.set_ylabel("Velocidade (rpm)")
        eixos[-1].set_xlabel("t (s)")
    else:
        eixos[0].set_ylabel("Velocidade da roda (rpm)")
        for ax in eixos:
            ax.set_xlabel("t (s)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f"res_bitria_degraus{sufixo}.pdf"))
    fig.savefig(os.path.join(FIG, f"res_bitria_degraus{sufixo}.png"))
    plt.close(fig)

# --------------------------------------------------------------------------------------
# 3b) So o degrau de 10 rpm: dispositivo x motor real, dispositivo x simulacao e o erro no tempo
p("\n=== Degrau de 10 rpm (Fig. 18): dispositivo, motor real, simulacao e erro ===")
T_EXTR10 = 0.0525   # a partir daqui a extracao por continuidade da curva medida de 10 rpm esta certa
# Antes disso as curvas medidas de 5 e 10 rpm se cruzam; a de 10 rpm e lida trecho a trecho, pela
# mediana dos pixels azuis dentro da faixa de cada trecho (sobe em 24,5 ms, cai em 45 ms, volta
# em 53 ms; a outra linha baixa, em 8 rpm de 28 a 52 ms e depois em -3 rpm, e a de 5 rpm).
TRECHOS10 = [(0.0, 0.0245, -0.6, 1.6), (0.0245, 0.0450, 9.5, 11.5), (0.0450, T_EXTR10, 3.0, 5.0)]


def medida_10rpm():
    cfg = FIGURAS["g018"]
    rgb = np.asarray(Image.open(os.path.join(ART, "g018.jpg")).convert("RGB"))
    m = mascara_cor(rgb, CORES["azul"])
    c0, c1, l0, l1 = cfg["caixa"]
    cx0, cx1, x0, x1, ly0, ly1, y0, y1 = cfg["cal"]
    linhas = np.arange(rgb.shape[0])
    valores = y0 + (linhas - ly0) / (ly1 - ly0) * (y1 - y0)
    ts, vs = [], []
    for c in range(c0 + 1, c1):
        tc = x0 + (c - cx0) / (cx1 - cx0) * (x1 - x0)
        for ti, tf, lo, hi in TRECHOS10:
            if ti <= tc < tf:
                sel = m[:, c] & (valores >= lo) & (valores <= hi)
                if sel.any():
                    ts.append(tc)
                    vs.append(np.median(valores[sel]))
    ext = le_digit("g018_medido_10rpm")
    ext = ext[ext[:, 0] >= T_EXTR10]
    t = np.concatenate([[0.0], ts, ext[:, 0]])
    v = np.concatenate([[0.0], vs, ext[:, 1]])
    return t, v


def segura(t_amostras, t, v):
    """Valor da escada (t, v) nos instantes pedidos (mantem o ultimo valor, como o 'step' post)."""
    i = np.searchsorted(t, t_amostras, side="right") - 1
    return v[np.clip(i, 0, len(v) - 1)]


t_d, w_d = disp18[10]
t_r, w_r = medida_10rpm()
t_s, w_s = sim18[10]
tt = np.arange(0.0, 0.2501, 0.0005)
e_real = segura(tt, t_d, w_d) - segura(tt, t_r, w_r)
e_sim = segura(tt, t_d, w_d) - np.interp(tt, t_s, w_s)
jan = tt >= 0.02
rms_real, rms_sim = np.sqrt(np.mean(e_real[jan] ** 2)), np.sqrt(np.mean(e_sim[jan] ** 2))
jan2 = tt >= 0.10
p(f"   10 rpm, diferenca RMS de 20 a 250 ms: motor real {rms_real:.2f} rpm; simulacao {rms_sim:.2f} rpm")
p(f"   10 rpm, diferenca RMS de 100 a 250 ms: motor real {np.sqrt(np.mean(e_real[jan2] ** 2)):.2f} rpm; "
  f"simulacao {np.sqrt(np.mean(e_sim[jan2] ** 2)):.2f} rpm")
p(f"   10 rpm, em 200-250 ms: dispositivo {w_d[(t_d > 0.2) & (t_d < 0.25)].mean():.2f}; "
  f"motor real {segura(np.arange(0.2, 0.25, 0.0005), t_r, w_r).mean():.2f}; "
  f"simulacao {np.interp(np.arange(0.2, 0.25, 0.0005), t_s, w_s).mean():.2f} rpm")

# tabela para o texto: diferenca RMS de 20 a 250 ms em todas as referencias
p("   Tabela, diferenca RMS (20 a 250 ms) do dispositivo para o motor real e para a simulacao:")
for ref in (5, 10, 20, 40, 60):
    t_dr, w_dr = disp18[ref]
    if ref == 10:
        tr_, wr_ = t_r, w_r
    else:
        med = le_digit(f"g018_medido_{ref:02d}rpm")
        tr_, wr_ = med[:, 0], med[:, 1]
    sel = tr_ >= 0.02
    er = np.interp(tr_[sel], t_dr, w_dr) - wr_[sel] if ref != 10 else e_real[jan]
    ts_, ws_ = sim18[ref]
    es = segura(tt[jan], t_dr, w_dr) - np.interp(tt[jan], ts_, ws_)
    p(f"      {ref:>2} rpm: motor real {np.sqrt(np.mean(er ** 2)):.2f} rpm "
      f"({np.sqrt(np.mean(er ** 2)) / ref * 100:.0f}%); simulacao {np.sqrt(np.mean(es ** 2)):.2f} rpm "
      f"({np.sqrt(np.mean(es ** 2)) / ref * 100:.0f}%)")

# velocidade em regime (200 a 250 ms) do dispositivo, do motor real e da simulacao, por referencia.
# Motor real: mediana dos pixels azuis na faixa de cada referencia (a extracao por continuidade da
# curva de 60 rpm para em 0,21 s, na legenda do artigo; aqui a legenda so tira as linhas 21 a 50).
def regime_medido(ref, legenda=leg18):
    cfg = FIGURAS["g018"]
    rgb = np.asarray(Image.open(os.path.join(ART, "g018.jpg")).convert("RGB"))
    m = mascara_cor(rgb, CORES["azul"])
    lc0, lc1, ll0, ll1 = legenda
    m[ll0:ll1 + 1, lc0:lc1 + 1] = False
    c0, c1, l0, l1 = cfg["caixa"]
    cx0, cx1, x0, x1, ly0, ly1, y0, y1 = cfg["cal"]
    linhas = np.arange(rgb.shape[0])
    valores = y0 + (linhas - ly0) / (ly1 - ly0) * (y1 - y0)
    lo, hi = ref - 3.0, ref + 3.0
    vs = []
    for c in range(c0 + 1, c1):
        tc = x0 + (c - cx0) / (cx1 - cx0) * (x1 - x0)
        if 0.20 <= tc <= 0.25:
            sel = m[:, c] & (valores >= lo) & (valores <= hi) & (linhas > l0) & (linhas < l1)
            if sel.any():
                vs.append(np.median(valores[sel]))
    return float(np.mean(vs))


p("   Velocidade em regime (200 a 250 ms): dispositivo / motor real / simulacao")
REGIME18 = {}
for ref in (5, 10, 20, 40, 60):
    t_dr, w_dr = disp18[ref]
    ts_, ws_ = sim18[ref]
    g = np.arange(0.20, 0.25, 0.0005)
    REGIME18[ref] = (segura(g, t_dr, w_dr).mean(), regime_medido(ref), np.interp(g, ts_, ws_).mean())
    p(f"      {ref:>2} rpm: {REGIME18[ref][0]:6.2f} / {REGIME18[ref][1]:6.2f} / {REGIME18[ref][2]:6.2f} rpm")

for sufixo, (nl, nc, tam) in {"": (3, 1, (7.2, 7.4)), "_slide": (1, 3, (8.2, 3.0))}.items():
    fig, eixos = plt.subplots(nl, nc, figsize=tam, sharex=True)
    lw = 1.5 if sufixo else 1.3
    a, b, c = eixos
    for ax in (a, b):
        ax.axhline(10, color="0.6", lw=0.7, ls=":", zorder=1)
        ax.set_ylim(-4, 13)
    a.step(t_r, w_r, where="post", color=COR_REAL, lw=lw, label="Motor real (artigo)")
    b.plot(t_s, w_s, color=COR_SIM, lw=lw, label="Simulação dos autores")
    for ax in (a, b):
        ax.step(t_d, w_d, where="post", color=COR_DISP, lw=lw, label="Dispositivo")
        ax.legend(loc="lower right", fontsize=8, framealpha=0.95)
    c.axhline(0, color="0.4", lw=0.8)
    if sufixo:   # quadro estreito nos slides: rotulos curtos, no canto vazio de cima
        r1 = f"× motor real (RMS {rms_real:.2f} rpm)".replace(".", ",")
        r2 = f"× simulação (RMS {rms_sim:.2f} rpm)".replace(".", ",")
    else:
        r1 = f"Dispositivo − motor real (RMS {rms_real:.2f} rpm)".replace(".", ",")
        r2 = f"Dispositivo − simulação (RMS {rms_sim:.2f} rpm)".replace(".", ",")
    c.step(tt, e_real, where="post", color=COR_REAL, lw=1.1, label=r1)
    c.step(tt, e_sim, where="post", color=COR_SIM, lw=1.1, label=r2)
    if sufixo:
        c.set_ylim(-7, 9)
        c.legend(loc="upper right", fontsize=7.5, framealpha=0.95)
    else:
        c.set_ylim(-7, 7)
        c.legend(loc="lower right", fontsize=8, framealpha=0.95)
    tits = (("(a) Dispositivo e motor real, medido por Bitriá e Palacín (2022)",
             "(b) Dispositivo e simulação de Bitriá e Palacín (2022)",
             "(c) Diferença do dispositivo em relação a cada referência")
            if not sufixo else ("Dispositivo × motor real", "Dispositivo × simulação", "Diferença"))
    for ax, tit in zip(eixos, tits):
        ax.set_title(tit, fontsize=10 if not sufixo else 10.5, loc="left" if not sufixo else "center")
        ax.set_xlim(0, 0.25)
    if not sufixo:
        a.set_ylabel("Velocidade (rpm)")
        b.set_ylabel("Velocidade (rpm)")
        c.set_ylabel("Diferença (rpm)")
        c.set_xlabel("t (s)")
    else:
        a.set_ylabel("Velocidade da roda (rpm)")
        c.set_ylabel("Diferença (rpm)")
        for ax in eixos:
            ax.set_xlabel("t (s)")
            ax.set_xticks([0, 0.1, 0.2])
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, f"res_bitria_10rpm{sufixo}.pdf"))
    fig.savefig(os.path.join(FIG, f"res_bitria_10rpm{sufixo}.png"))
    plt.close(fig)

# --------------------------------------------------------------------------------------
# 4) Degrau de PWM 0 -> 100% em malha aberta (Fig. 14): forma da resposta
p("\n=== Degrau de PWM em malha aberta (Fig. 14) ===")
d = le(os.path.join(DISP, "degrau_aberta_100.csv"))
t, w = d[:, 1] * 1e-6, d[:, 3] * 64.0
med14 = le_digit("g014_medido")
mod14 = le_digit("g014_modelo_continuo")


def tau63(t, w, final):
    return t[np.argmax(w >= 0.632 * final)]


fin_d = w[t > 0.3].mean()
fin_m = med14[med14[:, 0] > 0.3, 1].mean()
p(f"   valor final: dispositivo {fin_d:.0f} rpm (motor); motor real na Fig. 14 {fin_m:.0f} rpm; "
  f"modelo publicado (eq. 5) a 12 V {GANHO_MODELO * 12 * 60 / (2 * np.pi):.0f} rpm; Tabela 2 a 100% {64.4 * 64:.0f} rpm")
p(f"   tempo ate 63% do final: dispositivo {tau63(t, w, fin_d) * 1e3:.1f} ms; motor real {tau63(med14[:, 0], med14[:, 1], fin_m) * 1e3:.1f} ms; "
  f"polo mecanico da eq. 5: {1e3 / 25.2:.1f} ms")
tt = np.arange(0.02, 0.399, 0.001)
dn = np.interp(tt, t, w / fin_d) - np.interp(tt, med14[:, 0], med14[:, 1] / fin_m)
p(f"   curvas normalizadas pelo valor final, 20-400 ms: diferenca RMS {np.sqrt(np.mean(dn ** 2)) * 100:.1f}% "
  f"(maxima {np.max(np.abs(dn)) * 100:.1f}%)")
fig, ax = plt.subplots(figsize=(6.2, 3.0))
ax.step(med14[:, 0], med14[:, 1] / fin_m, where="post", color="tab:blue", lw=1.5, label="Motor real (Fig. 14 do artigo)")
ax.step(t, w / fin_d, where="post", color="tab:orange", lw=1.3, ls="--", label="Dispositivo")
ax.set_xlim(0, 0.4)
ax.set_xlabel("t (s)")
ax.set_ylabel("Velocidade / valor final")
ax.legend(loc="lower right")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "res_bitria_aberta.pdf"))
fig.savefig(os.path.join(FIG, "res_bitria_aberta.png"))
plt.close(fig)

with open(os.path.join(DISP, "comparacao.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(saida) + "\n")
