"""Parcours réel dans le navigateur, sur des données d'essai : python scripts/parcours.py reel|demo"""
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

base, out, part = "http://127.0.0.1:8798", Path("shots"), sys.argv[1]
out.mkdir(exist_ok=True)
expect.set_options(timeout=6000)


def shot(pg, n):
    pg.wait_for_timeout(350)
    pg.screenshot(path=out / f"p-{n}.png")


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    c = b.new_context(viewport={"width": 1360, "height": 880}, locale="fr-FR", timezone_id="America/New_York")
    c.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
    c.add_init_script(f"if(!localStorage.getItem('studio.mode'))localStorage.setItem('studio.mode','{'demo' if part == 'demo' else 'real'}')")
    pg = c.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    if part == "reel":
        v = out / "essai.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=540x960:d=2", "-pix_fmt", "yuv420p", str(v)], check=True)
        pg.goto(base + "/publication/new")
        pg.get_by_label("Titre").fill("Essai du parcours")
        pg.get_by_label("Légende commune").fill("Première ligne")
        expect(pg.get_by_text("Enregistré", exact=True)).to_be_visible()
        assert "/new" not in pg.url
        url = pg.url
        pg.get_by_label("Légende commune").type(" suite")
        shot(pg, "nouveau")
        pg.goto(base + "/")  # quitter juste après avoir tapé ne perd rien
        pg.goto(url)
        expect(pg.get_by_label("Légende commune")).to_have_value("Première ligne suite")
        pg.locator("input[type=file]").set_input_files(str(v))
        shot(pg, "ajout")
        pg.get_by_role("button", name="Ajouter", exact=True).click()
        ready = pg.get_by_role("button", name="Marquer comme prête").first
        expect(ready).to_be_disabled()
        shot(pg, "sans-confirmation")
        pg.get_by_label("Sans musique").check()
        expect(ready).to_be_enabled()
        ready.click()
        expect(pg.get_by_text("Prêt", exact=True).first).to_be_visible()
        pg.get_by_role("button", name="Prochain créneau libre").first.click()
        go = pg.get_by_role("button", name="Programmer sur Instagram")
        expect(go).to_be_visible()
        go.click()
        expect(pg.get_by_text("Retirez toute musique")).to_be_visible()
        shot(pg, "programmer")
        pg.get_by_role("button", name="C'est programmé").click()
        expect(pg.get_by_text("Programmé", exact=True)).to_be_visible()
        pg.get_by_role("button", name="Copier la légende").click()
        assert pg.evaluate("navigator.clipboard.readText()") == "Première ligne suite"
        shot(pg, "programme")
        pg.goto(base + "/reglages")
        pg.get_by_role("button", name="Modifier").last.click()
        shot(pg, "compte")
        pg.keyboard.press("Escape")
        pg.get_by_role("button", name="Guide YouTube").click()
        shot(pg, "guide")
        pg.keyboard.press("Escape")
        pg.get_by_role("button", name="Taper les chiffres").last.click()
        pg.get_by_label("Abonnés").fill("12")
        shot(pg, "chiffres")
        pg.get_by_role("button", name="Enregistrer", exact=True).click()
        expect(pg.get_by_text("Chiffres enregistrés")).to_be_visible()
        pg.goto(base + "/publication/1")
        pg.wait_for_load_state("networkidle")
        shot(pg, "idee")
    else:
        pg.goto(base + "/calendrier")
        pg.get_by_role("button", name="Suivant").click()
        pg.wait_for_timeout(500)
        src = pg.locator("button[title^='Une journée à Rome']")
        cell = pg.locator("div.min-h-\\[330px\\]").nth(3)
        src.drag_to(cell)
        expect(cell.locator("button[title^='Une journée à Rome']")).to_be_visible()
        cell.locator("button[title^='Une journée à Rome']").click()
        shot(pg, "apercu")
        pg.get_by_role("button", name="Mois").click()
        shot(pg, "mois")
        pg.goto(base + "/")
        before = pg.locator("nav").inner_text(), pg.locator("section", has_text="À faire à la main").first.inner_text()
        pg.get_by_label("Tous les réseaux").select_option("youtube")
        pg.wait_for_timeout(600)
        after = pg.locator("nav").inner_text(), pg.locator("section", has_text="À faire à la main").first.inner_text()
        assert before == after, "un filtre a caché une tâche ou un problème"
        shot(pg, "filtre")
        pg.goto(base + "/stats")
        pg.get_by_role("button", name="Vues", exact=True).click()
        pg.wait_for_timeout(400)
        nums = [int("".join(ch for ch in t if ch.isdigit())) for t in pg.locator("table").nth(1).locator("tbody tr td:nth-child(4)").all_inner_texts()]
        assert nums == sorted(nums, reverse=True) and len(nums) == 14, nums
        pg.mouse.move(800, 420)
        shot(pg, "stats")
        pg.goto(base + "/bibliotheque")
        pg.get_by_role("button", name="Effacer").click()
        pg.get_by_text("Et si le Soleil était bleu ?").click()
        shot(pg, "detail")
    assert not errs, errs
    print("parcours", part, "réussi")
