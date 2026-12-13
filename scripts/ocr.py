"""OCR dos livros que ainda não têm texto.md.

Para cada livro em livros/<slug>/ com fonte.pdf (ou fonte_url no meta.yml) e sem texto.md:
  1. converte as páginas em imagem (pdftoppm, 300 dpi, tons de cinza)
  2. roda o Tesseract em paralelo, guardando parágrafos e confiança de cada palavra
  3. grava ocr_bruto.txt (texto por página), relatorio_ocr.md (páginas mais duvidosas)
  4. chama limpar.py para gerar texto.md, que é o arquivo que se revisa à mão

Uso:  python scripts/ocr.py                 # só livros novos
      python scripts/ocr.py --refazer SLUG  # refaz o OCR de um livro (sobrescreve texto.md)
"""
import argparse
import concurrent.futures as cf
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from comum import livros  # noqa: E402
from limpar import limpar  # noqa: E402

MARCA = "<<<PAGINA {}>>>"


def idiomas_instalados():
    out = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout
    return set(out.split()[1:]) if out else set()


def idioma_tesseract(meta):
    pedidos = str(meta.get("idioma", "spa")).split("+")
    inst = idiomas_instalados()
    ok = [l for l in pedidos if l in inst]
    faltam = [l for l in pedidos if l not in inst]
    if faltam:
        print(f"  aviso: idioma(s) do Tesseract não instalados: {', '.join(faltam)}")
    return "+".join(ok or ["eng"])


def obter_pdf(pasta, meta, tmp):
    local = pasta / "fonte.pdf"
    if local.exists():
        return local
    url = meta.get("fonte_url")
    if url:
        destino = Path(tmp) / "fonte.pdf"
        print(f"  baixando {url}")
        urllib.request.urlretrieve(url, destino)
        return destino
    return None


def numero_paginas(pdf):
    out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    m = re.search(r"Pages:\s+(\d+)", out)
    return int(m.group(1)) if m else 0


def paginas_ignoradas(spec):
    """'1-4, 610' -> {1,2,3,4,610}"""
    res = set()
    for parte in str(spec or "").replace(" ", "").split(","):
        if not parte:
            continue
        if "-" in parte:
            a, b = parte.split("-")
            res.update(range(int(a), int(b) + 1))
        else:
            res.add(int(parte))
    return res


def dividir_duplas(imagens, meta):
    """Escaneamentos com duas páginas por imagem (livro aberto) são cortados ao meio,
    para que cabeçalhos, números de página e parágrafos fiquem na ordem certa."""
    if meta.get("paginas_duplas") is False:
        return imagens
    from PIL import Image
    res = []
    for im in imagens:
        with Image.open(im) as img:
            w, h = img.size
            if w > h * 1.15 or meta.get("paginas_duplas") is True:
                for lado, caixa in (("a", (0, 0, w // 2, h)), ("b", (w // 2, 0, w, h))):
                    destino = im.with_name(f"{im.stem}{lado}.png")
                    img.crop(caixa).save(destino)
                    res.append(destino)
            else:
                res.append(im)
    return res


def ocr_pagina(args):
    """Roda o Tesseract numa imagem e devolve (texto, confiança média)."""
    imagem, lang = args
    tsv = subprocess.run(
        ["tesseract", str(imagem), "stdout", "-l", lang, "--psm", "3", "tsv"],
        capture_output=True, text=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"}).stdout
    paragrafos = {}  # (bloco, par) -> {linha: [palavras]}
    confs = []
    for linha in tsv.splitlines()[1:]:
        c = linha.split("\t")
        if len(c) < 12 or c[0] != "5":
            continue
        palavra = c[11]
        if not palavra.strip():
            continue
        chave = (int(c[2]), int(c[3]))
        paragrafos.setdefault(chave, {}).setdefault(int(c[4]), []).append(palavra)
        try:
            confs.append(float(c[10]))
        except ValueError:
            pass
    blocos = []
    for chave in sorted(paragrafos):
        linhas = paragrafos[chave]
        blocos.append("\n".join(" ".join(linhas[n]) for n in sorted(linhas)))
    conf = sum(confs) / len(confs) if confs else 0.0
    return "\n\n".join(blocos), conf


def texto_existente(pdf, n):
    """Usa a camada de texto que o PDF já tem (ocr_existente: true no meta)."""
    paginas = []
    for i in range(1, n + 1):
        t = subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), str(pdf), "-"],
                           capture_output=True, text=True).stdout
        # na camada de texto, parágrafo costuma ser linha em branco ou recuo
        paginas.append((t.strip(), 100.0))
    return paginas


def processar(pasta, meta, refazer=False):
    if (pasta / "texto.md").exists() and not refazer:
        return False
    with tempfile.TemporaryDirectory() as tmp:
        pdf = obter_pdf(pasta, meta, tmp)
        if not pdf:
            print(f"- {pasta.name}: sem fonte.pdf nem fonte_url, pulando")
            return False
        n = numero_paginas(pdf)
        print(f"- {pasta.name}: {n} páginas")
        if meta.get("ocr_existente"):
            resultados = texto_existente(pdf, n)
        else:
            lang = idioma_tesseract(meta)
            print(f"  convertendo páginas em imagem…")
            subprocess.run(["pdftoppm", "-r", str(meta.get("dpi", 300)), "-gray", "-png",
                            str(pdf), f"{tmp}/p"], check=True)
            imagens = dividir_duplas(sorted(Path(tmp).glob("p-*.png")), meta)
            print(f"  OCR ({lang}) em {os.cpu_count()} núcleos…")
            with cf.ProcessPoolExecutor() as ex:
                resultados = list(ex.map(ocr_pagina, [(im, lang) for im in imagens], chunksize=2))

    ignorar = paginas_ignoradas(meta.get("paginas_ignorar"))
    partes, confs = [], []
    for i, (texto, conf) in enumerate(resultados, start=1):
        if i in ignorar:
            continue
        partes.append(f"{MARCA.format(i)}\n\n{texto}")
        if texto.strip():
            confs.append((conf, i))
    bruto = "\n\n".join(partes) + "\n"
    (pasta / "ocr_bruto.txt").write_text(bruto, encoding="utf-8")

    # relatório: páginas com menor confiança primeiro (por onde começar a revisão)
    piores = sorted(confs)[:25]
    media = sum(c for c, _ in confs) / len(confs) if confs else 0
    rel = [f"# Relatório do OCR — {meta.get('titulo', pasta.name)}", "",
           f"Confiança média do Tesseract: **{media:.1f}%** em {len(confs)} páginas com texto.", "",
           "Páginas com menor confiança (comece a revisão por elas):", "",
           "| Página do PDF | Confiança |", "|---|---|"]
    rel += [f"| {p} | {c:.1f}% |" for c, p in piores]
    (pasta / "relatorio_ocr.md").write_text("\n".join(rel) + "\n", encoding="utf-8")

    (pasta / "texto.md").write_text(limpar(bruto, meta), encoding="utf-8")
    print(f"  ok — confiança média {media:.1f}%")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refazer", help="slug do livro cujo OCR deve ser refeito")
    a = ap.parse_args()
    feitos = 0
    for pasta, meta in livros():
        feitos += processar(pasta, meta, refazer=(a.refazer == pasta.name))
    print(f"{feitos} livro(s) processado(s).")


if __name__ == "__main__":
    main()
