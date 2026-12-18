"""Trechos duvidosos: as palavras em que o OCR teve pouca certeza, com a posição na imagem.

Grava livros/<slug>/confianca.json, que a página "Revisar" usa para ordenar as páginas
por prioridade e destacar os trechos. Uma linha por página:

  "33": {"h": <hash do texto que saiu do OCR>, "c": <confiança média>, "d": [trecho, …]}
  trecho = [palavra, anterior, seguinte, motivo, x, y, largura, altura]

x, y, largura e altura são milésimos da página. motivo: 1 = leitura incerta do OCR;
2 = palavra estranha (letras provavelmente trocadas, ex.: «intetectuais»).
Se o texto da página não bate mais com "h", a página já foi corrigida por alguém.

ocr.py gera o arquivo junto com o OCR. Para um livro que ainda não o tem (o OCR é
refeito só para medir a certeza; o texto das páginas não é alterado):

    python scripts/confianca.py SLUG
"""
import difflib
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ARQUIVO = "confianca.json"
LIMITE_RARA = 65     # abaixo disto, palavra pouco usada no livro é duvidosa
LIMITE_COMUM = 35    # palavra comum no livro costuma estar certa mesmo com nota baixa
# letras que o OCR confunde em impressos antigos
TROCAS = [("t", "l"), ("i", "l"), ("c", "e"), ("n", "u"), ("h", "b"), ("f", "s"), ("f", "t"),
          ("rn", "m"), ("ni", "m"), ("in", "m"), ("cl", "d"), ("li", "h"), ("ii", "u"), ("v", "y")]
TROCAS += [(b, a) for a, b in TROCAS]


def hash_texto(texto):
    return hashlib.sha1(texto.strip().encode("utf-8")).hexdigest()[:12]


def miolo(p):
    """A palavra sem a pontuação em volta."""
    return re.sub(r"^[\W_]+|[\W_]+$", "", p)


def letras_trocadas(p, freq):
    """A palavra é rara e, trocando letras parecidas, vira uma palavra comum do livro?"""
    if len(p) < 5 or freq[p] > 1 or not p.isalpha():
        return False
    for a, b in TROCAS:
        i = p.find(a)
        while i >= 0:
            if freq[p[:i] + b + p[i + len(a):]] >= 5:
                return True
            i = p.find(a, i + 1)
    return False


def motivo(palavra, conf, freq):
    """0 = sem dúvida; 1 = leitura incerta; 2 = palavra estranha."""
    m = miolo(palavra)
    if not m:
        return 0
    if re.search(r"[^\W\d_]\d|\d[^\W\d_]", m) and not re.fullmatch(r"\d+[ªºao.]*", m):
        return 2  # número no meio da palavra
    if re.search(r"[a-zà-ÿ][A-ZÀ-Þ]", m) or re.search(r"[a-zà-ÿ][;:!?|{}\[\]»+*=][a-zà-ÿ]", m):
        return 2  # maiúscula ou sinal no meio da palavra
    cortada = palavra.rstrip().endswith("-")
    if not cortada and letras_trocadas(m.lower(), freq):
        return 2
    return int(conf < (LIMITE_COMUM if freq[m.lower()] >= 5 else LIMITE_RARA))


def gravar(pasta, resultados, textos, corrigidas=()):
    """resultados = {n: (confiança média, [(palavra, conf, x, y, l, a)])}; textos = {n: texto atual}."""
    freq = Counter(miolo(w[0]).lower() for _, ws in resultados.values() for w in ws)
    salvar(pasta, calcular(resultados, textos, freq, corrigidas))


def atualizar(pasta, resultados, textos):
    """Troca só as páginas de resultados; textos = {n: texto} do livro inteiro, já com as páginas novas."""
    freq = Counter(miolo(p).lower() for t in textos.values() for p in t.split())
    salvar(pasta, {**carregar(pasta), **calcular(resultados, textos, freq)})


def calcular(resultados, textos, freq, corrigidas=()):
    paginas = {}
    for n, (media, ws) in sorted(resultados.items()):
        d = []
        for i, (p, conf, *caixa) in enumerate(ws):
            m = motivo(p, conf, freq)
            if m:
                d.append([p, ws[i - 1][0] if i else "", ws[i + 1][0] if i + 1 < len(ws) else "", m, *caixa])
        h = "" if n in corrigidas else hash_texto(textos.get(n, ""))
        paginas[n] = {"h": h, "c": round(media), "d": d}
    return paginas


def salvar(pasta, paginas):
    linhas = [f'"{n}": ' + json.dumps(p, ensure_ascii=False, separators=(",", ":")) for n, p in sorted(paginas.items())]
    (Path(pasta) / ARQUIVO).write_text("{\n" + ",\n".join(linhas) + "\n}\n", encoding="utf-8")


def carregar(pasta):
    f = Path(pasta) / ARQUIVO
    return {int(k): v for k, v in json.loads(f.read_text(encoding="utf-8")).items()} if f.exists() else {}


def so_texto(pasta, textos, freq):
    """Livro sem imagem: só as palavras estranhas, achadas pelo próprio texto (sem posição)."""
    paginas = {}
    for n, t in textos.items():
        ws, d = t.split(), []
        for i, p in enumerate(ws):
            if estranha(p, freq):
                d.append([p, ws[i - 1] if i else "", ws[i + 1] if i + 1 < len(ws) else "", 2, 0, 0, 0, 0])
        paginas[n] = {"h": hash_texto(t), "c": 0, "d": d}
    salvar(pasta, paginas)


def de_medidas(pasta, medidas, textos, freq):
    """Livro montado de outro texto, com PDF: medidas = {página: [[palavra, nota, x, y, l, a, linha], …]}.
    Só entram as palavras que ainda estão no texto (muitas já foram corrigidas)."""
    paginas = {}
    for n, t in textos.items():
        ws = []
        for w in medidas.get(str(n), []):
            if ws and ws[-1][0].endswith("-") and ws[-1][6] != w[6] and w[0][:1].islower():
                ws[-1] = [ws[-1][0][:-1] + w[0], min(ws[-1][1], w[1]), *ws[-1][2:]]     # palavra cortada
            else:
                ws.append(w)
        # casa as duas leituras palavra a palavra; a palavra estranha do texto entra mesmo que a
        # leitura com as notas a tenha lido certo («cllos» / «ellos»)
        alvo, d = t.split(), []
        lidas = [w[0] for w in ws]
        for tipo, i1, i2, j1, j2 in difflib.SequenceMatcher(None, lidas, alvo, autojunk=False).get_opcodes():
            for j in range(j1, j2):
                i = i1 + j - j1 if tipo == "equal" or (tipo == "replace" and i2 - i1 == j2 - j1) else None
                m = 2 if estranha(alvo[j], freq) else 0
                if not m and tipo == "equal":
                    m = motivo(alvo[j], ws[i][1], freq)
                if m:
                    caixa = ws[i][2:6] if i is not None else [0, 0, 0, 0]
                    d.append([alvo[j], alvo[j - 1] if j else "", alvo[j + 1] if j + 1 < len(alvo) else "", m, *caixa])
        paginas[n] = {"h": hash_texto(t), "c": round(sum(w[1] for w in ws) / max(1, len(ws))), "d": d}
    salvar(pasta, paginas)


def estranha(palavra, freq):
    """Como motivo(), mas com a contagem de palavras de muitos livros juntos: pega também as curtas."""
    if "](" in palavra:      # nota com link
        return False
    if motivo(palavra, 100, Counter()) == 2:
        return True
    m = miolo(palavra).lower()
    if len(m) < 2 or not m.isalpha() or palavra.endswith("-"):
        return False
    alvo = max(25 if len(m) > 2 else 2000, 60 * freq[m])      # «cl» por «el»
    for a, b in TROCAS:
        i = m.find(a)
        while i >= 0:
            if freq[m[:i] + b + m[i + len(a):]] >= alvo:
                return True
            i = m.find(a, i + 1)
    return False


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    import tempfile
    from comum import livros
    from ocr import reconhecer
    from paginas import ler
    for pasta, meta in livros():
        if pasta.name in sys.argv[1:]:
            with tempfile.TemporaryDirectory() as tmp:
                res = reconhecer(pasta, meta, tmp)
            gravar(pasta, {n: (c, ws) for n, (_, c, ws) in enumerate(res, start=1)}, dict(ler(pasta)))
            print(f"- {pasta.name}: {ARQUIVO} gravado")
