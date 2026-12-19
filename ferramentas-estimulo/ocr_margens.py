"""Relê só as notas de margem, nas imagens originais (JP2), com Kraken e Tesseract."""
import json, subprocess, sys, time, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageOps
ID = "estimulopraticop00bernuoft"
parte, total = map(int, sys.argv[1:])
M = json.load(open("ferramentas-estimulo/margens.json"))
img, sai = Path("/tmp/m"), Path("saida"); img.mkdir(); sai.mkdir()
for k, (w, h, i, f, y0, y1) in M.items():
    n = int(k)
    if n % total != parte: continue
    for t in range(8):
        try:
            urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{ID}_jp2.zip/{ID}_jp2%2F{ID}_{n:04d}.jp2", "/tmp/a.jp2"); break
        except Exception as e: print(n, e); time.sleep(5 * (t + 1))
    im = Image.open("/tmp/a.jp2").convert("L"); e = im.width / w
    x0, x1 = (f + 4, w) if n % 2 else (0, i - 4)
    c = im.crop((int(x0 * e), max(0, int(y0 * e)), int(x1 * e), min(im.height, int(y1 * e))))
    c = ImageOps.autocontrast(c, cutoff=1)
    c = ImageOps.expand(c.resize((int(c.width * 1.5), int(c.height * 1.5)), Image.LANCZOS), 80, fill=235)
    c.save(img / f"{n:04d}.png"); (img / f"{n:04d}.geo").write_text(json.dumps([x0, y0, e * 1.5]))
modelo = next((Path.home() / ".local/share").rglob("catmus-print*.mlmodel"))
subprocess.run(["kraken", "-a", "-I", str(img / "*.png"), "-o", ".xml", "segment", "-bl", "ocr", "-m", str(modelo)], check=True)
for p in sorted(img.glob("*.png")):
    n = p.stem; x0, y0, e = json.loads((img / f"{n}.geo").read_text())
    x = img / f"{n}.xml"
    if not x.exists(): x = img / f"{n}.png.xml"
    r = ET.parse(x).getroot(); ls = []
    for el in r.iter(): el.tag = el.tag.split("}")[-1]
    for tl in r.iter("TextLine"):
        ws = [[s.get("CONTENT", ""), round(float(s.get("WC", 0)), 2)] + [round(v) for v in ((float(s.get("HPOS")) - 80) / e + x0, (float(s.get("VPOS")) - 80) / e + y0, float(s.get("WIDTH")) / e, float(s.get("HEIGHT")) / e)] for s in tl.iter("String") if s.get("HPOS") and s.get("CONTENT", "").strip()]
        if ws: ls.append({"b": tl.get("BASELINE", ""), "p": ws, "y": round((float(tl.get("VPOS") or 80) - 80) / e + y0), "a": round(float(tl.get("HEIGHT") or 0) / e)})
    t = subprocess.run(["tesseract", str(p), "stdout", "-l", "lat+por", "--psm", "6"], capture_output=True, text=True).stdout
    (sai / f"{n}.json").write_text(json.dumps({"k": ls, "t": t}, ensure_ascii=False, separators=(",", ":")))
print(len(list(sai.iterdir())))
