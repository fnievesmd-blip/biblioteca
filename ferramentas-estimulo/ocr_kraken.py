"""OCR de um pedaço do livro com Kraken + CATMuS-Print (lê o «s» longo).

Uso: python ocr_kraken.py PARTE TOTAL
Grava saida/NNNN.json (NNNN = página do PDF do archive.org):
  {"w": largura, "h": altura, "linhas": [{"x","y","l","a", "p": [[palavra, nota, x, y, l, a], …]}, …]}
"""
import json, subprocess, sys, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
ID = "estimulopraticop00bernuoft"
parte, total = map(int, sys.argv[1:])
urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{ID}.pdf", "/tmp/l.pdf")
n = int(next(l for l in subprocess.run(["pdfinfo", "/tmp/l.pdf"], capture_output=True, text=True).stdout.splitlines()
             if l.startswith("Pages")).split()[1])
print("páginas do PDF:", n)
img, sai = Path("/tmp/img"), Path("saida"); img.mkdir(); sai.mkdir()
for p in range(1, n + 1):
    if p % total == parte:
        subprocess.run(["pdftoppm", "-r", "300", "-png", "-singlefile", "-f", str(p), "-l", str(p), "/tmp/l.pdf", str(img / f"{p:04d}")], check=True)
modelo = next((Path.home() / ".local/share").rglob("catmus-print*.mlmodel"))
subprocess.run(["kraken", "-a", "-I", str(img / "*.png"), "-o", ".xml", "segment", "-bl", "ocr", "-m", str(modelo)], check=True)
num = lambda e, k: round(float(e.get(k, 0)))
cx = lambda e: [num(e, k) for k in ("HPOS", "VPOS", "WIDTH", "HEIGHT")]
feitas = 0
for x in sorted(img.glob("*.xml")):
    r = ET.parse(x).getroot()
    for e in r.iter(): e.tag = e.tag.split("}")[-1]
    pg = next(r.iter("Page"))
    ls = []
    for tl in r.iter("TextLine"):
        a = cx(tl)
        ps = [[s.get("CONTENT", ""), round(float(s.get("WC", 0)), 2), *cx(s)] for s in tl.iter("String")]
        ls.append(dict(zip("xyla", a), b=tl.get("BASELINE", ""), p=ps))
    nome = x.name.split(".")[0]
    (sai / f"{nome}.json").write_text(json.dumps({"w": num(pg, "WIDTH"), "h": num(pg, "HEIGHT"), "linhas": ls}, ensure_ascii=False, separators=(",", ":")))
    feitas += 1
print("feitas:", feitas, "de", len(list(img.glob("*.png"))))
assert feitas == len(list(img.glob("*.png"))), [p.name for p in img.iterdir()][:6]
