#!/usr/bin/env python3
"""Build the README hero: my desk, in voxels, with the terminal running.

    python3 scripts/build_hero.py

Writes assets/hero-{dark,light}.svg and assets/hero-mobile-{dark,light}.svg.
Dark is the desk at night (lamp, CRT and hologram light the room), light is
the same desk by day. Everything is readable without the animations.
"""

from pathlib import Path

from voxel import View, World, block_text, block_text_width, mono, noise, num, outline, paint, svg

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets"

USER = "antoinerg05"
TAGLINE = "full-stack developer, building with agents"
INFO = [
    ("front", "typescript · react · next.js"),
    ("back", "rails · postgres · rust · python"),
    ("ai", "llm apps · agents · automation"),
    ("3d", "blender + python · three.js"),
    ("since", "2021"),
]
COMMAND = "python3 scripts/build_hero.py"

THEMES = {
    "dark": {
        "text": "#e6edf3", "dim": "#8b949e", "key": "#3fb950", "path": "#58a6ff",
        "letters": ("#56e06d", "#a5f7b0", "#1b7a33"),
        "holo": "#6dff8a", "holo_soft": "#2ee65a", "glow": 0.5, "lamp": 0.38,
        "light": {
            "ambient": (0.62, 0.66, 0.78), "ao": 0.62,
            "face": {"top": 1.0, "left": 0.78, "right": 0.56},
            "points": [
                {"pos": (34, 34, 30), "reach": 34, "color": (0.25, 1.75, 0.45)},
                {"pos": (34, 20, 50), "reach": 30, "color": (0.25, 1.9, 0.5)},
                {"pos": (21, 30, 29), "reach": 36, "color": (2.9, 1.75, 0.7)},
            ],
        },
    },
    "light": {
        "text": "#1f2328", "dim": "#59636e", "key": "#1a7f37", "path": "#0969da",
        "letters": ("#1f9a42", "#5fd07c", "#0f5a26"),
        "holo": "#12a53c", "holo_soft": "#2fbf57", "glow": 0.18, "lamp": 0,
        "light": {
            "ambient": (0.66, 0.70, 0.78), "ao": 0.55,
            "face": {"top": 1.0, "left": 0.86, "right": 0.68},
            "sun": {"dir": (0.36, 0.52, 0.77), "color": (0.56, 0.51, 0.42), "steps": 60},
        },
    },
}

# ---------------------------------------------------------------------------
# The room (voxel units)
# ---------------------------------------------------------------------------
W, D = 58, 54  # island footprint
DESK_Z = 17  # first free layer above the desk top
SCREEN = {"x": 26, "y": 27, "z": 24, "w": 17, "h": 13}  # glass, on the +y side of the CRT
HOLO = (34.5, 20, 52)

WOOD, WOOD_DARK = "#8a5230", "#5e3720"
DESK, DESK_DARK = "#9a5c34", "#6b3f24"
SHELL, SHELL_DARK = "#b9b99a", "#94957c"
LEAF = ["#5fae2e", "#79c93a", "#4a9427", "#8fd84a"]
STONE = "#5d5a63"


def floor(w):
    def inside(x, y):
        cut = 5 + round(2 * noise(x // 3, y // 3, 5))
        far = abs(x - (W - 1) / 2) + abs(y - (D - 1) / 2)
        if far > (W + D) / 2 - cut:
            return False
        edge = min(x, y, W - 1 - x, D - 1 - y)
        return edge > 0 or noise(x // 3, y // 3, 9) > 0.45

    for x in range(W):
        for y in range(D):
            if not inside(x, y):
                continue
            plank = noise(y // 4, (x + 7 * (y // 4)) // 17, 3)
            tone = 0.82 + 0.34 * plank
            if y % 4 == 3:
                tone *= 0.78
            w.put(x, y, 0, tuple(c * tone for c in (138, 82, 48)), 0.05)
            edge = min(x, y, W - 1 - x, D - 1 - y)
            depth = 3 + min(edge, 9) * 0.55 + 6 * noise(x // 3, y // 3, 1) + 2 * noise(x, y, 2)
            for z in range(1, round(depth)):
                shade = 1.05 - 0.035 * z
                w.put(x, y, -z, tuple(c * shade for c in ((110, 66, 40) if z == 1 else (93, 90, 99))), 0.12)

    for cx, cy, r in ((3, 47, 8), (12, 53, 6), (54, 5, 8), (55, 47, 9), (57, 30, 5), (33, 53, 5), (2, 34, 4)):
        for x in range(W):
            for y in range(D):
                near = (x - cx) ** 2 + (y - cy) ** 2 < (r * (0.65 + 0.5 * noise(x // 2, y // 2, 7))) ** 2
                if not near or (x, y, 0) not in w.cells:
                    continue
                tint = LEAF[int(noise(x // 2, y // 2, 4) * 4)]
                w.put(x, y, 0, tint, 0.1)
                if noise(x // 2, y // 2, 8) > 0.55:
                    w.put(x, y, 1, tint, 0.1)
                hang = int(9 * noise(x // 2, y // 2, 6)) - 1
                for z in range(1, hang):
                    if (x, y + 1, -z) not in w.cells or (x + 1, y, -z) not in w.cells:
                        w.put(x, y, -z, LEAF[(z // 2 + x // 2) % 3], 0.1)


def rug(w):
    for x in range(14, 42):
        for y in range(36, 52):
            edge = min(x - 14, y - 36, 41 - x, 51 - y)
            dotted = edge == 2 and (x + y) % 3
            w.put(x, y, 1, "#c2b578" if edge == 0 or dotted else "#2f6b3c", 0.08)


def shelf(w):
    w.box(1, 5, 1, 8, 22, 44, WOOD_DARK, 0.06)
    for z in (3, 17, 31):
        w.clear(3, 7, z, 6, 18, 12)
        w.box(2, 7, z, 1, 18, 12, "#3a2418")
    books = ["#2f7d46", "#c9b98f", "#1f5a3a", "#7a4a2c", "#4f9a5e", "#d8cba6", "#274c55"]
    for z in (3, 17):
        y = 8
        while y < 23:
            thick = 1 + (noise(y, z, 1) > 0.5)
            w.box(3, y, z, 5, thick, 7 + int(4 * noise(y, z, 2)), books[int(noise(y, z, 3) * 7)], 0.05)
            y += thick + (noise(y, z, 4) > 0.8)
    w.box(3, 9, 31, 5, 8, 6, "#a99572", 0.05)
    w.box(8, 12, 34, 1, 2, 1, "#3a2c20")
    w.box(2, 8, 45, 6, 8, 5, "#b3a07c", 0.05)
    w.box(2, 7, 50, 7, 10, 1, "#c8b792", 0.04)
    for i in range(60):  # the vine pours over the near end of the shelf
        x, y = 1 + int(8 * noise(i, 1)), 17 + int(10 * noise(i, 2))
        w.box(x, y, 45, 2, 2, 1 + int(4 * noise(i, 3)), LEAF[i % 4], 0.1)
    for x, y, n in ((2, 27, 24), (5, 27, 15), (7, 27, 30), (9, 24, 13), (9, 19, 7), (3, 28, 10)):
        for k in range(n):
            if noise(x, y, k // 2, 5) > 0.22:
                sway = int(2 * noise(x, k // 4, 6))
                w.box(x + sway, y, 45 - k, 1 + (k % 5 < 2), 1, 1, LEAF[(k // 2 + x) % 4], 0.1)


def crate(w):
    w.box(3, 32, 1, 8, 9, 9, "#a8977a", 0.05)
    w.box(2, 31, 10, 10, 11, 2, "#c4b391", 0.04)
    w.box(5, 40, 6, 4, 1, 1, "#3a2c20")


def desk(w):
    w.box(13, 12, DESK_Z - 3, 43, 24, 3, DESK, 0.09)
    for y in range(12, 36, 4):
        w.box(13, y, DESK_Z - 1, 43, 1, 1, DESK_DARK, 0.06)
    for x in (14, 52):
        for y in (13, 32):
            w.box(x, y, 1, 3, 3, DESK_Z - 4, DESK_DARK, 0.06)
    w.box(41, 20, 1, 11, 15, 12, "#4a4850", 0.04)
    for z in (2, 8):
        w.box(42, 34, z, 9, 1, 4, "#5c5963", 0.03)
        w.box(45, 35, z + 2, 3, 1, 1, "#c8b08a")


def computer(w):
    z = DESK_Z
    w.box(28, 16, z, 13, 9, 2, SHELL_DARK, 0.03)
    w.box(24, 18, z + 3, 21, 9, 21, SHELL, 0.04)
    w.box(26, 13, z + 4, 17, 6, 18, SHELL_DARK, 0.04)
    w.box(25, 18, z + 2, 19, 8, 1, SHELL_DARK, 0.03)
    s = SCREEN
    w.box(s["x"] - 1, 26, s["z"] - 1, s["w"] + 2, 1, s["h"] + 2, "#23291f")
    for i in range(s["w"]):
        for k in range(s["h"]):
            corner = i in (0, s["w"] - 1) and k in (0, s["h"] - 1)
            if not corner:
                glass = "#06300f" if k % 2 else "#083b13"
                w.put(s["x"] + i, 26, s["z"] + k, glass, glow=True)
    w.box(39, 27, z + 4, 2, 1, 1, "#7dff8f", glow=True)
    w.box(42, 27, z + 4, 1, 1, 1, "#7dff8f", glow=True)
    for k in range(5):
        w.box(44, 20, z + 9 + 2 * k, 1, 5, 1, "#3c3f33")
    w.box(21, 29, z, 22, 6, 1, "#3b3d42", 0.03)
    for x, y in keys():
        accent = x < 24 or (x > 38 and y > 31)
        w.put(x, y, z + 1, "#4fd463" if accent else "#d5d3bd", 0.05)
    w.box(27, 33, z + 1, 9, 1, 1, "#d5d3bd")
    w.box(45, 27, z, 8, 7, 1, "#24483a", 0.04)
    w.box(47, 29, z + 1, 3, 4, 1, "#4b4d52", 0.03)
    w.put(48, 31, z + 2, "#7dff8f", glow=True)


def keys():
    return [(x, y) for y in (30, 32) for x in range(22, 42, 2)] + [
        (x, 33) for x in (22, 24, 38, 40)]


def lamp(w, lit):
    x, y, z = 14, 26, DESK_Z
    iron = "#5a4c50"
    w.box(x, y, z, 7, 7, 1, iron, 0.04)
    w.box(x + 1, y + 1, z + 1, 5, 5, 1, iron, 0.04)
    w.box(x + 2, y + 3, z + 2, 2, 1, 8, "#80604a", 0.04)
    for k in range(6):
        w.box(x + 2 + k // 2, y + 3, z + 10 + k, 2, 1, 1, iron)
    w.box(x + 4, y + 1, z + 15, 6, 6, 3, iron, 0.05)
    w.box(x + 5, y + 2, z + 18, 4, 4, 2, iron, 0.05)
    w.box(x + 4, y + 1, z + 13, 6, 6, 2, "#ffdf98" if lit else "#e9e4d4", glow=lit)


def plant(w):
    z = DESK_Z
    w.box(47, 14, z, 7, 7, 1, "#a8512c", 0.05)
    w.box(48, 15, z + 1, 5, 5, 4, "#d9ceb8", 0.04)
    w.box(47, 14, z + 5, 7, 7, 1, "#e6dcc8", 0.03)
    w.box(48, 15, z + 5, 5, 5, 1, "#3b2a1e")
    w.box(50, 17, z + 6, 1, 1, 9, "#4a9427")
    for i, (x, y, k, r) in enumerate(((49, 16, 14, 3), (52, 15, 9, 3), (46, 18, 9, 3), (50, 20, 7, 3),
                                      (54, 18, 6, 2), (48, 13, 8, 3), (45, 21, 6, 2), (52, 21, 5, 2))):
        w.box(x, y, z + k, r, r, 2, LEAF[i % 4], 0.1)


def chair(w):
    green, dark = "#2f7d42", "#33343a"
    for i in range(-5, 6):
        w.put(27 + i, 44, 2, dark)
        w.put(27, 44 + i, 2, dark)
        if abs(i) == 5:
            w.box(26 + i, 43, 2, 2, 2, 1, dark)
            w.box(26, 43 + i, 2, 2, 2, 1, dark)
    w.box(26, 43, 3, 2, 2, 5, dark)
    w.box(20, 38, 8, 14, 12, 2, green, 0.05)
    w.box(21, 49, 10, 12, 2, 3, "#26272c")
    w.box(20, 49, 12, 14, 2, 13, green, 0.05)
    w.box(21, 49, 25, 12, 2, 1, green, 0.05)


def build_room(lit):
    w = World()
    floor(w)
    rug(w)
    shelf(w)
    crate(w)
    desk(w)
    computer(w)
    lamp(w, lit)
    plant(w)
    chair(w)
    return w


# ---------------------------------------------------------------------------
# Moving parts
# ---------------------------------------------------------------------------
CODE = [(0, 6), (1, 9), (2, 5), (2, 8), (1, 11), (2, 4), (0, 7)]  # (indent, length)
LOOP = 9.0  # seconds, for the screen and the keyboard


def screen(view, th):
    """Lines of code that type themselves on the glass."""
    s = SCREEN
    top = s["z"] + s["h"]
    out = [f'<g transform="{view.plane_left(s["x"], s["y"], top)}">']
    css = []
    for i, (indent, n) in enumerate(CODE):
        t0 = 100 * (0.3 + i * 0.75) / LOOP
        t1 = 100 * (0.3 + i * 0.75 + n * 0.055) / LOOP
        css.append(f".k{i}{{transform-box:fill-box;transform-origin:0 0;animation:k{i} {LOOP}s {num(-0.7 * LOOP)}s infinite}}"
                   f"@keyframes k{i}{{0%,{num(t0)}%{{transform:scaleX(0);animation-timing-function:steps({n},end)}}"
                   f"{num(t1)}%,100%{{transform:none}}}}")
        y = 1.35 + i * 1.6
        out.append(f'<rect class="k{i}" x="{1.6 + indent * 1.1:.2f}" y="{y:.2f}" width="{n}" height=".85" '
                   f'fill="{th["holo"] if i % 3 else "#d2ffd9"}"/>')
    out.append(f'<rect class="blink" x="1.6" y="{1.35 + 7 * 1.6:.2f}" width=".9" height=".7" fill="#d2ffd9"/></g>')
    return "".join(out), "".join(css)


def typing_keys(view, tris):
    """Keys that light up as the code is written. Nobody is in the chair."""
    lit = {}
    for (x, y) in keys():
        lit.setdefault(int(noise(x, y, 11) * 6), set()).add((x, y, DESK_Z + 1))
    out, css = [], ""
    for group, cells in sorted(lit.items()):
        faces = [t for t, (p, _) in tris.items() if p in cells]
        out.append(f'<path class="key" style="animation-delay:{num(-group * 0.31)}s" d="{outline(faces)}"/>')
    css = (".key{fill:#b6ffc1;opacity:0;animation:key 1.86s steps(1,end) infinite}"
           "@keyframes key{0%{opacity:.85}12%{opacity:0}100%{opacity:0}}")
    return f'<g transform="{view.lattice()}">{"".join(out)}</g>', css


def hologram(view, th):
    """A wireframe cube that really rotates.

    Seen from a fixed height, a square turning around the vertical axis is a
    plain 2D rotation squashed vertically. The posts follow the corners with
    the squash and the rotation undone, so they stay upright.
    """
    cx, cy = view.at(*HOLO)
    r, half = 5.4 * view.s, 3.12 * view.s
    squash = 1 / 3 ** 0.5
    q = r / 2 ** 0.5
    line = f'fill="none" stroke="{th["holo"]}" stroke-width="{num(0.42 * view.s)}"'
    ring = (f'<g transform="scale(1 {squash:.4f})"><g class="spin"><rect x="{num(-q)}" y="{num(-q)}" width="{num(2 * q)}" '
            f'height="{num(2 * q)}" {line} stroke-linejoin="round"/></g></g>')
    posts = "".join(
        f'<g transform="translate({num(sx * q)} {num(sy * q)})"><g class="unspin"><path d="M0 {num(-half / squash)}V{num(half / squash)}" '
        f'{line}/></g></g>' for sx in (-1, 1) for sy in (-1, 1))
    cube = (f'<g transform="translate(0 {num(-half)})">{ring}</g><g transform="translate(0 {num(half)})">{ring}</g>'
            f'<g transform="scale(1 {squash:.4f})"><g class="spin">{posts}</g></g>')
    beam_y = view.at(HOLO[0], HOLO[1], DESK_Z + 24)[1] - cy
    rays = (f'<path d="M{num(-r * 0.35)} {num(beam_y)}L{num(-r)} {num(half * 0.6)}H{num(r)}L{num(r * 0.35)} {num(beam_y)}z" '
            f'fill="url(#beam)"/>')
    dust = "".join(
        f'<rect class="dust" style="animation-delay:{num(-i * 0.7)}s" x="{num((noise(i, 21) - 0.5) * r * 1.2)}" y="{num(beam_y)}" '
        f'width="{num(0.7 * view.s)}" height="{num(0.7 * view.s)}" fill="{th["holo"]}"/>' for i in range(6))
    css = (".spin{transform:rotate(18deg);animation:spin 14s linear infinite}@keyframes spin{to{transform:rotate(378deg)}}"
           ".unspin{transform:rotate(-18deg);animation:unspin 14s linear infinite}@keyframes unspin{to{transform:rotate(-378deg)}}"
           f".dust{{animation:dust 4.2s linear infinite}}@keyframes dust{{0%{{opacity:0;transform:none}}20%{{opacity:.9}}"
           f"100%{{opacity:0;transform:translateY({num(-(beam_y - half * 0.4))}px)}}}}"
           ".holo{animation:float 5s ease-in-out infinite alternate}@keyframes float{to{transform:translateY(-3px)}}")
    glow = f'<circle r="{num(r * 2.3)}" fill="url(#halo)"/>'
    return (f'<g transform="translate({num(cx)} {num(cy)})">{glow}{rays}{dust}<g class="holo">{cube}</g></g>', css)


def scene(theme_name, view):
    th = THEMES[theme_name]
    world = build_room(lit=theme_name == "dark")
    tris = world.visible()
    room = f'<g class="vx" transform="{view.lattice()}">{paint(world.colors(th["light"], tris))}</g>'
    code, css_code = screen(view, th)
    typed, css_keys = typing_keys(view, tris)
    holo, css_holo = hologram(view, th)
    lamp_x, lamp_y = view.at(21, 30, DESK_Z + 12)
    warm = (f'<circle class="flicker" cx="{num(lamp_x)}" cy="{num(lamp_y)}" r="{num(15 * view.s)}" fill="url(#warm)"/>'
            if th["lamp"] else "")
    gx, gy = view.at(34, 28, 30)
    crt = f'<circle cx="{num(gx)}" cy="{num(gy)}" r="{num(22 * view.s)}" fill="url(#halo)" opacity=".5"/>'
    defs = (
        f'<radialGradient id="halo"><stop stop-color="{th["holo_soft"]}" stop-opacity="{th["glow"]}"/>'
        f'<stop offset="1" stop-color="{th["holo_soft"]}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="warm"><stop stop-color="#ffb84d" stop-opacity="{th["lamp"]}"/>'
        f'<stop offset="1" stop-color="#ffb84d" stop-opacity="0"/></radialGradient>'
        f'<linearGradient id="beam" x1="0" y1="1" x2="0" y2="0"><stop stop-color="{th["holo_soft"]}" stop-opacity=".45"/>'
        f'<stop offset="1" stop-color="{th["holo_soft"]}" stop-opacity="0"/></linearGradient>')
    css = (css_code + css_keys + css_holo +
           ".isle{animation:bob 7s ease-in-out infinite alternate}@keyframes bob{to{transform:translateY(5px)}}"
           ".blink{animation:blink 1s steps(1,end) infinite}@keyframes blink{50%{opacity:0}100%{opacity:0}}"
           ".flicker{animation:flicker 6s linear infinite}@keyframes flicker{0%,41%,45%,72%,76%,100%{opacity:1}"
           "43%{opacity:.55}74%{opacity:.75}}")
    return f'<g class="isle">{room}{crt}{warm}{code}{typed}{holo}</g>', css, defs, len(world.cells)


# ---------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------
def info(x, y, size, step):
    out = []
    for i, (key, value) in enumerate(INFO):
        out.append(mono(x, y + i * step, key, size, "key-t"))
        out.append(mono(x + 7 * size * 0.6, y + i * step, value, size, "fg"))
    return "".join(out)


def shell(x, y, size, step, voxels, caret):
    adv = size * 0.6
    n = len(COMMAND)
    done = f"drew this desk: {voxels:,} voxels, 0 bitmaps"
    css = (f".wipe{{animation:wipe 14s -5s infinite}}@keyframes wipe{{0%{{transform:translateX({num(-n * adv)}px);"
           f"animation-timing-function:steps({n},end)}}18%,100%{{transform:none}}}}"
           f".hold{{animation:hold 14s -5s infinite}}@keyframes hold{{0%{{transform:translateX({num(n * adv)}px);"
           f"animation-timing-function:steps({n},end)}}18%,100%{{transform:none}}}}"
           ".done{animation:done 14s -5s steps(1,end) infinite}@keyframes done{0%{opacity:0}22%,100%{opacity:1}}")
    left = x + 4 * adv
    clip = f'<clipPath id="cmd"><rect x="{num(left)}" y="{num(y - size)}" width="{num(n * adv)}" height="{num(size * 1.5)}"/></clipPath>'
    # A clip window slides over the command while the text inside slides back by
    # the same amount, so letters appear in place, one keystroke at a time.
    body = (mono(x, y, "~", size, "path") + mono(x + 2 * adv, y, "$", size, "key-t")
            + f'<g class="wipe" clip-path="url(#cmd)"><g class="hold">{mono(left, y, COMMAND, size, "fg")}</g></g>'
            + f'<g class="wipe"><rect class="blink" x="{num(left + n * adv + 2)}" y="{num(y - size * 0.85)}" '
              f'width="{num(adv)}" height="{num(size * 1.1)}" fill="{caret}"/></g>'
            + f'<g class="done">{mono(x, y + step, done, size, "dim")}</g>')
    return body, css, clip


def text_css(th):
    return (f".fg{{fill:{th['text']}}}.dim{{fill:{th['dim']}}}.key-t{{fill:{th['key']};font-weight:700}}"
            f".path{{fill:{th['path']}}}")


def desktop(name):
    th = THEMES[name]
    art, css, defs, voxels = scene(name, View(4.4, 652, 214))
    px = 6.4
    front, top, side = th["letters"]
    x, y = 14, 96
    sh, css_sh, clip = shell(x, 392, 14.5, 25, voxels, th["key"])
    body = (art + block_text(USER, x, y, px, 3.4, front, top, side)
            + mono(x, 196, TAGLINE, 15.5, "fg")
            + info(x, 238, 14.5, 26) + sh)
    return svg(880, 500, USER, describe(), text_css(th) + css + css_sh, body, defs + clip)


def mobile(name):
    th = THEMES[name]
    art, css, defs, voxels = scene(name, View(3.5, 184, 164))
    front, top, side = th["letters"]
    x = 8
    px = (344 - 4) / (block_text_width(USER, 1))
    sh, css_sh, clip = shell(x, 628, 14, 24, voxels, th["key"])
    body = (art + block_text(USER, x, 398, px, 3, front, top, side)
            + mono(x, 470, TAGLINE, 13.6, "fg")
            + info(x, 502, 14, 24) + sh)
    return svg(360, 664, USER, describe(), text_css(th) + css + css_sh, body, defs + clip)


def describe():
    return ("A voxel desk on a floating island. An old CRT writes code by itself and projects a "
            "rotating wireframe cube. Beside it: " + USER + ", " + TAGLINE + ". "
            + "; ".join(f"{k}: {v}" for k, v in INFO) + ".")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name in THEMES:
        for prefix, build in (("hero", desktop), ("hero-mobile", mobile)):
            path = OUT_DIR / f"{prefix}-{name}.svg"
            path.write_text(build(name), encoding="utf-8")
            print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
