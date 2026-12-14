"""Hex-grid font: every glyph is a subset of the 12 segments of a pointy-top
hexagon (6 edges + 6 spokes to the centre). Run: python3 build.py"""
import math, os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
S3 = math.sqrt(3) / 2
# unit coordinates, y down (SVG); radius 1
P = {"T": (0, -1), "UR": (S3, -.5), "LR": (S3, .5), "B": (0, 1),
     "LL": (-S3, .5), "UL": (-S3, -.5), "C": (0, 0)}

O_ = "T-UR UR-LR LR-B B-LL LL-UL UL-T"
GLYPHS = {
    "A": "UL-T T-UR UR-C C-UL UL-LL UR-LR",
    "B": "T-C C-B T-UR UR-C C-LR LR-B",
    "C": "UR-T T-UL UL-LL LL-B B-LR",
    "D": "T-C C-B T-UR UR-LR LR-B",
    "E": "T-UL UL-LL LL-C LL-B",
    "F": "T-C C-B T-UR C-LR",
    "G": "UR-T T-UL UL-LL LL-B B-LR LR-C",
    "H": "UL-LL LL-B LL-C C-UR T-UR UR-LR",
    "I": "T-C C-B",
    "J": "UR-LR LR-B B-LL",
    "K": "T-C C-B C-UR C-LR",
    "L": "T-C C-B B-LR",
    "M": "LL-UL UL-C C-UR UR-LR",
    "N": "LL-UL UL-C C-LR LR-UR",
    "O": O_,
    "P": "T-C C-B T-UR UR-C",
    "Q": O_ + " C-LR",
    "R": "UL-T T-UR UR-C C-UL UL-LL C-LR",
    "S": "UL-T T-UR UL-C C-LR LR-B B-LL",
    "T": "T-UL T-UR T-C C-B",
    "U": "UL-LL LL-B B-LR LR-UR",
    "V": "UL-LL LL-B B-C C-T",
    "W": "UL-LL LL-B B-LR LR-UR T-C C-B",
    "X": "UL-C C-LR LL-C C-UR",
    "Y": "UL-C C-UR C-B",
    "Z": "T-UR UR-C C-LL LL-B",
    "1": "UL-T T-C C-B",
    "2": "UL-T T-UR UR-C C-LL LL-B",
    "3": "T-UR UR-C UR-LR LR-B",
    "4": "UL-LL LL-C C-UR T-C C-B",
    "5": "T-UL UL-LL LL-C C-LR LR-B",
    "6": "T-UR T-UL UL-LL LL-B B-LR LR-C C-LL",
    "7": "LL-UL UL-T T-UR UR-LR LR-B",
    "8": "UL-T T-UR UR-C C-UL LL-C C-LR LL-B LR-B",
    "9": "UL-T T-UR UR-C C-UL UR-LR LR-B B-LL",
    "0": O_ + " UL-C C-LR",
}
ORDER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890"


def segments(ch):
    return [tuple(s.split("-")) for s in GLYPHS[ch].split()]


def polylines(ch):
    """Chain segments into as few continuous strokes as possible."""
    adj = defaultdict(list)
    for a, b in segments(ch):
        adj[a].append(b); adj[b].append(a)
    used, lines = set(), []
    key = lambda a, b: frozenset((a, b))
    while True:
        rest = [n for n in adj if any(key(n, m) not in used for m in adj[n])]
        if not rest:
            return lines
        odd = [n for n in rest if sum(key(n, m) not in used for m in adj[n]) % 2]
        cur = (odd or rest)[0]
        line = [cur]
        while True:
            nxt = [m for m in adj[cur] if key(cur, m) not in used]
            if not nxt:
                break
            # prefer going straight on (keeps T-C-B as one line)
            def turn(m):
                if len(line) < 2:
                    return 0
                (px, py), (cx, cy), (mx, my) = P[line[-2]], P[cur], P[m]
                return -((cx - px) * (mx - cx) + (cy - py) * (my - cy))
            m = min(nxt, key=turn)
            used.add(key(cur, m)); line.append(m); cur = m
        lines.append(line)


# ---------------------------------------------------------------- SVG
R, SW, PAD = 100, 16, 20          # radius, stroke width, padding (SVG units)
CELL_W, CELL_H = 2 * S3 * R + 2 * PAD, 2 * R + 2 * PAD


def svg_d(ch, ox=0.0, oy=0.0):
    out = []
    for line in polylines(ch):
        pts = [(ox + P[n][0] * R, oy + P[n][1] * R) for n in line]
        out.append("M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in pts))
    return " ".join(out)


def stroke_attrs(color="#111"):
    return (f'fill="none" stroke="{color}" stroke-width="{SW}" '
            'stroke-linecap="round" stroke-linejoin="round"')


def write_svgs():
    d = os.path.join(HERE, "svg"); os.makedirs(d, exist_ok=True)
    cx, cy = CELL_W / 2, CELL_H / 2
    for ch in ORDER:
        with open(os.path.join(d, f"{ch}.svg"), "w") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CELL_W:.2f} {CELL_H:.2f}" '
                    f'width="{CELL_W:.0f}" height="{CELL_H:.0f}">\n'
                    f'  <path d="{svg_d(ch, cx, cy)}" {stroke_attrs()}/>\n</svg>\n')

    # specimen: guide hexagon + all glyphs, laid out like the notebook page
    rows = ["ABCDEFG", "HIJKLMN", "OPQRSTU", "VWXYZ", "1234567890"]
    gap = 30
    cw, ch_ = CELL_W + gap, CELL_H + gap
    W = 60 + cw * 10 + 40
    H = 60 + ch_ * len(rows) + 40
    parts = []
    for r, row in enumerate(rows):
        for c, g in enumerate(row):
            x, y = 60 + cw * c + CELL_W / 2, 60 + ch_ * r + CELL_H / 2
            guide = " ".join(f"M{x:.2f} {y:.2f} L{x + P[n][0] * R:.2f} {y + P[n][1] * R:.2f}"
                             for n in ["T", "UR", "LR", "B", "LL", "UL"])
            ring = "M" + " L".join(f"{x + P[n][0] * R:.2f} {y + P[n][1] * R:.2f}"
                                   for n in ["T", "UR", "LR", "B", "LL", "UL"]) + " Z"
            parts.append(f'  <path d="{ring} {guide}" fill="none" stroke="#d9dde3" stroke-width="2"/>')
            parts.append(f'  <path d="{svg_d(g, x, y)}" {stroke_attrs()}/>')
    with open(os.path.join(HERE, "specimen.svg"), "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" '
                f'width="{W:.0f}" height="{H:.0f}">\n'
                f'  <rect width="100%" height="100%" fill="#fff"/>\n' + "\n".join(parts) + "\n</svg>\n")


# ---------------------------------------------------------------- font
UPM, FR, FSW, SB = 1000, 340, 56, 70     # font radius, stroke, side bearing


def glyph_outline(ch):
    import pathops
    path = pathops.Path()
    pen = path.getPen()
    for line in polylines(ch):
        pts = [(P[n][0] * FR, (1 - P[n][1]) * FR) for n in line]   # y up, baseline = B
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.endPath()
    path.stroke(FSW, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 4)
    path.convertConicsToQuads()
    path.simplify()
    xs = [P[n][0] * FR for a in segments(ch) for n in a]
    return path, min(xs), max(xs)


def write_font():
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.transformPen import TransformPen

    names = [".notdef", "space"] + [f"g_{c}" for c in ORDER]
    fb = FontBuilder(UPM, isTTF=False)
    fb.setupGlyphOrder(names)
    cmap = {32: "space"}
    for c in ORDER:
        cmap[ord(c)] = f"g_{c}"
        if c.isalpha():
            cmap[ord(c.lower())] = f"g_{c}"
    fb.setupCharacterMap(cmap)

    charstrings, metrics = {}, {}
    p = T2CharStringPen(500, None); p.moveTo((50, 0)); p.lineTo((450, 0)); p.lineTo((450, 700)); p.lineTo((50, 700)); p.closePath()
    charstrings[".notdef"], metrics[".notdef"] = p.getCharString(), (500, 50)
    p = T2CharStringPen(360, None)
    charstrings["space"], metrics["space"] = p.getCharString(), (360, 0)
    for c in ORDER:
        path, x0, x1 = glyph_outline(c)
        shift = SB + FSW / 2 - x0
        adv = round(x1 - x0 + FSW + 2 * SB)
        pen = T2CharStringPen(adv, None)
        path.draw(TransformPen(pen, (1, 0, 0, 1, shift, 0)))
        charstrings[f"g_{c}"] = pen.getCharString()
        metrics[f"g_{c}"] = (adv, round(SB))
    fb.setupCFF("HexGrid-Regular", {"FullName": "HexGrid Regular"}, charstrings, {})
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "HexGrid", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200,
                sCapHeight=2 * FR, sxHeight=2 * FR)
    fb.setupPost()
    fb.save(os.path.join(HERE, "HexGrid-Regular.otf"))


if __name__ == "__main__":
    write_svgs()
    write_font()
    print("ok")
