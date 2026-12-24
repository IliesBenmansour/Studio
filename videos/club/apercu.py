"""python apercu.py : une image de chaque scène, dans apercu.png"""
import base64, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
D = Path(__file__).resolve().parent
F = base64.b64encode((D.parents[1] / "frontend/node_modules/@fontsource-variable/geist/files/geist-latin-wght-normal.woff2").read_bytes()).decode()
with sync_playwright() as p:
    pg = p.chromium.launch(channel="chrome").new_page()
    pg.on("pageerror", lambda e: print("ERREUR", e))
    pg.goto((D / "scenes.html").as_uri())
    pg.evaluate("f=>setup(f)", F)
    for i in range(6):
        (D / f"a{i}.jpg").write_bytes(base64.b64decode(pg.evaluate("([i,t])=>frame(i,t)", [i, 2.6])))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(D / "a%d.jpg"), "-vf", "scale=720:-1,tile=3x2:padding=12", "-frames:v", "1", str(D / "apercu.png")], check=True)
for i in range(6):
    (D / f"a{i}.jpg").unlink()
