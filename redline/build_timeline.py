"""Build the per-bar tempo timeline for the REDLINE video.

Inputs (analysis dir): beats_bat.npy (battery-driven beats), hits3.npy (battery hits),
brasshits.npy, show22.f32 (mono 22.05 kHz audio).  Plus score_map.json and anchors.json.
Output: timeline.json used by render.py.
"""
import json, sys, numpy as np

ANA = sys.argv[1]
HERE = sys.argv[2]
score = json.load(open(f"{HERE}/score_map.json"))
anc = json.load(open(f"{HERE}/anchors.json"))

beats = np.load(f"{ANA}/beats_bat.npy")
hits_hi = np.load(f"{ANA}/hits3.npy", allow_pickle=True).item()["hi"][:, 0]
brass = np.load(f"{ANA}/brasshits.npy")

BEATS = {"4/4×2": 8, "4/4": 4, "2/4": 2, "3/4": 3, "5/4": 5, "6/4": 6, "2/2": 4}


def bar_list(act):
    a = score["acts"][act - 1]
    out = []
    cut = a.get("cut", [])
    if a.get("pickup"):                  # a lead-in bar before m1 (e.g. the BD's opening figure)
        pk = a["pickup"]
        out.append(dict(act=act, bar=0, meter=pk["meter"], beats=BEATS[pk["meter"]],
                        score_bpm=a["tempo"][0][1], letter=pk["label"], rest_all=False, title=a["title"]))
    for b in range(1, a["bars"] + 1):
        if any(lo <= b <= hi for lo, hi in cut):
            continue                     # not played in the performance
        meter = next(m for lo, hi, m in a["meter"] if lo <= b <= hi)
        tempo = [t for s, t in a["tempo"] if s <= b][-1]
        letter = next((k for k, v in a["letters"].items() if v == b), None)
        rest = any(lo <= b <= hi for lo, hi in a["rest_all"])
        out.append(dict(act=act, bar=b, meter=meter, beats=BEATS[meter], score_bpm=tempo,
                        letter=letter, rest_all=rest, title=a["title"]))
    return out


bars = [b for act in (1, 2, 3) for b in bar_list(act)]
for b in bars:                           # bars shared with the end of the previous act
    n = score["acts"][b["act"] - 1].get("same_as_next_act", {}).get(str(b["bar"]))
    if n:
        b["also"] = [b["act"] + 1, n]
key = {(b["act"], b["bar"]): i for i, b in enumerate(bars)}
# cumulative score beats at each bar start (global, across acts)
cum = np.concatenate([[0], np.cumsum([b["beats"] for b in bars])])

anchors = sorted([x[:3] for x in anc["anchors"]], key=lambda x: x[2])
warnings = []
mismatch = []   # (t0, t1, tracked - score) for anchor spans whose beat counts differ


def snap(t):
    j = np.argmin(abs(beats - t))
    return float(beats[j]) if abs(beats[j] - t) < 0.12 else t


# ---- every score beat gets a time: tracked beats are labelled forward from the
# earlier anchor and backward from the later one; where the counts differ, the
# leftover stretch in the middle (the "seam") is spread evenly and flagged.
NS = int(cum[-1])
beat_t = np.full(NS + 1, np.nan)
seam = np.zeros(NS + 1, bool)
anchors = [(a, b, snap(t)) for a, b, t in anchors]
for (a0, b0, t0), (a1, b1, t1) in zip(anchors[:-1], anchors[1:]):
    c0, c1 = int(cum[key[(a0, b0)]]), int(cum[key[(a1, b1)]])
    n = c1 - c0
    P = np.concatenate([[t0], beats[(beats > t0 + 0.08) & (beats < t1 - 0.08)], [t1]])
    m = len(P) - 1
    if m == n:
        beat_t[c0:c1 + 1] = P
        continue
    if abs(m - n) <= 2:     # a stray or missed detection: space the score beats over the tracked ones
        beat_t[c0:c1 + 1] = (np.linspace(t0, t1, n + 1) if n <= 8 else
                              np.interp(np.linspace(0, m, n + 1), np.arange(m + 1), P))
        continue
    mismatch.append((t0, t1, m - n, (a0, b0), (a1, b1)))
    warnings.append(f"{t0:.1f}-{t1:.1f}s: tracked {m} beats vs score {n}")
    k = min(m, n) // 2 - 2          # labelled straight from each end
    beat_t[c0:c0 + k + 1] = P[:k + 1]
    beat_t[c1 - k:c1 + 1] = P[m - k:]
    lo, hi = c0 + k, c1 - k          # seam: score beats lo..hi spread over P[k..m-k]
    beat_t[lo:hi + 1] = np.interp(np.linspace(k, m - k, hi - lo + 1), np.arange(m + 1), P)
    seam[lo:hi] = True
# after the last anchor: follow tracked beats
aL, bL, tL = anchors[-1]
cL = int(cum[key[(aL, bL)]])
B = beats[beats >= tL - 0.02]
for c in range(cL, NS + 1):
    k = c - cL
    beat_t[c] = B[k] if k < len(B) else beat_t[c - 1] + 60 / 182

start = beat_t[cum.astype(int)]

# ---- per-beat tempo from the *real* beat intervals (not the labels)
hits_all = np.sort(hits_hi)
beat_rows = []
for i, b in enumerate(bars):
    for k in range(b["beats"]):
        beat_rows.append((i, k + 1, int(cum[i]) + k))
tapped = {(x[0], x[1]) for x in anc["anchors"] if len(x) > 3 and str(x[3]).startswith("tap")}


def local_bpm(t, half):
    """Tempo at time t from the real tracked-beat intervals around it (median IOI)."""
    j = np.searchsorted(beats, t)
    seg = beats[max(0, j - half):j + half + 1]
    d = np.diff(seg)
    d = d[(d > 0.22) & (d < 0.5)]
    return float(60 / np.median(d)) if len(d) else None


for i, b in enumerate(bars):
    b["t0"], b["t1"] = float(start[i]), float(start[i + 1])
    nh = int(((hits_hi >= b["t0"]) & (hits_hi < b["t1"])).sum())
    b["hits"] = nh
    b["seam"] = bool(seam[int(cum[i]):int(cum[i]) + b["beats"]].any())
    if b["act"] == 2 and 11 <= b["bar"] <= 32:
        b["status"] = "brass"           # user: estimate from brass here
    elif b["rest_all"]:
        b["status"] = "none"
    elif nh < 2 and (b["act"], b["bar"]) not in tapped:
        b["status"] = "unstable"         # few hits and no tap: the bar line itself is a guess
    else:
        b["status"] = "ok"

# ---- every beat
beat_list = []
for i, k, c in beat_rows:
    b = bars[i]
    t = float(beat_t[c])
    half = 8 if b["status"] == "brass" else 2      # brass: much wider window
    # tempo from the labelled beats (tracked beats where the counts agree), so fills,
    # flams and stray detections between beats do not read as tempo changes
    seg = beat_t[max(0, c - half):c + half + 2]
    dd = np.diff(seg[~np.isnan(seg)])
    dd = dd[(dd > 0.2) & (dd < 0.6)]
    bpm = float(60 / np.median(dd)) if len(dd) else None
    if seam[max(0, c - half):c + half + 1].any():   # labels squeezed here: use the real beats
        bpm = local_bpm(t, half)
    dev = None if bpm is None else 100 * (bpm - b["score_bpm"]) / b["score_bpm"]
    near = np.searchsorted(hits_all, t)
    dt = min([abs(hits_all[j] - t) for j in (near - 1, near) if 0 <= j < len(hits_all)] or [9])
    beat_list.append(dict(t=round(t, 3), bar=i, beat=k, bpm=None if bpm is None else round(bpm, 2),
                          dev=None if dev is None else round(dev, 2), hit=bool(dt < 0.06),
                          seam=bool(seam[c]), status=b["status"]))

# per-beat curve, lightly smoothed (3 beats; 9 for the brass estimate)
for act in (1, 2, 3):
    for kind, win in (("ok", 3), ("unstable", 3), ("brass", 9)):
        idx = [j for j, x in enumerate(beat_list) if bars[x["bar"]]["act"] == act
               and x["status"] == kind and x["dev"] is not None]
        if len(idx) < win:
            for j in idx: beat_list[j]["dev_s"] = beat_list[j]["dev"]
            continue
        v = np.array([beat_list[j]["dev"] for j in idx])
        sm = np.convolve(np.pad(v, win // 2, mode="edge"), np.ones(win) / win, mode="valid")
        for j, x in zip(idx, sm):
            beat_list[j]["dev_s"] = round(float(x), 2)
for x in beat_list:
    x.setdefault("dev_s", x["dev"])

# per-bar summary from its beats
for i, b in enumerate(bars):
    bb = [x for x in beat_list if x["bar"] == i and x["dev_s"] is not None]
    b["dev"] = float(np.mean([x["dev"] for x in bb])) if bb else None
    b["dev_s"] = float(np.mean([x["dev_s"] for x in bb])) if bb else None
    b["bpm"] = None if b["dev"] is None else b["score_bpm"] * (1 + b["dev"] / 100)
    b["beat_hits"] = sum(x["hit"] for x in beat_list if x["bar"] == i)

# how far ahead of the score (seconds) at each bar start, per act
for act in (1, 2, 3):
    idx = [i for i, b in enumerate(bars) if b["act"] == act]
    t_act = bars[idx[0]]["t0"]
    score_t = 0.0
    for i in idx:
        b = bars[i]
        b["ahead"] = float(score_t - (b["t0"] - t_act))
        score_t += 60 * b["beats"] / b["score_bpm"]

# caution callouts: runs of >= 6 measured bars beyond +-2 %
callouts = []
for act in (1, 2, 3):
    idx = [i for i, b in enumerate(bars) if b["act"] == act]
    run = []
    def flush(run, sign):
        if len(run) >= 6:
            devs = [bars[i]["dev_s"] for i in run]
            lo_b, hi_b = bars[run[0]], bars[run[-1]]
            letters = [bars[i]["letter"] for i in run if bars[i]["letter"]]
            # nearest letter at or before the start
            prev = [b for b in bars[: run[0] + 1] if b["act"] == act and b["letter"]]
            l0 = prev[-1]["letter"] if prev else None
            l1 = letters[-1] if letters else l0
            span = f"{l0}〜{l1} " if l0 and l1 and l0 != l1 else (f"{l0} " if l0 else "")
            a_lo, a_hi = sorted([abs(min(devs, key=abs)), abs(max(devs, key=abs))])
            rng = f"{'+' if sign > 0 else '−'}{max(1, round(a_lo))}〜{round(a_hi)}%"
            if sign > 0:
                desc = f"♩={lo_b['score_bpm']}の入りからずっと前のめり。{rng}"
                kind = "要注意・走る"
            else:
                desc = f"♩={lo_b['score_bpm']}より重たく、もたつき気味。{rng}"
                kind = "要注意・重い"
            callouts.append(dict(kind=kind, sign=sign, act=act, t0=lo_b["t0"], t1=hi_b["t1"],
                                 head=f"Act{act} {span}{lo_b['bar']}〜{hi_b['bar']}小節", desc=desc))
    for sign in (1, -1):
        run = []
        for i in idx:
            b = bars[i]
            hit = b["status"] in ("ok", "brass") and b["dev_s"] is not None and sign * b["dev_s"] > 2.0
            if hit:
                run.append(i)
            else:
                flush(run, sign); run = []
        flush(run, sign)

# loudness envelope (for the waveform strip and overview), 50 per second
y = np.fromfile(f"{ANA}/show22.f32", np.float32)
h = 22050 // 50
n = len(y) // h
rms = np.sqrt((y[: n * h].reshape(n, h) ** 2).mean(1))
rms = rms / np.percentile(rms, 99.5)

hits_out = np.load(f"{ANA}/hits3.npy", allow_pickle=True).item()["hi"]
hits_out = [[round(float(t), 3), round(float(v), 2)] for t, v in hits_out]
out = dict(bars=bars, beats=beat_list, hits=hits_out,
           mismatch=[dict(t0=a, t1=b, diff=d, frm=list(f), to=list(g)) for a, b, d, f, g in mismatch], callouts=sorted(callouts, key=lambda c: c["t0"]),
           acts=[dict(act=a["act"], title=a["title"],
                      t0=next(b["t0"] for b in bars if b["act"] == a["act"]),
                      t1=[b["t1"] for b in bars if b["act"] == a["act"]][-1]) for a in score["acts"]],
           env_rate=50, env=[round(float(v), 3) for v in np.clip(rms, 0, 1.2)],
           video_start=anc["video_start"], video_end=anc["video_end"], anchor_source=anc["source"],
           warnings=warnings)
json.dump(out, open(f"{HERE}/timeline.json", "w"), ensure_ascii=False)

print("warnings:", *warnings, sep="\n  ")
print("callouts:")
for c in out["callouts"]:
    print(f"  {c['t0']:6.1f}-{c['t1']:6.1f}  {c['kind']}  {c['head']}  {c['desc']}")
for a in out["acts"]:
    print(f"ACT{a['act']}: {a['t0']:.1f}-{a['t1']:.1f}s")
from collections import Counter
print(Counter(b["status"] for b in bars))
