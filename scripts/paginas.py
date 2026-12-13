"""Páginas de um livro: conversão do PDF em imagens (com corte de páginas duplas)
e leitura/gravação do texto página por página (livros/<slug>/paginas/NNNN.txt).

A numeração NNNN é a das páginas que o revisor vê: depois de cortar as imagens
com duas páginas, cada metade vira uma página.
"""
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path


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


def renderizar(pdf, destino, meta, dpi=300, formato="png", largura_max=None):
    """Converte o PDF em imagens destino/NNNN.<formato>, uma por página do livro.
    Devolve a lista de caminhos em ordem."""
    from PIL import Image
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", str(pdf), f"{tmp}/p"], check=True)
        brutas = sorted(Path(tmp).glob("p-*.png"), key=lambda p: int(re.findall(r"\d+", p.stem)[-1]))
        saida, n = [], 0
        for im in brutas:
            with Image.open(im) as img:
                w, h = img.size
                duplas = meta.get("paginas_duplas")
                if duplas is True or (duplas is not False and w > h * 1.15):
                    partes = [img.crop((0, 0, w // 2, h)), img.crop((w // 2, 0, w, h))]
                else:
                    partes = [img.copy()]
            for parte in partes:
                n += 1
                if largura_max and parte.width > largura_max:
                    parte = parte.resize((largura_max, round(parte.height * largura_max / parte.width)))
                caminho = destino / f"{n:04d}.{formato}"
                if formato == "jpg":
                    parte.convert("L").save(caminho, quality=62, optimize=False, progressive=True)
                else:
                    parte.save(caminho)
                saida.append(caminho)
    return saida


def intervalo(spec):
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


def ler(pasta):
    """[(n, texto)] das páginas do livro, em ordem."""
    d = Path(pasta) / "paginas"
    return [(int(f.stem), f.read_text(encoding="utf-8")) for f in sorted(d.glob("*.txt"))]


def tem_paginas(pasta):
    return (Path(pasta) / "paginas").is_dir() and any((Path(pasta) / "paginas").glob("*.txt"))
