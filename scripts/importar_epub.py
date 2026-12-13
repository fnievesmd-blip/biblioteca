"""Importa um EPUB já corrigido como texto.md de um livro (pula o OCR).

Uso:  python scripts/importar_epub.py arquivo.epub livros/<slug>

Remove capa, imagens, âncoras e atributos de estilo; junta o título do capítulo ao
"CAPÍTULO X." quando ele vem no parágrafo seguinte; mantém as notas de rodapé.
"""
import re
import subprocess
import sys
from pathlib import Path


def maiusculo(p):
    letras = [c for c in p if c.isalpha()]
    return bool(letras) and sum(c.isupper() for c in letras) / len(letras) > 0.7


def converter(epub):
    md = subprocess.run(["pandoc", str(epub), "-t", "markdown-smart-raw_html-native_divs-native_spans",
                         "--wrap=none"], capture_output=True, text=True, check=True).stdout
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?", "", md)           # imagens
    md = re.sub(r"\[\]\{[^}]*\}", "", md)                              # âncoras vazias
    md = re.sub(r"^(#+ .*?)\s*\{[^}]*\}\s*$", r"\1", md, flags=re.M)   # atributos de títulos
    md = re.sub(r"\[([^\]]*)\]\{[^}]*\}", r"\1", md)                   # spans com classe
    md = re.sub(r"^:::.*$", "", md, flags=re.M)                        # divs

    blocos = [b.strip() for b in re.split(r"\n\s*\n", md) if b.strip()]
    # descarta a portada: tudo antes do primeiro título
    while blocos and not blocos[0].startswith("#"):
        blocos.pop(0)
    out, i = [], 0
    while i < len(blocos):
        b = blocos[i]
        if b.startswith("#") and "\n" in b:
            # título e subtítulo no mesmo bloco: "## CAPÍTULO I.\nCuál sea…"
            cab, resto = b.split("\n", 1)
            if len(resto) < 220 and not resto.startswith("#"):
                b = f"{cab.rstrip('.')}. — {resto.strip().strip('*').rstrip('.')}"
            else:
                b = cab + "\n\n" + resto
        elif b.startswith("#") and i + 1 < len(blocos):
            prox = blocos[i + 1]
            if (not prox.startswith(("#", "[^")) and len(prox) < 160 and maiusculo(prox)):
                b = f"{b.rstrip('.')}. — {prox.strip('*').rstrip('.')}"
                i += 1
        out.append(b)
        i += 1
    return "\n\n".join(out) + "\n"


if __name__ == "__main__":
    epub, pasta = Path(sys.argv[1]), Path(sys.argv[2])
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "texto.md").write_text(converter(epub), encoding="utf-8")
    print(f"{pasta}/texto.md criado")
