"""Render the REDLINE tempo-analysis video (1280x720, 30 fps) from timeline.json.

usage: python3 render.py <fonts_dir> <audio.mp3> <out.mp4> [--frames a:b] [--png t1,t2,...]
"""
import json, sys, math, subprocess, numpy as np, skia
from scipy.interpolate import PchipInterpolator

FONTS, AUDIO, OUT = sys.argv[1:4]
args = sys.argv[4:]
W, H, FPS = 1280, 720, 30
TL = json.load(open("timeline.json"))
bars = TL["bars"]
V0, V1 = TL["video_start"], TL["video_end"]

# ---------------------------------------------------------------- fonts / paints
def tf(name):
    return skia.Typeface.MakeFromFile(f"{FONTS}/{name}.ttf")
JP = {w: tf(f"noto{w}") for w in (400, 500, 700)}
LAT = {w: tf(f"barlow{w}") for w in (500, 600, 700)}
_fc = {}
def font(face, size):
    k = (id(face), size)
    if k not in _fc:
        f = skia.Font(face, size); f.setEdging(skia.Font.Edging.kSubpixelAntiAlias); f.setSubpixel(True)
        _fc[k] = f
    return _fc[k]

def col(hexs, a=1.0):
    hexs = hexs.lstrip("#"); r, g, b = (int(hexs[i:i + 2], 16) for i in (0, 2, 4))
    return skia.Color4f(r / 255, g / 255, b / 255, a)

RED, BLUE, WHITE, GRAY, DIM = "#ff2e4d", "#3ea2ff", "#f2f2f4", "#9a9aa3", "#5c5c66"

def paint(c, a=1.0, stroke=None, aa=True):
    p = skia.Paint(Color4f=col(c, a), AntiAlias=aa)
    if stroke is not None:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke)
    return p

def text(cv, s, x, y, face, size, c, a=1.0, align="l"):
    f = font(face, size)
    w = f.measureText(s)
    if align == "r": x -= w
    elif align == "c": x -= w / 2
    cv.drawString(s, x, y, f, paint(c, a))
    return w

def mixed(cv, parts, x, y, a=1.0, align="l"):
    """parts: list of (string, face, size, color). Returns width."""
    w = sum(font(fc, sz).measureText(s) for s, fc, sz, _ in parts)
    if align == "r": x -= w
    elif align == "c": x -= w / 2
    for s, fc, sz, c in parts:
        x += text(cv, s, x, y, fc, sz, c, a)
    return w

# ---------------------------------------------------------------- data
tc = np.array([(b["t0"] + b["t1"]) / 2 for b in bars])
t0s = np.array([b["t0"] for b in bars]); t1s = np.array([b["t1"] for b in bars])
status = [b["status"] for b in bars]
devs = np.array([b["dev_s"] if b["dev_s"] is not None else np.nan for b in bars], float)
measured = np.array([s in ("ok", "brass") for s in status])
# per-beat data: the curve follows every beat (solid where measured, dotted elsewhere)
BT = TL["beats"]
bt_t = np.array([x["t"] for x in BT]); bt_bar = np.array([x["bar"] for x in BT]); bt_n = np.array([x["beat"] for x in BT])
bt_hit = np.array([x["hit"] for x in BT]); bt_seam = np.array([x["seam"] for x in BT])
bt_dev = np.array([np.nan if x["dev_s"] is None else x["dev_s"] for x in BT], float)
_m = np.array([x["status"] in ("ok", "brass") for x in BT]) & ~np.isnan(bt_dev)
_tt, _ii = np.unique(bt_t[_m], return_index=True)
_pchip = PchipInterpolator(_tt, bt_dev[_m][_ii], extrapolate=False)
_t_first, _t_last = _tt[0], _tt[-1]
def beat_at(t):
    j = np.searchsorted(bt_t, t, side="right") - 1
    return int(j) if j >= 0 else None
def dev_fn(t):
    t = np.clip(t, _t_first, _t_last)
    return _pchip(t)
ACT0, ACT_END = t0s[0], t1s[-1]

def bar_at(t):
    i = np.searchsorted(t0s, t, side="right") - 1
    return int(i) if 0 <= i < len(bars) and t < t1s[i] else None

env = np.array(TL["env"]); ER = TL["env_rate"]
_k = np.hanning(9); _k /= _k.sum()
ENV_S = np.convolve(np.maximum.reduce([np.roll(env, i) for i in range(-2, 3)]), _k, mode="same")
HITS = np.array(TL.get("hits", []))
def env_at(t):
    i = np.clip((np.asarray(t) * ER).astype(int), 0, len(env) - 1)
    return env[i]

acts = TL["acts"]; callouts = TL["callouts"]

def fmt_mmss(t):
    t = max(0, t); return f"{int(t // 60)}:{int(t % 60):02d}"

def smoothstep(a, b, x):
    x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)

# ---------------------------------------------------------------- layout constants
PH_X = 787             # playhead x
PXS = 96.0             # pixels per second in the scrolling graph
GX0, GX1 = 88, 1240    # graph horizontal extent
BASE = 353             # baseline y (score tempo)
PPC = 18.5             # px per percent
GY0, GY1 = 200, 505    # graph vertical extent
DMAX = 7.5
WAVE_Y, WAVE_H = 545, 26
OV_X0, OV_X1, OV_Y0, OV_Y1 = 88, 1232, 622, 656

def xt(t, now):
    return PH_X + (t - now) * PXS

def yd(d):
    return BASE - np.clip(d, -DMAX, DMAX) * PPC

# ---------------------------------------------------------------- static layers
def overview_layer():
    surf = skia.Surface(W, H); cv = surf.getCanvas(); cv.clear(skia.Color4f(0, 0, 0, 0))
    span = (V0, V1)
    def ox(t): return OV_X0 + (t - span[0]) / (span[1] - span[0]) * (OV_X1 - OV_X0)
    cv.drawRect(skia.Rect(OV_X0 - 14, OV_Y0 - 6, OV_X1 + 10, OV_Y1 + 6), paint("#16161b", 0.9))
    mid = (OV_Y0 + OV_Y1) / 2
    for x in np.arange(OV_X0, OV_X1, 3.0):
        t = span[0] + (x - OV_X0) / (OV_X1 - OV_X0) * (span[1] - span[0])
        lo = env_at(np.linspace(t, t + 3 / (OV_X1 - OV_X0) * (span[1] - span[0]), 6)).mean()
        h = max(1.5, min(1, lo) * (OV_Y1 - OV_Y0) / 2)
        i = bar_at(t)
        if i is None:
            c, a = "#3a3a44", 0.8
        else:
            js = [j for j in range(max(0, i - 2), min(len(bars), i + 3)) if status[j] in ("ok", "brass") and bars[j]["act"] == bars[i]["act"]]
            d = float(np.mean([devs[j] for j in js])) if js and status[i] in ("ok", "brass") else np.nan
            if np.isnan(d) or abs(d) < 1.5: c, a = "#4a4a55", 0.9
            else:
                c = RED if d > 0 else BLUE; a = 0.45 + 0.55 * min(1, (abs(d) - 1.5) / 3.0)
        cv.drawRect(skia.Rect(x, mid - h, x + 2.2, mid + h), paint(c, a))
    for c in callouts:
        cv.drawRect(skia.Rect(ox(c["t0"]), OV_Y1 + 4, ox(c["t1"]), OV_Y1 + 6.5), paint(RED if c["sign"] > 0 else BLUE, 0.95))
    for a in acts:
        x = ox(a["t0"])
        cv.drawLine(x, OV_Y0 - 14, x, OV_Y1 + 2, paint("#8a8a94", 0.7, 1))
        text(cv, f"ACT {a['act']}", x - 1, OV_Y0 - 9, LAT[600], 10.5, "#b8b8c0")
    text(cv, "曲全体（色が濃いほど大きくずれている・下線は要注意の区間）", OV_X1, OV_Y1 + 22, JP[400], 9.5, "#6e6e78", align="r")
    return surf.makeImageSnapshot(), ox

OVERVIEW, OVX = overview_layer()

def background_layer():
    surf = skia.Surface(W, H); cv = surf.getCanvas()
    cv.clear(col("#0c0c10"))
    return surf.makeImageSnapshot()
BG = background_layer()

HATCH = None
def hatch_shader():
    s = skia.Surface(12, 12); c = s.getCanvas(); c.clear(skia.Color4f(0, 0, 0, 0))
    c.drawLine(-2, 14, 14, -2, paint("#ffffff", 0.07, 1.2))
    return s.makeImageSnapshot().makeShader(skia.TileMode.kRepeat, skia.TileMode.kRepeat)
HATCH = hatch_shader()

# ---------------------------------------------------------------- frame
def draw_frame(cv, now, vt):
    cv.drawImage(BG, 0, 0)
    i = bar_at(now)
    b = bars[i] if i is not None else None
    st = status[i] if i is not None else None
    d_now = float(dev_fn(now)) if b is not None else 0.0
    # ambient glow following the sign of the deviation
    if b is not None and st in ("ok", "brass") and abs(d_now) > 0.8:
        g = min(1, abs(d_now) / 5) * 0.22
        shader = skia.GradientShader.MakeRadial((PH_X, 300), 620, [col(RED if d_now > 0 else BLUE, g), col("#000000", 0)])
        p = skia.Paint(Shader=shader); cv.drawRect(skia.Rect(0, 0, W, H), p)

    main_a = smoothstep(3.7, 4.6, vt)          # title card -> main
    if main_a > 0:
        cv.saveLayerAlpha(None, int(255 * main_a))
        draw_graph(cv, now)
        draw_wave(cv, now)
        cv.drawImage(OVERVIEW, 0, 0)
        x = OVX(now)
        cv.drawLine(x, OV_Y0 - 8, x, OV_Y1 + 4, paint(WHITE, 0.95, 1.4))
        path = skia.Path(); path.moveTo(x - 4, OV_Y0 - 14); path.lineTo(x + 4, OV_Y0 - 14); path.lineTo(x, OV_Y0 - 8); path.close()
        cv.drawPath(path, paint(WHITE))
        draw_hud(cv, now, b, st, d_now)
        draw_act_title(cv, now)
        cv.restore()
    if vt < 4.6:
        draw_title(cv, 1 - smoothstep(3.2, 4.1, vt), vt)

def draw_graph(cv, now):
    tl = now - (PH_X - GX0) / PXS; tr = now + (GX1 - PH_X) / PXS
    cv.save(); cv.clipRect(skia.Rect(GX0 - 20, 150, GX1 + 4, 512))
    # unmeasurable bars: hatched columns
    for j in range(len(bars)):
        if t1s[j] < tl or t0s[j] > tr: continue
        if status[j] in ("none", "unstable"):
            r = skia.Rect(xt(t0s[j], now), GY0, xt(t1s[j], now), GY1)
            cv.drawRect(r, paint("#ffffff", 0.025)); cv.drawRect(r, skia.Paint(Shader=HATCH))
    # grid
    for p in (-6, -4, -2, 2, 4, 6):
        y = BASE - p * PPC
        cv.drawLine(GX0, y, GX1, y, paint("#ffffff", 0.035, 1))
        text(cv, f"{'+' if p > 0 else '−'}{abs(p)}%", 64, y + 4, LAT[500], 10.5, "#6c6c76", align="r")
    # before Act 1 / after the end: nothing measured
    # curve samples
    ts = np.arange(max(tl, ACT0), min(tr, ACT_END), 1 / PXS * 3)
    if len(ts) > 1:
        dv = dev_fn(ts); xs = xt(ts, now); ys = yd(dv)
        idx = np.searchsorted(t0s, ts, side="right") - 1
        stt = np.array([status[k] for k in idx])
        fut = ts > now
        for seg_kind in ("ok", "brass", "none"):
            mask = (stt == seg_kind) if seg_kind != "none" else np.isin(stt, ["none", "unstable"])
            # split into runs
            runs = np.split(np.arange(len(ts)), np.where(np.diff(mask.astype(int)) != 0)[0] + 1)
            for r in runs:
                if not mask[r[0]] or len(r) < 2: continue
                r = np.r_[max(0, r[0] - 1), r]
                draw_run(cv, xs[r], ys[r], fut[r], seg_kind)
    # baseline with bar ticks
    cv.drawLine(GX0, BASE, GX1, BASE, paint(WHITE, 0.75, 1.3))
    text(cv, "楽譜のテンポ", 180, BASE - 10, JP[500], 10.5, "#c9c9d0")
    for j in range(len(bars)):
        x = xt(t0s[j], now)
        if x < GX0 - 2 or x > GX1 + 2: continue
        cv.drawLine(x, BASE - 6, x, BASE + 6, paint(WHITE, 0.8, 1.3))
        lab = str(bars[j]["bar"]) + (f"={bars[j]['also'][1]}" if bars[j].get("also") else "")
        text(cv, lab, x, GY1 - 6, LAT[500], 10, "#e0b050" if bars[j].get("also") else "#5a5a64", align="c")
        if bars[j]["letter"]:
            lt = bars[j]["letter"]
            f = font(LAT[600], 12); w = max(22, f.measureText(lt) + 10)
            r = skia.Rect(x - w / 2, 170, x + w / 2, 192)
            cv.drawRect(r, paint("#101014", 0.9)); cv.drawRect(r, paint("#8a8a94", 0.9, 1))
            text(cv, lt, x, 186, LAT[600], 12, "#d8d8de", align="c")
            cv.drawLine(x, 192, x, GY1, paint("#ffffff", 0.06, 1))
        if j == 0 or bars[j - 1]["act"] != bars[j]["act"]:   # act boundary
            cv.drawLine(x, 160, x, GY1, paint("#ffffff", 0.25, 1))
            text(cv, f"ACT {bars[j]['act']}", x + 6, 168, LAT[600], 11, "#a8a8b2")
    # every beat: tick on the baseline; filled dot where a battery hit lands on it
    m = (bt_t > tl) & (bt_t < tr)
    for t, n, h, sm in zip(bt_t[m], bt_n[m], bt_hit[m], bt_seam[m]):
        x = xt(t, now)
        if n != 1:
            cv.drawLine(x, BASE - 2.5, x, BASE + 2.5, paint(WHITE, 0.35, 1))
        cv.drawCircle(x, 486, 2.2 if h else 1.4, paint(WHITE if h else "#5a5a64", (0.8 if t <= now else 0.45) if h else 0.6))
        if sm:
            cv.drawLine(x - 3, 480, x + 3, 492, paint("#e0b050", 0.8, 1.2))
    cv.drawRect(skia.Rect(GX0, 480, GX0 + 84, 492), paint("#0e0e12", 0.92))
    text(cv, "拍（●＝打音あり）", GX0 + 2, 489, JP[400], 9, "#6e6e78")
    # detected battery hits
    if len(HITS):
        m = (HITS[:, 0] > tl) & (HITS[:, 0] < tr)
        for t, v in HITS[m]:
            x = xt(t, now); past = t <= now
            cv.drawLine(x, 469, x, 477, paint(WHITE if past else "#8a8a94", 0.55 if past else 0.3, 1.2))
        cv.drawRect(skia.Rect(GX0, 454, GX0 + 74, 466), paint("#0e0e12", 0.92))
        text(cv, "バッテリーの打音", GX0 + 2, 463, JP[400], 9, "#5e5e68")
    # direction labels
    text(cv, "▲ 走ってる（速い）", 1226, 212, JP[500], 11.5, RED, align="r")
    text(cv, "▼ 重い（遅い）", 1226, 448, JP[500], 11.5, BLUE, align="r")
    # playhead
    cv.drawLine(PH_X, 163, PH_X, 508, paint(WHITE, 0.85, 1.2))
    i = bar_at(now)
    if i is not None and now >= ACT0:
        y = float(yd(dev_fn(now)))
        meas = status[i] in ("ok", "brass")
        cc = (RED if dev_fn(now) > 0.8 else BLUE if dev_fn(now) < -0.8 else WHITE) if meas else WHITE
        if not meas: y = BASE - (0 if np.isnan(devs[i]) else float(np.clip(dev_fn(now), -DMAX, DMAX)) * PPC)
        glow = paint(cc, 0.35); glow.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 6))
        cv.drawCircle(PH_X, y, 9, glow)
        cv.drawCircle(PH_X, y, 7.5, paint(cc, 0.95, 1.6))
        cv.drawCircle(PH_X, y, 3, paint(cc))
    cv.restore()

def draw_run(cv, xs, ys, fut, kind):
    path = skia.Path(); path.moveTo(xs[0], ys[0])
    for x, y in zip(xs[1:], ys[1:]): path.lineTo(x, y)
    fill = skia.Path(path); fill.lineTo(xs[-1], BASE); fill.lineTo(xs[0], BASE); fill.close()
    fa = {"ok": 1.0, "brass": 0.55, "none": 0.0}[kind]
    for sign, c in ((1, RED), (-1, BLUE)):
        cv.save()
        cv.clipRect(skia.Rect(0, 0, W, BASE) if sign > 0 else skia.Rect(0, BASE, W, H))
        if fa > 0:
            y_far = BASE - sign * DMAX * PPC
            sh = skia.GradientShader.MakeLinear([(0, y_far), (0, BASE)], [col(c, 0.42 * fa), col(c, 0.05 * fa)])
            cv.drawPath(fill, skia.Paint(Shader=sh, AntiAlias=True))
        # stroke: past bright, future dim
        for is_f, a in ((False, 1.0), (True, 0.45)):
            m = fut == is_f
            if m.sum() < 2: continue
            sub = skia.Path(); k = np.where(m)[0]
            sub.moveTo(xs[k[0]], ys[k[0]])
            for kk in k[1:]: sub.lineTo(xs[kk], ys[kk])
            if kind == "ok":
                g = paint(c, 0.35 * a, 5); g.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 4))
                cv.drawPath(sub, g)
                cv.drawPath(sub, paint(c, 0.95 * a, 2.2))
            else:
                p = paint(c if kind == "brass" else "#c8c8d0", (0.8 if kind == "brass" else 0.55) * a, 1.6)
                p.setPathEffect(skia.DashPathEffect.Make([6, 5] if kind == "brass" else [2, 5], 0))
                cv.drawPath(sub, p)
        cv.restore()

def draw_wave(cv, now):
    tl = now - (PH_X - 73) / PXS
    text(cv, "録音の音量", 80, WAVE_Y - 28, JP[400], 9.5, "#5e5e68")
    xs = np.arange(73, 1241, 1.5)
    ts = now + (xs - PH_X) / PXS
    a = ENV_S[np.clip((np.maximum(ts, 0) * ER).astype(int), 0, len(ENV_S) - 1)] * (ts >= V0)
    hs = np.maximum(0.6, np.minimum(1.15, a) * WAVE_H)
    for past, c, al in ((True, "#a8a8b0", 0.8), (False, "#5a5a64", 0.85)):
        m = (ts <= now) if past else (ts >= now)
        if m.sum() < 2: continue
        k = np.where(m)[0]
        p = skia.Path(); p.moveTo(xs[k[0]], WAVE_Y - hs[k[0]])
        for j in k[1:]: p.lineTo(xs[j], WAVE_Y - hs[j])
        for j in k[::-1]: p.lineTo(xs[j], WAVE_Y + hs[j])
        p.close(); cv.drawPath(p, paint(c, al))

def letter_of(i):
    b = bars[i]; prev = [x for x in bars[: i + 1] if x["act"] == b["act"] and x["letter"]]
    return prev[-1]["letter"] if prev else None

def draw_hud(cv, now, b, st, d_now):
    # top-left
    mixed(cv, [("REDLINE", LAT[600], 12.5, "#b8b8c0"), ("    録音 ", JP[400], 12, "#7a7a84"), (fmt_mmss(now), LAT[500], 12.5, "#7a7a84")], 73, 49)
    if b is None:
        text(cv, "開演前", 73, 89, JP[700], 22, WHITE)
        return
    mixed(cv, [(f"ACT {b['act']}", LAT[700], 27, WHITE), ("   " + b["title"], LAT[500], 15.5, "#a6a6ae")], 73, 89)
    x = 73
    lt = letter_of(bars.index(b))
    if lt:
        f = font(LAT[700], 20 if len(lt) == 1 else 15); w = max(38, f.measureText(lt) + 16)
        cv.drawRect(skia.Rect(x, 112, x + w, 150), paint(WHITE, 0.95, 1.6))
        text(cv, lt, x + w / 2, 138 if len(lt) == 1 else 136, LAT[700], 20 if len(lt) == 1 else 15, WHITE, align="c")
        x += w + 12
    jb = beat_at(now)
    bn = int(bt_n[jb]) if jb is not None and bt_bar[jb] == bars.index(b) else 1
    mixed(cv, [(str(b["bar"]), LAT[700], 27, WHITE), (" 小節目 ", JP[500], 13.5, "#b6b6be"),
               (str(bn), LAT[700], 20, WHITE), (" 拍目", JP[500], 13.5, "#b6b6be"),
               ("    " + b["meter"], LAT[500], 14, "#b6b6be"), ("    ♩", JP[500], 14, "#b6b6be"),
               (f"={b['score_bpm']}", LAT[500], 14, "#b6b6be")], x, 140)
    if b.get("also"):
        mixed(cv, [("＝ ", JP[500], 13, "#e0b050"), (f"ACT {b['also'][0]}", LAT[700], 15, "#e0b050"),
                   (f"  {b['also'][1]}", LAT[700], 15, "#e0b050"), (" 小節目（譜面）と同じ小節", JP[500], 13, "#e0b050")], 73, 166)
    # top-right tempo
    text(cv, "本番のテンポ", 1233, 49, JP[500], 13, "#c4c4cc", align="r")
    if st in ("ok", "brass"):
        bpm = b["score_bpm"] * (1 + d_now / 100)
        c = RED if d_now > 0.8 else BLUE if d_now < -0.8 else WHITE
        w = text(cv, f"{bpm:.1f}", 1233, 106, LAT[700], 54, c, align="r")
        text(cv, "♩", 1233 - w - 8, 104, JP[500], 40, c, align="r")
        word = "走ってる" if d_now > 0.8 else "重い" if d_now < -0.8 else "ほぼ楽譜どおり"
        sg = "+" if d_now >= 0 else "−"
        mixed(cv, [(f"{sg}{abs(d_now):.1f}%", LAT[600], 15, c), ("   " + word, JP[700], 14, c)], 1233, 134, align="r")
        if st == "brass":
            text(cv, "※バッテリーが休みのためブラスの音から推定", 1233, 172, JP[400], 10.5, "#8e8e98", align="r")
        elif b.get("seam"):
            text(cv, "※このあたりで拍数が楽譜と合わない（小節番号は目安）", 1233, 172, JP[400], 10.5, "#e0b050", align="r")
    else:
        cv.drawRect(skia.Rect(1146, 86, 1176, 90), paint("#bdbdc5", 0.9))
        cv.drawRect(skia.Rect(1198, 86, 1230, 90), paint("#bdbdc5", 0.9))
        text(cv, "ここは照合が不安定で測れない", 1233, 130, JP[500], 15, "#c8c8d0", align="r")
    k = bars.index(b)
    nxt = bars[k + 1]["ahead"] if k + 1 < len(bars) and bars[k + 1]["act"] == b["act"] else b["ahead"]
    ah = b["ahead"] + (nxt - b["ahead"]) * (now - b["t0"]) / max(1e-3, b["t1"] - b["t0"])
    word = "先に進んでいる" if ah >= 0 else "遅れている"
    mixed(cv, [("お手本より ", JP[400], 11.5, "#8e8e98"), (f"{abs(ah):.2f}", LAT[500], 12.5, "#8e8e98"), (f"秒 {word}", JP[400], 11.5, "#8e8e98")], 1233, 156, align="r")
    # callout
    for c in callouts:
        a = smoothstep(c["t0"] - 0.6, c["t0"] + 0.2, now) * (1 - smoothstep(c["t1"] - 0.2, c["t1"] + 0.6, now))
        if a <= 0: continue
        cc = RED if c["sign"] > 0 else BLUE
        cv.drawRect(skia.Rect(500, 42, 503, 115), paint(cc, a))
        text(cv, c["kind"], 518, 60, JP[700], 10.5, cc, a)
        text(cv, c["head"], 518, 84, JP[700], 17, WHITE, a)
        text(cv, c["desc"], 518, 106, JP[400], 12.5, "#d6d6dc", a)

def draw_act_title(cv, now):
    for a in acts:
        k = smoothstep(a["t0"] - 0.6, a["t0"] + 0.1, now) * (1 - smoothstep(a["t0"] + 2.6, a["t0"] + 3.6, now))
        if k <= 0: continue
        cv.drawRect(skia.Rect(GX0, 300, GX1, 420), paint("#0c0c10", 0.55 * k))
        text(cv, f"ACT {a['act']}", PH_X - 160, 372, LAT[700], 38, WHITE, k, align="c")
        cv.drawRect(skia.Rect(PH_X - 180, 382, PH_X - 140, 384), paint(RED, k))
        text(cv, a["title"], PH_X - 160, 410, LAT[500], 15, "#b4b4bc", k, align="c")

def draw_title(cv, a, vt):
    if a <= 0: return
    cv.saveLayerAlpha(None, int(255 * a))
    cv.drawRect(skia.Rect(0, 0, W, H), paint("#0c0c10", 0.92))
    text(cv, "REDLINE", 52, 152, LAT[700], 64, WHITE)
    cv.drawRect(skia.Rect(52, 166, 52 + 535 * smoothstep(0.2, 1.4, vt), 168), paint(RED))
    mixed(cv, [("テンポ解析　", JP[500], 17, "#c8c8d0"), ("本番録音", JP[500], 17, "#c8c8d0"), ("  ×  ", LAT[500], 17, "#8e8e98"), ("楽譜", JP[500], 17, "#c8c8d0")], 54, 205)
    text(cv, "線が上 ＝ 走ってる（楽譜より速い）", 54, 245, JP[700], 12.5, RED)
    text(cv, "線が下 ＝ 重い（楽譜より遅い）", 54, 268, JP[700], 12.5, BLUE)
    text(cv, "斜線と点線 ＝ 測れない区間（点線は前後からの推定）", 54, 291, JP[500], 12.5, "#c8c8d0")
    text(cv, "破線 ＝ バッテリーが休みでブラスの音から推定した区間", 54, 314, JP[500], 12.5, "#c8c8d0")
    text(cv, "楽譜：OHORI 2026『REDLINE』Act1〜3 ／ バッテリーの打音を拾って1小節ごとに楽譜と照合", 54, 352, JP[400], 10.5, "#7c7c86")
    cv.restore()

# ---------------------------------------------------------------- main
def render_png(times):
    for t in times:
        s = skia.Surface(W, H); draw_frame(s.getCanvas(), V0 + t, t)
        s.makeImageSnapshot().save(f"frame_{t:07.2f}.png", skia.kPNG)
        print("wrote", f"frame_{t:07.2f}.png")

if "--png" in args:
    render_png([float(x) for x in args[args.index("--png") + 1].split(",")]); sys.exit()

n = int((V1 - V0) * FPS)
a, b = 0, n
if "--frames" in args:
    a, b = (int(x) for x in args[args.index("--frames") + 1].split(":"))
dur = (b - a) / FPS
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-ss", f"{V0 + a / FPS:.3f}", "-t", f"{dur:.3f}", "-i", AUDIO,
                       "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                       "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
surf = skia.Surface(W, H)
info = skia.ImageInfo.Make(W, H, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType)
buf = np.empty((H, W, 4), np.uint8)
for k in range(a, b):
    vt = k / FPS
    draw_frame(surf.getCanvas(), V0 + vt, vt)
    surf.readPixels(info, buf, W * 4)
    ff.stdin.write(buf.tobytes())
    if k % 300 == 0: print(f"frame {k}/{b}", flush=True)
ff.stdin.close(); ff.wait()
print("done", OUT)
