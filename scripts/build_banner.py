#!/usr/bin/env python3
"""Build the animated terminal banner for the GitHub profile README.

    python3 scripts/build_banner.py

Writes assets/terminal-dark.svg and assets/terminal-light.svg.

Everything worth tweaking (text, timing, colors, sizes) is a constant at the
top of this file. The SVGs animate with CSS only (GitHub strips JavaScript),
and browsers play CSS animations inside an SVG shown as an <img>.

Design notes:
- Every character sits on a fixed grid (CHAR_W). Text is split into runs at
  spaces and each run gets an exact textLength, so the ASCII art stays aligned
  on whatever monospace font the visitor has.
- The un-animated state is the final screen, so the banner still reads fine
  with prefers-reduced-motion or in a renderer that ignores CSS animations.
- Output is deterministic: same constants, same bytes.
"""

from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets"

# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------
# Privacy: the banner only ever shows the GitHub username, never a real name.
WINDOW_TITLE = "antoinerg05@github: ~"
NEOFETCH_USER = "antoinerg05"
NEOFETCH_HOST = "github"
WHOAMI = "antoinerg05"

# neofetch rows: (key, value)
INFO = [
    ("role", "full-stack developer"),
    ("stack", "typescript · react · next.js · rails"),
    ("ai", "llm apps · agents · automation"),
    ("3d", "blender + python · three.js"),
    ("tools", "claude code · codex · git"),
    ("since", "2021"),
]

# Wireframe cube. A "d" in CUBE_DEPTH marks a hidden edge, drawn dimmer so the
# cube reads as 3D instead of a flat Necker cube.
CUBE = [
    "   +--------+",
    "  /|       /|",
    " / |      / |",
    "+--------+  |",
    "|  |     |  |",
    "|  +-----|--+",
    "| /      | /",
    "|/       |/",
    "+--------+",
]
CUBE_DEPTH = [
    "",
    "   d",
    "   d",
    "",
    "   d",
    "   dddddd dd",
    "  d",
    " d",
    "",
]

# ---------------------------------------------------------------------------
# Layout (px unless noted)
# ---------------------------------------------------------------------------
WIDTH = 800
MARGIN = 20  # room around the window for its shadow
RADIUS = 12
TITLE_BAR_H = 40
PAD_X = 28
PAD_TOP = 20
PAD_BOTTOM = 22
FONT_SIZE = 16
TITLE_FONT_SIZE = 13
CHAR_W = 9.6  # grid advance per character
LINE_H = 24
BASELINE = 17  # baseline offset inside a row
CURSOR_INSET = 3  # cursor top/bottom inset inside a row
INFO_COL = 19  # grid column where the neofetch info starts
KEY_W = 8  # neofetch key column width (characters)
SWATCH_W = 3  # palette swatch width (characters)
SWATCH_GAP = 4
SWATCH_INSET = 4  # swatch top/bottom inset inside a row
PROMPT_COL = 4  # typed commands start after "~ $ "
DOT_R = 6
DOT_SPACING = 20
DEPTH_OPACITY = 0.35
CURSOR_OPACITY = 0.85
FONT_STACK = (
    'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, '
    '"Liberation Mono", "DejaVu Sans Mono", monospace'
)

# ---------------------------------------------------------------------------
# Timing (seconds)
# ---------------------------------------------------------------------------
START = 0.6  # empty screen before the first prompt
THINK = 0.7  # cursor blinks on a fresh prompt before typing starts
KEY = 0.085  # per typed character
ENTER = 0.35  # last keystroke -> output
GAP = 0.8  # output -> next prompt
HOLD = 6.0  # the final screen stays up this long
FADE = 0.6  # fade-out before the loop restarts
BLINK = 1.0  # cursor blink period
EPS = 0.01  # gap between two keyframes that make a hard cut

# ---------------------------------------------------------------------------
# Themes (sRGB hex)
# ---------------------------------------------------------------------------
THEMES = {
    "dark": {
        "window": "#010409",
        "bar": "#161b22",
        "border": "#30363d",
        "shadow": 0.45,
        "text": "#e6edf3",
        "dim": "#7d8590",
        "green": "#3fb950",
        "blue": "#58a6ff",
        "dots": ["#ff5f57", "#febc2e", "#28c840"],
        "swatches": ["#6e7681", "#ff7b72", "#3fb950", "#d29922",
                     "#58a6ff", "#bc8cff", "#39c5cf", "#e6edf3"],
    },
    "light": {
        "window": "#ffffff",
        "bar": "#f6f8fa",
        "border": "#d0d7de",
        "shadow": 0.12,
        "text": "#1f2328",
        "dim": "#656d76",
        "green": "#1a7f37",
        "blue": "#0969da",
        "dots": ["#ff5f57", "#febc2e", "#28c840"],
        "swatches": ["#24292f", "#cf222e", "#1a7f37", "#9a6700",
                     "#0969da", "#8250df", "#1b7c83", "#8c959f"],
    },
}

COMMANDS = ["whoami", "neofetch"]
NEOFETCH_ROWS = len(INFO) + 4  # title, rule, info rows, blank, palette
OUTPUT_ROWS = {"whoami": 1, "neofetch": NEOFETCH_ROWS}
TOTAL_ROWS = sum(1 + OUTPUT_ROWS[c] for c in COMMANDS) + 1  # + final prompt

CONTENT_TOP = MARGIN + TITLE_BAR_H + PAD_TOP
HEIGHT = CONTENT_TOP + TOTAL_ROWS * LINE_H + PAD_BOTTOM + MARGIN


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def gx(col):
    return MARGIN + PAD_X + col * CHAR_W


def row_top(row):
    return CONTENT_TOP + row * LINE_H


def f(v):
    """Compact number formatting for SVG attributes."""
    return f"{v:.2f}".rstrip("0").rstrip(".")


def grid_text(col, row, s, cls):
    """One <text> per run of non-space characters, each pinned to the grid."""
    out = []
    i = 0
    while i < len(s):
        if s[i] == " ":
            i += 1
            continue
        j = i
        while j < len(s) and s[j] != " ":
            j += 1
        chunk = s[i:j]
        out.append(
            f'<text x="{f(gx(col + i))}" y="{f(row_top(row) + BASELINE)}" '
            f'class="{cls}" textLength="{f(len(chunk) * CHAR_W)}" '
            f'lengthAdjust="spacing">{escape(chunk)}</text>'
        )
        i = j
    return out


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------
def schedule():
    """Times of each command's prompt, typing and output, plus the loop length."""
    t = START
    steps = []
    for cmd in COMMANDS:
        prompt = t
        type_start = prompt + THINK
        type_end = type_start + len(cmd) * KEY
        output = type_end + ENTER
        steps.append(
            {"prompt": prompt, "type_start": type_start,
             "type_end": type_end, "output": output}
        )
        t = output + GAP
    final_prompt = t
    total = final_prompt + HOLD + FADE
    return steps, final_prompt, total


class Anim:
    """Builds CSS animations that all share one loop length."""

    def __init__(self, total):
        self.total = total
        self.rules = []

    def pct(self, t):
        return f"{f(100 * t / self.total)}%"

    def _rule(self, name, static, frames):
        self.rules.append(
            f".{name}{{{static};animation:{name} {f(self.total)}s linear infinite both}}"
            f"@keyframes {name}{{{''.join(frames)}}}"
        )

    def appear(self, name, on, off=None, static_visible=True):
        """Hidden, visible from `on`, hidden again at `off` if given."""
        frames = [
            "0%{opacity:0}",
            f"{self.pct(on - EPS)}{{opacity:0}}",
            f"{self.pct(on)}{{opacity:1}}",
        ]
        end = 1
        if off is not None:
            frames += [f"{self.pct(off - EPS)}{{opacity:1}}", f"{self.pct(off)}{{opacity:0}}"]
            end = 0
        frames.append(f"100%{{opacity:{end}}}")
        self._rule(name, f"opacity:{1 if static_visible else 0}", frames)

    def typing(self, name, start, end, n):
        """Slide a cover (and the cursor) right one character per keystroke."""
        w = f"translateX({f(n * CHAR_W)}px)"
        frames = [
            "0%{transform:translateX(0px)}",
            f"{self.pct(start)}{{transform:translateX(0px);animation-timing-function:steps({n},end)}}",
            f"{self.pct(end)}{{transform:{w}}}",
            f"100%{{transform:{w}}}",
        ]
        self._rule(name, f"transform:{w}", frames)

    def fade_out(self, name, start):
        frames = ["0%{opacity:1}", f"{self.pct(start)}{{opacity:1}}", "100%{opacity:0}"]
        self._rule(name, "opacity:1", frames)


# ---------------------------------------------------------------------------
# Pieces
# ---------------------------------------------------------------------------
def prompt(row):
    return grid_text(0, row, "~", "b") + grid_text(2, row, "$", "g")


def cursor(row, col, cls, visible_cls):
    x = gx(col)
    y = row_top(row) + CURSOR_INSET
    h = LINE_H - 2 * CURSOR_INSET
    return (
        f'<g class="{visible_cls}"><rect class="{cls}" x="{f(x)}" y="{f(y)}" '
        f'width="{f(CHAR_W)}" height="{f(h)}"/></g>'
    )


def whoami_output(row, theme):
    return grid_text(0, row, WHOAMI, "fg")


def neofetch_output(row, theme):
    out = []
    # Cube, half a row lower so it sits centered against the info block.
    cube_row = row + (NEOFETCH_ROWS - len(CUBE)) / 2
    for i, line in enumerate(CUBE):
        mask = CUBE_DEPTH[i].ljust(len(line))
        front = "".join(" " if mask[k] == "d" else ch for k, ch in enumerate(line))
        depth = "".join(ch if mask[k] == "d" else " " for k, ch in enumerate(line))
        out += grid_text(0, cube_row + i, depth, "depth")
        out += grid_text(0, cube_row + i, front, "g bold")
    # Info block.
    user, host = NEOFETCH_USER, NEOFETCH_HOST
    out += grid_text(INFO_COL, row, user, "g bold")
    out += grid_text(INFO_COL + len(user), row, "@", "fg")
    out += grid_text(INFO_COL + len(user) + 1, row, host, "g bold")
    out += grid_text(INFO_COL, row + 1, "-" * (len(user) + 1 + len(host)), "dim")
    for i, (key, value) in enumerate(INFO):
        out += grid_text(INFO_COL, row + 2 + i, key, "g bold")
        out += grid_text(INFO_COL + KEY_W, row + 2 + i, value, "fg")
    # Palette swatches.
    swatch_row = row + 2 + len(INFO) + 1
    y = row_top(swatch_row) + SWATCH_INSET
    h = LINE_H - 2 * SWATCH_INSET
    w = SWATCH_W * CHAR_W - SWATCH_GAP
    for i, color in enumerate(theme["swatches"]):
        x = gx(INFO_COL + i * SWATCH_W)
        out.append(f'<rect x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="2" fill="{color}"/>')
    return out


OUTPUTS = {"whoami": whoami_output, "neofetch": neofetch_output}


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------
def render(theme):
    steps, final_prompt, total = schedule()
    anim = Anim(total)
    screen = []
    row = 0

    for i, (cmd, step) in enumerate(zip(COMMANDS, steps)):
        line, typer, cur, out = f"l{i}", f"t{i}", f"c{i}", f"o{i}"
        anim.appear(line, step["prompt"])
        anim.typing(typer, step["type_start"], step["type_end"], len(cmd))
        anim.appear(cur, step["prompt"], step["output"], static_visible=False)
        anim.appear(out, step["output"])

        cover_x = gx(PROMPT_COL)
        cover_w = len(cmd) * CHAR_W + 1
        screen.append(f'<g class="{line}">')
        screen += prompt(row)
        screen += grid_text(PROMPT_COL, row, cmd, "fg")
        screen.append(f'<g class="{typer}">')
        screen.append(
            f'<rect class="cover" x="{f(cover_x)}" y="{f(row_top(row))}" '
            f'width="{f(cover_w)}" height="{f(LINE_H)}"/>'
        )
        screen.append(cursor(row, PROMPT_COL, "cursor", cur))
        screen.append("</g></g>")
        row += 1

        screen.append(f'<g class="{out}">')
        screen += OUTPUTS[cmd](row, theme)
        screen.append("</g>")
        row += OUTPUT_ROWS[cmd]

    anim.appear("lf", final_prompt)
    screen.append('<g class="lf">')
    screen += prompt(row)
    screen.append(cursor(row, PROMPT_COL, "cursor", "cf"))
    screen.append("</g>")

    anim.fade_out("screen", total - FADE)

    th = theme
    win_x, win_y = MARGIN, MARGIN
    win_w, win_h = WIDTH - 2 * MARGIN, HEIGHT - 2 * MARGIN
    bar_line_y = win_y + TITLE_BAR_H
    dots = "".join(
        f'<circle cx="{f(win_x + DOT_SPACING * (k + 1))}" cy="{f(win_y + TITLE_BAR_H / 2)}" '
        f'r="{DOT_R}" fill="{c}"/>'
        for k, c in enumerate(th["dots"])
    )

    css = (
        f"text{{font-family:{FONT_STACK};font-size:{FONT_SIZE}px}}"
        f".fg{{fill:{th['text']}}}.dim{{fill:{th['dim']}}}"
        f".g{{fill:{th['green']}}}.b{{fill:{th['blue']}}}.bold{{font-weight:700}}"
        f".depth{{fill:{th['green']};fill-opacity:{DEPTH_OPACITY}}}"
        f".cover{{fill:{th['window']}}}"
        f".cursor{{fill:{th['green']};fill-opacity:{CURSOR_OPACITY}}}"
        f".cf{{opacity:1}}"
        f".blink{{animation:blink {f(BLINK)}s steps(1,end) infinite}}"
        "@keyframes blink{0%{opacity:1}50%{opacity:0}100%{opacity:0}}"
        f".title{{font-size:{TITLE_FONT_SIZE}px;fill:{th['dim']}}}"
        + "".join(anim.rules)
        + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    )

    desc = (
        f"An animated terminal. whoami prints {WHOAMI}. neofetch shows a 3D "
        "wireframe cube next to: "
        + "; ".join(f"{k}: {v}" for k, v in INFO)
        + "."
    )

    # Every cursor blinks; its parent group decides when it is on screen.
    body = "\n".join(screen).replace('class="cursor"', 'class="cursor blink"')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{f(HEIGHT)}" viewBox="0 0 {WIDTH} {f(HEIGHT)}" role="img" aria-labelledby="title desc">
<title id="title">{escape(WINDOW_TITLE)}</title>
<desc id="desc">{escape(desc)}</desc>
<defs>
<style>{css}</style>
<filter id="shadow" x="-10%" y="-10%" width="120%" height="130%" color-interpolation-filters="sRGB">
<feDropShadow dx="0" dy="4" stdDeviation="6" flood-color="#000" flood-opacity="{th['shadow']}"/>
</filter>
<clipPath id="win"><rect x="{f(win_x)}" y="{f(win_y)}" width="{f(win_w)}" height="{f(win_h)}" rx="{RADIUS}"/></clipPath>
<clipPath id="content"><rect x="{f(win_x)}" y="{f(bar_line_y)}" width="{f(win_w)}" height="{f(win_h - TITLE_BAR_H)}"/></clipPath>
</defs>
<rect x="{f(win_x)}" y="{f(win_y)}" width="{f(win_w)}" height="{f(win_h)}" rx="{RADIUS}" fill="{th['window']}" filter="url(#shadow)"/>
<rect x="{f(win_x)}" y="{f(win_y)}" width="{f(win_w)}" height="{f(win_h)}" rx="{RADIUS}" fill="{th['window']}"/>
<g clip-path="url(#win)">
<rect x="{f(win_x)}" y="{f(win_y)}" width="{f(win_w)}" height="{TITLE_BAR_H}" fill="{th['bar']}"/>
<line x1="{f(win_x)}" y1="{f(bar_line_y)}" x2="{f(win_x + win_w)}" y2="{f(bar_line_y)}" stroke="{th['border']}"/>
</g>
{dots}
<text class="title" x="{f(WIDTH / 2)}" y="{f(win_y + TITLE_BAR_H / 2 + 4.5)}" text-anchor="middle">{escape(WINDOW_TITLE)}</text>
<g clip-path="url(#content)"><g class="screen">
{body}
</g></g>
<rect x="{f(win_x + 0.5)}" y="{f(win_y + 0.5)}" width="{f(win_w - 1)}" height="{f(win_h - 1)}" rx="{RADIUS}" fill="none" stroke="{th['border']}"/>
</svg>
"""


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _, _, total = schedule()
    for name, theme in THEMES.items():
        svg = render(theme)
        path = OUT_DIR / f"terminal-{name}.svg"
        path.write_text(svg, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({len(svg.encode()):,} bytes, loop {total:.2f}s)")


if __name__ == "__main__":
    main()
