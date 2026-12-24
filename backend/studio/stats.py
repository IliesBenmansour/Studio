"""Vues gagnées = différence entre deux relevés réels. Rien n'est estimé.
exact=False veut dire « au moins » : l'historique ne couvre pas toute la période."""
from collections import defaultdict
from datetime import timedelta

from . import db as D
from . import timeutil as T

SLACK = timedelta(hours=26)  # un relevé par jour (TikTok) reste considéré comme couvrant la borne


def gain(snaps, start, end):
    """snaps : [(datetime, vues)] triés. Renvoie (gain ou None, exact)."""
    snaps = [s for s in snaps if s[1] is not None and s[0] <= end]
    if not snaps:
        return None, False
    last = snaps[-1]
    before = [s for s in snaps if s[0] <= start]
    base = before[-1] if before and start - before[-1][0] <= SLACK else next((s for s in snaps if s[0] > start), None)
    if not base or base[0] >= last[0] or last[0] <= start:
        return None, False
    return last[1] - base[1], base[0] <= start and end - last[0] <= SLACK


def total(values):
    """Somme des valeurs connues + nombre de valeurs manquantes. Aucune connue : None, jamais 0."""
    known = [v for v in values if v is not None]
    return (sum(known) if known else None), len(values) - len(known)


def daily(series, first_day, last_day, tz):
    """Gain par jour local, publication par publication, seulement entre deux jours relevés consécutifs."""
    out, partial = defaultdict(int), set()
    seen = set()
    for snaps in series:
        ends = {}
        for at, v in snaps:
            if v is not None:
                ends[T.to_local(at, tz).date()] = v
        for d, v in ends.items():
            prev = ends.get(d - timedelta(days=1))
            if prev is None:
                partial.add(d)
            else:
                out[d] += v - prev
                seen.add(d)
    days, d = [], first_day
    while d <= last_day:
        days.append({"day": d.isoformat(), "gain": out[d] if d in seen else None, "partial": d in partial})
        d += timedelta(days=1)
    return days


def compute(db, tz, period, filters, now=None):
    now = now or T.now()
    accs = {a["id"]: a for a in D.rows(db, "SELECT * FROM accounts ORDER BY network, handle")
            if (not filters.get("project") or a["project_id"] == int(filters["project"]))
            and (not filters.get("network") or a["network"] == filters["network"])
            and (not filters.get("language") or a["language"] == filters["language"])}
    posts = [p for p in D.rows(db, "SELECT * FROM remote_posts") if p["account_id"] in accs]
    unknown_format = 0
    if filters.get("format"):
        unknown_format = sum(p["format"] is None for p in posts)
        posts = [p for p in posts if p["format"] == filters["format"]]
    ids = {p["id"] for p in posts}
    snaps = defaultdict(list)
    for s in db.execute("SELECT * FROM post_snapshots ORDER BY taken_at, id"):
        if s["remote_post_id"] in ids:
            snaps[s["remote_post_id"]].append(s)
    start = now - timedelta(days=period) if period else None
    series, rows = [], []
    for p in posts:
        ss = snaps[p["id"]]
        pts = [(T.parse(s["taken_at"]), s["views"]) for s in ss]
        series.append(pts)
        last = ss[-1] if ss else None
        known = [x for x in pts if x[1] is not None]
        if start:
            g, exact = gain(pts, start, now)
        else:
            g, exact = (known[-1][1] - known[0][1], False) if len(known) > 1 else (None, False)
        a = accs[p["account_id"]]
        rows.append({**p, "network": a["network"], "handle": a["handle"], "gain": g, "exact": exact,
                     **{k: last[k] if last else None for k in ("views", "likes", "comments", "shares")},
                     "taken_at": last["taken_at"] if last else None})

    def block(rs):
        v, vm = total([r["views"] for r in rs])
        likes, lm = total([r["likes"] for r in rs])
        g, gm = total([r["gain"] for r in rs])
        return {"posts": len(rs), "views": v, "views_missing": vm, "likes": likes, "likes_missing": lm,
                "gain": g, "gain_missing": gm, "exact": bool(rs) and gm == 0 and all(r["exact"] for r in rs)}

    per_acc = []
    for a in accs.values():
        fs = [(T.parse(s["taken_at"]), s["followers"]) for s in db.execute(
            "SELECT taken_at, followers FROM account_snapshots WHERE account_id=? AND followers IS NOT NULL "
            "ORDER BY taken_at, id", (a["id"],))]
        fg, fe = gain(fs, start, now) if start else ((fs[-1][1] - fs[0][1], False) if len(fs) > 1 else (None, False))
        b = block([r for r in rows if r["account_id"] == a["id"]])
        if not b["posts"] and not db.execute("SELECT 1 FROM source_state WHERE account_id=? AND last_ok IS NOT NULL", (a["id"],)).fetchone():
            b["posts"] = None  # compte jamais lu : inconnu, pas zéro
        per_acc.append({"id": a["id"], "network": a["network"], "handle": a["handle"], "project_id": a["project_id"],
                        "followers": fs[-1][1] if fs else None, "followers_at": T.iso(fs[-1][0]) if fs else None,
                        "followers_gain": fg, "followers_exact": fe,
                        **b})
    fol, fm = total([a["followers"] for a in per_acc])
    today = T.to_local(now, tz).date()
    all_at = [x[0] for s in series for x in s]
    first = today - timedelta(days=period - 1) if period else (
        max(T.to_local(min(all_at), tz).date(), today - timedelta(days=364)) if all_at else today)
    return {"totals": {**block(rows), "followers": fol, "followers_missing": fm}, "accounts": per_acc, "posts": rows,
            "daily": daily(series, first, today, tz), "unknown_format": unknown_format,
            "since": T.iso(min(all_at)) if all_at else None}
