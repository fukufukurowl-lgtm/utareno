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
lat = [l for l in lines if l[0] == "LATENCY_MS"]
if lat:
    print("latency check:", " ".join(lat[0][1:]))
lines = [l for l in lines if l[0].replace(".", "", 1).isdigit()]
taps = [(float(l[0]), l[1] if len(l) > 1 else "V") for l in lines]
# v2 (tap_phone.html): "t HEAD" = song start takes, "t BAR act bar" = a tapped bar head
bar_taps = [(float(l[0]), int(l[2]), int(l[3])) for l in lines if len(l) > 3 and l[1] == "BAR"]
taps = [(t, "ACT1開始" if k == "HEAD" else k) for t, k in taps if k not in ("BAR", "V")]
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

# ---- v3 (tap every beat): estimate the song start from the first tapped beats
v3 = [float(l[0]) for l in lines if len(l) == 1]
if v3:
    T = np.sort(np.array(v3))
    k = np.arange(min(8, len(T)))
    slope, icpt = np.polyfit(k, T[:len(k)], 1)
    print(f"v3: {len(T)} beat taps from {T[0]:.3f}s; first {len(k)} taps -> ♩={60 / slope:.1f}, "
          f"scatter {np.std(T[:len(k)] - (icpt + slope * k)) * 1000:.0f} ms")
    y = np.fromfile(f"{ANA}/show22.f32", np.float32)
    def level(t):
        i = int(t * 22050); w = y[max(0, i - 1100):i + 2200]
        return float(20 * np.log10(np.sqrt((w ** 2).mean()) + 1e-9))
    print("  extrapolated grid before the first tap (beat, time, loudness dB, nearest tracked beat):")
    for j in range(-12, 1):
        t = icpt + slope * j
        nb = beats[np.argmin(abs(beats - t))]
        print(f"   {j:+3d}  {t:8.3f}  {level(t):6.1f} dB   beat {nb:8.3f} ({(nb - t) * 1000:+4.0f} ms)")
    sn = np.array([beats[np.argmin(abs(beats - t))] for t in T])
    off = (T - sn) * 1000
    print(f"  taps vs tracked beats: median {np.median(off):+.0f} ms, within 100 ms {np.mean(abs(off) < 100) * 100:.0f}%")

# ---- v4 (tap_phone.html, whole song): one tap per bar head, optional ACT2/ACT3 marks
if lines and any(len(l) == 2 and l[1] in ("ACT2", "ACT3") for l in lines) or "v4" in open(TAPS, encoding="utf-8").read(200):
    T = np.sort([float(l[0]) for l in lines if len(l) == 1])
    mk = {l[1]: float(l[0]) for l in lines if len(l) == 2 and l[1] in ("ACT2", "ACT3")}
    sc = json.load(open("score_map.json"))
    edges = [T[0] - 1, mk.get("ACT2", 1e9) - 0.01, mk.get("ACT3", 1e9) - 0.01, 1e9]
    out = []
    for ai, a in enumerate(sc["acts"]):
        tt = T[(T > edges[ai]) & (T < edges[ai + 1])]
        slots = []          # bar heads the user taps: a "4/4×2" bar is tapped twice
        for m in range(1, a["bars"] + 1):
            met = next(x for lo, hi, x in a["meter"] if lo <= m <= hi)
            slots += [m] + ([None] if "×2" in met else [])
        print(f"ACT{a['act']}: {len(tt)} taps vs {len(slots)} bar heads in the score map")
        for t, m in zip(tt, slots):
            if m is not None:
                s_, ok = snap(t, 0.10)
                out.append([a["act"], m, round(s_, 3), "tap v4"])
    if "ACT2" in mk and "ACT3" in mk:
        anc["anchors"] = out
        anc["video_start"] = round(max(0, out[0][2] - 3), 2)
        anc["source"] = "user taps (whole song)"
        json.dump(anc, open("anchors.json", "w"), ensure_ascii=False, indent=1)
        print(len(out), "anchors written")
    else:
        print("no ACT2/ACT3 marks: split the acts by hand before writing anchors")
