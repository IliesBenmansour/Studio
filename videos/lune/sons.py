"""python sons.py : fabrique ambiance.wav (bruitages d'environnement calculés, aucune musique, aucun enregistrement). Demande numpy (Python du système)."""
import json, wave
from pathlib import Path
import numpy as np
D = Path(__file__).resolve().parent
SR, FPS = 48000, 30
L = json.loads((D / "mots.json").read_text(encoding="utf-8"))
C = [0.0] + [round(l["start"] * FPS) / FPS for l in L[1:]] + [round((L[-1]["end"] + 1.45) * FPS) / FPS]  # mêmes coupes que rendre.py
R = np.random.default_rng(7)
db = lambda x: 10 ** (x / 20)


def noise(d, lo, hi, tilt=0.5):
    """Bruit filtré entre lo et hi (Hz), stéréo, niveau moyen 1."""
    n = int(d * SR)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / np.sqrt((1 + (lo / np.maximum(f, 1)) ** 4) * (1 + (f / hi) ** 4)) / np.maximum(f, 20) ** tilt
    x = np.fft.irfft(np.fft.rfft(R.standard_normal((2, n))) * g, n)
    return x / x.std()


def slow(d, per, lo=0.0):
    k = np.arange(int(d / per) + 3)
    v = np.interp(np.arange(int(d * SR)) / SR / per, k, R.random(len(k)))
    return lo + (1 - lo) * v * v * (3 - 2 * v)


def pan(x, p):
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)])


def put(b, x, t, g=1.0):
    i = int(t * SR)
    x = x[:, :max(0, b.shape[1] - i)]
    b[:, i:i + x.shape[1]] += x * g


def echo(x, d=0.9, wet=0.35):
    n = int(d * SR)
    ir = R.standard_normal((2, n)) * np.exp(-np.arange(n) / SR * 6)
    ir /= np.sqrt((ir ** 2).sum(1, keepdims=True))
    m = x.shape[1] + n
    w = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)
    w[:, :x.shape[1]] += x / max(wet, 1e-6) * 1.0
    return w * wet


def waves(d, per, t0, big=1.0):
    """Vagues : un grondement qui monte, puis la mousse qui se retire."""
    t = np.arange(int(d * SR)) / SR
    b = noise(d, 120, 900) * 0.30
    low, foam = noise(d, 150, 1300), noise(d, 900, 6500, 0.3)
    k = t0
    while k < d:
        u = t - k
        rise = np.where(u < 0, np.exp(-(u / (per * .20)) ** 2), np.exp(-u / (per * .24)))
        wash = np.where(u < 0, np.exp(-(u / .16) ** 2), np.exp(-u / (per * .34)))
        b += low * rise * .8 * big + foam * wash * .42 * big
        k += per * (0.9 + .2 * R.random())
    return b


def crickets(d, n=5):
    b = np.zeros((2, int(d * SR)))
    t = np.arange(b.shape[1]) / SR
    for i in range(n):
        f, rate, puls, ph = 3900 + 230 * i + 60 * R.random(), 1.5 + .7 * R.random(), 26 + 5 * R.random(), R.random()
        c = (t * rate + ph) % 1 / rate                      # position dans le cri
        env = (c < 4 / puls) * np.maximum(0, np.sin(np.pi * ((c * puls) % 1))) ** 1.5
        b += pan(np.sin(2 * np.pi * f * t + .4 * np.sin(2 * np.pi * 7 * t)) * env * (.45 + .55 * R.random()), -0.9 + 1.8 * i / (n - 1))
    return b / b.std()


def owl():
    b = np.zeros((2, int(2.0 * SR)))
    for t0, d, f0 in ((0, .42, 372), (.72, .16, 350), (.95, .62, 366)):
        t = np.arange(int(d * SR)) / SR
        f = f0 * (1 + .05 * np.sin(np.pi * t / d) + .006 * np.sin(2 * np.pi * 6 * t))
        p = 2 * np.pi * np.cumsum(f) / SR
        put(b, pan((np.sin(p) + .22 * np.sin(2 * p) + .08 * np.sin(3 * p)) * np.sin(np.pi * t / d) ** .7, -.55), t0)
    return echo(b, 1.4, .4)


def gull(p, n, f0):
    b = np.zeros((2, int((n * .34 + .6) * SR)))
    for i in range(n):
        d = .30 if i else .48
        t = np.arange(int(d * SR)) / SR
        u = t / d
        f = f0 * (1 + .55 * np.sin(np.pi * u ** .45) - .25 * u) * (1 - .03 * i)
        q = 2 * np.pi * np.cumsum(f * (1 + .012 * R.standard_normal(1) + .015 * np.sin(2 * np.pi * 38 * t))) / SR
        x = sum(np.sin(k * q) / k ** .8 for k in (1, 2, 3, 4)) * np.sin(np.pi * u) ** .6
        put(b, pan(x * (1 - .1 * i), p), i * .34 + (.16 if i else 0))
    return echo(b, 1.0, .35)


def grains(d, n, lo, hi, shape):
    """Poussière ou sable : des milliers de petits grains."""
    b = np.zeros((2, int((d + .1) * SR)))
    src = noise(4, lo, hi, 0)
    for t in np.sort(shape(R.random(n))) * d:
        m = int(SR * (.003 + .012 * R.random()))
        j = R.integers(0, src.shape[1] - m)
        put(b, src[:, j:j + m] * np.exp(-np.arange(m) / m * 5) * pan(np.ones(m), R.random() * 1.6 - .8), t, R.random() ** 2)
    return b


def wind(d, f=500):
    return noise(d, f * .5, f * 1.6, .8) * slow(d, 1.3, .25)


X = .25  # fondu entre deux scènes
def scene(i, build, level):
    d = C[i + 1] - C[i] + X
    b = build(d)
    b = b[:, :int(d * SR)]
    n = int(X * SR)
    r = np.sin(np.linspace(0, np.pi / 2, n))
    if i:
        b[:, :n] *= r
    b[:, -n:] *= r[::-1]
    put(OUT, b, C[i], db(level))


def s0(d):
    b = waves(d, 2.9, .5, .7) * .8
    put(b, grains(1.5, 2600, 2500, 9000, lambda r: r ** 1.3), 2.0, 1.5)          # la Lune part en poussière
    return b
def s1(d):
    b = crickets(d) * .50 + wind(d, 420) * .75
    put(b, owl(), 2.55, 1.5)
    return b
def s2(d):
    b = waves(d, 2.35, .7)
    put(b, gull(-.5, 4, 1050), .15, .75); put(b, gull(.6, 3, 1180), 3.0, .6); put(b, gull(-.2, 2, 980), 4.75, .4)
    return b
def s3(d):
    b = waves(d, 2.2, .35, 1.1)
    for k in np.arange(.1, d - .2, .2856):                                            # pattes des tortues dans le sable
        put(b, grains(.16, 130, 1200, 5200, lambda r: r), k, 1.1)
    return b
def s4(d):
    t = np.arange(int(d * SR)) / SR
    tilt = np.exp(-((t - 3.2) / .75) ** 2)
    return noise(d, 130, 420) * (.55 + .2 * slow(d, 1)) + noise(d, 120, 600) * tilt * 1.5 + wind(d, 900) * .22  # la Terre qui bascule
def s5(d):
    b = crickets(d) * .45 + wind(d, 420) * .7
    put(b, grains(1.0, 1700, 2500, 9000, lambda r: r ** .8), d - X - 1.15, 1.3)      # la Lune revient
    return b


OUT = np.zeros((2, int(C[-1] * SR)))
for i, (f, lv) in enumerate([(s0, -23), (s1, -25), (s2, -24), (s3, -24.5), (s4, -27), (s5, -26)]):
    scene(i, f, lv)
n = int(.5 * SR); OUT[:, -n:] *= np.linspace(1, 0, n); OUT[:, :2400] *= np.linspace(0, 1, 2400)
pk = np.abs(OUT).max()
OUT = np.tanh(OUT * 1.6) / 1.6
with wave.open(str(D / "ambiance.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(OUT.T, -1, 1) * 32767).astype("<i2").tobytes())
print("crête", round(20 * np.log10(pk), 1), "dB ; niveau par scène", [round(20 * np.log10(OUT[:, int(C[i] * SR):int(C[i + 1] * SR)].std()), 1) for i in range(6)])
