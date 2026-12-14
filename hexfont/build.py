"""HexGrid — a font drawn on a pointy-top hexagon.

Every letter and digit is a subset of the 12 segments of one hexagon
(6 edges + 6 spokes to the centre). Punctuation also uses a few extra points.

    python3 build.py

writes:
    svg/          one stroke SVG per glyph (editable line paths)
    svg-outline/  the same glyphs as filled outlines (for logos, cutting, etc.)
    fonts/        HexGrid Light / Regular / Bold as .ttf and .woff2
    specimen.svg  all glyphs on their guide hexagons
    preview.html  type text, adjust weight/spacing, download as SVG
"""
import json, math, os, shutil
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
S3 = math.sqrt(3) / 2

# ---------------------------------------------------------------- geometry
# unit coordinates, y down, hexagon radius 1, centre at (0, 0)
P = {
    "T": (0, -1), "UR": (S3, -.5), "LR": (S3, .5), "B": (0, 1),
    "LL": (-S3, .5), "UL": (-S3, -.5), "C": (0, 0),
    # extra points, used only by punctuation
    "t": (0, -.5), "b": (0, .5),                      # halfway up / down the centre line
    "cm": (-S3 / 2, 1.25),                             # comma tail (parallel to UR-C)
    "hl": (-S3 / 2, 0), "hr": (S3 / 2, 0),            # hyphen / plus bar
    "q1": (-.22, -1), "q2": (-.22, -.6), "q3": (.22, -1), "q4": (.22, -.6),  # quotes
}

# "A-B-C" draws a chain of segments, "@X" a dot at point X.
O_ = "T-UR-LR-B-LL-UL-T"
GLYPHS = {
    "A": "LL-UL-T-UR-LR UL-C-UR",
    "B": "T-B T-UR-C-LR-B",
    "C": "UR-T-UL-LL-B-LR",
    "D": "T-B T-UR-LR-B",
    "E": "T-UL-LL-B LL-C",
    "F": "T-B T-UR C-LR",
    "G": "UR-T-UL-LL-B-LR-C",
    "H": "UL-LL-B LL-C-UR-LR T-UR",
    "I": "T-B",
    "J": "UR-LR-B-LL",
    "K": "T-B UR-C-LR",
    "L": "T-B-LR",
    "M": "LL-UL-C-UR-LR",
    "N": "LL-UL-C-LR-UR",
    "O": O_,
    "P": "T-B T-UR-C",
    "Q": O_ + " C-LR",
    "R": "LL-UL-T-UR-C-UL C-LR",
    "S": "UR-T-UL-C-LR-B-LL",
    "T": "UL-T-UR T-B",
    "U": "UL-LL-B-LR-UR",
    "V": "UL-LL-B-T",
    "W": "UL-LL-B-LR-UR T-B",
    "X": "UL-C-LR LL-C-UR",
    "Y": "UL-C-UR C-B",
    "Z": "T-UR-C-LL-B",
    "1": "UL-T-B",
    "2": "UL-T-UR-C-LL-B",
    "3": "T-UR-C UR-LR-B",
    "4": "UL-LL-C-UR T-B",
    "5": "T-UL-LL-C-LR-B",
    "6": "UR-T-UL-LL-B-LR-C-LL",
    "7": "LL-UL-T-UR-LR-B",
    "8": "C-UL-T-UR-C-LL-B-LR-C",
    "9": "C-UL-T-UR-C UR-LR-B-LL",
    "0": O_ + " UL-C-LR",
    ".": "@B",
    ",": "B-cm",
    ":": "@C @B",
    ";": "@C B-cm",
    "!": "T-b @B",
    "?": "UL-T-UR-C-b @B",
    "'": "T-t",
    '"': "q1-q2 q3-q4",
    "-": "hl-hr",
    "+": "hl-hr t-b",
    "/": "B-UR",
    "(": "T-UL-LL-B",
    ")": "T-UR-LR-B",
}
ORDER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890.,:;!?'\"-+/()"
FILE_NAMES = {".": "period", ",": "comma", ":": "colon", ";": "semicolon", "!": "exclam",
              "?": "question", "'": "quotesingle", '"': "quotedbl", "-": "hyphen",
              "+": "plus", "/": "slash", "(": "parenleft", ")": "parenright"}
fname = lambda ch: FILE_NAMES.get(ch, ch)
DOT = 1e-3   # a dot is a near-zero-length stroke, so round caps make it a disc


def polylines(ch):
    """Glyph -> list of point-name chains, each drawn as one continuous stroke."""
    out = []
    for tok in GLYPHS[ch].split():
        out.append([tok[1:], tok[1:] + "."] if tok.startswith("@") else tok.split("-"))
    return out


def pt(name):
    if name.endswith("."):           # dot partner
        x, y = P[name[:-1]]
        return x, y + DOT
    return P[name]


def segments(ch):
    s = set()
    for line in polylines(ch):
        for a, b in zip(line, line[1:]):
            s.add(frozenset((a, b)))
    return s


def x_extent(ch):
    xs = [pt(n)[0] for line in polylines(ch) for n in line]
    return min(xs), max(xs)


def check():
    names = set(P)
    for ch in ORDER:
        for line in polylines(ch):
            for n in line:
                assert n.rstrip(".") in names, (ch, n)
    sigs = defaultdict(list)
    for ch in ORDER:
        sigs[frozenset(segments(ch))].append(ch)
    dup = [v for v in sigs.values() if len(v) > 1]
    assert not dup, f"identical glyphs: {dup}"


# ---------------------------------------------------------------- outlines (pathops)
def outline(ch, radius, width, flip_y, clockwise):
    """Filled outline of the stroked glyph, overlaps removed."""
    import pathops
    path = pathops.Path()
    pen = path.getPen()
    for line in polylines(ch):
        pts = [pt(n) for n in line]
        pts = [(x * radius, ((1 - y) if flip_y else y) * radius) for x, y in pts]
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.endPath()
    path.stroke(width, pathops.LineCap.ROUND_CAP, pathops.LineJoin.ROUND_JOIN, 4)
    path.convertConicsToQuads()
    path.simplify(clockwise=clockwise)
    return path


# ---------------------------------------------------------------- SVG
R, SW, PAD = 100, 16, 20
CELL_W, CELL_H = 2 * S3 * R + 2 * PAD, 2 * R + 2 * PAD


def svg_d(ch, ox=0.0, oy=0.0):
    return " ".join("M" + " L".join(f"{ox + pt(n)[0] * R:.2f} {oy + pt(n)[1] * R:.2f}" for n in line)
                    for line in polylines(ch))


STROKE = (f'fill="none" stroke="#111" stroke-width="{SW}" '
          'stroke-linecap="round" stroke-linejoin="round"')


def hex_guide(x, y):
    ring = "M" + " L".join(f"{x + P[n][0] * R:.2f} {y + P[n][1] * R:.2f}"
                           for n in ["T", "UR", "LR", "B", "LL", "UL"]) + " Z"
    spokes = " ".join(f"M{x:.2f} {y:.2f} L{x + P[n][0] * R:.2f} {y + P[n][1] * R:.2f}"
                      for n in ["T", "UR", "LR", "B", "LL", "UL"])
    return f'<path d="{ring} {spokes}" fill="none" stroke="#d9dde3" stroke-width="2"/>'


def write_svgs():
    from fontTools.pens.svgPathPen import SVGPathPen
    for sub in ("svg", "svg-outline"):
        shutil.rmtree(os.path.join(HERE, sub), ignore_errors=True)
        os.makedirs(os.path.join(HERE, sub))
    cx, cy = CELL_W / 2, CELL_H / 2
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CELL_W:.2f} {CELL_H:.2f}" '
            f'width="{CELL_W:.0f}" height="{CELL_H:.0f}">\n')
    for ch in ORDER:
        with open(os.path.join(HERE, "svg", f"{fname(ch)}.svg"), "w") as f:
            f.write(head + f'  <path d="{svg_d(ch, cx, cy)}" {STROKE}/>\n</svg>\n')
        pen = SVGPathPen(None, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        path = outline(ch, R, SW, flip_y=False, clockwise=True)
        path.transform(1, 0, 0, 1, cx, cy)
        path.draw(pen)
        with open(os.path.join(HERE, "svg-outline", f"{fname(ch)}.svg"), "w") as f:
            f.write(head + f'  <path d="{pen.getCommands()}" fill="#111"/>\n</svg>\n')

    rows = ["ABCDEFGHIJ", "KLMNOPQRST", "UVWXYZ", "1234567890", ".,:;!?'\"-+/()"]
    gap, margin = 30, 50
    cw, chh = CELL_W + gap, CELL_H + gap
    W = 2 * margin + cw * max(map(len, rows)) - gap
    H = 2 * margin + chh * len(rows) - gap
    parts = []
    for r, row in enumerate(rows):
        for c, g in enumerate(row):
            x, y = margin + cw * c + CELL_W / 2, margin + chh * r + CELL_H / 2
            parts += ["  " + hex_guide(x, y), f'  <path d="{svg_d(g, x, y)}" {STROKE}/>']
    with open(os.path.join(HERE, "specimen.svg"), "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" '
                f'width="{W:.0f}" height="{H:.0f}">\n  <rect width="100%" height="100%" fill="#fff"/>\n'
                + "\n".join(parts) + "\n</svg>\n")


# ---------------------------------------------------------------- fonts
UPM, FR, SB = 1000, 340, 70           # units/em, hexagon radius (cap height = 2*FR), side bearing
WEIGHTS = [("Light", 300, 36), ("Regular", 400, 56), ("Bold", 700, 84)]
VERSION = "1.100"


def write_font(style, weight_class, width):
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.pens.transformPen import TransformPen

    gname = lambda c: "g_" + fname(c)
    order = [".notdef", "space"] + [gname(c) for c in ORDER]
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    cmap = {0x20: "space", 0xA0: "space"}
    for c in ORDER:
        cmap[ord(c)] = gname(c)
        if c.isalpha():
            cmap[ord(c.lower())] = gname(c)        # lower case falls back to the capitals
    cmap[0x2019] = gname("'")
    cmap[0x2010] = cmap[0x2212] = gname("-")
    fb.setupCharacterMap(cmap)

    glyphs, metrics = {}, {}
    pen = TTGlyphPen(None)
    for c in [(60, 0), (440, 0), (440, 680), (60, 680)]:
        (pen.moveTo if c == (60, 0) else pen.lineTo)(c)
    pen.closePath()
    glyphs[".notdef"], metrics[".notdef"] = pen.glyph(), (500, 60)
    glyphs["space"], metrics["space"] = TTGlyphPen(None).glyph(), (round(FR * 1.05), 0)
    for c in ORDER:
        x0, x1 = x_extent(c)
        x0, x1 = x0 * FR, x1 * FR
        shift = SB + width / 2 - x0
        pen = TTGlyphPen(None)
        outline(c, FR, width, flip_y=True, clockwise=True).draw(TransformPen(pen, (1, 0, 0, 1, shift, 0)))
        glyphs[gname(c)] = pen.glyph()
        metrics[gname(c)] = (round(x1 - x0 + width + 2 * SB), round(SB))
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    asc, desc = 2 * FR + 140, -(FR // 2 + 60)
    fb.setupHorizontalHeader(ascent=asc, descent=desc, lineGap=0)
    full = f"HexGrid {style}"
    fb.setupNameTable({"familyName": "HexGrid" if style in ("Regular", "Bold") else full,
                       "styleName": style if style in ("Regular", "Bold") else "Regular",
                       "typographicFamily": "HexGrid", "typographicSubfamily": style,
                       "uniqueFontIdentifier": f"HexGrid-{style};{VERSION}",
                       "fullName": full, "psName": f"HexGrid-{style}",
                       "version": f"Version {VERSION}"})
    fs = {"Regular": 0x40, "Bold": 0x20}.get(style, 0x40)
    fb.setupOS2(version=4, usWeightClass=weight_class, fsSelection=fs | 0x80, achVendID="NONE",
                sTypoAscender=asc, sTypoDescender=desc, sTypoLineGap=200,
                usWinAscent=asc, usWinDescent=-desc,
                sCapHeight=2 * FR, sxHeight=2 * FR)
    fb.setupPost()
    fb.font["head"].macStyle = 1 if style == "Bold" else 0
    fb.font["head"].fontRevision = float(VERSION)
    d = os.path.join(HERE, "fonts")
    os.makedirs(d, exist_ok=True)
    base = os.path.join(d, f"HexGrid-{style}")
    fb.save(base + ".ttf")
    fb.font.flavor = "woff2"
    fb.font.save(base + ".woff2")


# ---------------------------------------------------------------- preview page
def write_preview():
    data = [[ch, {"lines": [[[round(c, 4) for c in pt(n)] for n in line] for line in polylines(ch)],
                  "x": [round(v, 4) for v in x_extent(ch)]}] for ch in ORDER]   # list keeps ORDER
    with open(os.path.join(HERE, "preview_template.html")) as f:
        html = f.read()
    with open(os.path.join(HERE, "preview.html"), "w") as f:
        f.write(html.replace("/*GLYPHS*/[]", json.dumps(data, separators=(",", ":"))))


if __name__ == "__main__":
    check()
    write_svgs()
    for w in WEIGHTS:
        write_font(*w)
    write_preview()
    print(f"ok: {len(ORDER)} glyphs, {len(WEIGHTS)} weights")
