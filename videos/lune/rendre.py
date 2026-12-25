"""python sons.py d'abord, puis : python rendre.py apercu | python rendre.py son | python rendre.py   (image par image, puis montage avec la voix et des bruitages, sans musique)"""
import base64, json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright

D = Path(__file__).resolve().parent
FPS, N = 30, 4
FONT = base64.b64encode((D.parents[1] / "frontend/node_modules/@fontsource-variable/geist/files/geist-latin-wght-normal.woff2").read_bytes()).decode()
LEAD = 0.15
lines = json.loads((D / "mots.json").read_text(encoding="utf-8"))
cuts = [0.0] + [round(l["start"] * FPS) / FPS for l in lines[1:]] + [round((lines[-1]["end"] + 1.45) * FPS) / FPS]
tl = []
for i, l in enumerate(lines):
    ws, x = l["words"], l["text"]
    words = [{"t": w["t"], "s": x[w["p"] if j else 0:ws[j + 1]["p"] if j + 1 < len(ws) else len(x)]} for j, w in enumerate(ws)]
    tl.append({"at": cuts[i], "dur": cuts[i + 1] - cuts[i], "lead": l["start"] + LEAD - cuts[i], "words": words})
at = cuts[-1]
TOTAL = round(at * FPS)


def run(job):
    k, frames, preview = job
    enc = None if preview else subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "fast",
        "-crf", "20", "-threads", "2", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(D / f"part{k}.mp4")], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", args=["--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist"])
        pg = b.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto((D / "scenes.html").as_uri())
        gpu = pg.evaluate("([a,b,c])=>setup(a,b,c)", [tl, FONT, (D / "decors.glsl").read_text(encoding="utf-8")])
        if not k:
            print(gpu)
        for f in frames:
            jpg = base64.b64decode(pg.evaluate("t=>frame(t)", f / FPS))
            (D / f"apercu-{f:04d}.jpg").write_bytes(jpg) if preview else enc.stdin.write(jpg)
        assert not errs, errs
    if enc:
        enc.stdin.close()
        assert enc.wait() == 0


if sys.argv[1:] == ["apercu"]:
    pts = [round((s["at"] + s["dur"] * q) * FPS) for s in tl for q in (.12, .45, .7, .93)]
    run((0, pts, True))
    lst = D / "parts.txt"
    lst.write_text("".join(f"file 'apercu-{p:04d}.jpg'\n" for p in pts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(lst), "-vf", "scale=360:-1,tile=8x3", "-frames:v", "1", str(D / "planche.png")], check=True)
    lst.unlink()
    for p in pts:
        (D / f"apercu-{p:04d}.jpg").unlink()
else:
    out = D.parent / "Et si la Lune disparaissait.mp4"
    new = D / "nouveau.mp4"
    son = sys.argv[1:] == ["son"]  # refaire seulement le son, sur les images déjà calculées
    cut = [TOTAL * k // N for k in range(N + 1)]
    if not son:
      with ThreadPoolExecutor(N) as ex:
        list(ex.map(run, [(k, range(cut[k], cut[k + 1]), False) for k in range(N)]))
    if son:
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(out)]
    else:
        (D / "parts.txt").write_text("".join(f"file 'part{k}.mp4'\n" for k in range(N)))
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(D / "parts.txt")]
    cmd += ["-i", str(D / "voix.mp3"), "-i", str(D / "ambiance.wav")]
    fx = [f"[1]aresample=48000,loudnorm=I=-15:TP=-2:LRA=11,aresample=48000,aformat=channel_layouts=mono,adelay={round(LEAD * 1000)}:all=1,pan=stereo|c0=0.707*c0|c1=0.707*c0[v]", "[v]asplit[a0][cle]"]
    fx.append("anoisesrc=d=1.3:c=pink:r=48000:a=0.5:seed=1,bandpass=f=700:w=900,afade=t=in:d=0.8,afade=t=out:st=0.8:d=0.5,volume=0.35,adelay=2000[a1]")  # souffle
    fx.append("[cle]apad[cle2];[2][cle2]sidechaincompress=threshold=0.03:ratio=2.5:attack=60:release=450[a2]")  # l'ambiance baisse un peu quand la voix parle
    for i in range(1, 6):  # un souffle court à chaque changement de scène
        fx.append(f"anoisesrc=d=0.5:c=pink:r=48000:a=0.5:seed={i + 5},bandpass=f={900 + 150 * i}:w=1100,afade=t=in:d=0.2,afade=t=out:st=0.2:d=0.3,volume=0.3,adelay={round(cuts[i] * 1000) - 60}[a{i + 2}]")
    fx.append("".join(f"[a{i}]" for i in range(8)) + f"amix=8:normalize=0,apad,atrim=0:{TOTAL / FPS},alimiter=limit=0.84:level=0,aresample=async=1:first_pts=0[a]")
    subprocess.run(cmd + ["-filter_complex", ";".join(fx), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-ac", "2", "-b:a", "192k", "-movflags", "+faststart", str(new)], check=True)
    new.replace(out)
    for k in range(N):
        (D / f"part{k}.mp4").unlink(missing_ok=True)
    (D / "parts.txt").unlink(missing_ok=True)
print("durée", TOTAL / FPS, "s")
