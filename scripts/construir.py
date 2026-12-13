"""Constrói o site da biblioteca em dist/: catálogo + página, EPUB, PDF e Markdown de cada livro.

Uso:  python scripts/construir.py
"""
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from comum import RAIZ, config, lang_html, livros  # noqa: E402
from limpar import limpar  # noqa: E402
from paginas import ler, obter_pdf, renderizar, tem_paginas  # noqa: E402

DIST = RAIZ / "dist"
MODELOS = RAIZ / "modelos"
STATUS = {"automatico": "Texto automático — pode conter erros de OCR",
          "corrigido": "Texto corrigido — revisão final em andamento",
          "revisado": "Edição revisada"}
ROTULO = {"automatico": "automático", "corrigido": "corrigido", "revisado": "revisado"}


def topo(cfg, raiz="./"):
    """Cabeçalho comum: nome da biblioteca + menu com os outros sites do projeto."""
    e = html.escape
    links = "".join(f'<a href="{e(r["url"])}">{e(r["nome"])}</a>'
                    for r in cfg.get("rede") or [] if "biblioteca" not in r["url"].rstrip("/").rsplit("/", 1)[-1])
    menu = f'<nav class="rede">{links}</nav>' if links else ""
    return f'<header class="topo"><a class="marca" href="{raiz}">{e(cfg.get("nome", "Biblioteca"))}</a>{menu}</header>'


def ficha(meta):
    partes = [meta.get("edicao_origem"), meta.get("tradutor") and f"Trad. {meta['tradutor']}"]
    return " · ".join(p for p in partes if p)


def pandoc(entrada, saida, *args):
    subprocess.run(["pandoc", str(entrada), "-f", "markdown-smart", "-o", str(saida), *args],
                   check=True)


def construir_livro(pasta, meta, cfg, repo):
    slug = meta["slug"]
    destino = DIST / slug
    destino.mkdir(parents=True, exist_ok=True)
    revisavel = tem_paginas(pasta)
    if revisavel:
        # o livro é montado a partir das páginas revisadas
        texto = destino / f"{slug}.md"
        texto.write_text(limpar(ler(pasta), meta), encoding="utf-8")
        construir_revisao(pasta, meta, cfg, repo, destino)
    else:
        texto = pasta / "texto.md"
    titulo, autor, lang = meta.get("titulo", slug), meta.get("autor", ""), lang_html(meta)

    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False, encoding="utf-8") as f:
        yaml.safe_dump({"title": titulo, "author": autor, "lang": lang,
                        "rights": "Domínio público", "publisher": cfg.get("nome", "")},
                       f, allow_unicode=True)
        metafile = f.name

    # EPUB
    pandoc(texto, destino / f"{slug}.epub", "--metadata-file", metafile, "--toc",
           "--split-level=2", "--css", str(MODELOS / "epub.css"))

    # Página web
    erro_url = (f"https://github.com/{repo}/issues/new?" + urllib.parse.urlencode(
        {"title": f"Erro em {titulo}", "body": "Capítulo/trecho:\n\nComo está:\n\nComo deveria ser:\n"})
        if repo else "#")
    if revisavel:
        erro_url = "revisar/"
    variaveis = {"biblioteca": cfg.get("nome", "Biblioteca"), "slug": slug,
                 "ficha": ficha(meta), "status": meta["status"],
                 "status_texto": STATUS.get(meta["status"], meta["status"]),
                 "descricao": meta.get("descricao", ""), "fonte_url": meta.get("fonte_url", ""),
                 "erro_url": erro_url, "revisar": "1" if revisavel else "",
                 "topo": topo(cfg, "../")}
    vs = [a for k, v in variaveis.items() if v for a in ("-V", f"{k}={v}")]
    pandoc(texto, destino / "index.html", "--metadata-file", metafile, "--standalone",
           "--template", str(MODELOS / "livro.html"), "--toc", "--toc-depth=2", *vs)

    # PDF (A5) via WeasyPrint
    from weasyprint import HTML, CSS
    corpo = subprocess.run(["pandoc", str(texto), "-f", "markdown-smart", "-t", "html"],
                           capture_output=True, text=True, check=True).stdout
    e = html.escape
    pagina = (f'<html lang="{lang}"><body><section class="rosto"><h1>{e(titulo)}</h1>'
              f'<p class="autor">{e(autor)}</p><p class="ficha">{e(ficha(meta))}<br>'
              f'{e(cfg.get("nome", ""))}</p></section>{corpo}</body></html>')
    HTML(string=pagina).write_pdf(destino / f"{slug}.pdf",
                                  stylesheets=[CSS(filename=str(MODELOS / "pdf.css"))])

    if not revisavel:
        shutil.copy(texto, destino / f"{slug}.md")
    os.unlink(metafile)
    return {"slug": slug, "titulo": titulo, "autor": autor, "idioma": lang,
            "status": meta["status"], "ano": meta.get("ano"), "descricao": meta.get("descricao", "")}


def construir_revisao(pasta, meta, cfg, repo, destino):
    """Imagens das páginas (JPEG leve) + paginas.json + página do revisor."""
    rev = destino / "revisar"
    with tempfile.TemporaryDirectory() as tmp:
        pdf = obter_pdf(pasta, meta, tmp)
        imagens = renderizar(pdf, rev / "img", meta, dpi=110, formato="jpg", largura_max=900) if pdf else []
    paginas = [{"n": n, "texto": t, "img": f"img/{n:04d}.jpg" if n <= len(imagens) else None}
               for n, t in ler(pasta)]
    (rev / "paginas.json").write_text(json.dumps(paginas, ensure_ascii=False), encoding="utf-8")
    rc = cfg.get("revisao") or {}
    conf = {"slug": meta["slug"], "titulo": meta.get("titulo", meta["slug"]),
            "worker": rc.get("worker_url", ""), "turnstile": rc.get("turnstile_sitekey", ""),
            "repo": repo, "biblioteca": cfg.get("nome", "Biblioteca")}
    modelo = (MODELOS / "revisar.html").read_text(encoding="utf-8")
    (rev / "index.html").write_text(
        modelo.replace("__CONFIG__", json.dumps(conf, ensure_ascii=False))
              .replace("__TITULO__", html.escape(conf["titulo"]))
              .replace("__BIBLIOTECA__", html.escape(conf["biblioteca"])),
        encoding="utf-8")


def construir_catalogo(itens, cfg):
    e = html.escape
    itens = sorted(itens, key=lambda x: (x["autor"].lower(), x["titulo"].lower()))
    cartoes = "\n".join(
        f'<a class="livro" href="{e(i["slug"])}/" data-busca="{e((i["titulo"] + " " + i["autor"]).lower())}">'
        f'<h2>{e(i["titulo"])}</h2><p>{e(i["autor"])}'
        f'{" · " + str(i["ano"]) if i.get("ano") else ""} · '
        f'<span class="selo {e(i["status"])}">{ROTULO.get(i["status"], i["status"])}</span></p></a>'
        for i in itens)
    destaques = "\n".join(
        f'<a class="destaque" href="{e(d["url"])}"><b>{e(d["titulo"])}</b><span>{e(d.get("texto", ""))}</span></a>'
        for d in cfg.get("destaques") or [])
    pagina = f"""<!DOCTYPE html>
<html lang="{e(cfg.get('lang', 'es'))}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(cfg.get('nome', 'Biblioteca'))}</title>
<meta name="description" content="{e(cfg.get('descricao', ''))}">
<link rel="stylesheet" href="estilo.css"></head><body>
{topo(cfg)}
<main>
<p class="intro">{e(cfg.get('descricao', ''))}</p>
{destaques}
<input id="busca" type="search" placeholder="Buscar por título ou autor…" aria-label="Buscar">
<div id="lista">
{cartoes}
</div>
</main>
<footer>{len(itens)} livro(s). Todos em domínio público; textos livres para ler, copiar e redistribuir. · <a href="colaborar.html">Como colaborar</a></footer>
<script>
const b=document.getElementById('busca');
b.addEventListener('input',()=>{{const q=b.value.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,'');
document.querySelectorAll('.livro').forEach(el=>{{const t=el.dataset.busca.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'');
el.style.display=t.includes(q)?'':'none';}});}});
</script>
</body></html>"""
    (DIST / "index.html").write_text(pagina, encoding="utf-8")
    repo = os.environ.get("GITHUB_REPOSITORY") or cfg.get("repositorio", "")
    gh = f"https://github.com/{repo}" if repo else "#"
    colab = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Como colaborar — {e(cfg.get('nome', 'Biblioteca'))}</title><link rel="stylesheet" href="estilo.css"></head><body>
{topo(cfg)}
<main><h1>Como colaborar</h1>
<p>Esta biblioteca é gratuita e feita a muitas mãos. Os textos vêm de escaneamentos antigos e passam por OCR, então sempre há o que corrigir.</p>
<h2>Corrigir um erro</h2>
<p>Abra o livro e clique em <b>Ajudar a revisar</b>. Você verá a página escaneada ao lado do texto: corrija o que estiver diferente e clique em <b>Enviar correção</b>. Não precisa de cadastro. Cada correção é conferida antes de entrar no livro.</p>
<h2>Revisar um livro inteiro</h2>
<p>Livros marcados como <em>automático</em> ou <em>corrigido</em> precisam de uma leitura atenta, página por página. Se quiser adotar um livro inteiro ou um capítulo, <a href="{gh}/issues/new?title=Quero%20revisar%3A%20">avise qual</a>, para que duas pessoas não revisem a mesma parte.</p>
<h2>Sugerir um livro</h2>
<p>Conhece uma obra católica em domínio público (autor e tradutor falecidos há mais de 70 anos) que só existe em escaneamento? <a href="{gh}/issues/new?title=Sugest%C3%A3o%20de%20livro%3A%20">Sugira aqui</a>, de preferência com o link do PDF.</p>
</main></body></html>"""
    (DIST / "colaborar.html").write_text(colab, encoding="utf-8")
    (DIST / "catalogo.json").write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    cfg = config()
    repo = os.environ.get("GITHUB_REPOSITORY") or cfg.get("repositorio", "")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copy(MODELOS / "estilo.css", DIST / "estilo.css")
    itens = []
    for pasta, meta in livros():
        if not (pasta / "texto.md").exists() and not tem_paginas(pasta):
            print(f"- {pasta.name}: ainda sem texto (aguardando OCR), pulando")
            continue
        print(f"- {pasta.name}")
        itens.append(construir_livro(pasta, meta, cfg, repo))
    construir_catalogo(itens, cfg)
    (DIST / ".nojekyll").touch()
    print(f"Site gerado em dist/ com {len(itens)} livro(s).")


if __name__ == "__main__":
    main()
