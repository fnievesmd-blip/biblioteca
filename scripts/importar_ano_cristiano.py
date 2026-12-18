"""Monta os 12 volumes do Año Cristiano a partir do repositório do podcast.

Uso:  python scripts/importar_ano_cristiano.py [pasta do repositório ano-cristiano]
      (sem a pasta, baixa o repositório do GitHub)

Para cada dia usa o melhor texto que existir: fiel/MM-DD.txt (corrigido para o podcast) e, se
ainda não houver, o OCR de fontes/. Grava livros/ano-cristiano-MM-mes/paginas/, uma por página do PDF. Roda sozinho a cada
publicação do site e mantém as correções feitas pelos revisores em paginas/ (ver trechos.py).
Os títulos dos dias estão em scripts/ano-cristiano-titulos.yml.
"""
import difflib
import html
import re
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import trechos  # noqa: E402
from comum import LIVROS  # noqa: E402

REPO = "https://github.com/sursum-catolico/ano-cristiano"
TITULOS = yaml.safe_load((Path(__file__).parent / "ano-cristiano-titulos.yml").read_text(encoding="utf-8"))

# Dias cujo começo a divisão automática deixou no fim do dia anterior: trecho que abre o dia
COMECO = {(2, 28): "# SAN ROMANO", (4, 5): r"MANE NL VEN REVES.*DIA QUINTO", (7, 22): "# DIA VEINTE Y DOS"}
# Páginas que faltam no escaneado: (mês, dia) -> (páginas impressas, página do PDF que vem depois da falha).
# None = a falha vai até o fim do dia; 0 = falta o começo. Nov. e dez. já trazem o aviso no texto.
FALTAS = {(2, 26): ("516", 519),
          (3, 13): ("306", 309), (6, 9): ("160 a 173", None), (6, 18): ("378 a 392", None),
          (8, 1): ("1 y 2", 0), (8, 5): ("116", 120), (8, 19): ("396 a 405", 404),
          (9, 1): ("1 y 2", 0), (9, 27): ("637 y 638", 649), (10, 2): ("38", 40), (10, 14): ("344 y 345", 345), (11, 2): ("23 a 26", 0)}
# Páginas escaneadas duas vezes: (mês, dia) -> (1ª página do PDF da cópia, 1ª página depois dela)
REPETIDAS = {(3, 13): (308, 309), (4, 9): (209, 211), (4, 10): (231, 232), (4, 15): (369, 371), (4, 17): (432, 434),
             (4, 19): (490, 492), (5, 14): (379, 381), (8, 5): (119, 120), (10, 2): (39, 40)}
SECOES = ["MARTIROLOGIO ROMANO", "MARTIROLOGIO", "NOTA", "NOTA DEL TRADUCTOR", "REFLEXIONES", "MEDITACION",
          "PUNTO PRIMERO", "PUNTO SEGUNDO", "PUNTO TERCERO", "JACULATORIAS", "PROPOSITOS"]
BONITO = {"MARTIROLOGIO ROMANO": "Martirologio romano", "MARTIROLOGIO": "Martirologio romano", "NOTA": "Nota",
          "NOTA DEL TRADUCTOR": "Nota del traductor", "REFLEXIONES": "Reflexiones", "MEDITACION": "Meditacion",
          "PUNTO PRIMERO": "Punto primero", "PUNTO SEGUNDO": "Punto segundo", "PUNTO TERCERO": "Punto tercero",
          "JACULATORIAS": "Jaculatorias", "PROPOSITOS": "Propósitos"}


def simples(t):
    """'PROPÓSITOS,.' -> 'PROPOSITOS'"""
    t = "".join(c for c in unicodedata.normalize("NFD", t.upper()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z ]", "", t)).strip()


def secao(t):
    s = simples(t)
    if not s or len(s) > 24:
        return None
    perto = difflib.get_close_matches(s, SECOES, n=1, cutoff=0.82)
    return BONITO[perto[0]] if perto else None


VOCAB = set()    # palavras frequentes do próprio livro, para distinguir texto de ornamento


def aprender(blocos):
    """Palavras que aparecem ao menos 3 vezes no texto corrido do mês."""
    n = Counter(w for b in blocos if not b.startswith("#") and len(b) > 200 for w in simples(b).split())
    VOCAB.clear()
    VOCAB.update(w for w, k in n.items() if k >= 3 and len(w) > 2)


def ornamento(t):
    """Linha decorativa ou título ilegível no OCR: 'VVWWYWV Yi]', 'VANDAL VILLA A VA ULA DAVANT…'"""
    ws = [w for w in simples(t).split() if len(w) > 2]
    if not ws:
        return True
    return t.upper() == t and sum(w in VOCAB for w in ws) / len(ws) < 0.4


def blocos_do_dia(base, m, d):
    """(texto corrigido?, [blocos]); os títulos do OCR vêm com '# '."""
    f = base / f"fiel/{m:02d}-{d:02d}.txt"
    if f.exists():
        bs = [b.strip() for b in re.split(r"\n\s*\n", f.read_text(encoding="utf-8")) if b.strip()]
        return True, ["# " + b if b.upper() == b and len(b) < 200 and re.search(r"[A-Z]{3}", b) else b for b in bs]
    f = base / f"fontes/{m:02d}/{d:02d}.txt"
    if f.exists():
        return False, [b.strip() for b in re.split(r"\n\s*\n", f.read_text(encoding="utf-8")) if b.strip()]
    for ep in (base / "fontes").glob(f"{m:02d}-*.epub"):
        s = zipfile.ZipFile(ep).read(f"OEBPS/text/dia{d:02d}.xhtml").decode("utf-8")
        return False, [("# " if x[1] != "p" else "") + html.unescape(re.sub(r"<[^>]+>", "", x[2])).strip()
                       for x in re.finditer(r"<(h\d|p)[^>]*>(.*?)</\1>", s, re.S)]
    return False, []


def paginas_soltas(base, mes, ini, fim):
    """Páginas de OCR que ficaram fora da divisão por dia (hoje, só o começo de setembro)."""
    texto = ""
    for n in range(ini, fim + 1):
        linhas = (base / f"ocr/{mes}/pg-{n:03d}.txt").read_text(encoding="utf-8").strip().split("\n")[1:]
        texto = texto.rstrip() + ("\n" if n > ini else "") + "\n".join(linhas).strip()
    # quebra de página no meio da frase já ficou como quebra simples de linha
    texto = re.sub(r"-\n(?=[a-záéíóúñ])", "", texto)
    return [re.sub(r"\s*\n\s*", " ", p).strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]


def aviso(pags):
    uma = " " not in pags
    return (f"[Falta en el escaneo la página {pags} de la edición impresa.]" if uma
            else f"[Faltan en el escaneo las páginas {pags} de la edición impresa.]")


def achar(base, m, blocos, pag):
    """(bloco, posição) onde começa a página do PDF; a última ocorrência, se houver cópia."""
    letras, onde = [], []
    for i, b in enumerate(blocos):
        for j, c in enumerate(b):
            if c.isalpha():
                letras.append(c.lower())
                onde.append((i, j))
    tudo = "".join(letras)
    pasta = next((base / "ocr").glob(f"{m:02d}-*"))
    linhas = [x for x in (pasta / f"pg-{pag:03d}.txt").read_text(encoding="utf-8").split("\n") if x.strip()]
    for k in range(1, 5):       # a linha 0 é o cabeçalho corrido
        alvo = "".join(c.lower() for c in "".join(linhas[k:k + 2]) if c.isalpha())[:45]
        pos = tudo.rfind(alvo) if len(alvo) >= 20 else -1
        if pos >= 0:
            return onde[pos]
    raise ValueError(f"não achei a página {pag} do PDF no mês {m}")


def cortar(blocos, onde):
    i, j = onde
    antes, depois = blocos[i][:j].rstrip(), blocos[i][j:]
    if len(re.sub(r"\W", "", antes)) < 3:
        return blocos[:i], blocos[i:]
    return blocos[:i] + [antes], [depois] + blocos[i + 1:]


def acertar_paginas(base, m, d, blocos):
    """Tira as páginas repetidas e põe o aviso no lugar exato das que faltam."""
    if (m, d) in REPETIDAS:
        ini, fim = REPETIDAS[m, d]
        resto = cortar(blocos, achar(base, m, blocos, fim))[1]
        antes = cortar(blocos, achar(base, m, blocos, ini))[0]
        meio = [aviso(FALTAS[m, d][0])] if (m, d) in FALTAS else []
        if not meio and antes and resto and not antes[-1].startswith("#") and resto[0][:1].islower():
            antes, resto = antes[:-1], [antes[-1] + " " + resto[0]] + resto[1:]
        return antes + meio + resto
    if (m, d) in FALTAS:
        pags, pag = FALTAS[m, d]
        if pag is None:
            return blocos + [aviso(pags)]
        if pag == 0:
            return [aviso(pags)] + blocos
        antes, depois = cortar(blocos, achar(base, m, blocos, pag))
        return antes + [aviso(pags)] + depois
    return blocos


def separar(base, m):
    """{dia: (corrigido, blocos)} do mês, com o começo e o fim de cada dia acertados."""
    dias = {d: blocos_do_dia(base, m, d) for d in TITULOS[m]}
    for (mm, d), marca in COMECO.items():
        if mm != m or dias[d][0]:
            continue
        ant = dias[d - 1][1]
        k = next((i for i, b in enumerate(ant) if re.search(marca, b)), None)
        if k is not None:
            dias[d] = (False, ant[k:] + [b for b in dias[d][1] if "o OCR perdeu" not in b])
            dias[d - 1] = (dias[d - 1][0], ant[:k])
    if m == 8 and not dias[1][0]:     # folha de rosto do volume
        k = next((i for i, b in enumerate(dias[1][1]) if "ROSA Y BOURET" in b), -1)
        dias[1] = (False, dias[1][1][k + 1:])
    if m == 9 and not dias[1][0]:
        dias[1] = (False, paginas_soltas(base, "09-septiembre", 2, 5)
                   + [b for b in dias[1][1] if "o OCR perdeu" not in b])
    # índice do fim do volume ("Fin del mes de marzo. Tabla de los títulos que se contienen…")
    ult = max(dias)
    bs = dias[ult][1]
    k = next((i for i, b in enumerate(bs) if len(b) < 200 and re.search(
        r"^#? ?[FT]IN DEL MES|T[IÍ]TULOS QUE SE CONTIENEN", b.upper())), None)
    if k is not None and not dias[ult][0]:
        dias[ult] = (False, bs[:k])
    for d, (corrigido, bs) in dias.items():
        if not corrigido:
            dias[d] = (False, acertar_paginas(base, m, d, bs))
    if 8 in dias and m == 6 and not dias[8][0]:     # título colado no texto
        dias[8] = (False, [re.sub(r"^SAN MEDARDO, oBisro ", "", b) for b in dias[8][1]])
    return dias


def montar_dia(m, d, corrigido, blocos):
    titulo = TITULOS[m][d]
    out = [f"# Día {d}. {titulo}"]
    alvo = set(simples(titulo).split())
    no_topo = True      # ainda na parte do título (DIA…, nome do santo)
    for b in blocos:
        b = re.sub(r"\s*\n\s*", " ", b).strip()
        if re.match(r"\[(Faltan? en el escaneo|Las páginas .* faltan en el escaneo)", b):
            out.append(b)
            no_topo = False
            continue
        tit = b.startswith("# ")
        t = b.lstrip("#").strip()
        s = simples(t)
        if not s or (not corrigido and not secao(t) and ornamento(t)):
            continue
        maiusc = sum(c.isupper() for c in t) > sum(c.islower() for c in t)
        if no_topo:
            # título do livro, já substituído pelo corrigido
            if tit or (len(t) < 130 and maiusc) or len(s) < 6:
                if secao(t):
                    no_topo = False
                else:
                    continue
            no_topo = False
        nome = secao(t) if (tit or len(t) < 30) else None
        if nome:
            out.append(f"### {nome}")
        elif tit:
            # cabeçalho corrido da página (MARZO. DIA II. 35 / S. HILARIO, O. Y C.)
            if not corrigido and (re.search(r"\bD[IÍ1]A\b.*(\d|\bDIA\b)|^\W*A\w?O CRI", t.upper()) or len(s) < 5
                                  or (len(s) < 30 and re.match(r"(EL )?(S[.:,]|STA\b|\$)", t))
                                  or (len(s.split()) <= 6 and len(s) < 30 and set(s.split()) & alvo
                                      - {"SAN", "SANTA", "DE", "LA", "Y"} and not t.startswith(("SAN ", "SANTA ")))):
                continue
            if out[-1].startswith("#### "):       # título partido em várias linhas
                out[-1] += " " + t
            else:
                out.append(f"#### {t}")
        else:
            # parágrafo partido pela quebra de página
            ant = out[-1]
            if (not corrigido and not ant.startswith(("#", "[Falta")) and t[:1].islower()
                    and not re.search(r"[.!?»:;)\]]$", ant)):
                out[-1] = ant[:-1] + t if ant.endswith("-") else f"{ant} {t}"
            else:
                out.append(t)
    return out


def paginar(base, m, blocos):
    """Divide o texto do mês pelas páginas do PDF. [(página, continua?, texto)]"""
    pasta = next((base / "ocr").glob(f"{m:02d}-*"))
    paginas = {int(f.stem[3:]): f.read_text(encoding="utf-8").split("\n") for f in sorted(pasta.glob("pg-*.txt"))}
    return trechos.por_pagina("\n\n".join(blocos), paginas, r"Día \d+\.", r"D.{0,2}A [A-Z]{3}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        if len(sys.argv) > 1:
            base = Path(sys.argv[1])
        else:
            # sem os PDFs: só o texto
            base = Path(tmp) / "ac"
            subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", REPO, str(base)],
                           check=True)
            subprocess.run(["git", "-C", str(base), "sparse-checkout", "set", "fiel", "fontes", "ocr"],
                           check=True)
            subprocess.run(["git", "-C", str(base), "checkout", "-q"], check=True)
        for pasta in sorted(LIVROS.glob("ano-cristiano-*")):
            m = int(pasta.name.split("-")[2])
            md, n_fiel = [], 0
            dias = separar(base, m)
            aprender([b for _, bs in dias.values() for b in bs])
            for d, (corrigido, blocos) in dias.items():
                if not blocos:
                    print(f"  aviso: {m:02d}-{d:02d} sem texto")
                    continue
                n_fiel += corrigido
                md += montar_dia(m, d, corrigido, blocos)
            pags = paginar(base, m, md)
            mantidas = trechos.gravar(pasta, pags)
            print(f"- {pasta.name}: {len(TITULOS[m])} dias, {n_fiel} corrigidos, {len(pags)} páginas, "
                  f"{mantidas} com correção de revisor")


if __name__ == "__main__":
    main()
