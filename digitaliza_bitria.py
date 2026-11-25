"""Extrai das figuras de Bitria e Palacin (Sensors 22(20), 7817, 2022) as curvas MEDIDAS.

As figuras sao do MATLAB, com as cores padrao (azul 0,114,189; laranja 217,83,25;
amarelo 237,177,32). A escala de cada eixo foi calibrada pelas linhas de grade, que caem
nas marcas impressas na figura (posicoes em pixels medidas na imagem e conferidas com as
demais linhas de grade, com erro de ate 1 pixel). Para cada coluna de pixels, a curva e a
mediana das linhas com a cor dela. A resolucao da extracao e de um pixel (cerca de 0,7 ms
e 0,14 rpm na Fig. 22).

Uso: python digitaliza_bitria.py <pasta das figuras> <pasta de saida>
"""
import csv
import os
import sys

import numpy as np
from PIL import Image

CORES = {
    "azul": (0, 114, 189),
    "laranja": (217, 83, 25),
    "amarelo": (237, 177, 32),
}

# Figura: calibracao (coluna em x0, coluna em x1, x0, x1, linha em y0, linha em y1, y0, y1),
# caixa dos eixos em pixels (col0, col1, lin0, lin1) e regiao da legenda a ignorar, em pixels.
FIGURAS = {
    "g014": {"cal": (44, 725, 0.0, 0.4, 242, 40, 0.0, 3000.0), "caixa": (45, 725, 6, 242),
             "legenda": (575, 725, 150, 205),
             "curvas": {"medido": "azul", "modelo_continuo": "laranja", "modelo_discreto": "amarelo"}},
    "g022": {"cal": (28, 782.5, 0.0, 0.5, 255, 44, 0.0, 30.0), "caixa": (28, 782, 9, 255),
             "legenda": (595, 782, 195, 255),
             "curvas": {"medido_otimo": "azul", "medido_referencia": "amarelo"}},
    "g018": {"cal": (33, 784, 0.0, 0.25, 267, 7, 0.0, 60.0), "caixa": (33, 784, 7, 310),
             "legenda": (665, 784, 7, 50),
             "curvas": {"medido": "azul", "simulado": "amarelo"}},
}


def para_dados(cfg, col, lin):
    cx0, cx1, x0, x1, ly0, ly1, y0, y1 = cfg["cal"]
    return (x0 + (col - cx0) / (cx1 - cx0) * (x1 - x0),
            y0 + (lin - ly0) / (ly1 - ly0) * (y1 - y0))


def mascara_cor(rgb, cor, tol=55):
    d = np.sqrt(((rgb.astype(float) - np.array(cor)) ** 2).sum(axis=2))
    return d < tol


def extrai(img, nome, cfg):
    rgb = np.asarray(img.convert("RGB"))
    c0, c1, l0, l1 = cfg["caixa"]
    lc0, lc1, ll0, ll1 = cfg["legenda"]
    res = {}
    for curva, cor in cfg["curvas"].items():
        m = mascara_cor(rgb, CORES[cor])
        # so dentro da caixa, sem a legenda
        m[:l0 + 1, :] = False
        m[l1:, :] = False
        m[:, :c0 + 1] = False
        m[:, c1:] = False
        m[ll0:ll1 + 1, lc0:lc1 + 1] = False
        pts = []
        for c in range(c0, c1 + 1):
            ys = np.where(m[:, c])[0]
            if len(ys) == 0:
                continue
            t, v = para_dados(cfg, c, np.median(ys))
            pts.append((t, v, ys.min(), ys.max()))
        res[curva] = np.array(pts)
    return res, (c0, c1, l0, l1)


def main():
    pasta, saida = sys.argv[1], sys.argv[2]
    os.makedirs(saida, exist_ok=True)
    for nome, cfg in FIGURAS.items():
        img = Image.open(os.path.join(pasta, nome + ".jpg"))
        res, caixa = extrai(img, nome, cfg)
        print(nome, "caixa dos eixos (col0, col1, lin0, lin1):", caixa)
        for curva, pts in res.items():
            arq = os.path.join(saida, f"{nome}_{curva}.csv")
            with open(arq, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow([f"# {nome} {curva}; calibracao {cfg['cal']}"])
                w.writerow(["t_s", "valor"])
                for t, v, _, _ in pts:
                    w.writerow([f"{t:.5f}", f"{v:.4f}"])
            print(f"  {curva}: {len(pts)} colunas")


if __name__ == "__main__":
    main()
