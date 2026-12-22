#!/usr/bin/env python3
"""Turn the contribution graph into a voxel city: one lot per day.

    GITHUB_TOKEN=... python3 scripts/build_city.py --user antoinerg05 --out dist
    python3 scripts/build_city.py --data calendar.json --out dist

Height is logarithmic, so an 800-contribution day does not flatten the rest of
the year. Roofs keep GitHub's four greens. Days off become parks, and today is
the lot with the crane. .github/workflows/city.yml redraws it every day.
"""

import argparse
import datetime
import json
import math
import os
import sys
import urllib.request
from pathlib import Path

from voxel import View, World, block_text, mono, noise, num, outline, paint, svg

PITCH = 5  # one lot: a 4x4 building and a 1-wide street
LOT = PITCH - 1
MARGIN = 3
ROAD = 4  # avenue along the front
QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } } } } }"""

THEMES = {
    "dark": {
        "text": "#e6edf3", "dim": "#8b949e", "key": "#3fb950", "letters": ("#56e06d", "#a5f7b0", "#1b7a33"),
        "roofs": ["#0e6b33", "#12903f", "#2fc552", "#7df08f"],
        "walls": ["#3a4756", "#40504f", "#494a5e", "#35504a"],
        "window": ["#ffd27a", "#ffe9b0", "#8dffa6"], "unlit": "#27313c", "lit": 0.42,
        "asphalt": "#30343d", "curb": "#4a505b", "grass": "#2c6b34",
        "light": {"ambient": (0.80, 0.84, 0.98), "ao": 0.6, "face": {"top": 1.0, "left": 0.72, "right": 0.9}},
    },
    "light": {
        "text": "#1f2328", "dim": "#59636e", "key": "#1a7f37", "letters": ("#1f9a42", "#5fd07c", "#0f5a26"),
        "roofs": ["#a5e8b0", "#5fd07c", "#37b257", "#1f8a3d"],
        "walls": ["#d9d4c7", "#c9d2d6", "#dccbb4", "#cfd6c6"],
        "window": ["#7fa6bd", "#8fb6c9", "#6c96b0"], "unlit": "#8ba7b5", "lit": 0.5,
        "asphalt": "#8a8f98", "curb": "#b9bcc0", "grass": "#6cbf4b",
        "light": {"ambient": (0.68, 0.71, 0.77), "ao": 0.5, "face": {"top": 1.0, "left": 0.84, "right": 0.74},
                  "sun": {"dir": (0.55, 0.30, 0.78), "color": (0.52, 0.48, 0.40), "steps": 34}},
    },
}


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def fetch(user, token):
    body = json.dumps({"query": QUERY, "variables": {"login": user}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "voxel-city"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def parse(payload):
    """GraphQL payload -> (total, weeks), each week a list of (date, count)."""
    if payload.get("errors") or not (payload.get("data") or {}).get("user"):
        raise ValueError(f"no calendar in the response: {payload.get('errors')}")
    cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [[(datetime.date.fromisoformat(d["date"]), d["contributionCount"]) for d in w["contributionDays"]]
             for w in cal["weeks"]]
    return cal["totalContributions"], weeks


def stats(days):
    """Numbers printed next to the city. Today may still be empty: that ends no streak."""
    longest = run = 0
    for i, (_, n) in enumerate(days):
        if n:
            run += 1
            longest = max(longest, run)
        elif i < len(days) - 1:
            run = 0
    return {"active": sum(1 for _, n in days if n), "days": len(days), "longest": longest, "current": run,
            "best": max(days, key=lambda d: d[1])}


def floors(count):
    return 2 + round(2.5 * math.log2(1 + count)) if count else 0


def level(count, peak):
    """0-3, on the same log scale as the height."""
    return min(3, int(4 * math.log2(1 + count) / math.log2(1 + peak))) if count else 0


# ---------------------------------------------------------------------------
# City
# ---------------------------------------------------------------------------
class City:
    def __init__(self, weeks, th):
        self.weeks, self.th = weeks, th
        self.w = World()
        self.X = MARGIN + 7 * PITCH + ROAD
        self.Y = MARGIN * 2 + len(weeks) * PITCH
        self.roofs = [set() for _ in weeks]
        self.dark_windows = []
        self.beacons = []
        days = [d for week in weeks for d in week]
        self.peak = max(days, key=lambda d: d[1])
        self.today = days[-1][0]
        self.ground()
        for i, week in enumerate(weeks):
            for date, count in week:
                self.lot(i, date, count)

    def corner(self, week, weekday):
        return MARGIN + weekday * PITCH, self.Y - MARGIN - (week + 1) * PITCH + 1

    def ground(self):
        w, th = self.w, self.th
        for x in range(self.X):
            for y in range(self.Y):
                road = MARGIN - 1 <= x and MARGIN - 1 <= y < self.Y - MARGIN + 1
                color = th["asphalt"] if road else th["grass"]
                if x == self.X - 1:
                    color = th["curb"]
                elif x == self.X - 3 and y % 6 < 3:
                    color = th["curb"]
                w.put(x, y, 0, color, 0.05)
                if x < self.X - 9 and y < self.Y - 9:
                    continue  # never visible from below
                edge = min(self.X - 1 - x, self.Y - 1 - y)
                depth = 8 + 6 * noise(x // 4, y // 4, 1) + 3 * noise(x, y, 2) + min(edge, 6) * 0.5
                for z in range(1, round(depth)):
                    base = (110, 72, 46) if z < 3 else (98, 95, 104)
                    w.put(x, y, -z, tuple(c * (1.02 - 0.03 * z) for c in base), 0.12)

    def lot(self, week, date, count):
        x, y = self.corner(week, (date.weekday() + 1) % 7)
        seed = date.toordinal()
        if date == self.today:
            self.crane(x, y, floors(count))
        elif not count:
            self.park(x, y, seed)
            return
        self.tower(x, y, floors(count), level(count, self.peak[1]), seed, week)
        if date == self.peak[0]:
            self.mast(x + 1, y + 1, floors(count))

    def tower(self, x, y, h, lvl, seed, week):
        w, th = self.w, self.th
        wall = th["walls"][int(noise(seed, 1) * 4)]
        setback = h - 4 if h > 17 and noise(seed, 2) > 0.35 else h
        for z in range(1, h + 1):
            inset = 1 if z > setback else 0
            size = LOT - 2 * inset
            w.box(x + inset, y + inset, z, size, size, 1, wall, 0.03)
            if z % 2 == 0 and z < h and not inset:
                for k in (1, 2):
                    for p in ((x + LOT - 1, y + k, z), (x + k, y + LOT - 1, z)):
                        if noise(seed, z, p[0] - x, p[1] - y) < th["lit"]:
                            w.put(*p, th["window"][int(noise(seed, z, 3) * 3)], glow=True)
                        else:
                            w.put(*p, th["unlit"])
                            self.dark_windows.append(p)
        for top in {h, setback}:
            inset = 1 if top > setback else 0
            size = LOT - 2 * inset
            w.box(x + inset, y + inset, top + 1, size, size, 1, th["roofs"][lvl], 0.03)
            self.roofs[week] |= {(x + inset + i, y + inset + j, top + 1) for i in range(size) for j in range(size)}

    def park(self, x, y, seed):
        w = self.w
        w.box(x, y, 1, LOT, LOT, 1, self.th["grass"], 0.1)
        if noise(seed, 4) > 0.35:
            i, j = x + int(noise(seed, 5) * 2), y + int(noise(seed, 6) * 2)
            w.put(i + 1, j + 1, 2, "#7a5033")
            w.box(i, j, 3, 3, 3, 2, "#4f9a34", 0.14)
            w.put(i + 1, j + 1, 5, "#5fae3e")

    def crane(self, x, y, h):
        w, steel, top = self.w, "#f2b233", h + 10
        w.box(x - 1, y - 1, 1, 1, 1, top, steel, 0.05)
        w.box(x - 5, y - 1, top, 14, 1, 1, steel, 0.05)
        w.box(x - 5, y - 1, top - 2, 2, 1, 2, "#6b6e75")
        w.box(x + 6, y - 1, top - 5, 1, 1, 5, "#6b6e75")
        self.beacons.append((x - 1, y - 1, top + 1))
        w.put(x - 1, y - 1, top + 1, "#ff5a4f", glow=True)

    def mast(self, x, y, h):
        self.w.box(x, y, h + 2, 1, 1, 6, "#c9ced6")
        self.w.put(x, y, h + 8, "#ff5a4f", glow=True)
        self.beacons.append((x, y, h + 8))


def cars(city, view, th):
    """Traffic on the front avenue. Nothing stands in front of it, so it never needs hiding."""
    out, css = [], []
    paints = ["#e5534b", "#e8c547", "#5aa9e6", "#f0f0f0"]
    length = city.Y - 8
    for i in range(6):
        up = i % 2 == 0
        w = World()
        w.box(0, 0, 0, 1, 3, 1, paints[i % 4])
        w.put(0, 1, 1, "#cfe3ee")
        w.put(0, 0 if up else 2, 0, "#fff4c2" if up else "#ff6b5e", glow=True)
        art = paint(w.colors(th["light"]))
        x = city.X - (2 if up else 4)
        start, end = (city.Y - 5, city.Y - 5 - length) if up else (city.Y - 5 - length, city.Y - 5)
        x0, y0 = view.at(x, start, 1)
        x1, y1 = view.at(x, end, 1)
        secs = 26 + 5 * i
        css.append(f".c{i}{{animation:c{i} {secs}s linear {-secs * (0.13 + 0.29 * i) % -secs:.1f}s infinite}}"
                   f"@keyframes c{i}{{0%{{transform:translate({num(x0)}px,{num(y0)}px);opacity:0}}3%,97%{{opacity:1}}"
                   f"100%{{transform:translate({num(x1)}px,{num(y1)}px);opacity:0}}}}")
        mid = view.at(x, start + (end - start) * (0.12 + 0.15 * i), 1)
        out.append(f'<g class="c{i}" transform="translate({num(mid[0])} {num(mid[1])})"><g class="vx" '
                   f'transform="{View(view.s, 0, 0).lattice()}">{art}</g></g>')
    return "".join(out), "".join(css)


def overlays(city, tris, th):
    """Lights that change: windows, warning beacons, and a pulse replaying the year."""
    owner = {}
    for key, (p, face) in tris.items():
        owner.setdefault(p, []).append((key, face))
    out = []
    groups = {}
    for p in city.dark_windows:
        if p in owner and noise(*p, 9) < 0.45:
            groups.setdefault(int(noise(*p, 10) * 9), []).extend(k for k, _ in owner[p])
    for g, keys in sorted(groups.items()):
        out.append(f'<path class="win" style="animation-delay:{num(-g * 2.3)}s" d="{outline(keys)}"/>')
    n = len(city.roofs)
    for i, cells in enumerate(city.roofs):
        keys = [k for p in cells for k, face in owner.get(p, ()) if face == "top"]
        if keys:
            out.append(f'<path class="wave" style="animation-delay:{num(1 + 6.5 * i / n)}s" d="{outline(keys)}"/>')
    for i, p in enumerate(city.beacons):
        keys = [k for k, _ in owner.get(p, ())]
        out.append(f'<path class="off" style="animation-delay:{num(-0.7 * i)}s" d="{outline(keys)}"/>')
    css = (f".win{{fill:{th['window'][0]};opacity:0;animation:win 21s steps(1,end) infinite}}"
           "@keyframes win{0%{opacity:0}30%{opacity:1}72%,100%{opacity:0}}"
           ".wave{fill:#eafff0;opacity:0;animation:wave 14s ease-out infinite}"
           "@keyframes wave{0%{opacity:0}2%{opacity:.85}12%,100%{opacity:0}}"
           ".off{fill:#4a1512;opacity:0;animation:off 2s steps(1,end) infinite}@keyframes off{50%,100%{opacity:1}}")
    return "".join(out), css


def month_labels(city, view, size):
    """Month names painted on the cliff under the avenue."""
    out, last = [], None
    for i, week in enumerate(city.weeks):
        month = week[0][0].month
        if month != last and (last is not None or week[0][0].day <= 7) and i < len(city.weeks) - 1:
            _, y = city.corner(i, 6)
            out.append(f'<g transform="{view.cliff_right(city.X, y + LOT, -1.6)}">'
                       + mono(0, size * 0.95, week[0][0].strftime("%b").lower(), size, "sign") + "</g>")
        last = month
    return "".join(out)


def bounds(tris, view):
    xs = [c for c, _ in tris]
    ys = [m for _, m in tris]
    k = view.s / 2
    return (view.ox + min(xs) * view.s * 0.866, view.oy + (min(ys) - 1) * k,
            view.ox + (max(xs) + 1) * view.s * 0.866, view.oy + (max(ys) + 1) * k)


def plural(n, word):
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def draw(theme, total, weeks, mobile):
    th = THEMES[theme]
    info = stats([d for w in weeks for d in w])
    best_day, best = info["best"]
    shown = weeks[-20:] if mobile else weeks
    city = City(shown, th)
    tris = city.w.visible()
    width = 360 if mobile else 880
    cols = [c for c, _ in tris]
    s = (width - 8) / ((max(cols) - min(cols) + 1) * 0.8660254)
    top = 128 if mobile else 14
    view = View(s, 4 - min(cols) * s * 0.8660254, 0)
    view.oy = top - bounds(tris, view)[1]
    _, _, _, bottom = bounds(tris, view)
    lights, css_lights = overlays(city, tris, th)
    traffic, css_cars = cars(city, view, th)
    front, roof, side = th["letters"]
    number = f"{total:,}"
    best_text = f"{best_day.strftime('%b').lower()} {best_day.day} ({best:,})"
    facts = [f"{info['active']} active days out of {info['days']}", f"longest streak: {plural(info['longest'], 'day')}",
             f"busiest day: {best_text}"]
    art = (f'<g class="vx" transform="{view.lattice()}">{paint(city.w.colors(th["light"], tris))}</g>'
           f'<g transform="{view.lattice()}">{lights}</g>{traffic}{month_labels(city, view, 10 if mobile else 12)}')
    if mobile:
        words = (block_text(number, 6, 14, 5.4, 3, front, roof, side)
                 + mono(6, 84, "contributions in the last year", 13.5, "fg")
                 + mono(6, 105, "one building per day (last 20 weeks)", 13, "dim"))
        words += "".join(mono(6, bottom + 26 + 21 * i, t, 13.5, "fg") for i, t in enumerate(facts))
        height = bottom + 26 + 21 * 3
    else:
        words = (block_text(number, 14, 26, 7.4, 4, front, roof, side)
                 + mono(14, 116, "contributions in the last year", 15.5, "fg")
                 + mono(14, 140, "one building per day, redrawn daily", 13.5, "dim"))
        words += "".join(mono(866, bottom - 58 + 24 * i, t, 14.5, "fg", "end") for i, t in enumerate(facts))
        height = bottom + 10
    css = f".fg{{fill:{th['text']}}}.dim{{fill:{th['dim']}}}.sign{{fill:#dfe4ea;font-weight:700}}" + css_lights + css_cars
    desc = (f"My GitHub contribution graph as a voxel city, one building per day. {number} contributions in the last "
            f"year. {'. '.join(facts)}.")
    return svg(width, math.ceil(height), "Contribution city", desc, css, art + words)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--user", default="antoinerg05")
    ap.add_argument("--data", type=Path, help="saved GraphQL response, instead of calling the API")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.data:
        payload = json.loads(args.data.read_text())
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            sys.exit("set GITHUB_TOKEN, or pass --data")
        payload = fetch(args.user, token)
    total, weeks = parse(payload)
    args.out.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        for prefix, mobile in (("city", False), ("city-mobile", True)):
            path = args.out / f"{prefix}-{theme}.svg"
            path.write_text(draw(theme, total, weeks, mobile), encoding="utf-8")
            print(f"wrote {path} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
