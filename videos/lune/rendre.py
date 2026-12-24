"""python rendre.py apercu | python rendre.py   (image par image, puis montage avec la voix et deux bruitages, sans musique)"""
import base64, json, subprocess, sys, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright

D = Path(__file__).resolve().parent
FPS, N = 30, 4
FONT = base64.b64encode((D.parents[1] / "frontend/node_modules/@fontsource-variable/geist/files/geist-latin-wght-normal.woff2").read_bytes()).decode()
tl, at = [], 0.0
for i, l in enumerate(json.loads((D / "mots.json").read_text(encoding="utf-8-sig"))):
    ws, x = l["words"], l["text"]
    words = [{"t": w["t"], "s": x[w["p"] if j else 0:ws[j + 1]["p"] if j + 1 < len(ws) else len(x)]} for j, w in enumerate(ws)]
    with wave.open(str(D / f"v{i}.wav")) as v:
        voice = v.getnframes() / v.getframerate()
    lead = 0.15
    dur = round((lead + voice - 0.63 + {0: 0.75, 5: 1.7}.get(i, 0.45)) * FPS) / FPS
    tl.append({"at": at, "dur": dur, "lead": lead, "words": words})
    at += dur
TOTAL = round(at * FPS)


def run(job):
    k, frames, preview = job
    enc = None if preview else subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "fast",
        "-crf", "17", "-threads", "2", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(D / f"part{k}.mp4")], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto((D / "scenes.html").as_uri())
        pg.evaluate("([a,b])=>setup(a,b)", [tl, FONT])
        for f in frames:
            jpg = base64.b64decode(pg.evaluate("t=>frame(t)", f / FPS))
            (D / f"apercu-{f:04d}.jpg").write_bytes(jpg) if preview else enc.stdin.write(jpg)
        assert not errs, errs
    if enc:
        enc.stdin.close()
        assert enc.wait() == 0


if len(sys.argv) > 1:
    pts = [round((s["at"] + s["dur"] * q) * FPS) for s in tl for q in (.3, .8)]
    run((0, pts, True))
    lst = D / "parts.txt"
    lst.write_text("".join(f"file 'apercu-{p:04d}.jpg'\n" for p in pts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(lst), "-vf", "scale=360:-1,tile=6x2", "-frames:v", "1", str(D / "planche.png")], check=True)
    lst.unlink()
    for p in pts:
        (D / f"apercu-{p:04d}.jpg").unlink()
else:
    cut = [TOTAL * k // N for k in range(N + 1)]
    with ThreadPoolExecutor(N) as ex:
        list(ex.map(run, [(k, range(cut[k], cut[k + 1]), False) for k in range(N)]))
    (D / "parts.txt").write_text("".join(f"file 'part{k}.mp4'\n" for k in range(N)))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(D / "parts.txt")]
    for i in range(6):
        cmd += ["-i", str(D / f"v{i}.wav")]
    fx = [f"[{i + 1}]aresample=48000,adelay={round((s['at'] + s['lead']) * 1000)}[a{i}]" for i, s in enumerate(tl)]
    fx.append("anoisesrc=d=1.3:c=pink:r=48000:a=0.5:seed=1,bandpass=f=700:w=900,afade=t=in:d=0.8,afade=t=out:st=0.8:d=0.5,volume=0.35,adelay=1250[a6]")  # souffle
    d2 = tl[2]["dur"]
    fx.append(f"anoisesrc=d={d2}:c=brown:r=48000:a=0.5:seed=2,highpass=f=150,lowpass=f=1400,tremolo=f=0.4:d=0.6,afade=t=in:d=0.4,afade=t=out:st={d2 - .5}:d=0.5,volume=0.22,adelay={round(tl[2]['at'] * 1000)}[a7]")  # vagues
    fx.append("".join(f"[a{i}]" for i in range(8)) + f"amix=8:normalize=0,apad,atrim=0:{TOTAL / FPS},loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000[a]")
    out = D.parent / "Et si la Lune disparaissait.mp4"
    subprocess.run(cmd + ["-filter_complex", ";".join(fx), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
    for k in range(N):
        (D / f"part{k}.mp4").unlink()
    (D / "parts.txt").unlink()
print("durée", TOTAL / FPS, "s")
