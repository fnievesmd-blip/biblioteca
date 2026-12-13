"""Limpeza automática do OCR: ocr_bruto.txt -> texto.md (Markdown).

O que faz:
  - remove cabeçalhos correntes (linhas que se repetem no topo/rodapé de várias páginas)
  - remove números de página (arábicos ou romanos, soltos no topo/rodapé)
  - junta palavras hifenizadas no fim da linha e da página
  - junta parágrafos que continuam na página seguinte
  - transforma LIBRO/TRATADO/PARTE e CAPÍTULO em títulos (# e ##)
  - corrige ligaduras e espaços antes de pontuação

Uso isolado:  python scripts/limpar.py livros/<slug>
"""
import re
import sys
from collections import Counter
from pathlib import Path

MARCA = re.compile(r"^<<<PAGINA (\d+)>>>$", re.M)
NUM_PAGINA = re.compile(r"^[\W_]*(\d{1,4}|[ivxlcdmIVXLCDM]{1,7})[\W_]*$")

TITULO_MAIOR = r"(LIBRO|TRATADO|PARTE|LIVRO|BOOK|PART|SECCI[OÓ]N)\b"
TITULO_CAPITULO = r"(CAP[IÍ]TULO|CAP\.|CHAPTER|CAPITOLO|LECCI[OÓ]N|PL[AÁ]TICA|DISCURSO)\b"

SUBST = [("ﬁ", "fi"), ("ﬂ", "fl"), ("ﬀ", "ff"), ("ﬃ", "ffi"), ("ﬄ", "ffl"),
         ("ſ", "s"), ("¬", "-"), ("—-", "—"), ("--", "—")]
FIM_FRASE = '.!?:;»"”)]…'


def normalizar_cabecalho(linha):
    import unicodedata
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", linha.lower())
                         if unicodedata.category(c) != "Mn")
    return re.sub(r"[\d\W_]+", "", sem_acento)


def paginas(bruto):
    partes = MARCA.split(bruto)
    # partes = ['', '1', texto1, '2', texto2, ...]
    return [(int(partes[i]), partes[i + 1]) for i in range(1, len(partes), 2)]


def remover_cabecalhos(pags, minimo=3):
    """Tira cabeçalhos correntes e números de página do topo e do rodapé."""
    blocos_pag = [[b for b in re.split(r"\n\s*\n", t.strip()) if b.strip()] for _, t in pags]

    def linhas_borda(blocos):
        if not blocos:
            return []
        prim = blocos[0].split("\n")[:2]
        ult = blocos[-1].split("\n")[-2:]
        return prim + ult

    contagem = Counter()
    for blocos in blocos_pag:
        vistos = {normalizar_cabecalho(l) for l in linhas_borda(blocos) if len(l) < 90}
        contagem.update(v for v in vistos if len(v) >= 4)
    repetidos = {k for k, n in contagem.items() if n >= minimo}

    def descartavel(linha):
        s = linha.strip()
        if s and re.match(TITULO_MAIOR + "|" + TITULO_CAPITULO, s) and s.split()[0].isupper():
            return False  # nunca apagar um título de capítulo
        return (not s or NUM_PAGINA.match(s)
                or (len(s) < 90 and normalizar_cabecalho(s) in repetidos))

    # cabeçalho corrente com número de página, em qualquer lugar da página
    # (ex.: "A VONTADE E A FÉ — 35", "38 — ANÁLISE DO ATO DE FÉ")
    def cabecalho_com_numero(linha):
        s = linha.strip(" |\\'\"“”)+")
        if len(s) > 80 or re.match(TITULO_MAIOR + "|" + TITULO_CAPITULO, s):
            return False
        # número de página + travessão numa ponta, texto em maiúsculas
        if (re.match(r"^\S{0,3}\d\S{0,3}\s*[—–-]+\s*\D{4,}$", s) or re.match(r"^\D{4,}?\s*[—–.-]+\s*\d[\d,\]]{0,3}$", s)) \
                and maiusculo(s):
            return True
        return False

    resultado = []
    for blocos in blocos_pag:
        blocos = ["\n".join(l for l in b.split("\n") if not cabecalho_com_numero(l)) for b in blocos]
        blocos = [b for b in blocos if b.strip()]
        # achata em (bloco, linha) para tirar até 3 linhas do topo e 2 do rodapé,
        # mesmo que o Tesseract tenha posto cabeçalho e número em blocos separados
        plano = [(bi, l) for bi, b in enumerate(blocos) for l in b.split("\n")]
        ini, fim = 0, len(plano)
        while ini < min(3, fim) and descartavel(plano[ini][1]):
            ini += 1
        while fim > max(ini, len(plano) - 2) and descartavel(plano[fim - 1][1]):
            fim -= 1
        novos = {}
        for bi, l in plano[ini:fim]:
            novos.setdefault(bi, []).append(l)
        resultado.append(["\n".join(novos[k]) for k in sorted(novos) if "".join(novos[k]).strip()])
    return resultado


def juntar_linhas(texto):
    linhas = [l.strip() for l in texto.split("\n") if l.strip()]
    out = ""
    for l in linhas:
        if not out:
            out = l
        elif out.endswith("-") and l[:1].islower():
            out = out[:-1] + l
        else:
            out += " " + l
    return out


def continua(anterior, seguinte):
    """O parágrafo seguinte (início de página) é continuação do anterior?"""
    if eh_titulo(seguinte.split("\n")[0]) or eh_titulo(anterior):
        return False
    return (anterior and anterior[-1] not in FIM_FRASE
            and (seguinte[:1].islower() or anterior.endswith("-")))


def corrigir_romano(p):
    """Em títulos, o OCR costuma ler I como 1 ou l: 'CAPÍTULO 11.' -> 'CAPÍTULO II.'"""
    def troca(m):
        return m.group(1) + m.group(2).replace("1", "I").replace("l", "I")
    return re.sub(r"^(\S+\s+)([IVXLCDM1l]+)(?=[.\s]|$)", troca, p)


def eh_titulo(p):
    if len(p) > 120:
        return None
    if re.match(TITULO_MAIOR, p, re.I) and p.split()[0].isupper():
        return "#"
    if re.match(TITULO_CAPITULO, p, re.I) and p.split()[0].isupper():
        return "##"
    return None


def maiusculo(p):
    letras = [c for c in p if c.isalpha()]
    return letras and sum(c.isupper() for c in letras) / len(letras) > 0.7


def escapar(p):
    if re.match(r"^\d+[.)]\s", p):
        return re.sub(r"^(\d+)([.)])", r"\1\\\2", p)
    if p[:1] in "#*-+>|<=_`":
        return "\\" + p
    return p


def corrigir(p):
    for a, b in SUBST:
        p = p.replace(a, b)
    p = re.sub(r"\s+([,.;:!?)\]])", r"\1", p)
    p = re.sub(r"([¿¡(\[«])\s+", r"\1", p)
    p = re.sub(r"\s+»", "»", p)
    p = re.sub(r" {2,}", " ", p)
    return p.strip()


def limpar(bruto, meta=None):
    meta = meta or {}
    pags = paginas(bruto)
    minimo = meta.get("cabecalho_minimo", 3 if len(pags) >= 20 else 2)
    blocos_pag = remover_cabecalhos(pags, minimo=minimo)

    paragrafos = []
    for blocos in blocos_pag:
        for i, b in enumerate(blocos):
            p = juntar_linhas(b)
            if i == 0 and paragrafos and continua(paragrafos[-1], p):
                ant = paragrafos.pop()
                p = (ant[:-1] + p) if ant.endswith("-") else (ant + " " + p)
            paragrafos.append(p)

    md = []
    i = 0
    while i < len(paragrafos):
        p = corrigir(paragrafos[i])
        # "CaríTULO I", "CapríTULO II"…: o OCR erra as letras miúdas de CAPÍTULO
        m = re.match(r"^C[^\W\d_]{4,8}(?=\s+[IVXLC1l]{1,4}\.?(\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ—-]|\s*$))", p)
        if m:
            p = "CAPÍTULO" + p[m.end():]
        nivel = eh_titulo(p)
        if nivel:
            # o título do capítulo costuma vir no parágrafo seguinte, em maiúsculas
            if i + 1 < len(paragrafos):
                prox = corrigir(paragrafos[i + 1])
                if len(prox) < 160 and maiusculo(prox) and not eh_titulo(prox):
                    p = f"{p.rstrip('.')} — {prox.rstrip('.')}"
                    i += 1
            md.append(f"{nivel} {corrigir_romano(p)}")
        elif p:
            md.append(escapar(p))
        i += 1

    cab = ("<!-- Texto gerado por OCR automático. Pode ser editado à vontade: "
           "corrija aqui e o site, o EPUB e o PDF se atualizam sozinhos. "
           "Ao terminar a revisão, mude status para 'revisado' no meta.yml. -->\n\n")
    return cab + "\n\n".join(md) + "\n"


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    from comum import carregar_yaml
    pasta = Path(sys.argv[1])
    meta = carregar_yaml(pasta / "meta.yml")
    bruto = (pasta / "ocr_bruto.txt").read_text(encoding="utf-8")
    (pasta / "texto.md").write_text(limpar(bruto, meta), encoding="utf-8")
    print("texto.md regenerado")
