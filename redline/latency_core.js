// Mechanical latency check, analysis part (no DOM; also run by tests in Node).
//
// The page plays clicks at known times on its audio clock, records the microphone,
// and the user taps the screen along with the clicks (with a fingernail, so the tap
// makes a sound). From the recording:
//   L_out  = click heard by the mic  - click scheduled         (speaker + mic delay)
//   L_tap  = tap event in the page   - tap sound heard by mic  (touch delay - mic delay)
//   L_out + L_tap = speaker delay + touch delay = how much later a tap is stamped than
//                   it would be with no machine in the way. The mic delay and any fixed
//                   offset of the recording clock cancel out.
//   human  = tap sound - click sound, both in the recording: the player's own timing.
"use strict";
const LAT = {};
LAT.CLICK_HZ = 600;

// 4th-order Butterworth high-pass (two biquads)
LAT.highpass = function (x, sr, fc) {
  let y = x;
  for (const q of [0.5412, 1.3066]) {
    const w0 = 2 * Math.PI * fc / sr, al = Math.sin(w0) / (2 * q), cs = Math.cos(w0), a0 = 1 + al;
    const b0 = (1 + cs) / 2 / a0, b1 = -(1 + cs) / a0, b2 = b0, a1 = -2 * cs / a0, a2 = (1 - al) / a0;
    const z = new Float32Array(y.length); let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    for (let i = 0; i < y.length; i++) { const v = y[i], o = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
      x2 = x1; x1 = v; y2 = y1; y1 = o; z[i] = o; }
    y = z;
  }
  return y;
};

// envelope of the click tone (quadrature at CLICK_HZ) and of broadband high frequencies
LAT.envelopes = function (x, sr) {
  const win = Math.max(8, Math.round(sr * 0.001));        // 1 ms frames
  const n = Math.floor(x.length / win);
  const tone = new Float32Array(n), hf = new Float32Array(n);
  const w = 2 * Math.PI * LAT.CLICK_HZ / sr;
  const h = LAT.highpass(x, sr, 3000);                     // tap knock: above the click tone
  for (let f = 0; f < n; f++) {
    let I = 0, Q = 0, e = 0;
    for (let k = 0; k < win; k++) {
      const i = f * win + k, v = x[i];
      I += v * Math.cos(w * i); Q += v * Math.sin(w * i);
      e += h[i] * h[i];
    }
    tone[f] = Math.sqrt(I * I + Q * Q) / win;
    hf[f] = Math.sqrt(e / win);
  }
  return { tone, hf, dt: win / sr };
};

function median(a) {
  const s = a.slice().sort((p, q) => p - q), h = s.length >> 1;
  return s.length ? (s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2) : NaN;
}
LAT.median = median;

// first time within [t0, t1] where env rises above frac * (peak in the window),
// provided that peak stands well above the noise floor
function onset(env, dt, tStart, t0, t1, noise, frac = 0.3, snr = 4) {
  const a = Math.max(0, Math.floor((t0 - tStart) / dt)), b = Math.min(env.length, Math.ceil((t1 - tStart) / dt));
  let pk = 0;
  for (let i = a; i < b; i++) pk = Math.max(pk, env[i]);
  if (b <= a || pk < snr * noise) return null;
  for (let i = a; i < b; i++) if (env[i] >= frac * pk) {
    // sub-frame: interpolate the crossing
    const lo = i > 0 ? env[i - 1] : 0, r = (frac * pk - lo) / Math.max(1e-12, env[i] - lo);
    return tStart + (i - 1 + Math.min(1, Math.max(0, r)) + 0.5) * dt;
  }
  return null;
}

// x: mic samples, sr, tStart: audio-clock time of x[0],
// clicks: scheduled click times, taps: tap event times (same clock)
LAT.analyze = function (x, sr, tStart, clicks, taps) {
  const { tone, hf, dt } = LAT.envelopes(x, sr);
  const nTone = median(Array.from(tone)), nHf = median(Array.from(hf));
  const heard = clicks.map(c => onset(tone, dt, tStart, c - 0.02, c + 0.35, nTone));
  const out = [];
  clicks.forEach((c, i) => { if (heard[i] != null) out.push(heard[i] - c); });
  const tapRows = [];
  for (const e of taps) {
    const s = onset(hf, dt, tStart, e - 0.2, e + 0.08, nHf);
    if (s == null) { tapRows.push({ e, sound: null }); continue; }
    // nearest heard click
    let best = null;
    heard.forEach(h => { if (h != null && (best == null || Math.abs(h - s) < Math.abs(best - s))) best = h; });
    tapRows.push({ e, sound: s, human: best == null ? null : s - best });
  }
  const tapLag = tapRows.filter(r => r.sound != null).map(r => r.e - r.sound);
  const human = tapRows.filter(r => r.human != null && Math.abs(r.human) < 0.25).map(r => r.human);
  const mOut = median(out), mTap = median(tapLag);
  return {
    clicksHeard: out.length, clicks: clicks.length, tapsHeard: tapLag.length, taps: taps.length,
    out: mOut, tap: mTap, total: mOut + mTap, human: median(human),
    spreadOut: median(out.map(v => Math.abs(v - mOut))), spreadTap: median(tapLag.map(v => Math.abs(v - mTap))),
    rows: tapRows,
  };
};
if (typeof module !== "undefined") module.exports = LAT;
