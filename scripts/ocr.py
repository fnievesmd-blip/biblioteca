"""OCR dos livros novos, página por página.

Para cada livro em livros/<slug>/ com fonte.pdf (ou fonte_url no meta.yml) e sem pasta paginas/:
  1. converte o PDF em imagens a 300 dpi, cortando ao meio as imagens com duas páginas
  2. roda o Tesseract em paralelo
  3. grava paginas/0001.txt, paginas/0002.txt… (o texto que se revisa, página a página)
     relatorio_ocr.md (as páginas em que o OCR teve menos confiança)
     e confianca.json (as palavras duvidosas de cada página, para a página "Revisar")

O livro final (site, EPUB, PDF) é montado a partir das páginas por construir.py.

Uso:  python scripts/ocr.py                 # só livros novos
      python scripts/ocr.py --refazer SLUG  # refaz o OCR de um livro (apaga as correções!)
      python scripts/ocr.py --colunas SLUG 16,45
          # refaz só essas páginas, lendo cada coluna em separado (para quando o OCR mistura as duas;
          # serve para páginas com um fio vertical entre as colunas; apaga as correções delas!)
"""
import argparse
import concurrent.futures as cf
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import confianca  # noqa: E402
from comum import livros  # noqa: E402
from paginas import intervalo, ler, obter_pdf, renderizar, tem_paginas  # noqa: E402


def idioma_tesseract(meta):
    out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout
    inst = set(out.split()[1:])
    pedidos = str(meta.get("idioma", "spa")).split("+")
    faltam = [l for l in pedidos if l not in inst]
    if faltam:
        print(f"  aviso: idioma(s) do Tesseract não instalados: {', '.join(faltam)}")
    return "+".join([l for l in pedidos if l in inst] or ["eng"])


def ocr_pagina(args):
    """Roda o Tesseract numa imagem e devolve (texto, confiança média, palavras com nota e posição).
    Parágrafos separados por linha em branco, linhas por quebra simples."""
    imagem, lang = args
    tsv = subprocess.run(
        ["tesseract", str(imagem), "stdout", "-l", lang, "--psm", "3", "tsv"],
        capture_output=True, text=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"}).stdout
    paragrafos, confs, palavras, larg, alt = {}, [], [], 1, 1
    for linha in tsv.splitlines()[1:]:
        c = linha.split("\t")
        if c[0] == "1":
            larg, alt = int(c[8]) or 1, int(c[9]) or 1
        if len(c) < 12 or c[0] != "5" or not c[11].strip():
            continue
        paragrafos.setdefault((int(c[2]), int(c[3])), {}).setdefault(int(c[4]), []).append(c[11])
        try:
            confs.append(float(c[10]))
        except ValueError:
            continue
        x, y, w, h = map(int, c[6:10])
        palavras.append((c[11], confs[-1], *(round(1000 * v) for v in (x / larg, y / alt, w / larg, h / alt))))
    blocos = ["\n".join(" ".join(ls[n]) for n in sorted(ls)) for _, ls in sorted(paragrafos.items())]
    return "\n\n".join(blocos), (sum(confs) / len(confs) if confs else 0.0), palavras


def reconhecer(pasta, meta, tmp):
    """OCR do livro inteiro: lista de (texto, confiança, palavras), uma por página. None se não há PDF."""
    pdf = obter_pdf(pasta, meta, tmp)
    if not pdf:
        return None
    print(f"- {pasta.name}: convertendo páginas em imagem…")
    imagens = renderizar(pdf, Path(tmp) / "img", meta, dpi=meta.get("dpi", 300))
    lang = idioma_tesseract(meta)
    print(f"  OCR ({lang}) de {len(imagens)} páginas em {os.cpu_count()} núcleos…")
    with cf.ProcessPoolExecutor() as ex:
        return list(ex.map(ocr_pagina, [(im, lang) for im in imagens], chunksize=2))


def processar(pasta, meta, refazer=False):
    if meta.get("ocr") is False:
        return False  # texto montado por outro script (ex.: Año Cristiano)
    if tem_paginas(pasta) and not refazer:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        resultados = reconhecer(pasta, meta, tmp)
    if resultados is None:
        if not (pasta / "texto.md").exists():
            print(f"- {pasta.name}: sem fonte.pdf nem fonte_url, pulando")
        return False  # livro importado de EPUB, sem escaneamento

    destino = pasta / "paginas"
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir()
    confs = []
    for n, (texto, conf, _) in enumerate(resultados, start=1):
        (destino / f"{n:04d}.txt").write_text(texto.strip() + "\n", encoding="utf-8")
        if texto.strip():
            confs.append((conf, n))
    confianca.gravar(pasta, {n: (c, ws) for n, (_, c, ws) in enumerate(resultados, start=1)},
                     {n: t for n, (t, _, _) in enumerate(resultados, start=1)})
    for velho in ("ocr_bruto.txt", "texto.md"):
        (pasta / velho).unlink(missing_ok=True)

    media = sum(c for c, _ in confs) / len(confs) if confs else 0
    rel = [f"# Relatório do OCR — {meta.get('titulo', pasta.name)}", "",
           f"Confiança média do Tesseract: **{media:.1f}%** em {len(confs)} páginas com texto.", "",
           "Páginas com menor confiança (comece a revisão por elas):", "",
           "| Página | Confiança |", "|---|---|"]
    rel += [f"| {p} | {c:.1f}% |" for c, p in sorted(confs)[:25]]
    (pasta / "relatorio_ocr.md").write_text("\n".join(rel) + "\n", encoding="utf-8")
    print(f"  ok — {len(resultados)} páginas, confiança média {media:.1f}%")
    return True


def separar_colunas(imagem, destino):
    """Duas cópias da página, cada uma com uma só coluna (a outra em branco, para manter as posições).
    O cabeçalho, acima do fio que divide as colunas, fica na primeira. None se não acha o fio."""
    import numpy as np
    from PIL import Image
    a = np.array(Image.open(imagem).convert("L"))
    alt, larg = a.shape
    escuro = a < 128
    ini, fim, faixa = int(larg * .38), int(larg * .62), 60
    # fio: o lugar em que mais faixas horizontais têm um traço vertical contínuo (nenhuma letra
    # é tão alta); a tolerância de 25 pixels aceita fio inclinado
    tracos = [(y, ini + int(i)) for y in range(0, alt - faixa, faixa)
              for i in np.flatnonzero(escuro[y:y + faixa, ini:fim].sum(0) >= faixa * .8)]
    if not tracos:
        return None
    centro = max({x for _, x in tracos}, key=lambda c: len({y for y, x in tracos if abs(x - c) <= 25}))
    do_fio = {y: x for y, x in tracos if abs(x - centro) <= 25}
    if len(do_fio) * faixa < alt * .35:
        return None
    x = do_fio[min(do_fio)]
    # o corpo começa no espaço em branco depois da primeira linha (o cabeçalho), ou onde o fio começa
    linhas = np.delete(escuro, slice(centro - 25, centro + 26), 1).sum(1) > 8
    y = next((i for i in range(alt) if linhas[i:i + 12].all()), 0)   # 12 linhas seguidas: não é um cisco
    while y < alt and linhas[y:y + 6].any():
        y += 1
    topo = min(y, min(do_fio))
    esq, dir_ = a.copy(), a.copy()
    dir_[:topo] = 255
    for y in range(0, alt, faixa):
        x = do_fio.get(y, x)
        de = max(y, topo)
        esq[de:y + faixa, x - 6:] = 255
        dir_[de:y + faixa, :x + 7] = 255
    saida = []
    for nome, m in (("e", esq), ("d", dir_)):
        saida.append(Path(destino) / f"{Path(imagem).stem}-{nome}.png")
        Image.fromarray(m).save(saida[-1])
    return saida


def refazer_colunas(pasta, meta, numeros):
    textos, novos = dict(ler(pasta)), {}
    with tempfile.TemporaryDirectory() as tmp:
        imagens = renderizar(obter_pdf(pasta, meta, tmp), Path(tmp) / "img", meta, dpi=meta.get("dpi", 300))
        lang = idioma_tesseract(meta)
        for n in sorted(numeros):
            partes = separar_colunas(imagens[n - 1], tmp)
            if not partes:
                print(f"  página {n}: não achei o fio entre as colunas, pulando")
                continue
            lidas = [ocr_pagina((p, lang)) for p in partes]
            palavras = [w for _, _, ws in lidas for w in ws]
            novos[n] = (sum(w[1] for w in palavras) / max(1, len(palavras)), palavras)
            textos[n] = "\n\n".join(t.strip() for t, _, _ in lidas) + "\n"
            (pasta / "paginas" / f"{n:04d}.txt").write_text(textos[n], encoding="utf-8")
            print(f"  página {n}: refeita, confiança {novos[n][0]:.1f}%")
    confianca.atualizar(pasta, novos, textos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refazer", help="slug do livro cujo OCR deve ser refeito")
    ap.add_argument("--colunas", nargs=2, metavar=("SLUG", "PÁGINAS"), help="refaz páginas lendo coluna por coluna")
    a = ap.parse_args()
    if a.colunas:
        for p, m in livros():
            if p.name == a.colunas[0]:
                refazer_colunas(p, m, intervalo(a.colunas[1]))
        return
    feitos = sum(processar(p, m, refazer=(a.refazer == p.name)) for p, m in livros())
    print(f"{feitos} livro(s) processado(s).")


if __name__ == "__main__":
    main()
