"""python miniatures.py : une miniature 1080x1920 par vidéo et la photo de profil, dans videos/miniatures. L'essentiel tient dans le centre 3:4, montré sur le profil."""
import base64, json
from pathlib import Path
from playwright.sync_api import sync_playwright
D = Path(__file__).resolve().parent
F = base64.b64encode((D.parent / "frontend/node_modules/@fontsource-variable/geist/files/geist-latin-wght-normal.woff2").read_bytes()).decode()
CLUB = """()=>{const t=2.35;g.setTransform(1,0,0,1,0,0);g.save();g.translate(540,1130);g.scale(1.12,1.12);g.translate(-540,-1060);sky(t);hills(930,'#24466b',1,40);lamp(110,1130,420,1,-1);lamp(970,1130,420,1,1);stand(1140,{t});pitch(1130);
 guy(255,1480,1.25,{n:'9',sad:1,ph:1});guy(825,1480,1.25,{n:'10',sad:1,ph:2});guy(540,1500,1.5,{suit:1,c:BLU,hair:'#3a261c',arm:[2.5,-2.5]});ball(690,1530,50,1);g.restore();
 torn('TU REPRENDS',540,350,112,{r:-.035,seed:2});torn('UN CLUB',540,555,176,{c:YEL,r:.022,seed:4});torn('POUR 1 €',540,790,184,{c:RED,ink:CREAM,r:-.035,seed:6});torn('ÉPISODE 1',540,1640,76,{r:.02,seed:9});
 const v=g.createRadialGradient(540,900,620,540,960,1250);v.addColorStop(0,'rgba(5,8,20,0)');v.addColorStop(1,'rgba(5,8,20,.45)');g.fillStyle=v;g.fillRect(0,0,W,H);return document.getElementById('c').toDataURL('image/jpeg',.94).slice(23)}"""
LUNE = """()=>{const o=out;layer(L1,0,2.4);o.setTransform(1,0,0,1,0,0);o.filter='none';o.globalAlpha=1;o.fillStyle='#0a1530';o.fillRect(0,0,W,H);o.drawImage(L1.canvas,-62,0,W+124,H+220);
 o.textAlign='center';o.lineJoin='round';[['ET SI LA LUNE',1110,132,'#fff'],['DISPARAISSAIT ?',1262,118,'#ffd257']].forEach(([s,y,z,c])=>{o.font=`900 ${z}px Geist`;o.lineWidth=34;o.strokeStyle='#040918';o.strokeText(s,540,y);o.fillStyle=c;o.fillText(s,540,y)});
 return document.getElementById('c').toDataURL('image/jpeg',.94).slice(23)}"""
PROFIL = """()=>{g.setTransform(1,0,0,1,0,0);g.globalAlpha=1;pap(Q(-60,-60,1200,1200),YEL,{sh:0,t:FE,rim:0});crest(540,496,3.35,0);
 const o=document.createElement('canvas');o.width=o.height=1080;o.getContext('2d').drawImage(document.getElementById('c'),0,0);return o.toDataURL('image/jpeg',.95).slice(23)}"""
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist"])
    def shot(page, setup, args, js, nom):
        pg = b.new_page(); pg.on("pageerror", lambda e: print("ERREUR", e)); pg.goto((D / page).as_uri()); pg.evaluate(setup, args)
        (D / "miniatures" / nom).write_bytes(base64.b64decode(pg.evaluate(js))); pg.close()
    T = json.loads((D / "club/temps.json").read_text(encoding="utf-8"))
    shot("club/scenes.html", "([f,t])=>setup(f,t)", [F, T], CLUB, "Un club de foot pour 1 euro - episode 1.jpg")
    shot("club/scenes.html", "([f,t])=>setup(f,t)", [F, T], PROFIL, "Photo de profil - AS Valbrume.jpg")
    tl = [{"at": 0, "dur": 3.9, "lead": .2, "words": [{"t": 0, "s": "Et"}]}]
    shot("lune/scenes.html", "([a,b,c])=>setup(a,b,c)", [tl, F, (D / "lune/decors.glsl").read_text(encoding="utf-8")], LUNE, "Et si la Lune disparaissait.jpg")
