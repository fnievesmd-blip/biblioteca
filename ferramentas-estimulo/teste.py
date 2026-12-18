"""Compara motores de OCR em páginas de amostra do Estímulo prático (1762, «s» longo)."""
import subprocess, time, urllib.request
from pathlib import Path
from PIL import Image
ID = "estimulopraticop00bernuoft"
SAI = Path("ferramentas-estimulo/teste"); SAI.mkdir(exist_ok=True)
TMP = Path("/tmp/amostra"); TMP.mkdir(exist_ok=True)

def sh(nome, cmd):
    t = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(nome, r.returncode, f"{time.time()-t:.0f}s", (r.stderr or r.stdout)[-600:] if r.returncode else "", flush=True)
    return r

imgs = []
for n in (8, 20, 21, 250, 400):
    f = TMP / f"{n:04d}.jp2"
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{ID}_jp2.zip/{ID}_jp2%2F{ID}_{n:04d}.jp2", f)
    im = Image.open(f).convert("RGB"); print(n, im.size, flush=True)
    p = TMP / f"{n:04d}.png"; im.save(p); imgs.append(p)

for lang in ("por", "por_best", "spa_old_best", "ita_old_best", "por_best+spa_old_best", "spa_old_best+por_best", "frm_best"):
    for p in imgs:
        r = sh(f"{lang} {p.stem}", ["tesseract", str(p), "stdout", "-l", lang, "--psm", "3"])
        (SAI / f"{p.stem}-{lang}.txt").write_text(r.stdout)

# CATMuS-Print: modelo aberto do Kraken para impressos antigos
r = sh("kraken list", ["kraken", "--version"]); print(r.stdout)
r = sh("kraken get", ["kraken", "get", "10.5281/zenodo.10592716"]); print(r.stdout[-800:], r.stderr[-800:])
mods = [m for d in (Path.home()/".config", Path.home()/".local", Path(".")) if d.exists() for m in d.rglob("*.mlmodel")]
print("modelos:", mods)
for m in mods:
    for p in imgs:
        out = SAI / f"{p.stem}-kraken-{m.stem}.txt"
        sh(f"kraken {m.stem} {p.stem}", ["kraken", "-i", str(p), str(out), "segment", "-bl", "ocr", "-m", str(m)])
