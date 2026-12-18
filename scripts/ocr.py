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
from paginas import obter_pdf, renderizar, tem_paginas  # noqa: E402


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refazer", help="slug do livro cujo OCR deve ser refeito")
    a = ap.parse_args()
    feitos = sum(processar(p, m, refazer=(a.refazer == p.name)) for p, m in livros())
    print(f"{feitos} livro(s) processado(s).")


if __name__ == "__main__":
    main()
