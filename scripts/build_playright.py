#!/usr/bin/env python3
"""Build the PlayRight card: the memory of 15 browser sessions, as blocks.

    python3 scripts/build_playright.py

Writes assets/playright-{dark,light}.svg and assets/playright-mobile-{dark,light}.svg.
The figures come from the benchmark table in the PlayRight README. One block is
50 MB, so both piles are to scale: change the numbers and the piles follow.
"""

from pathlib import Path

from voxel import COS30, mono, num, svg

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets"

BLOCK_MB = 50
PLAYWRIGHT_MB = 7800
PLAYRIGHT_MB = 348.3
LOOP = 16.0
FILL = 5.0  # seconds the tall pile needs to stack up

THEMES = {
    "dark": {"text": "#e6edf3", "dim": "#8b949e", "good": "#56e06d", "bad": "#f0883e", "floor": "#161b22", "line": "#30363d",
             "hot": ("#f7a15c", "#c9622a", "#8f3f1a"), "cool": ("#a5f7b0", "#3fc75a", "#1f7f38")},
    "light": {"text": "#1f2328", "dim": "#59636e", "good": "#1a7f37", "bad": "#bc4c00", "floor": "#f6f8fa", "line": "#d0d7de",
              "hot": ("#ffc08a", "#ec8142", "#c05f24"), "cool": ("#8ee8a0", "#37b257", "#1f8a3d")},
}


def block(name, s, colors):
    """One cube, drawn from its front corner."""
    w, h = s * COS30 * 0.94, s * 0.5 * 0.94
    up = s * 0.94
    top, left, right = colors
    return (f'<g id="{name}"><path fill="{left}" d="M0 0l{num(-w)} {num(-h)}v{num(-up)}l{num(w)} {num(h)}z"/>'
            f'<path fill="{right}" d="M0 0l{num(w)} {num(-h)}v{num(-up)}l{num(-w)} {num(h)}z"/>'
            f'<path fill="{top}" d="M0 {num(-up)}l{num(-w)} {num(-h)}L0 {num(-up - 2 * h)}l{num(w)} {num(h)}z"/></g>')


def pile(name, count, nx, ny, x, y, s, seconds):
    """Blocks stacked bottom-up and back to front, so later ones may cover earlier ones.

    They land in small groups and all leave together, just before the loop restarts.
    """
    out = [f'<path class="pad" d="M{num(x)} {num(y + s * 0.35)}l{num(-(ny + 0.35) * s * COS30)} {num(-(ny + 0.35) * s / 2)}'
           f'l{num((nx + 0.35) * s * COS30)} {num(-(nx + 0.35) * s / 2)}l{num((ny + 0.35) * s * COS30)} {num((ny + 0.35) * s / 2)}z"/>']
    css = []
    size = 3 if count > 20 else 1
    for first in range(0, count, size):
        group = f"{name}{first // size}"
        land = 100 * (0.4 + seconds * first / count) / LOOP
        css.append(f".{group}{{animation:{group} {LOOP}s {-0.55 * LOOP}s infinite}}@keyframes {group}{{0%,{num(land)}%"
                   "{opacity:0;transform:translateY(-26px);animation-timing-function:cubic-bezier(.5,0,.8,.5)}"
                   f"{num(land + 1.8)}%,97%{{opacity:1;transform:none}}98.5%,100%{{opacity:0;transform:none}}}}")
        out.append(f'<g class="{group}">')
        for i in range(first, min(first + size, count)):
            layer, rest = divmod(i, nx * ny)
            row, col = divmod(rest, nx)
            a, b = nx - 1 - col, ny - 1 - row  # distance from the front corner
            out.append(f'<use href="#{name}" x="{num(x + (a - b) * s * COS30)}" y="{num(y - (a + b) * s / 2 - layer * s)}"/>')
        out.append("</g>")
    return "".join(out), "".join(css)


def card(theme, mobile):
    th = THEMES[theme]
    many, few = round(PLAYWRIGHT_MB / BLOCK_MB), round(PLAYRIGHT_MB / BLOCK_MB)
    ratio = PLAYWRIGHT_MB / PLAYRIGHT_MB
    s = 15 if mobile else 19
    defs = block("hot", s, th["hot"]) + block("cool", s, th["cool"])
    title = "RAM for 15 browser sessions"
    note = f"1 block = {BLOCK_MB} MB"
    if mobile:
        w, h = 360, 352
        tall, css_tall = pile("hot", many, 6, 6, 96, 228, s, FILL)
        short, css_short = pile("cool", few, 2, 2, 276, 228, s, 0.6)
        words = (mono(6, 20, title, 15, "fg b") + mono(6, 42, note, 13, "dim")
                 + mono(96, 258, "Playwright", 14, "fg", "middle") + mono(96, 280, f"~{PLAYWRIGHT_MB:,} MB", 14, "bad", "middle")
                 + mono(276, 258, "PlayRight", 14, "fg b", "middle") + mono(276, 280, f"{PLAYRIGHT_MB} MB", 14, "good b", "middle")
                 + mono(6, 318, f"{ratio:.0f}x less memory", 15, "good b")
                 + mono(6, 340, "PlayRight: 4 live, 11 hibernated", 13, "dim"))
    else:
        w, h = 880, 268
        tall, css_tall = pile("hot", many, 8, 5, 500, 214, s, FILL)
        short, css_short = pile("cool", few, 2, 2, 762, 214, s, 0.6)
        words = (mono(14, 74, title, 17, "fg b") + mono(14, 122, f"{ratio:.0f}x less", 40, "good b")
                 + mono(14, 164, note, 14, "dim")
                 + mono(14, 188, "PlayRight: 4 live, 11 hibernated", 14, "dim")
                 + mono(14, 212, "measured on Apple Silicon", 14, "dim")
                 + mono(500, 252, f"Playwright  ~{PLAYWRIGHT_MB:,} MB", 14.5, "bad", "middle")
                 + mono(762, 252, f"PlayRight  {PLAYRIGHT_MB} MB", 14.5, "good b", "middle"))
    css = (f".fg{{fill:{th['text']}}}.dim{{fill:{th['dim']}}}.good{{fill:{th['good']}}}.bad{{fill:{th['bad']}}}.b{{font-weight:700}}"
           f".pad{{fill:{th['floor']};stroke:{th['line']}}}" + css_tall + css_short)
    desc = (f"Memory used by 15 concurrent browser sessions. Playwright: about {PLAYWRIGHT_MB:,} MB. PlayRight: {PLAYRIGHT_MB} MB, "
            f"about {ratio:.0f} times less, with 4 live and 11 hibernated sessions on Apple Silicon.")
    return svg(w, h, "PlayRight memory benchmark", desc, css, words + tall + short, defs)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        for prefix, mobile in (("playright", False), ("playright-mobile", True)):
            path = OUT_DIR / f"{prefix}-{theme}.svg"
            path.write_text(card(theme, mobile), encoding="utf-8")
            print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
