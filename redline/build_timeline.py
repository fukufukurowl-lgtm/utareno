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

BEATS = {"4/4": 4, "2/4": 2, "3/4": 3, "5/4": 5, "6/4": 6, "2/2": 4}


def bar_list(act):
    a = score["acts"][act - 1]
    out = []
    for b in range(1, a["bars"] + 1):
        meter = next(m for lo, hi, m in a["meter"] if lo <= b <= hi)
        tempo = [t for s, t in a["tempo"] if s <= b][-1]
        letter = next((k for k, v in a["letters"].items() if v == b), None)
        rest = any(lo <= b <= hi for lo, hi in a["rest_all"])
        out.append(dict(act=act, bar=b, meter=meter, beats=BEATS[meter], score_bpm=tempo,
                        letter=letter, rest_all=rest, title=a["title"]))
    return out


bars = [b for act in (1, 2, 3) for b in bar_list(act)]
key = {(b["act"], b["bar"]): i for i, b in enumerate(bars)}
# cumulative score beats at each bar start (global, across acts)
cum = np.concatenate([[0], np.cumsum([b["beats"] for b in bars])])

anchors = sorted(anc["anchors"], key=lambda x: x[2])
warnings = []


def times_between(t0, t1, n):
    """Return n+1 times from t0 to t1 following the tracked beats (absorbs +-a few beats)."""
    B = beats[(beats > t0 + 0.05) & (beats < t1 - 0.05)]
    pts = np.concatenate([[t0], B, [t1]])
    m = len(pts) - 1
    if abs(m - n) > max(2, 0.08 * n):
        warnings.append(f"{t0:.1f}-{t1:.1f}s: tracked {m} beats vs score {n}")
    k = np.linspace(0, m, n + 1)
    return np.interp(k, np.arange(m + 1), pts)


start = np.full(len(bars) + 1, np.nan)
for (a0, b0, t0), (a1, b1, t1) in zip(anchors[:-1], anchors[1:]):
    i0, i1 = key[(a0, b0)], key[(a1, b1)]
    n = int(cum[i1] - cum[i0])
    tt = times_between(t0, t1, n)
    for i in range(i0, i1 + 1):
        start[i] = tt[int(cum[i] - cum[i0])]
# after the last anchor: follow beats to the end of the score
aL, bL, tL = anchors[-1]
iL = key[(aL, bL)]
B = beats[beats >= tL - 0.02]
for i in range(iL, len(bars) + 1):
    k = int(cum[i] - cum[iL])
    start[i] = B[k] if k < len(B) else start[i - 1] + 60 / 182 * bars[i - 1]["beats"]
# before the first anchor: nothing (cut)

for i, b in enumerate(bars):
    b["t0"], b["t1"] = float(start[i]), float(start[i + 1])
    dur = b["t1"] - b["t0"]
    b["bpm"] = float(60 * b["beats"] / dur) if dur > 0 else None
    nh = int(((hits_hi >= b["t0"]) & (hits_hi < b["t1"])).sum())
    b["hits"] = nh
    if b["act"] == 2 and 11 <= b["bar"] <= 32:
        b["status"] = "brass"           # user: estimate from brass here
    elif b["rest_all"]:
        b["status"] = "none"
    elif nh < 2:
        b["status"] = "unstable"
    else:
        b["status"] = "ok"

# brass bars: tempo shape from brass attacks, heavily smoothed (only the shape; the
# anchors already fix the section average)
for b in bars:
    b["dev"] = None if b["bpm"] is None else 100 * (b["bpm"] - b["score_bpm"]) / b["score_bpm"]


def smooth_dev(idx, win):
    vals = np.array([bars[i]["dev"] for i in idx], float)
    k = np.ones(win) / win
    pad = np.pad(vals, win // 2, mode="edge")
    return np.convolve(pad, k, mode="valid")[: len(vals)]


brass_idx = [i for i, b in enumerate(bars) if b["status"] == "brass"]
if brass_idx:
    sm = smooth_dev(brass_idx, 5)
    for i, v in zip(brass_idx, sm):
        bars[i]["dev"] = float(v)
# light smoothing everywhere else (bar-to-bar jitter of a tracked beat is ~1%)
for act in (1, 2, 3):
    idx = [i for i, b in enumerate(bars) if b["act"] == act and b["status"] in ("ok", "unstable")]
    if len(idx) > 3:
        sm = smooth_dev(idx, 3)
        for i, v in zip(idx, sm):
            bars[i]["dev_s"] = float(v)
for b in bars:
    b.setdefault("dev_s", b["dev"])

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
out = dict(bars=bars, hits=hits_out, callouts=sorted(callouts, key=lambda c: c["t0"]),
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
