"""Funções compartilhadas pelos scripts da biblioteca."""
from pathlib import Path
import yaml

RAIZ = Path(__file__).resolve().parent.parent
LIVROS = RAIZ / "livros"


def carregar_yaml(caminho):
    with open(caminho, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def config():
    return carregar_yaml(RAIZ / "biblioteca.yml")


def livros():
    """Devolve [(pasta, meta)] de todos os livros, em ordem alfabética de pasta."""
    res = []
    for d in sorted(LIVROS.iterdir()):
        m = d / "meta.yml"
        if d.is_dir() and m.exists():
            meta = carregar_yaml(m)
            meta.setdefault("slug", d.name)
            meta.setdefault("idioma", "spa")
            meta.setdefault("status", "automatico")
            res.append((d, meta))
    return res


# Código tesseract -> código de idioma para EPUB/HTML
LANG_HTML = {"spa": "es", "por": "pt-BR", "eng": "en", "lat": "la",
             "ita": "it", "fra": "fr", "deu": "de"}


def lang_html(meta):
    principal = str(meta.get("idioma", "spa")).split("+")[0]
    return LANG_HTML.get(principal, "es")
