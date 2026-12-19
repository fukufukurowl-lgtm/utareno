const LAT = require("./latency_core.js");
function run(out, inl, touch, human, overlapKnock) {
  const sr = 22050, tStart = 10, dur = 12, x = new Float32Array(sr * dur);
  let seed = 1; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5;
  for (let i = 0; i < x.length; i++) x[i] = 0.01 * rnd();            // room noise
  const clicks = [], taps = [];
  for (let k = 0; k < 16; k++) {
    const c = 11 + k * 0.5; clicks.push(c);
    const a = c + out + inl;                                          // click arrives in mic
    for (let i = 0; i < 0.04 * sr; i++) { const j = Math.round((a - tStart) * sr) + i;
      x[j] += 0.5 * Math.sin(2 * Math.PI * 600 * i / sr) * Math.min(1, i / (0.002 * sr)) * Math.exp(-i / (0.015 * sr)); }
    const jit = 0.01 * Math.sin(k * 1.7);
    const tt = c + out + human + jit;                                 // finger hits the glass
    const ks = tt + inl;                                              // knock in mic
    for (let i = 0; i < 0.006 * sr; i++) { const j = Math.round((ks - tStart) * sr) + i;
      x[j] += 0.3 * rnd() * 2 * Math.exp(-i / (0.0015 * sr)); }
    taps.push(tt + touch);
  }
  const r = LAT.analyze(x, sr, tStart, clicks, taps);
  console.log(`truth out+in=${((out+inl)*1000).toFixed(0)} touch-in=${((touch-inl)*1000).toFixed(0)} total=${((out+touch)*1000).toFixed(0)} human=${(human*1000).toFixed(0)}  ->  ` +
    `L_out ${(r.out*1000).toFixed(1)}  L_tap ${(r.tap*1000).toFixed(1)}  total ${(r.total*1000).toFixed(1)}  human ${(r.human*1000).toFixed(1)}  heard ${r.clicksHeard}/${r.clicks} taps ${r.tapsHeard}/${r.taps}`);
}
run(0.050, 0.015, 0.030, -0.020);
run(0.180, 0.010, 0.040, 0.000);    // Bluetooth-like speaker delay, tap right on the click
run(0.010, 0.020, 0.015, 0.030);
