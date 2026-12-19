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
import confianca  # noqa: E402
import trechos  # noqa: E402
from comum import RAIZ, config, lang_html, livros  # noqa: E402
from limpar import limpar  # noqa: E402
from paginas import intervalo, ler, obter_pdf, renderizar, tem_paginas  # noqa: E402

DIST = RAIZ / "dist"
MODELOS = RAIZ / "modelos"
TEXTOS = yaml.safe_load((RAIZ / "textos-site.yml").read_text(encoding="utf-8"))


def idiomas(cfg):
    """Idiomas publicados (biblioteca.yml); o primeiro fica na raiz do site."""
    return [i for i in (cfg.get("idiomas") or ["es"]) if i in TEXTOS] or ["es"]


def ui(cfg, lang):
    """Idioma da interface de um livro ('pt-BR' -> 'pt'): o do livro, se publicado; senão o principal."""
    base = lang.split("-")[0]
    return base if base in idiomas(cfg) else idiomas(cfg)[0]


def prefixo(cfg, i):
    """Pasta do idioma a partir da raiz do site: '' para o principal, 'pt/' para os outros."""
    return "" if i == idiomas(cfg)[0] else f"{i}/"


def topo(cfg, i, raiz, trocar=None):
    """Cabeçalho comum: nome da biblioteca, menu com os outros sites do projeto e, nas páginas
    fixas, o seletor de idioma. raiz = caminho até a raiz do site; trocar = página a abrir em cada idioma."""
    e = html.escape
    links = "".join(f'<a href="{e(r["url"])}">{e(r["nome"])}</a>'
                    for r in cfg.get("rede") or [] if not r["url"].rstrip("/").endswith("/biblioteca"))
    if trocar is not None and len(idiomas(cfg)) > 1:
        links += '<span class="idiomas">' + " ".join(
            f'<b>{j.upper()}</b>' if j == i else
            f'<a href="{raiz}{prefixo(cfg, j)}{trocar}" hreflang="{j}" lang="{j}" '
            f'title="{e(TEXTOS[j]["nome_idioma"])}">{j.upper()}</a>'
            for j in idiomas(cfg)) + '</span>'
    menu = f'<nav class="rede">{links}</nav>' if links else ""
    return (f'<header class="topo"><a class="marca" href="{raiz}{prefixo(cfg, i)}">{e(TEXTOS[i]["nome"])}</a>'
            f'{menu}</header>')


def alternativas(cfg, raiz, pagina=""):
    """<link rel=alternate hreflang> para o Google saber das versões em outros idiomas."""
    return "".join(f'<link rel="alternate" hreflang="{j}" href="{raiz}{prefixo(cfg, j)}{pagina}">'
                   for j in idiomas(cfg))


def site_url(repo):
    """Endereço público do site (GitHub Pages), para as prévias de link (WhatsApp, redes)."""
    dono, _, nome = (repo or "sursum-catolico/biblioteca").partition("/")
    return f"https://{dono}.github.io/{nome}/"


def previa(titulo, descricao, url, imagem, tipo="website", locale="es"):
    """Tags Open Graph: título, texto e imagem que aparecem ao compartilhar o link."""
    e = html.escape
    loc = {"es": "es_AR", "pt": "pt_BR", "en": "en_US"}.get(locale.split("-")[0][:2], "es_AR")
    return (f'<link rel="canonical" href="{e(url)}">'
            f'<meta property="og:type" content="{tipo}"><meta property="og:locale" content="{loc}">'
            f'<meta property="og:title" content="{e(titulo)}"><meta property="og:description" content="{e(descricao)}">'
            f'<meta property="og:url" content="{e(url)}"><meta property="og:image" content="{e(imagem)}">'
            f'<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            f'<meta name="twitter:card" content="summary_large_image">')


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
        texto.write_text(trechos.montar(pasta, meta) if (pasta / "origem.md").exists()
                         else limpar(ler(pasta), meta), encoding="utf-8")
        construir_revisao(pasta, meta, cfg, repo, destino)
    else:
        texto = pasta / "texto.md"
    titulo, autor, lang = meta.get("titulo", slug), meta.get("autor", ""), lang_html(meta)
    i = ui(cfg, lang)
    t = TEXTOS[i]

    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False, encoding="utf-8") as f:
        yaml.safe_dump({"title": titulo, "author": autor, "lang": lang,
                        "rights": "Domínio público", "publisher": t["nome"]},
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
    variaveis = {"slug": slug, "ficha": ficha(meta), "status": meta["status"],
                 "status_texto": t["status"].get(meta["status"], meta["status"]),
                 "descricao": meta.get("descricao", ""), "fonte_url": meta.get("fonte_url", ""),
                 "revisar": "1" if revisavel else "",
                 "topo": topo(cfg, i, "../"),
                 "previa": previa(f"{titulo} — {autor}", meta.get("descricao") or
                                  t["meta_livro"].format(titulo=titulo, autor=autor),
                                  f"{site_url(repo)}{slug}/", f"{site_url(repo)}compartilhar.png",
                                  "book", lang),
                 "meta_descricao": html.escape(t["meta_livro"].format(titulo=titulo, autor=autor)),
                 "baixar_epub": t["baixar_epub"], "baixar_pdf": t["baixar_pdf"],
                 "baixar_md": t["baixar_md"], "ajudar": t["ajudar"], "original": t["original"],
                 "erro": t["erro_revisar" if meta.get("pdf_revisao") or not (pasta / "origem.md").exists()
                           else "erro_revisar_texto"] if revisavel else
                         t["erro_aviso"].format(url=html.escape(erro_url))}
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
              f'{e(t["nome"])}</p></section>{corpo}</body></html>')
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
        # livro montado de outro texto: sem PDF aqui (pdf_revisao aponta para o PDF de outro site nosso)
        origem = trechos.ler_origem(pasta)
        pdf = None if origem else obter_pdf(pasta, meta, tmp)
        rev.mkdir(parents=True, exist_ok=True)
        imagens = renderizar(pdf, rev / "img", meta, dpi=110, formato="jpg", largura_max=900) if pdf else []
    paginas = [{"n": n, "texto": t, "img": f"img/{n:04d}.jpg" if n <= len(imagens) else None}
               for n, t in ler(pasta)]
    if origem:
        # na ordem do livro; "corrigida" = diferente do texto automático
        por_n = {p["n"]: p for p in paginas}
        paginas = [por_n[n] for n, _, _ in origem if n in por_n]
        autom = {n: t for n, _, t in origem}
        for p in paginas:
            n = p["n"]
            if meta.get("pdf_revisao"):
                p["pdf"] = n if n < 1000 else (n - 1000) // 10
                p["rotulo"] = f"{p['pdf']}" + ("" if n < 1000 else "bcdefghij"[n % 10 - 1])
    # trechos duvidosos do OCR (confianca.json): prioridade das páginas e destaques no texto
    certeza, fora = confianca.carregar(pasta), intervalo(meta.get("paginas_ignorar"))
    for p in paginas if certeza else []:
        c = certeza.get(p["n"], {"h": "", "d": []})
        p.update(d=c["d"], corrigida=p["texto"].strip() != autom[p["n"]] if origem
                 else c["h"] != confianca.hash_texto(p["texto"]), fora=p["n"] in fora)
    (rev / "paginas.json").write_text(json.dumps(paginas, ensure_ascii=False), encoding="utf-8")
    pdf_url = meta.get("pdf_revisao", "")
    if pdf_url == "fonte.pdf":           # a página "Revisar" desenha as imagens direto do PDF
        shutil.copy(pasta / "fonte.pdf", rev / "fonte.pdf")
    rc = cfg.get("revisao") or {}
    conf = {"slug": meta["slug"], "titulo": meta.get("titulo", meta["slug"]),
            "worker": rc.get("worker_url", ""), "turnstile": rc.get("turnstile_sitekey", ""),
            "confianca": bool(certeza), "pdf": pdf_url, "repo": repo, "biblioteca": TEXTOS[ui(cfg, lang_html(meta))]["nome"]}
    modelo = (MODELOS / "revisar.html").read_text(encoding="utf-8")
    (rev / "index.html").write_text(
        modelo.replace("__CONFIG__", json.dumps(conf, ensure_ascii=False))
              .replace("__TITULO__", html.escape(conf["titulo"]))
              .replace("__BIBLIOTECA__", html.escape(conf["biblioteca"])),
        encoding="utf-8")


BUSCA_JS = """<script>
const b=document.getElementById('busca');let filtro='';
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,'');
function aplicar(){const q=norm(b.value);document.querySelectorAll('.livro').forEach(el=>{
 el.style.display=norm(el.dataset.busca).includes(q)&&(!filtro||el.dataset.idioma===filtro)?'':'none';});}
b.addEventListener('input',aplicar);
document.querySelectorAll('.filtros button').forEach(bt=>bt.addEventListener('click',()=>{
 filtro=bt.dataset.idioma;document.querySelectorAll('.filtros button').forEach(x=>x.classList.toggle('ativo',x===bt));aplicar();}));
</script>"""


def construir_catalogo(itens, cfg, repo):
    e = html.escape
    itens = sorted(itens, key=lambda x: (x["autor"].lower(), x["titulo"].lower()))
    gh = f"https://github.com/{repo}/issues" if repo else "#"
    # idiomas dos livros (filtro), com o nome escrito no próprio idioma
    langs = sorted({x["idioma"].split("-")[0] for x in itens})
    for i in idiomas(cfg):
        t, pre = TEXTOS[i], prefixo(cfg, i)
        raiz = "../" if pre else ""
        pasta = DIST / pre
        pasta.mkdir(parents=True, exist_ok=True)
        cartoes = "\n".join(
            f'<a class="livro" href="{raiz}{e(x["slug"])}/" data-idioma="{e(x["idioma"].split("-")[0])}" '
            f'data-busca="{e((x["titulo"] + " " + x["autor"]).lower())}">'
            f'<h2 lang="{e(x["idioma"])}">{e(x["titulo"])}</h2><p>{e(x["autor"])}'
            f'{" · " + str(x["ano"]) if x.get("ano") else ""} · '
            f'<span class="selo {e(x["status"])}" title="{e(t["status"].get(x["status"], ""))}">'
            f'{e(t["rotulo"].get(x["status"], x["status"]))}</span></p></a>'
            for x in itens)
        # legenda dos selos (só os que aparecem), já que o "title" não funciona no celular
        presentes = [k for k in ("automatico", "corrigido", "revisado") if any(x["status"] == k for x in itens)]
        legenda = ('<p class="legenda">' + " · ".join(
            f'<span class="selo {k}">{e(t["rotulo"][k])}</span> {e(t["status"][k])}' for k in presentes)
            + '</p>') if presentes else ""
        filtros = ""
        if len(langs) > 1:
            filtros = ('<div class="filtros"><button class="ativo" data-idioma="">' + e(t["todos"]) + '</button>'
                       + "".join(f'<button data-idioma="{l}" lang="{l}">'
                                 f'{e(TEXTOS[l]["nome_idioma"]) if l in TEXTOS else l}</button>' for l in langs)
                       + '</div>')
        destaque = (f'<a class="destaque" href="{e(cfg["destaque_url"])}"><b>{e(t["destaque_titulo"])}</b>'
                    f'<span>{e(t["destaque_texto"])}</span></a>') if cfg.get("destaque_url") else ""
        pagina = f"""<!DOCTYPE html>
<html lang="{i}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(t['nome'])}</title>
<meta name="description" content="{e(t['descricao'])}">
{previa(t['nome'], t['descricao'], site_url(repo) + pre, site_url(repo) + "compartilhar.png", locale=i)}
{alternativas(cfg, raiz)}
<link rel="stylesheet" href="{raiz}estilo.css"></head><body>
{topo(cfg, i, raiz, trocar="")}
<main>
<p class="intro">{e(t['descricao'])}</p>
{destaque}
<input id="busca" type="search" placeholder="{e(t['buscar'])}" aria-label="{e(t['buscar'])}">
{filtros}
<div id="lista">
{cartoes}
</div>
{legenda}
</main>
<footer>{e(t['rodape'].format(n=len(itens)))} · <a href="colaborar.html">{e(t['como_colaborar'])}</a></footer>
{BUSCA_JS}
</body></html>"""
        (pasta / "index.html").write_text(pagina, encoding="utf-8")
        colab = f"""<!DOCTYPE html>
<html lang="{i}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(t['como_colaborar'])} — {e(t['nome'])}</title>
{previa(t['como_colaborar'] + " — " + t['nome'], t['descricao'], site_url(repo) + pre + "colaborar.html", site_url(repo) + "compartilhar.png", locale=i)}
{alternativas(cfg, raiz, "colaborar.html")}
<link rel="stylesheet" href="{raiz}estilo.css"></head><body>
{topo(cfg, i, raiz, trocar="colaborar.html")}
<main>{t['colaborar_html'].replace('{issues}', gh)}</main></body></html>"""
        (pasta / "colaborar.html").write_text(colab, encoding="utf-8")
    (DIST / "catalogo.json").write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding="utf-8")


def construir_sitemap(itens, cfg, repo):
    """sitemap.xml: lista de páginas para os buscadores, com as versões em cada idioma."""
    base, e = site_url(repo), html.escape
    linhas = []
    for pagina in ("", "colaborar.html"):
        alt = "".join(f'<xhtml:link rel="alternate" hreflang="{j}" href="{e(base + prefixo(cfg, j) + pagina)}"/>'
                      for j in idiomas(cfg))
        linhas += [f"<url><loc>{e(base + prefixo(cfg, i) + pagina)}</loc>{alt}</url>" for i in idiomas(cfg)]
    linhas += [f'<url><loc>{e(base + x["slug"])}/</loc></url>' for x in itens]
    (DIST / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(linhas) + "\n</urlset>\n", encoding="utf-8")


def main():
    cfg = config()
    repo = os.environ.get("GITHUB_REPOSITORY") or cfg.get("repositorio", "")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copy(MODELOS / "estilo.css", DIST / "estilo.css")
    shutil.copy(MODELOS / "compartilhar.png", DIST / "compartilhar.png")
    for arq in MODELOS.glob("google*.html"):      # verificação do Google Search Console (não apagar)
        shutil.copy(arq, DIST / arq.name)
    itens = []
    for pasta, meta in livros():
        if not (pasta / "texto.md").exists() and not tem_paginas(pasta):
            print(f"- {pasta.name}: ainda sem texto (aguardando OCR), pulando")
            continue
        print(f"- {pasta.name}")
        itens.append(construir_livro(pasta, meta, cfg, repo))
    construir_catalogo(itens, cfg, repo)
    construir_sitemap(itens, cfg, repo)
    (DIST / ".nojekyll").touch()
    print(f"Site gerado em dist/ com {len(itens)} livro(s).")


if __name__ == "__main__":
    main()
