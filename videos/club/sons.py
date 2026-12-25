"""python sons.py : ambiance.wav (stade, pluie, tampons, papier : tout est calculé, aucune musique). Demande numpy (Python du système)."""
import wave
from pathlib import Path
import numpy as np
D = Path(__file__).resolve().parent
SR, L = 48000, .12
R = np.random.default_rng(5)
C = [0, 3.14, 10.4, 17.61, 24.74, 39.77, 47.94]
OUT = np.zeros((2, int(C[-1] * SR)))
db = lambda x: 10 ** (x / 20)
tt = lambda d: np.arange(int(d * SR)) / SR


def noise(d, lo, hi, tilt=.5):
    n = int(d * SR); f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / np.sqrt((1 + (lo / np.maximum(f, 1)) ** 4) * (1 + (f / hi) ** 4)) / np.maximum(f, 20) ** tilt
    x = np.fft.irfft(np.fft.rfft(R.standard_normal((2, n))) * g, n)
    return x / x.std()


def slow(d, per, lo=0.):
    k = np.arange(int(d / per) + 3); v = np.interp(tt(d) / per, k, R.random(len(k)))
    return lo + (1 - lo) * v * v * (3 - 2 * v)


def put(x, t, g=0.):
    i = int(t * SR); x = x[:, :max(0, OUT.shape[1] - i)]; OUT[:, i:i + x.shape[1]] += x * db(g)


def fade(x, a, b):
    n, m = int(a * SR), int(b * SR)
    x[:, :n] *= np.sin(np.linspace(0, np.pi / 2, n)); x[:, -m:] *= np.cos(np.linspace(0, np.pi / 2, m))
    return x


def crowd(d):
    """Foule : plusieurs bandes de voix qui bougent chacune à leur rythme."""
    x = sum(noise(d, f * .75, f * 1.3, 0) * slow(d, .22 + .06 * i, .35) * a for i, (f, a) in enumerate([(320, 1), (520, .9), (800, .6), (1250, .35), (2100, .14)]))
    return x / x.std()


def stamp():
    t = tt(.4); b = np.sin(2 * np.pi * (52 * t + 2.2 * (1 - np.exp(-t * 28)))) * np.exp(-t * 13)
    return np.stack([b, b]) * .9 + noise(.4, 150, 1300) * np.exp(-t * 38) * .30


def tap():
    t = tt(.16); return noise(.16, 260, 1900) * np.exp(-t * 48) * np.minimum(1, t * 900) * .5


def paper():
    t = tt(.55); return noise(.55, 700, 4200, .3) * np.exp(-((t - .27) / .12) ** 2) * .4


def kick():
    t = tt(.25); b = np.sin(2 * np.pi * (85 * t + 1.6 * (1 - np.exp(-t * 40)))) * np.exp(-t * 24)
    return np.stack([b, b]) * .8 + noise(.25, 300, 1500) * np.exp(-t * 70) * .2


def whistle(d):
    t = tt(d); trill = .62 + .38 * np.sin(2 * np.pi * 34 * t)
    x = (np.sin(2 * np.pi * 2780 * t + .8 * np.sin(2 * np.pi * 34 * t)) + .7 * np.sin(2 * np.pi * 3010 * t)) * trill * .5
    e = np.minimum(1, t * 60) * np.minimum(1, (d - t) * 25)
    return np.stack([x * .8, x]) * e + noise(d, 2300, 5000, 0) * e * .06


# ambiances
put(fade(crowd(3.3), .15, .4), 0, -26)
put(fade(crowd(7.6), .3, .5), 2.9, -33); put(fade(noise(3.7, 500, 5200, .35), .6, .4), 6.8, -31)      # pluie douce
put(fade(noise(7, 110, 420), .3, .3), C[2], -37)                                                       # bureau calme
put(fade(crowd(7.6), .3, .4), C[3] - .1, -31)
put(fade(crowd(15.2), .3, .4), C[4] - .1, -34)
put(fade(crowd(8.7), .3, .8), C[5] - .1, -26)
cheer = crowd(2.6) * np.exp(-((tt(2.6) - .7) / .75) ** 2); put(cheer, C[5] - .1, -21); put(cheer, 46.0, -20); put(cheer, 33.35, -25)
gasp = crowd(1.4) * np.exp(-((tt(1.4) - .45) / .3) ** 2); put(gasp, 15.1, -25); put(gasp, 23.15, -25)
# gestes
for t in (C[1], C[2], C[3], C[4], C[5]): put(paper(), t - .27, -14)
for t in (.05, 1.0, 1.7, 17.82, 19.67, 20.92, 22.57, 25.25, 26.9, 28.0, 32.18, 41.23, 42.13, 42.53, 42.83): put(tap(), t + .04, -13)
for t in (29.72, 35.01, 37.42): put(paper(), t - .15, -17); put(tap(), t + .1, -12)
for i in range(8): put(tap(), 32.35 + i * .17, -21)                      # les pseudos défilent
for t in (5.28, 15.09, 33.7, 44.19): put(stamp(), t + .11, -11)
put(whistle(.42), 2.62, -29); put(whistle(.5), 46.4, -29)
put(kick(), .92, -20); put(kick(), 1.84, -20)

OUT = np.tanh(OUT * 1.4) / 1.4
n = int(.5 * SR); OUT[:, -n:] *= np.linspace(1, 0, n)
with wave.open(str(D / "ambiance.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(OUT.T, -1, 1) * 32767).astype("<i2").tobytes())
print("crête", round(20 * np.log10(np.abs(OUT).max()), 1), [round(20 * np.log10(OUT[:, int(C[i] * SR):int(C[i + 1] * SR)].std()), 1) for i in range(6)])
