"""python sons.py, puis python rendre.py apercu | son | (rien = tout). Voix + bruitages, aucune musique."""
import base64, json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from playwright.sync_api import sync_playwright
D = Path(__file__).resolve().parent
OUT = D.parent / "Un club de foot pour 1 euro - episode 1.mp4"
FPS, N, LEAD = 30, 5, 0.12
F = base64.b64encode((D.parents[1] / "frontend/node_modules/@fontsource-variable/geist/files/geist-latin-wght-normal.woff2").read_bytes()).decode()
T = json.loads((D / "temps.json").read_text(encoding="utf-8"))
T["coupes"] = [0] + [c + LEAD - .08 for c in T["coupes"][1:]]
T["sous"] = [[a + LEAD, b + LEAD, s] for a, b, s in T["sous"]]
TOTAL = round(T["coupes"][-1] * FPS)
ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


def run(k, frames, sink):
    with sync_playwright() as p:
        pg = p.chromium.launch(channel="chrome", args=["--enable-gpu", "--use-angle=d3d11", "--ignore-gpu-blocklist"]).new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto((D / "scenes.html").as_uri())
        pg.evaluate("([f,t])=>setup(f,t)", [F, T])
        for f in frames:
            sink(f, base64.b64decode(pg.evaluate("t=>frame(t)", f / FPS)))
        assert not errs, errs


def part(k):
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "24.5", "-threads", "2",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(D / f"part{k}.mp4")], stdin=subprocess.PIPE)
    run(k, range(TOTAL * k // N, TOTAL * (k + 1) // N), lambda f, b: enc.stdin.write(b))
    enc.stdin.close()
    assert enc.wait() == 0


if sys.argv[1:2] == ["apercu"]:
    pts = [float(x) for x in sys.argv[2:]]
    names = []
    def sink(f, b):
        names.append(D / f"a{len(names):02d}.jpg"); names[-1].write_bytes(b)
    run(0, [round(x * FPS) for x in pts], sink)
    ff("-i", D / "a%02d.jpg", "-vf", f"scale=300:-1,tile=8x{-(-len(pts) // 8)}", "-frames:v", 1, D / "planche.png")
    for n in names:
        n.unlink()
else:
    son = sys.argv[1:] == ["son"]
    if not son:
        with ThreadPoolExecutor(N) as ex:
            list(ex.map(part, range(N)))
        (D / "parts.txt").write_text("".join(f"file 'part{k}.mp4'\n" for k in range(N)))
    src = ["-i", OUT] if son else ["-f", "concat", "-i", D / "parts.txt"]
    fx = (f"[1]aresample=48000,loudnorm=I=-15:TP=-2:LRA=11,aresample=48000,aformat=channel_layouts=mono,adelay={round(LEAD * 1000)}:all=1,pan=stereo|c0=0.707*c0|c1=0.707*c0[v];[v]asplit[a][k];[k]apad[k2];"
          f"[2][k2]sidechaincompress=threshold=0.03:ratio=2.2:attack=60:release=400[b];[a][b]amix=2:normalize=0:duration=longest,apad,atrim=0:{TOTAL / FPS},alimiter=limit=0.84:level=0,aresample=async=1:first_pts=0[m]")
    ff(*src, "-i", D / "voix.mp3", "-i", D / "ambiance.wav", "-filter_complex", fx, "-map", "0:v", "-map", "[m]", "-c:v", "copy", "-c:a", "aac", "-ac", 2, "-b:a", "192k", "-movflags", "+faststart", D / "nouveau.mp4")
    (D / "nouveau.mp4").replace(OUT)
    for n in [D / "parts.txt", *(D / f"part{k}.mp4" for k in range(N))]:
        n.unlink(missing_ok=True)
    print("durée", TOTAL / FPS)
