"""Extrai SEPARADAMENTE as 5 curvas (5, 10, 20, 40 e 60 rpm) da Fig. 18 de Bitria e Palacin (2022).

O digitaliza_bitria.py guarda, por coluna de pixels, a mediana de todos os pixels de uma cor, o que
mistura os cinco degraus. Aqui cada degrau e seguido pela continuidade: as curvas partem de t = 0,20 s,
onde estao separadas, e sao acompanhadas coluna a coluna para tras (ate t = 0) e para frente (ate
0,25 s). Em cada coluna, os pixels da cor formam grupos (trechos verticais contiguos); cada curva fica
com o grupo mais proximo do valor anterior. Um grupo alto e um trecho vertical da escada: a curva passa
para a outra ponta dele. Mesma calibracao e mesma tolerancia de cor do digitaliza_bitria.py.

Uso: python digitaliza_bitria_degraus.py   (gera capturas/bitria_artigo/digitalizado/g018_<curva>_<ref>rpm.csv
     e capturas/bitria_artigo/digitalizado/g018_conferencia.png, com as curvas extraidas sobre a figura)
"""
import csv
import os

import numpy as np
from PIL import Image, ImageDraw

from digitaliza_bitria import CORES, FIGURAS, mascara_cor, para_dados

ART = "capturas/bitria_artigo"
SAIDA = os.path.join(ART, "digitalizado")
REFS = (5, 10, 20, 40, 60)
T_SEMENTE = 0.20
SALTO_MAX = 2.0     # rpm: maior distancia aceita entre colunas vizinhas fora de um trecho vertical


def grupos_por_coluna(m, cfg):
    """Para cada coluna, lista de (valor_central, valor_min, valor_max) dos trechos contiguos."""
    c0, c1, _, _ = cfg["caixa"]
    res = {}
    for c in range(c0, c1 + 1):
        ys = np.where(m[:, c])[0]
        gs = []
        if len(ys):
            ini = ys[0]
            for a, b in zip(ys[:-1], ys[1:]):
                if b - a > 2:
                    gs.append((ini, a))
                    ini = b
            gs.append((ini, ys[-1]))
        vals = []
        for a, b in gs:
            _, v_a = para_dados(cfg, c, a)
            _, v_b = para_dados(cfg, c, b)
            _, v_m = para_dados(cfg, c, (a + b) / 2)
            vals.append((v_m, min(v_a, v_b), max(v_a, v_b)))
        res[c] = vals
    return res


def segue(grupos, c_ini, c_fim, passo, v_ini):
    """Segue uma curva de c_ini ate c_fim; devolve {coluna: valor} (sem valor onde nao achou)."""
    out, v = {}, v_ini
    for c in range(c_ini, c_fim + passo, passo):
        melhor, dist = None, None
        for vm, lo, hi in grupos.get(c, []):
            if lo - 0.6 <= v <= hi + 0.6 and hi - lo > 1.5:
                # trecho vertical da escada que contem o valor atual: vai para a outra ponta
                novo = lo if abs(v - hi) < abs(v - lo) else hi
                d = 0.0
            else:
                novo, d = vm, abs(vm - v)
            if dist is None or d < dist:
                melhor, dist = novo, d
        if melhor is not None and dist <= SALTO_MAX:
            v = melhor
            out[c] = v
    return out


def coluna(cfg, t):
    cx0, cx1, x0, x1 = cfg["cal"][:4]
    return int(round(cx0 + (t - x0) / (x1 - x0) * (cx1 - cx0)))


def main():
    cfg = FIGURAS["g018"]
    img = Image.open(os.path.join(ART, "g018.jpg"))
    rgb = np.asarray(img.convert("RGB"))
    c0, c1, l0, l1 = cfg["caixa"]
    lc0, lc1, ll0, ll1 = cfg["legenda"]
    confs = {}
    cores_conf = {5: (230, 0, 0), 10: (0, 160, 0), 20: (160, 0, 200), 40: (0, 0, 0), 60: (255, 0, 160)}
    cs = coluna(cfg, T_SEMENTE)
    for curva, cor in cfg["curvas"].items():
        m = mascara_cor(rgb, CORES[cor])
        m[:l0 + 1, :] = False
        m[l1:, :] = False
        m[:, :c0 + 1] = False
        m[:, c1:] = False
        m[ll0:ll1 + 1, lc0:lc1 + 1] = False
        grupos = grupos_por_coluna(m, cfg)
        conf = Image.fromarray((np.asarray(img.convert("RGB")) * 0.35 + 165).astype(np.uint8))
        desenho = ImageDraw.Draw(conf)
        confs[curva] = conf
        for ref in REFS:
            # semente: coluna mais proxima de t = 0,20 s em que ha um grupo perto do valor final
            # (as curvas simuladas ficam escondidas sob as medidas em parte do eixo)
            semente = None
            for desloc in range(0, 200):
                for c in (cs - desloc, cs + desloc):
                    perto = [g[0] for g in grupos.get(c, []) if abs(g[0] - ref) < 2.5 and g[2] - g[1] < 1.5]
                    if perto and semente is None:
                        semente = (c, min(perto, key=lambda v: abs(v - ref)))
                if semente:
                    break
            assert semente, (curva, ref)
            cs_ref, v0 = semente
            pts = {**segue(grupos, cs_ref, c0 + 1, -1, v0), **segue(grupos, cs_ref, c1 - 1, +1, v0)}
            cols = sorted(pts)
            arq = os.path.join(SAIDA, f"g018_{curva}_{ref:02d}rpm.csv")
            with open(arq, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow([f"# g018 {curva}, degrau de {ref} rpm, seguido por continuidade a partir de t = {T_SEMENTE} s"])
                w.writerow(["t_s", "valor"])
                for c in cols:
                    t, _ = para_dados(cfg, c, 0)
                    w.writerow([f"{t:.5f}", f"{pts[c]:.4f}"])
            # conferencia: desenha a curva extraida sobre a figura original
            cx0, cx1, x0, x1, ly0, ly1, y0, y1 = cfg["cal"]
            xy = [(c, ly0 + (pts[c] - y0) / (y1 - y0) * (ly1 - ly0)) for c in cols]
            for (xa, ya), (xb, yb) in zip(xy[:-1], xy[1:]):
                if xb - xa == 1:   # so liga colunas vizinhas (lacunas ficam em branco)
                    desenho.line([(xa, ya), (xb, yb)], fill=cores_conf[ref], width=2)
            cobertura = len(cols) / (c1 - c0 - 1) * 100
            print(f"{curva:9s} {ref:2d} rpm: semente {v0:5.1f}; {len(cols)} colunas ({cobertura:.0f}% do eixo)")
    for curva, conf in confs.items():
        conf = conf.resize((conf.width * 2, conf.height * 2), Image.NEAREST)
        conf.save(os.path.join(SAIDA, f"g018_conferencia_{curva}.png"))


if __name__ == "__main__":
    main()
