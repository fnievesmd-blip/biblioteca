"""Limpeza automática do OCR: páginas (paginas/NNNN.txt) -> livro em Markdown.

O que faz:
  - remove cabeçalhos correntes (linhas que se repetem no topo/rodapé de várias páginas)
  - remove números de página (arábicos ou romanos, soltos no topo/rodapé)
  - junta palavras hifenizadas no fim da linha e da página
  - junta parágrafos que continuam na página seguinte
  - transforma LIBRO/TRATADO/PARTE e CAPÍTULO em títulos (# e ##)
  - corrige ligaduras e espaços antes de pontuação

Nas páginas, uma linha começando com "# " ou "## " é um título escrito à mão pelo
revisor: é mantida como está. Páginas listadas em paginas_ignorar no meta.yml
(folha de rosto, índices…) ficam fora do livro.

Uso isolado:  python scripts/limpar.py livros/<slug>   (mostra o livro montado)
"""
import re
import sys
from collections import Counter
from pathlib import Path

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


# Cabeçalhos correntes de livros antigos que começam como título, p. ex.
# "TRATADO PRIMERO, CAP. XII." e "PARTE I." (Ejercicio de perfección, 1861).
# Diferem de um título de verdade pela vírgula + "CAP." ou por estarem sozinhos e curtos.
CORRENTE_CAP = re.compile(r"^(\d{1,4}\s+)?(TRATADO|LIBRO|PARTE)\s+[A-ZÁÉÍÓÚÑ0-9IVXL]+\s*[,.]+[\s.,]*CAP[,.]\s*[\wIVXL]{1,7}[\s.,:;*'\-—]*")
CORRENTE_PARTE = re.compile(r"^(\d{1,4}\s+)?PARTE\s+[IVXl1]{1,4}\s*[.,]*$")


def tirar_corrente(linha):
    """Devolve a linha sem o cabeçalho corrente, ou None se só havia o cabeçalho."""
    s = linha.strip(" '\"‘’|*-")
    if eh_manual(linha.strip()):
        return linha
    if CORRENTE_PARTE.match(s):
        return None
    m = CORRENTE_CAP.match(s)
    if m:
        resto = s[m.end():].lstrip(" ,.|")
        return resto or None
    return linha


def eh_manual(linha):
    return linha.lstrip().startswith("#")


def remover_cabecalhos(pags, minimo=3):
    """Tira cabeçalhos correntes e números de página do topo e do rodapé."""
    # títulos manuais ("# …") viram blocos próprios
    pags = [(n, re.sub(r"^(#{1,3} .*)$", r"\n\1\n", t, flags=re.M)) for n, t in pags]
    blocos_pag = [[b.strip() for b in re.split(r"\n\s*\n", t.strip()) if b.strip()] for _, t in pags]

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
        if eh_manual(s):
            return False
        if s and re.match(TITULO_MAIOR + "|" + TITULO_CAPITULO, s) and s.split()[0].isupper():
            return False  # nunca apagar um título de capítulo
        return (not s or NUM_PAGINA.match(s)
                or (len(s) < 90 and normalizar_cabecalho(s) in repetidos))

    # cabeçalho corrente com número de página, em qualquer lugar da página
    # (ex.: "A VONTADE E A FÉ — 35", "38 — ANÁLISE DO ATO DE FÉ")
    def cabecalho_com_numero(linha):
        s = linha.strip(" |\\'\"“”)+")
        if len(s) > 80 or eh_manual(s) or re.match(TITULO_MAIOR + "|" + TITULO_CAPITULO, s):
            return False
        # número de página + travessão numa ponta, texto em maiúsculas
        if (re.match(r"^\S{0,3}\d\S{0,3}\s*[—–-]+\s*\D{4,}$", s) or re.match(r"^\D{4,}?\s*[—–.-]+\s*\d[\d,\]]{0,3}$", s)) \
                and maiusculo(s):
            return True
        return False

    resultado = []
    for blocos in blocos_pag:
        blocos = ["\n".join(l for l in (tirar_corrente(x) for x in b.split("\n"))
                            if l is not None and not cabecalho_com_numero(l)) for b in blocos]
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
    if (eh_manual(seguinte) or eh_manual(anterior)
            or eh_titulo(seguinte.split("\n")[0]) or eh_titulo(anterior)):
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


def montar_prontas(pags, novos):
    """Livro cujas páginas já vêm limpas (meta: paginas_prontas): só junta as linhas e as páginas.
    Versos: linhas que começam com "| ". Notas: ^[...]. A página continua o parágrafo da anterior,
    a não ser que esteja em paginas_novo_paragrafo ou comece com título."""
    md = []
    for n, t in pags:
        t = re.sub(r"^(#{1,3} .*)$", r"\n\1\n", t, flags=re.M)
        for i, b in enumerate(b for b in re.split(r"\n\s*\n", t) if b.strip()):
            linhas = [l.strip() for l in b.strip().split("\n")]
            if all(l.startswith("| ") for l in linhas):
                p = "\n".join("| " + corrigir(l[2:]) for l in linhas)
                if i == 0 and md and md[-1].startswith("| ") and n not in novos:
                    p = md.pop() + "\n" + p
            else:
                p = corrigir(juntar_linhas(b))
                if not p.startswith(("#", "*")):
                    # "II. Disse…" é número de parágrafo do autor, não item de lista do Markdown
                    p = re.sub(r"^([IVXLC]+|[A-Z])\.(?=\s)", r"\1\\.", escapar(p))
                if i == 0 and md and n not in novos and not eh_manual(p) and not eh_manual(md[-1]) \
                        and not md[-1].startswith("| "):
                    p = juntar_linhas(md.pop() + "\n" + p)
            md.append(p)
    return "\n\n".join(md) + "\n"


def limpar(pags, meta=None):
    """pags: [(número, texto)] -> Markdown do livro."""
    meta = meta or {}
    sys.path.insert(0, str(Path(__file__).parent))
    from paginas import intervalo
    ignorar = intervalo(meta.get("paginas_ignorar"))
    pags = [(n, t) for n, t in pags if n not in ignorar]
    if meta.get("paginas_prontas"):
        return montar_prontas(pags, intervalo(meta.get("paginas_novo_paragrafo")))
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
        if eh_manual(paragrafos[i]):
            md.append(paragrafos[i].strip())
            i += 1
            continue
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
                if len(prox) < 160 and maiusculo(prox) and not eh_titulo(prox) and not eh_manual(prox):
                    p = f"{p.rstrip('.')} — {prox.rstrip('.')}"
                    i += 1
            p = corrigir_romano(p)
            # "CAPÍTULO I DEFINIÇÃO DA FÉ" -> "CAPÍTULO I — DEFINIÇÃO DA FÉ"
            p = re.sub(r"^(\S+ [IVXLCDM]+)\.? +(?=[^\W\d_—])", r"\1 — ", p)
            md.append(f"{nivel} {p}")
        elif p:
            md.append(escapar(p))
        i += 1

    return "\n\n".join(md) + "\n"


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    from comum import carregar_yaml
    from paginas import ler
    pasta = Path(sys.argv[1])
    print(limpar(ler(pasta), carregar_yaml(pasta / "meta.yml")))
