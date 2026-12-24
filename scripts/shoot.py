"""Capture chaque écran de la démo : python scripts/shoot.py [dossier]"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base, out = "http://127.0.0.1:8798", Path(sys.argv[1] if len(sys.argv) > 1 else "shots")
out.mkdir(exist_ok=True)
only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    logs = []
    for mode, theme, w in (("demo", "dark", 1360), ("demo", "light", 1360), ("real", "dark", 1360), ("demo", "dark", 800)):
        c = b.new_context(viewport={"width": w, "height": 880}, locale="fr-FR", timezone_id="America/New_York")
        c.add_init_script(f"localStorage.setItem('studio.mode','{mode}');localStorage.setItem('studio.theme','{theme}')")
        pg = c.new_page()
        pg.on("console", lambda m: m.type in ("error", "warning") and logs.append(m.text))
        pg.on("pageerror", lambda e: logs.append(str(e)))
        for name, path in (("home", "/"), ("cal", "/calendrier"), ("stats", "/stats"), ("lib", "/bibliotheque"), ("post", "/publication/1"), ("health", "/sante"), ("settings", "/reglages")):
            tag = f"{mode}-{theme}-{w}-{name}"
            if only and not any(o in tag for o in only):
                continue
            pg.goto(base + path)
            pg.wait_for_load_state("networkidle")
            pg.wait_for_timeout(300)
            wide = pg.evaluate("[...document.querySelectorAll('main, body')].some(e => e.scrollWidth > e.clientWidth + 1)")
            if wide:
                logs.append(f"déborde en largeur : {tag}")
            h = pg.evaluate("Math.max(880, ...[...document.querySelectorAll('main, main > div > div')].map(e => e.scrollHeight + 90))")
            pg.set_viewport_size({"width": w, "height": min(int(h), 2000)})
            pg.wait_for_timeout(150)
            pg.screenshot(path=out / f"{tag}.png")
            pg.set_viewport_size({"width": w, "height": 880})
        c.close()
    print("\n".join(sorted(set(logs))) or "aucune erreur")
