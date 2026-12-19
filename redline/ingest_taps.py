"""Read the text exported by tap.html and update anchors.json.

usage: python3 ingest_taps.py <analysis_dir> <taps.txt>
- "ACT1開始" marks (several takes) are averaged and snapped to the nearest tracked beat -> Act1 bar 1.
- Downbeat taps ("D") are snapped to the nearest tracked beat and compared with the bar
  starts in timeline.json, to report where the analysis disagrees with the user.
"""
import json, sys, numpy as np

ANA, TAPS = sys.argv[1:3]
beats = np.load(f"{ANA}/beats_bat.npy")
lines = [l.split() for l in open(TAPS, encoding="utf-8").read().splitlines() if l.strip() and not l.startswith("REDLINE")]
taps = [(float(l[0]), l[1]) for l in lines]
# v2 (tap_phone.html): "t HEAD" = song start takes, "t BAR act bar" = a tapped bar head
bar_taps = [(float(l[0]), int(l[2]), int(l[3])) for l in lines if l[1] == "BAR"]
taps = [(t, "ACT1開始" if k == "HEAD" else k) for t, k in taps if k != "BAR"]
marks = {}
for t, k in taps:
    marks.setdefault(k, []).append(t)

def snap(t, tol=0.12):
    j = np.argmin(abs(beats - t))
    return (float(beats[j]), True) if abs(beats[j] - t) <= tol else (t, False)

anc = json.load(open("anchors.json"))
if "ACT1開始" in marks:
    raw = np.array(marks["ACT1開始"])
    m = float(np.median(raw)) if len(raw) > 2 else float(raw.mean())
    t1, ok = snap(m)
    print(f"ACT1開始: {len(raw)} taps {np.round(raw, 3).tolist()}  spread {raw.std() * 1000:.0f} ms -> {m:.3f}s"
          f" -> {'snapped to beat ' if ok else 'kept (no beat nearby) '}{t1:.3f}s")
    anc["anchors"] = [x for x in anc["anchors"] if (x[0], x[1]) != (1, 1)] + [[1, 1, round(t1, 3), "user taps"]]
    anc["video_start"] = round(max(0.0, t1 - 3.0), 2)
    anc["source"] = "user taps"
    json.dump(anc, open("anchors.json", "w"), ensure_ascii=False, indent=1)
    print("anchors.json updated")

if bar_taps:
    have = {(x[0], x[1]) for x in anc["anchors"]}
    for t, a, b in bar_taps:
        s_, ok = snap(t, 0.10)
        anc["anchors"] = [x for x in anc["anchors"] if (x[0], x[1]) != (a, b)] + [[a, b, round(s_, 3), "tap"]]
    anc["source"] = "user taps"
    json.dump(anc, open("anchors.json", "w"), ensure_ascii=False, indent=1)
    print(f"{len(bar_taps)} bar taps -> anchors.json")
d = [t for t, k in taps if k == "D"]
if d:
    tl = json.load(open("timeline.json"))
    starts = np.array([b["t0"] for b in tl["bars"]])
    print(f"downbeat taps: {len(d)}")
    for t in d:
        s, ok = snap(t)
        j = np.argmin(abs(starts - s)); b = tl["bars"][j]
        off = s - starts[j]
        flag = "" if abs(off) < 0.12 else "  <-- disagrees with analysis"
        print(f"  tap {t:8.3f} snap {s:8.3f}{'' if ok else '(raw)'}  nearest bar ACT{b['act']} m{b['bar']} at {starts[j]:8.3f}  off {off * 1000:+5.0f} ms{flag}")
    dd = np.diff(sorted(d))
    print("tapped bar lengths (s):", np.round(dd, 3).tolist())
for k, v in marks.items():
    if k not in ("D", "ACT1開始"):
        print(f"mark {k}: {np.round(v, 2).tolist()}")
