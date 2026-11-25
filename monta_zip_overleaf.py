"""Monta um zip unico para subir no Overleaf: os dois capitulos, todas as imagens que eles usam
(nos caminhos Cap03/imgs e Cap04/imgs) e o arquivo .bib.

Uso (na pasta tcc):  python monta_zip_overleaf.py
"""
import io
import os
import re
import zipfile

SAIDA = "tcc_overleaf_atualizado.zip"
CAPITULOS = (("latex_introducao.tex", "figuras"),
             ("latex_fundamentacao.tex", "figuras"),
             ("latex_metodologia_completa.tex", "metodologia_enxuta"),
             ("latex_resultados.tex", "entrega_resultados"),
             ("latex_conclusao.tex", "figuras"))
RE_IMG = re.compile(r"\\includegraphics\[[^\]]*\]\{([^}]+)\}")

arquivos = {}
for tex, pasta_img in CAPITULOS:
    texto = io.open(tex, encoding="utf-8").read()
    arquivos[tex] = tex
    for img in RE_IMG.findall(texto):
        origem = os.path.join(pasta_img, img)
        if not os.path.exists(origem):
            origem = os.path.join("figuras", os.path.basename(img))
        if not os.path.exists(origem):
            raise SystemExit(f"imagem nao encontrada: {img}")
        arquivos[img] = origem
arquivos["referencias_introducao.bib"] = "referencias_introducao.bib"
arquivos["Simbolos.tex"] = "Simbolos.tex"
arquivos["latex_resumo.tex"] = "latex_resumo.tex"

def png_rapido(origem):
    """PNG em RGB de 8 bits, sem transparencia e nao entrelacado: o pdfLaTeX copia esse
    formato direto para o PDF, sem decodificar; com canal alfa ele decodifica a imagem
    inteira a cada compilacao, o que deixa a compilacao no Overleaf lenta."""
    from PIL import Image

    im = Image.open(origem)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        fundo = Image.new("RGB", im.size, "white")
        fundo.paste(im, mask=im.split()[3])
        im = fundo
    elif im.mode != "RGB":
        im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


with zipfile.ZipFile(SAIDA, "w", zipfile.ZIP_DEFLATED) as z:
    for destino, origem in sorted(arquivos.items()):
        if destino.lower().endswith(".png"):
            z.writestr(destino, png_rapido(origem))
        else:
            z.write(origem, destino)
for nome in sorted(arquivos):
    print(nome)
print(f"{len(arquivos)} arquivos -> {SAIDA} ({os.path.getsize(SAIDA) // 1024} kB)")
