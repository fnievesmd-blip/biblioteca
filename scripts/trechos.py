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
from pathlib import Path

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
    out = []
    for n, cont, _ in ler_origem(pasta):
        f = Path(pasta) / "paginas" / f"{n:04d}.txt"
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        t = re.sub(r"^(#{1,4} .*)$", r"\n\1\n", t, flags=re.M)
        bs = [re.sub(r"\s*\n\s*", " ", b).strip() for b in re.split(r"\n\s*\n", t) if b.strip()]
        if cont and bs and out and not bs[0].startswith("#") and not out[-1].startswith("#"):
            out[-1] += " " + bs.pop(0)
        out += bs
    return out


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
