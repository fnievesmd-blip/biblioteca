"""Monta o texto de cada página (ortografia original) a partir das linhas do Kraken:
separa o corpo das notas de margem, tira cabeçalho, assinatura de caderno e palavra de chamada,
e marca parágrafos, versos e títulos. Devolve tokens com nota e posição."""
import json, re, unicodedata, statistics as st
from pathlib import Path
AQUI = Path(__file__).parent

def palavras(l):
    return [[unicodedata.normalize("NFC", w[0]), *w[1:]] for w in l["p"] if w[0].strip()]

def separar_colada(ws, fim):
    """Fim de linha cortado por hífen e colado à nota de margem («Amfilo-Ursus») -> duas palavras."""
    out = []
    for w in ws:
        m = re.match(r"^([a-zà-ÿ]+[-¬])(\S+)$", w[0], re.I) if fim and w[2] < fim - 15 and w[2] + w[4] > fim + 25 else None
        if m:
            out += [[m[1], w[1], w[2], w[3], int(fim - w[2]), w[5]], [m[2], w[1], int(fim + 20), w[3], int(w[2] + w[4] - fim - 20), w[5]]]
        else:
            out.append(w)
    return out

def separar_inicio(ws, ini):
    """Página par: nota cortada por hífen e colada à primeira palavra do corpo («He-quer») -> duas palavras."""
    out = []
    for w in ws:
        m = re.match(r"^(\S*?[A-Za-zÀ-ÿœæιςν]-)([A-Za-zÀ-ÿ]+.*)$", w[0]) if w[2] < ini - 25 and w[2] + w[4] > ini + 12 else None
        if m:
            out += [[m[1], w[1], w[2], w[3], int(ini - 15 - w[2]), w[5]], [m[2], w[1], int(ini), w[3], int(w[2] + w[4] - ini), w[5]]]
        else: out.append(w)
    return out

def base(l):
    n = [float(v) for v in l["b"].replace(",", " ").split()]
    return sum(n[1::2]) / len(n[1::2]) if n else l["y"] + l["a"] * .7

def pagina(n):
    """[{'tipo': 'p'|'cont'|'verso'|'titulo'|'nota', 'ws': [...], 'y', 'x'}]"""
    d = json.loads((AQUI / "linhas" / f"{n:04d}.json").read_text())
    W, H = d["w"], d["h"]
    ls = []
    for l in d["linhas"]:
        ws = palavras(l)
        if ws:
            ls.append({"ws": ws, "y": base(l), "x": ws[0][2], "x2": ws[-1][2] + ws[-1][4], "h": l["a"]})
    longas = [l for l in ls if l["x2"] - l["x"] > W * .7]
    if len(longas) < 4:
        return [], [], (0, W)
    impar = n % 2 == 1                      # página ímpar: margem à direita
    ini = st.median(l["x"] for l in longas) if impar else None
    fim = None if impar else st.median(l["x2"] for l in longas)
    larg = 1155
    if impar: fim = min(st.median(l["x2"] for l in longas), ini + larg + 12)
    else: ini = max(st.median(l["x"] for l in longas), fim - larg - 12)
    corpo, notas = [], []
    for l in ls:
        dentro, fora = [], []
        ws = separar_colada(l["ws"], fim if impar else None)
        if not impar: ws = separar_inicio(ws, ini)
        if len(ws) > 3 and not impar and re.fullmatch(r"[eao]|se", ws[0][0]) and 0 <= ini - ws[0][2] - ws[0][4] < 21 and ws[1][2] + ws[1][4] / 2 > ini - 12:
            ws[0] = [*ws[0][:2], int(ini), *ws[0][3:]]          # «e», «a», «o» do corpo, um pouco para fora da coluna
        for w in ws:
            cx = w[2] + w[4] / 2
            (fora if (cx > fim + 12 if impar else cx < ini - 12) else dentro).append(w)
        for parte, dest in ((dentro, corpo), (fora, notas)):
            if parte:
                dest.append({"ws": parte, "y": l["y"], "x": parte[0][2], "x2": parte[-1][2] + parte[-1][4]})
    corpo.sort(key=lambda l: l["y"]); notas.sort(key=lambda l: l["y"])
    # pedaços da mesma linha
    for grupo, tol in ((corpo, 18), (notas, 9)):
        i = 1
        while i < len(grupo):
            a, b = grupo[i - 1], grupo[i]
            if abs(a["y"] - b["y"]) < tol and (a["x2"] <= b["x"] + 15 or b["x2"] <= a["x"] + 15):
                a["ws"] = sorted(a["ws"] + b["ws"], key=lambda w: w[2])
                a["x"], a["x2"] = min(a["x"], b["x"]), max(a["x2"], b["x2"])
                del grupo[i]
            else: i += 1
    txt = lambda l: " ".join(w[0] for w in l["ws"])
    # cabeçalho
    while corpo and corpo[0]["y"] < 130 and (re.search(r"(?i)guir|fugir|e?stimulo|prat[it]co|\bmal\b", txt(corpo[0])) or len(txt(corpo[0])) < 6):
        corpo.pop(0)
    notas = [l for l in notas if l["y"] > 130 or len(txt(l)) > 4]
    # rodapé: assinatura e palavra de chamada, abaixo da última linha de texto
    if corpo:
        ult = corpo[-1]
        while corpo and corpo[-1]["y"] > 1960 and (corpo[-1]["x"] > ini + (fim - ini) * .55 or re.fullmatch(r"[A-Z][a-zA-Z]? ?[ivxIV]{0,4}\.?( \S+)?", txt(corpo[-1])) or
              (len(txt(corpo[-1])) < 32 and corpo[-1]["x"] > ini + (fim - ini) * .35)):
            corpo.pop()
    return corpo, notas, (ini, fim)

TITULO = re.compile(r"^(E?X?E[MN]PLO|EXEMPL|KEMPLO|NOTAS|REFLEX|ANNOTA|S\.? |§|\$)")

def blocos(n):
    """Linhas da página com tipo: titulo, inicio (parágrafo novo), cont, verso."""
    corpo, notas, (ini, fim) = pagina(n)
    xs = [l["x"] for l in corpo]
    for i, l in enumerate(corpo):
        viz = sorted(xs[max(0, i - 4):i + 5])
        esq = viz[len(viz) // 4] if viz else ini          # margem esquerda local (a página entorta)
        if abs(esq - ini) > 40: esq = ini
        rec, falta = l["x"] - esq, fim - l["x2"]
        t = " ".join(w[0] for w in l["ws"])
        ant = corpo[i - 1] if i else None
        salto = l["y"] - ant["y"] if ant else 0
        if TITULO.match(t) and len(t) < 40 and rec > 150 or (rec > 180 and falta > 180 and t.isupper() and len(t) > 2):
            l["tipo"] = "titulo"
        elif rec > 125 and falta > 60 or rec > 200: l["tipo"] = "verso"
        elif rec > 30: l["tipo"] = "inicio"
        else: l["tipo"] = "cont"
        l["rec"], l["salto"], l["falta"] = round(rec), round(salto), round(falta)
    return corpo, notas, (ini, fim)

if __name__ == "__main__":
    import sys
    for n in map(int, sys.argv[1:]):
        c, m, lim = blocos(n)
        print("==", n, lim)
        for l in c: print(f"{l['tipo']:7}{l['x']-lim[0]:6.0f} {l['x2']-lim[1]:6.0f} {l['y']:6.0f}", " ".join(w[0] for w in l["ws"]))
        for l in m: print("   NOTA", f"{l['y']:.0f}", " ".join(w[0] for w in l["ws"]))
