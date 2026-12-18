"""Livros cujo texto já vem montado (Año Cristiano, importados de EPUB): divisão em páginas
para a revisão e montagem do livro a partir delas.

Cada página fica em paginas/NNNN.txt, como nos outros livros, e é o que os revisores corrigem.
paginas/ é a fonte do livro. origem.md guarda o texto gerado automaticamente, com uma marca no
começo de cada página:

    <!-- 100 -->      página 100
    <!-- 101 + -->    página 101, que começa no meio de um parágrafo da anterior

Quando o texto automático muda (um dia foi corrigido no repositório do podcast, por exemplo),
gravar() atualiza as páginas e mantém as correções dos revisores: compara palavra por palavra
a versão automática antiga, a nova e a do revisor; se as duas mudaram a mesma palavra, vale a do revisor.

Dividir um livro que só tem texto.md (uma vez só; o texto.md é trocado pelas páginas):
    python scripts/trechos.py SLUG
"""
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

NOTA = re.compile(r"\[\^(\w+)\]:")       # nota de rodapé: na página em que é citada; no livro, vai para o fim
MARCA = re.compile(r"^<!-- (\d+)( \+)? -->\n", re.M)
TAMANHO = 2600       # letras por trecho, quando não há página escaneada
MAXIMO = 7000        # página com mais que isto (trecho completado de outra edição) é dividida


def ler_origem(pasta):
    """[(n, continua?, texto automático)] na ordem do livro."""
    f = Path(pasta) / "origem.md"
    if not f.exists():
        return []
    p = MARCA.split(f.read_text(encoding="utf-8"))[1:]
    return [(int(p[i]), bool(p[i + 1]), p[i + 2].strip()) for i in range(0, len(p), 3)]


def partir(texto, tamanho):
    """Divide em pedaços de mais ou menos `tamanho` letras, no fim de um parágrafo ou, se ele é muito
    longo, no fim de uma frase: [(continua o parágrafo anterior?, pedaço)]"""
    out, cont = [], False
    while len(texto) > tamanho * 1.4:
        cortes = [(m.start(), False) for m in re.finditer(r"\n\n", texto[:int(tamanho * 1.4)]) if m.start() > tamanho * .6
                  and not texto[:m.start()].rsplit("\n\n", 1)[-1].startswith("#")]
        cortes = cortes or [(m.end(), True) for m in re.finditer(r"[.;:?!](?= )", texto[:int(tamanho * 1.4)])
                            if m.start() > tamanho * .6]
        if not cortes:
            break
        k, meio = min(cortes, key=lambda c: abs(c[0] - tamanho))
        out.append((cont, texto[:k].strip()))
        texto, cont = texto[k:].strip(), meio
    return out + [(cont, texto.strip())]


def palavras(texto):
    sem_acento = lambda t: "".join(c for c in unicodedata.normalize("NFD", t.upper()) if "A" <= c <= "Z")
    return [(w, m.start()) for m in re.finditer(r"\S+", texto) if (w := sem_acento(m[0]))]


def por_pagina(texto, paginas, marca="(?!)", titulo="(?!)"):
    """Divide o texto do livro pelas páginas do PDF, comparando-o com o OCR de cada página (o texto já
    passou por correções, então a comparação é por grupos de 4 palavras).
    paginas = {n: [linhas do OCR]}; marca e titulo = como começa uma divisão do livro (um dia) no texto
    e no OCR. Devolve [(página, continua o parágrafo?, texto)]."""
    ws = palavras(texto)
    grupo = lambda lista, i: " ".join(w for w, _ in lista[i:i + 4])
    vezes = Counter(grupo(ws, i) for i in range(len(ws) - 3))
    onde = {g: i for i in range(len(ws) - 3) if vezes[g := grupo(ws, i)] == 1}
    inicio = {0: "bloco"}        # palavra em que começa um bloco -> tipo
    pos = {p: i for i, (_, p) in enumerate(ws)}
    for x in re.finditer(r"\n\n(#+ )?(" + marca + ")?", texto):
        k = next((pos[q] for q in range(x.end(1) if x[1] else x.end(), x.end() + 40) if q in pos), None)
        if x[2]:
            k = next((pos[q] for q in range(x.start(2), x.start(2) + 5) if q in pos), k)
        if k is not None:
            inicio[k] = "dia" if x[2] else "bloco"
    achadas = []
    for numero, linhas in sorted(paginas.items()):
        linhas = [x for x in linhas if x.strip()]
        if linhas and len(linhas[0]) < 45 and (re.search(r"\d", linhas[0]) or linhas[0].upper() == linhas[0]) \
                and not re.match(titulo, linhas[0]):
            linhas = linhas[1:]          # cabeçalho corrido
        pag = palavras(re.sub(r"-\n", "", "\n".join(linhas)))
        ancoras = [onde[g] - i for i in range(len(pag) - 3) if (g := grupo(pag, i)) in onde][:9]
        if len(ancoras) < 3:
            continue                     # estampa, página em branco, índice, página repetida
        meio = sorted(ancoras)[len(ancoras) // 2]
        k = max(0, next(a for a in ancoras if abs(a - meio) <= 8))
        abre_dia = any(re.match(titulo, x) for x in linhas[:3])
        perto = [i for i, tipo in inicio.items() if abs(i - k) <= (15 if tipo == "dia" and abre_dia else 2)]
        if perto:
            k = min(perto, key=lambda i: (inicio[i] != "dia" or not abre_dia, abs(i - k)))
        achadas.append((numero, k))
    # só a maior sequência crescente: uma página fora de ordem é um engano da comparação
    melhor = []
    for n, k in achadas:
        ant = max((x for x in melhor if x[-1][1] < k), key=len, default=[])
        melhor.append(ant + [(n, k)])
    seq = max(melhor, key=len)
    seq[0] = (seq[0][0], 0)
    out = []
    for (n, k), (_, fim) in zip(seq, seq[1:] + [(0, len(ws))]):
        ini = ws[k][1]
        if k in inicio:                  # inclui o "# " do título
            ini = texto.rfind("\n\n", 0, ini + 1) + 2 if k else 0
        bloco = texto.rfind("\n\n", 0, ini + 1) + 2 if ini else 0
        if bloco < ini and texto.startswith("#", bloco) and "\n" not in texto[bloco:ini]:
            ini = bloco                  # nunca corta um título no meio
        if not out or ini > out[-1][2]:
            out.append([n, ini != bloco and k not in inicio, ini])
    res = []
    for i, (n, cont, ini) in enumerate(out):
        t = texto[ini:out[i + 1][2] if i + 1 < len(out) else len(texto)].strip()
        partes = partir(t, TAMANHO) if len(t) > MAXIMO else [(cont, t)]
        # os pedaços extras levam número próprio, que não muda se outras páginas mudarem
        res += [(n if not j else 1000 + n * 10 + j, c if j else cont, p) for j, (c, p) in enumerate(partes[:10])]
        assert len(partes) <= 10, f"página {n} grande demais"
    return res


def fundir(base, revisor, novo):
    """Junta a correção do revisor com a mudança do texto automático, palavra por palavra."""
    if novo == base:
        return revisor
    with tempfile.TemporaryDirectory() as tmp:
        nomes = []
        for nome, t in (("revisor", revisor), ("base", base), ("novo", novo)):
            t = re.sub(r"\n\s*\n", " ¶ ", t.strip())
            nomes.append(Path(tmp) / nome)
            nomes[-1].write_text("\n".join(t.split()) + "\n", encoding="utf-8")
        r = subprocess.run(["git", "merge-file", "-p", "--ours", *map(str, nomes)], capture_output=True, text=True)
    return re.sub(r" ?¶ ?", "\n\n", " ".join(r.stdout.split())).strip() if r.stdout.strip() else revisor


def gravar(pasta, trechos):
    """trechos = [(n, continua?, texto)]. Grava origem.md e paginas/, sem perder correções."""
    d = Path(pasta) / "paginas"
    d.mkdir(exist_ok=True)
    antes = {n: t for n, _, t in ler_origem(pasta)}
    mantidas = 0
    for n, _, t in trechos:
        f = d / f"{n:04d}.txt"
        atual = f.read_text(encoding="utf-8").strip() if f.exists() else None
        if atual is not None and n in antes and atual != antes[n]:
            t = fundir(antes[n], atual, t)
            mantidas += 1
        if t != atual:
            f.write_text(t + "\n", encoding="utf-8")
    novos = {n for n, _, _ in trechos}
    for n in antes.keys() - novos:
        f = d / f"{n:04d}.txt"
        if f.exists() and f.read_text(encoding="utf-8").strip() == antes[n]:
            f.unlink()
        elif f.exists():
            print(f"  AVISO: {f} tem correção de revisor, mas a página não existe mais no texto automático")
    (Path(pasta) / "origem.md").write_text(
        "".join(f"<!-- {n}{' +' if c else ''} -->\n{t}\n\n" for n, c, t in trechos), encoding="utf-8")
    return mantidas


def juntar(pasta):
    """O livro inteiro, a partir das páginas."""
    out, notas = [], []
    for n, cont, _ in ler_origem(pasta):
        f = Path(pasta) / "paginas" / f"{n:04d}.txt"
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        t = re.sub(r"^(#{1,4} .*)$", r"\n\1\n", t, flags=re.M)
        bs = [re.sub(r"\s*\n\s*", " ", b).strip() for b in re.split(r"\n\s*\n", t) if b.strip()]
        notas += [b for b in bs if NOTA.match(b)]
        bs = [b for b in bs if not NOTA.match(b)]
        if cont and bs and out and not bs[0].startswith("#") and not out[-1].startswith("#"):
            out[-1] += " " + bs.pop(0)
        out += bs
    return out + notas


def distribuir_notas(trechos, notas):
    """Põe cada nota de rodapé no fim da página em que ela é citada."""
    res = []
    for n, cont, t in trechos:
        aqui = [b for b in notas if f"[^{NOTA.match(b)[1]}]" in t]
        notas = [b for b in notas if b not in aqui]
        res.append((n, cont, "\n\n".join([t, *aqui])))
    assert not notas, notas[:3]
    return res


def montar(pasta, meta):
    blocos = juntar(pasta)
    if meta.get("montagem") == "simples":      # texto puro: os símbolos não são formatação
        blocos = [formatar(b) for b in blocos]
    return "\n\n".join(blocos) + "\n"


def escapar(p):
    p = re.sub(r"([\\`*_\[\]<>$~^|{}#@])", r"\\\1", p)
    p = re.sub(r"^(\d+|\w)([.)])(\s)", r"\1\\\2\3", p)
    return re.sub(r"^([-+=:%])", r"\\\1", p)


def formatar(b):
    m = re.match(r"(#{1,4}) (.*)", b)
    if m:
        return f"{m[1]} {escapar(m[2])}"
    if re.match(r"\[(Faltan? en el escaneo|Las páginas .* faltan en el escaneo)[^\]]*\]$", b):
        return f"**{escapar(b)}**"
    return escapar(b)


if __name__ == "__main__":
    for slug in sys.argv[1:]:
        pasta = Path(__file__).resolve().parent.parent / "livros" / slug
        texto = (pasta / "texto.md").read_text(encoding="utf-8")
        gravar(pasta, [(i, c, t) for i, (c, t) in enumerate(partir(texto.strip(), TAMANHO), start=1)])
        (pasta / "texto.md").unlink()
        print(f"- {slug}: {len(ler_origem(pasta))} trechos")
