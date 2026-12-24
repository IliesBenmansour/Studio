"""Cale chaque mot sur voix.mp3 : débuts et fins mesurés entre les pauses, position estimée à l'intérieur d'un morceau."""
import json
from pathlib import Path
D = Path(__file__).resolve().parent
# (début, fin) mesurés de chaque morceau entre deux pauses, phrase par phrase
SEG = [[(0.05, 0.50), (0.62, 1.37), (1.74, 3.03)],
       [(3.89, 4.50), (4.77, 6.67), (7.13, 8.69)],
       [(9.37, 10.58), (10.80, 12.47), (12.88, 14.67)],
       [(15.35, 18.59)],
       [(19.13, 20.62), (20.83, 23.38), (23.68, 24.95)],
       [(25.65, 26.03), (26.49, 27.84)]]
old = json.loads((D / "mots.json").read_text(encoding="utf-8-sig"))
out = []
for l, segs in zip(old, SEG):
    x, ws = l["text"], l["words"]
    part = [x[w["p"] if j else 0:ws[j + 1]["p"] if j + 1 < len(ws) else len(x)] for j, w in enumerate(ws)]
    groups = [[]]
    for j, s in enumerate(part):
        groups[-1].append(j)
        if s.rstrip()[-1:] in ",.:?" and j + 1 < len(part):
            groups.append([])
    assert len(groups) == len(segs), (x, groups)
    words = []
    for g, (a, b) in zip(groups, segs):
        size = [sum(c.isalpha() for c in part[j]) + 1 for j in g]
        t = a
        for j, n in zip(g, size):
            words.append({"t": round(t - segs[0][0], 3), "w": part[j].strip(), "p": ws[j]["p"]})
            t += (b - a) * n / sum(size)
    out.append({"text": x, "start": segs[0][0], "end": segs[-1][1], "words": words})
(D / "mots.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
