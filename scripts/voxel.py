"""A tiny isometric voxel renderer that writes compact SVG. Standard library only.

How it works: in a true isometric view every voxel face covers exactly two
triangles of one fixed triangular lattice. So instead of sorting and
overlapping polygons, the renderer finds the front-most face for each lattice
triangle, lights it, then merges neighbours of the same colour into outlines.
Nothing hidden is ever written to the file.

Axes: x runs down-right, y runs down-left, z goes up. The three visible faces
are "top" (+z), "left" (+y) and "right" (+x).
"""

import math
from xml.sax.saxutils import escape

COS30 = math.sqrt(3) / 2
FONT_STACK = (
    'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, '
    '"Liberation Mono", "DejaVu Sans Mono", monospace'
)
NORMALS = {"top": (0, 0, 1), "left": (0, 1, 0), "right": (1, 0, 0)}
GLOW_FACE = {"top": 1.0, "left": 0.94, "right": 0.82}  # glowing voxels ignore the lights
QUANT = 7  # colour step: higher merges more faces and makes smaller files


def rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def noise(*key):
    """Deterministic pseudo-random number in [0, 1) for integer coordinates."""
    n = 2166136261
    for k in key:
        n = ((n ^ (int(k) & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
        n ^= n >> 13
    n = (n * 0x5BD1E995) & 0xFFFFFFFF
    return ((n ^ (n >> 15)) & 0xFFFFFF) / 0x1000000


def num(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class World:
    def __init__(self):
        self.cells = {}  # (x, y, z) -> (rgb, emissive)

    def put(self, x, y, z, color, jitter=0.0, glow=False):
        c = rgb(color) if isinstance(color, str) else color
        if jitter:
            k = 1 + (noise(x, y, z) - 0.5) * 2 * jitter
            c = tuple(v * k for v in c)
        self.cells[(x, y, z)] = (c, glow)

    def box(self, x, y, z, w, d, h, color, jitter=0.0, glow=False):
        for i in range(x, x + w):
            for j in range(y, y + d):
                for k in range(z, z + h):
                    self.put(i, j, k, color, jitter, glow)

    def clear(self, x, y, z, w, d, h):
        for i in range(x, x + w):
            for j in range(y, y + d):
                for k in range(z, z + h):
                    self.cells.pop((i, j, k), None)

    # -- visibility ---------------------------------------------------------
    def visible(self):
        """Map each lattice triangle (column, centre) to its front-most face."""
        tris = {}
        cells = self.cells
        for p in sorted(cells, key=lambda q: -(q[0] + q[1] + q[2])):
            x, y, z = p
            top = (x, y, z + 1) not in cells
            left = (x, y + 1, z) not in cells
            right = (x + 1, y, z) not in cells
            if not (top or left or right):
                continue
            a, b = x - y, x + y - 2 * z
            if top:
                tris.setdefault((a - 1, b - 1), (p, "top"))
                tris.setdefault((a, b - 1), (p, "top"))
            if left:
                tris.setdefault((a - 1, b), (p, "left"))
                tris.setdefault((a - 1, b + 1), (p, "left"))
            if right:
                tris.setdefault((a, b), (p, "right"))
                tris.setdefault((a, b + 1), (p, "right"))
        return tris

    # -- lighting -----------------------------------------------------------
    def _open_sky(self, p, n, direction, steps):
        """True when a ray leaving face n of voxel p meets no other voxel."""
        x, y, z = (p[i] + 0.5 + n[i] * 0.51 for i in range(3))
        dx, dy, dz = direction
        for _ in range(steps):
            x, y, z = x + dx, y + dy, z + dz
            q = (math.floor(x), math.floor(y), math.floor(z))
            if q != p and q in self.cells:
                return False
        return True

    def _occlusion(self, p, face):
        """Share of the 8 cells around a face's front cell that are filled."""
        x, y, z = p
        hit = 0
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                if i or j:
                    q = {"top": (x + i, y + j, z + 1),
                         "left": (x + i, y + 1, z + j),
                         "right": (x + 1, y + i, z + j)}[face]
                    hit += q in self.cells
        return hit / 8

    def shade(self, p, face, light):
        color, glow = self.cells[p]
        if glow:
            return tuple(c * GLOW_FACE[face] for c in color)
        n = NORMALS[face]
        ambient = 1 - light.get("ao", 0.6) * self._occlusion(p, face)
        total = [c * light["face"][face] * ambient for c in light["ambient"]]
        sun = light.get("sun")
        if sun:
            d = sun["dir"]
            facing = sum(n[i] * d[i] for i in range(3))
            if facing > 0 and self._open_sky(p, n, d, sun.get("steps", 40)):
                total = [t + c * facing for t, c in zip(total, sun["color"])]
        for lamp in light.get("points", ()):
            v = [lamp["pos"][i] - (p[i] + 0.5 + n[i] * 0.5) for i in range(3)]
            dist = math.sqrt(sum(c * c for c in v)) or 1
            if dist > lamp["reach"]:
                continue
            u = [c / dist for c in v]
            facing = sum(n[i] * u[i] for i in range(3))
            if facing <= 0 or not self._open_sky(p, n, u, int(dist) - 1):
                continue
            k = facing * (1 - dist / lamp["reach"]) ** 2
            total = [t + c * k for t, c in zip(total, lamp["color"])]
        return tuple(c * t for c, t in zip(color, total))

    def colors(self, light, tris=None):
        """Lit and quantised hex colour for every visible lattice triangle."""
        tris = self.visible() if tris is None else tris
        cache = {}
        out = {}
        for key, face in tris.items():
            if face not in cache:
                c = self.shade(face[0], face[1], light)
                cache[face] = "#" + "".join(
                    f"{min(255, max(0, round(v / QUANT) * QUANT)):02x}" for v in c)
            out[key] = cache[face]
        return out


# ---------------------------------------------------------------------------
# Lattice -> SVG
# ---------------------------------------------------------------------------
def _corners(col, mid):
    """Clockwise corners of one lattice triangle, as (a, b) lattice points."""
    if (col + mid) % 2 == 0:  # one corner on the left edge, two on the right
        return (col, mid), (col + 1, mid - 1), (col + 1, mid + 1)
    return (col, mid - 1), (col + 1, mid), (col, mid + 1)


def outline(tris):
    """Merge lattice triangles into closed outlines, as compact path data."""
    edges = set()
    for t in tris:
        c = _corners(*t)
        for e in ((c[0], c[1]), (c[1], c[2]), (c[2], c[0])):
            if (e[1], e[0]) in edges:
                edges.remove((e[1], e[0]))
            else:
                edges.add(e)
    nexts = {}
    for s, e in sorted(edges):
        nexts.setdefault(s, []).append(e)
    parts = []
    pen = (0, 0)
    for start in sorted(nexts):
        while nexts.get(start):
            loop = [start]
            cur = nexts[start].pop()
            while cur != start:
                loop.append(cur)
                cur = nexts[cur].pop()
            pts = []
            for i, p in enumerate(loop):
                q, r = loop[i - 1], loop[(i + 1) % len(loop)]
                if (p[0] - q[0]) * (r[1] - p[1]) != (p[1] - q[1]) * (r[0] - p[0]):
                    pts.append(p)
            parts.append("m" + _pair(pts[0][0] - pen[0], pts[0][1] - pen[1]) + "l"
                         + " ".join(_pair(b[0] - a[0], b[1] - a[1])
                                    for a, b in zip(pts, pts[1:])).replace(" -", "-") + "z")
            pen = pts[0]
    d = "".join(parts)
    return "M" + d[1:] if d else ""


def _pair(x, y):
    return f"{x}{y}" if y < 0 else f"{x} {y}"


def paint(colors):
    """One <path> per colour. A hairline stroke hides anti-aliasing seams."""
    groups = {}
    for key, c in colors.items():
        groups.setdefault(c, []).append(key)
    return "".join(f'<path color="{c}" d="{outline(groups[c])}"/>' for c in sorted(groups))


PAINT_CSS = ".vx path{fill:currentColor;stroke:currentColor;stroke-width:.12;stroke-linejoin:round}"


class View:
    """Places a world on the page: s is the voxel edge in px."""

    def __init__(self, s, ox, oy):
        self.s, self.ox, self.oy = s, ox, oy

    def at(self, x, y, z):
        return (self.ox + (x - y) * COS30 * self.s,
                self.oy + ((x + y) / 2 - z) * self.s)

    def lattice(self):
        """Transform from lattice units to px."""
        return f"matrix({self.s * COS30:.4f} 0 0 {self.s / 2:.4f} {num(self.ox)} {num(self.oy)})"

    def plane_left(self, x, y, z):
        """Voxel units on a +y face: u along x, v downwards."""
        px, py = self.at(x, y, z)
        return f"matrix({self.s * COS30:.4f} {self.s / 2:.4f} 0 {self.s} {num(px)} {num(py)})"

    def cliff_right(self, x, y, z):
        """Text painted on a +x face, in px, reading towards -y (up and right)."""
        px, py = self.at(x, y, z)
        return f"matrix({COS30:.4f} -0.5 0 1 {num(px)} {num(py)})"


# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------
GLYPHS = {
    "a": ["     ", "     ", " ### ", "    #", " ####", "#   #", " ####", "     ", "     "],
    "e": ["     ", "     ", " ### ", "#   #", "#####", "#    ", " ### ", "     ", "     "],
    "g": ["     ", "     ", " ####", "#   #", "#   #", " ####", "    #", " ### ", "     "],
    "i": ["#", " ", "#", "#", "#", "#", "#", " ", " "],
    "n": ["     ", "     ", "#### ", "#   #", "#   #", "#   #", "#   #", "     ", "     "],
    "o": ["     ", "     ", " ### ", "#   #", "#   #", "#   #", " ### ", "     ", "     "],
    "r": ["    ", "    ", "# ##", "##  ", "#   ", "#   ", "#   ", "    ", "    "],
    "t": [" #  ", " #  ", "####", " #  ", " #  ", " #  ", "  ##", "    ", "    "],
    "0": [" ### ", "#   #", "#   #", "#   #", "#   #", "#   #", " ### ", "     ", "     "],
    "1": [" # ", "## ", " # ", " # ", " # ", " # ", "###", "   ", "   "],
    "2": [" ### ", "#   #", "    #", "  ## ", " #   ", "#    ", "#####", "     ", "     "],
    "3": ["#### ", "    #", "    #", " ### ", "    #", "    #", "#### ", "     ", "     "],
    "4": ["#   #", "#   #", "#   #", "#####", "    #", "    #", "    #", "     ", "     "],
    "5": ["#####", "#    ", "#### ", "    #", "    #", "#   #", " ### ", "     ", "     "],
    "6": [" ### ", "#    ", "#    ", "#### ", "#   #", "#   #", " ### ", "     ", "     "],
    "7": ["#####", "    #", "   # ", "  #  ", "  #  ", "  #  ", "  #  ", "     ", "     "],
    "8": [" ### ", "#   #", "#   #", " ### ", "#   #", "#   #", " ### ", "     ", "     "],
    "9": [" ### ", "#   #", "#   #", " ####", "    #", "    #", " ### ", "     ", "     "],
    ",": ["  ", "  ", "  ", "  ", "  ", " #", " #", "# ", "  "],
}


def block_text_width(text, px):
    return (sum(len(GLYPHS[c][0]) + 1 for c in text) - 1) * px


def block_text(text, x, y, px, depth, front, top, side):
    """Text built from blocks: flat fronts with an extruded top and side."""
    on = set()
    col = 0
    for ch in text:
        for r, line in enumerate(GLYPHS[ch]):
            on |= {(col + c, r) for c, v in enumerate(line) if v == "#"}
        col += len(GLYPHS[ch][0]) + 1
    tops, sides, fronts = [], [], []
    d, p = num(depth), num(px)
    for c, r in sorted(on):
        cx, cy = num(x + c * px), num(y + r * px)
        if (c, r - 1) not in on:
            tops.append(f"M{cx} {cy}l{d}-{d}h{p}l-{d} {d}z")
        if (c + 1, r) not in on:
            sides.append(f"M{num(x + (c + 1) * px)} {cy}l{d}-{d}v{p}l-{d} {d}z")
        if (c - 1, r) not in on:
            run = 1
            while (c + run, r) in on:
                run += 1
            fronts.append(f"M{cx} {cy}h{num(run * px)}v{p}h-{num(run * px)}z")
    return (f'<path fill="{side}" d="{"".join(sides)}"/><path fill="{top}" d="{"".join(tops)}"/>'
            f'<path fill="{front}" stroke="{front}" stroke-width=".3" d="{"".join(fronts)}"/>')


def mono(x, y, text, size, cls, anchor=None):
    """Monospace text pinned to an exact width, whatever font the visitor has."""
    width = len(text) * size * 0.6
    if anchor == "end":
        x -= width
    elif anchor == "middle":
        x -= width / 2
    return (f'<text x="{num(x)}" y="{num(y)}" font-size="{num(size)}" class="{cls}" '
            f'textLength="{num(width)}" lengthAdjust="spacingAndGlyphs" '
            f'xml:space="preserve">{escape(text)}</text>')


def svg(width, height, title, desc, css, body, defs=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{num(width)}" height="{num(height)}" '
        f'viewBox="0 0 {num(width)} {num(height)}" role="img" aria-labelledby="t d">\n'
        f'<title id="t">{escape(title)}</title>\n<desc id="d">{escape(desc)}</desc>\n'
        f"<defs><style>text{{font-family:{FONT_STACK}}}{PAINT_CSS}{css}"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        f"</style>{defs}</defs>\n{body}\n</svg>\n"
    )
