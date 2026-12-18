"""Monta os 12 volumes do Año Cristiano a partir do repositório do podcast.

Uso:  python scripts/importar_ano_cristiano.py [pasta do repositório ano-cristiano]
      (sem a pasta, baixa o repositório do GitHub)

Para cada dia usa o melhor texto que existir: fiel/MM-DD.txt (corrigido para o podcast) e, se
ainda não houver, o OCR de fontes/. Grava livros/ano-cristiano-MM-mes/texto.md. Roda sozinho a
cada publicação do site, então não edite esses texto.md: corrija no repositório ano-cristiano.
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
from comum import LIVROS  # noqa: E402

REPO = "https://github.com/sursum-catolico/ano-cristiano"
TITULOS = yaml.safe_load((Path(__file__).parent / "ano-cristiano-titulos.yml").read_text(encoding="utf-8"))

# Dias cujo começo a divisão automática deixou no fim do dia anterior: trecho que abre o dia
COMECO = {(2, 28): "# SAN ROMANO", (4, 5): r"MANE NL VEN REVES.*DIA QUINTO", (7, 22): "# DIA VEINTE Y DOS"}
NOTAS = {(6, 9): "[Al escaneo le faltan las páginas siguientes de este dia.]",
         (8, 1): "[Al escaneo le falta la primera página de este dia.]",
         (9, 1): "[Al escaneo le falta la primera página de este dia.]",
         (11, 2): "[Al escaneo le faltan las primeras páginas de este dia.]"}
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
    if 8 in dias and m == 6 and not dias[8][0]:     # título colado no texto
        dias[8] = (False, [re.sub(r"^SAN MEDARDO, oBisro ", "", b) for b in dias[8][1]])
    return dias


def escapar(p):
    p = re.sub(r"([\\`*_\[\]<>$~^|{}#@])", r"\\\1", p)
    p = re.sub(r"^(\d+|\w)([.)])(\s)", r"\1\\\2\3", p)
    return re.sub(r"^([-+=:%])", r"\\\1", p)


def montar_dia(m, d, corrigido, blocos):
    titulo = TITULOS[m][d]
    out = [f"# Día {d}. {titulo}"]
    if (m, d) in NOTAS and not corrigido:
        out.append(escapar(NOTAS[m, d]))
    alvo = set(simples(titulo).split())
    no_topo = True      # ainda na parte do título (DIA…, nome do santo)
    for b in blocos:
        b = re.sub(r"\s*\n\s*", " ", b).strip()
        tit = b.startswith("# ")
        t = b.lstrip("#").strip()
        s = simples(t)
        if not s or (not corrigido and ornamento(t)):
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
                out[-1] += " " + escapar(t)
            else:
                out.append(f"#### {escapar(t)}")
        else:
            # parágrafo partido pela quebra de página
            ant = out[-1]
            if (not corrigido and not ant.startswith("#") and t[:1].islower()
                    and not re.search(r"[.!?»:;)\]]$", ant)):
                out[-1] = ant[:-1] + escapar(t) if ant.endswith("-") else f"{ant} {escapar(t)}"
            else:
                out.append(escapar(t))
    return out


def main():
    with tempfile.TemporaryDirectory() as tmp:
        if len(sys.argv) > 1:
            base = Path(sys.argv[1])
        else:
            # sem os PDFs: só o texto
            base = Path(tmp) / "ac"
            subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", REPO, str(base)],
                           check=True)
            subprocess.run(["git", "-C", str(base), "sparse-checkout", "set", "fiel", "fontes", "ocr/09-septiembre"],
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
            (pasta / "texto.md").write_text("\n\n".join(md) + "\n", encoding="utf-8")
            print(f"- {pasta.name}: {len(TITULOS[m])} dias, {n_fiel} corrigidos")


if __name__ == "__main__":
    main()
