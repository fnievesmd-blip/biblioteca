"""Texto corrido: aplica correcoes.py e devolve, por página, linhas com tipo e palavras."""
import montar
from correcoes import FALTA, LINHAS
import re

USADAS = set()

def linhas(n):
    corpo, notas, lim = montar.blocos(n)
    out = []
    ed = LINHAS.get(n, {})
    for i, l in enumerate(corpo):
        ws = [list(w) for w in l["ws"]]
        tipo = l["tipo"]
        if i in ed:
            e = ed[i]
            if e is None: continue
            if isinstance(e, str): e = ("inicio", e)
            tipo = e[0]
            if len(e) > 1:
                cx = [min(w[2] for w in ws), min(w[3] for w in ws), max(w[2] + w[4] for w in ws), max(w[3] + w[5] for w in ws)]
                if "=>" in e[1]:
                    de, para = e[1].split("=>")
                    k = len(de.split()); lido = " ".join(w[0] for w in ws[:k])
                    assert lido.startswith(de), (n, i, de, lido)
                    resto = lido[len(de):]
                    novo = (para + resto).split()
                    x0, x1 = ws[0][2], ws[k - 1][2] + ws[k - 1][4]
                    d = (x1 - x0) / max(1, len(novo))
                    ws = [[t, 1.0, int(x0 + j * d), ws[0][3], int(d), ws[0][5]] for j, t in enumerate(novo)] + ws[k:]
                else:
                    novo = e[1].split(); d = (cx[2] - cx[0]) / len(novo)
                    ws = [[t, 1.0, int(cx[0] + j * d), cx[1], int(d), cx[3] - cx[1]] for j, t in enumerate(novo)]
        elif tipo == "verso" and not (l["rec"] > 125 and l["falta"] > 100): tipo = "cont"
        for fim, mais in FALTA.get(n, []):
            if " ".join(w[0] for w in ws).endswith(fim):
                u = ws[-1]
                if mais.startswith(u[0][:2]) and len(u[0]) > 1: ws = ws[:-1]      # palavra lida pela metade
                ws = ws + [[mais, 1.0, u[2] + (0 if ws[-1] is not u else u[4]), u[3], 40, u[5]]]
                USADAS.add((n, fim))
        out.append({"tipo": tipo, "ws": ws, "y": l["y"], "i": i})
    return out, notas

if __name__ == "__main__":
    import sys
    for n in map(int, sys.argv[1:]):
        print("==", n)
        for l in linhas(n)[0]: print(l["i"], l["tipo"], " ".join(w[0] for w in l["ws"]))
