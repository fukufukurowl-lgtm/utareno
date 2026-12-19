"""Build tap_phone.html: a phone page with the show audio built in, for tapping
(1) the start of the song several times and (2) the head of every bar.

usage: python3 make_tap.py <audio file | -> <out.html>   (reads timeline.json)
"-" builds a light page without audio: the user picks the file.
"""
import base64, json, sys

AUDIO, OUT = sys.argv[1:3]
tl = json.load(open("timeline.json"))
bars = []
cur = ""
for b in tl["bars"]:
    if b["bar"] == 1:
        cur = ""
    if b["letter"]:
        cur = b["letter"]
    bars.append([b["act"], b["bar"], cur, b["meter"], round(b["t0"], 2)])
audio = "" if AUDIO == "-" else base64.b64encode(open(AUDIO, "rb").read()).decode()
mime = "audio/mpeg" if AUDIO.endswith(".mp3") else "audio/mp4"

html = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, user-scalable=no">
<title>REDLINE 小節タップ</title>
<style>
:root{--bg:#121216;--card:#1c1c22;--ink:#eee;--sub:#8b8b96;--red:#e8334a;--line:#2c2c35;}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none;}
html,body{margin:0;background:var(--bg);color:var(--ink);font-family:"Hiragino Sans","Noto Sans JP",sans-serif;}
body{padding:12px 14px calc(24px + env(safe-area-inset-bottom));touch-action:manipulation;}
h1{font-size:17px;margin:0 0 2px;letter-spacing:.06em;}
.sub{font-size:12px;color:var(--sub);line-height:1.65;}
.tabs{display:flex;gap:6px;margin:10px 0 4px;}
.tabs button{flex:1;padding:11px 0;font-size:15px;font-weight:700;border-radius:12px;background:var(--card);color:var(--sub);border:1px solid var(--line);}
.tabs button.on{background:#2a1118;color:#fff;border-color:var(--red);}
.row{display:flex;gap:8px;margin-top:9px;align-items:center;flex-wrap:wrap;}
button{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:12px;padding:11px 13px;font-size:14px;font-family:inherit;}
select{background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:10px;padding:9px;font-size:15px;}
#time{font-size:24px;font-weight:800;font-variant-numeric:tabular-nums;margin-left:auto;}
.big{display:block;width:100%;height:38vh;min-height:200px;margin-top:10px;border-radius:22px;background:#2a1118;border:2px solid var(--red);
  color:#fff;font-size:30px;font-weight:800;letter-spacing:.06em;line-height:1.35;}
.big.flash{background:var(--red);}
.big small{display:block;font-size:14px;font-weight:500;color:#e6b3bb;letter-spacing:0;}
#next{font-size:22px;font-weight:800;margin-top:10px;}
#next span{font-size:13px;color:var(--sub);font-weight:500;}
.list{font-size:13px;color:#cfcfd6;margin-top:8px;line-height:1.8;font-variant-numeric:tabular-nums;}
textarea{width:100%;height:110px;margin-top:8px;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:10px;padding:8px;font-size:11px;-webkit-user-select:text;user-select:text;}
.hide{display:none;}
#seek{flex:1;accent-color:var(--red);}
</style>
</head>
<body>
<h1>REDLINE 小節タップ</h1>
<div class="sub" id="intro">曲の最初から最後まで、<b>毎小節の1拍目</b>で大きいボタンを叩いてください。全員休みの所も、数えて叩いてください。ACT 2・ACT 3 の1小節目を叩いたら、下の「ACT2の頭だった」などを押すと確実です。途中で止めても記録は残ります（ずれたら -5秒 →「いまより後を消す」で叩き直し）。</div>
<div class="row hide" id="pick"><label style="background:#2a1118;border:2px solid var(--red);border-radius:12px;padding:12px 16px;font-size:16px;font-weight:700">🎵 本番の音源を選ぶ<input type="file" id="file" accept="audio/*,video/*" style="display:none"></label><span id="fname" class="sub"></span></div>
<div class="sub" id="st" style="color:#e0b050">音源を準備中…</div>
<div class="row">
  <button id="play">▶︎ 再生</button><button id="back">-5秒</button><button id="top">0:40へ</button>
  <span id="time">0:00.00</span>
</div>
<div class="row"><input type="range" id="seek" min="0" max="1000" value="0"></div>
<div class="row">速度 <select id="rate"><option>1</option><option>0.9</option><option>0.75</option><option>0.5</option></select>
  <span class="sub" id="bpm" style="margin-left:auto;font-size:15px"></span></div>
<button class="big" id="tap">小節の頭<small id="cnt">0 小節</small></button>
<div class="row"><button id="undo">↶ 1つ消す</button><button id="cut">いまより後を消す</button></div>
<div class="row"><button class="mk" data-m="ACT2">直前のタップは ACT2の頭</button><button class="mk" data-m="ACT3">直前のタップは ACT3の頭</button></div>
<div class="sub" id="marks"></div>
<div style="margin-top:18px;padding:12px;border:1px solid var(--line);border-radius:14px">
  <b>遅延チェック</b>
  <div class="sub">曲を叩くときと同じ状態（同じイヤホン・同じ持ち方）で。メトロノームが ♩=172 → 176 → 182 の順に鳴ります。それぞれ<b>4小節聞くだけ → 4小節叩く</b>。高い音が小節の頭なので、曲のときと同じように<b>小節の頭だけ</b>叩いてください。</div>
  <div class="row"><button id="c_start">▶︎ 遅延チェック開始</button><span id="c_now" style="font-size:18px;font-weight:800"></span></div>
  <button class="big" id="c_tap" style="height:24vh;min-height:140px">小節の頭</button>
  <div class="list" id="c_res"></div>
  <label class="sub" style="display:block;margin-top:6px"><input type="checkbox" id="c_use"> このズレを小節タップの時刻から差し引いて書き出す</label>
</div>
<div class="row"><button id="copy">📋 結果をコピー</button><button id="clear">全部消す</button></div>
<textarea id="out" readonly placeholder="結果（コピーしてチャットに貼ってください）"></textarea>
<script type="text/plain" id="b64">__B64__</script>
<script>
"use strict";
const BARS=__BARS__;   // [act, bar, letter, meter, estimated start]
const $=id=>document.getElementById(id);
const st=m=>{$("st").textContent=m;};
// Player on the Web Audio API (works where <audio> is blocked); the time it reports is
// what is being heard: output latency is taken off.
const au=(()=>{
  let ctx=null,buf=null,src=null,t0=0,pos=0,rate=1,playing=false;const me={onchange:()=>{}};
  const lat=()=>ctx?((ctx.outputLatency||0)+(ctx.baseLatency||0)):0;
  const now=()=>playing?pos+(ctx.currentTime-t0)*rate:pos;
  function mk(){if(ctx)return;const C=window.AudioContext||window.webkitAudioContext;
    try{ctx=new C({sampleRate:22050});}catch(e){ctx=new C();}}
  me.load=async ab=>{mk();st("音源を読み込み中…");
    try{buf=await new Promise((ok,ng)=>{const r=ctx.decodeAudioData(ab,ok,ng);if(r&&r.then)r.then(ok,ng);});
      st("準備OK（"+Math.round(buf.duration)+"秒）");}catch(e){st("音源を読み込めませんでした: "+e);}};
  me.play=()=>{if(!buf){alert("音源がまだ準備できていません");return;}mk();if(ctx.state!=="running")ctx.resume();
    if(playing)return;src=ctx.createBufferSource();src.buffer=buf;src.playbackRate.value=rate;src.connect(ctx.destination);
    src.start(0,Math.min(pos,buf.duration-0.05));t0=ctx.currentTime;playing=true;
    src.onended=()=>{if(playing&&now()>=buf.duration-0.1){playing=false;pos=buf.duration;me.onchange();}};me.onchange();};
  me.pause=()=>{if(!playing)return;pos=now();playing=false;try{src.stop();}catch(e){}me.onchange();};
  Object.defineProperties(me,{
    paused:{get:()=>!playing},
    duration:{get:()=>buf?buf.duration:0},
    src:{get:()=>!!buf},
    currentTime:{get:()=>Math.max(0,now()-(playing?lat()*rate:0)),
      set:v=>{const p=playing;if(p)me.pause();pos=Math.max(0,Math.min(v,me.duration||v));if(p)me.play();me.onchange();}},
    playbackRate:{get:()=>rate,set:v=>{if(playing){pos=now();t0=ctx.currentTime;src.playbackRate.value=v;}rate=v;}}});
  me.ctx=()=>{mk();if(ctx.state!=="running")ctx.resume();return ctx;};
  me.lat=lat;
  return me;})();
{const b=$("b64").textContent.trim();
 if(b){const bin=atob(b),u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);au.load(u.buffer);}
 else{$("pick").classList.remove("hide");$("intro").textContent="最初に本番の音源（mp3）を選んでください。記録はこのページに残ります。";st("音源を選んでください");
  $("file").onchange=async e=>{const f=e.target.files[0];if(f){$("fname").textContent=f.name;au.load(await f.arrayBuffer());}};}}
const S=JSON.parse(localStorage.getItem("redlineBars")||'{"t":[],"m":{}}');
const save=()=>{localStorage.setItem("redlineBars",JSON.stringify(S));render();};
const fmt=s=>{s=Math.max(0,s||0);return Math.floor(s/60)+":"+(s%60).toFixed(2).padStart(5,"0");};
function render(){
  S.t.sort((a,b)=>a-b);
  $("cnt").textContent=S.t.length+" 小節";S.m=S.m||{};$("marks").textContent=Object.entries(S.m).map(([k,v])=>k+"の頭 = "+fmt(v)).join("　");
  const r=S.t.filter(t=>t<=au.currentTime+0.05).slice(-6);
  if(r.length>=3){const d=(r[r.length-1]-r[0])/(r.length-1);$("bpm").textContent="1小節 ≈"+d.toFixed(2)+"秒（4拍なら♩≈"+(240/d).toFixed(0)+"）";}else $("bpm").textContent="";
  const sh=(S.useLat&&S.lat!=null)?S.lat/1000:0;
  $("out").value="REDLINE_BARS v4\n"+(S.lat!=null?`LATENCY_MS ${S.lat.toFixed(0)} spread ${S.latSd.toFixed(0)} ${sh?"applied":"not_applied"}\n`:"")+
    Object.entries(S.m).map(([k,v])=>(v-sh).toFixed(3)+" "+k+"\n").join("")+S.t.map(t=>(t-sh).toFixed(3)).join("\n");
  $("c_use").checked=!!S.useLat;
}
const flash=el=>{el.classList.add("flash");setTimeout(()=>el.classList.remove("flash"),80);};
// ---- latency check: a metronome at the show's tempi, tapped like the song (bar heads).
// Tap times are taken exactly as in the song (audio clock minus the reported output
// delay), so the offset found here is the offset hidden in the song taps.
const CHK={on:false,downs:[],taps:[],plan:[]};
function click(ctx,t,acc){const o=ctx.createOscillator(),g=ctx.createGain();o.frequency.value=acc?1600:900;
  g.gain.setValueAtTime(0.0001,t);g.gain.exponentialRampToValueAtTime(acc?0.9:0.5,t+0.001);g.gain.exponentialRampToValueAtTime(0.0001,t+0.04);
  o.connect(g);g.connect(ctx.destination);o.start(t);o.stop(t+0.05);}
$("c_start").onclick=()=>{
  if(CHK.on)return;au.pause();const ctx=au.ctx();let t=ctx.currentTime+0.5;
  CHK.downs=[];CHK.taps=[];CHK.plan=[];
  for(const bpm of [172,176,182]){const b=60/bpm;
    for(let bar=0;bar<8;bar++){for(let k=0;k<4;k++)click(ctx,t+k*b,k===0);
      const listen=bar<4;CHK.plan.push({t,bpm,listen,left:listen?4-bar:8-bar});if(!listen)CHK.downs.push({t,bpm});t+=4*b;}}
  CHK.end=t;CHK.on=true;$("c_res").textContent="";
  const tick=()=>{if(!CHK.on)return;const n=ctx.currentTime;const cur=CHK.plan.filter(p=>p.t<=n).pop();
    $("c_now").textContent=cur?`♩=${cur.bpm}　${cur.listen?"聞くだけ":"叩く！"}（あと${cur.left}小節）`:"";
    $("c_now").style.color=cur&&!cur.listen?"#e8334a":"#8b8b96";
    $("c_tap").style.opacity=cur&&cur.listen?0.35:1;
    if(n>CHK.end+0.3){CHK.on=false;$("c_now").textContent="";$("c_tap").style.opacity=1;chkDone();}else setTimeout(tick,50);};tick();};
$("c_tap").addEventListener("pointerdown",e=>{e.preventDefault();if(!CHK.on)return;
  CHK.taps.push(au.ctx().currentTime-au.lat());flash($("c_tap"));});
function chkDone(){
  const rows=[];
  for(const t of CHK.taps){let best=null;for(const d of CHK.downs)if(best==null||Math.abs(d.t-t)<Math.abs(best.t-t))best=d;
    if(best&&Math.abs(t-best.t)<0.3)rows.push({bpm:best.bpm,ms:(t-best.t)*1000});}
  if(rows.length<6){$("c_res").textContent=`小節の頭のタップが少なすぎます（${rows.length}回）。もう一度どうぞ。`;return;}
  const med=a=>{const s=a.slice().sort((p,q)=>p-q),h=s.length>>1;return s.length%2?s[h]:(s[h-1]+s[h])/2;};
  const sd=a=>{const m=a.reduce((x,y)=>x+y)/a.length;return Math.sqrt(a.reduce((x,y)=>x+(y-m)**2,0)/a.length);};
  const f=v=>(v>=0?"+":"")+v.toFixed(0)+"ms";
  const all=rows.map(r=>r.ms),m=med(all);
  S.lat=m;S.latSd=sd(all);
  $("c_res").innerHTML=`<b style="font-size:20px">ズレ ${f(m)}</b>（${m>=0?"鳴った時刻より遅れて記録":"鳴った時刻より早く記録"}）・ばらつき ±${sd(all).toFixed(0)}ms・${all.length}回<br>`+
    [172,176,182].map(b=>{const a=rows.filter(r=>r.bpm===b).map(r=>r.ms);return a.length?`♩=${b}: ${f(med(a))}（±${sd(a).toFixed(0)}ms、${a.length}回）`:`♩=${b}: —`;}).join("<br>");
  save();}
$("c_use").onchange=e=>{S.useLat=e.target.checked;save();};
$("tap").addEventListener("pointerdown",e=>{e.preventDefault();if(au.paused)return;S.t.push(+au.currentTime.toFixed(3));flash($("tap"));save();});
document.addEventListener("keydown",e=>{if(e.code==="Space"){e.preventDefault();$("tap").dispatchEvent(new PointerEvent("pointerdown"));}});
$("play").onclick=()=>{if(au.paused)au.play();else au.pause();};
$("back").onclick=()=>{au.currentTime=Math.max(0,au.currentTime-5);};
$("top").onclick=()=>{au.currentTime=40;};
document.querySelectorAll(".mk").forEach(b=>b.onclick=()=>{const n=au.currentTime,last=S.t.filter(t=>t<=n+0.05).pop();if(last===undefined)return alert("先にその小節を叩いてね");S.m[b.dataset.m]=last;save();});
$("rate").onchange=e=>{au.playbackRate=+e.target.value;};
$("seek").oninput=e=>{if(au.duration)au.currentTime=e.target.value/1000*au.duration;};
$("undo").onclick=()=>{S.t.pop();save();};
$("cut").onclick=()=>{const n=au.currentTime;if(confirm(fmt(n)+" より後のタップを消しますか？")){S.t=S.t.filter(t=>t<=n);save();}};
au.onchange=()=>{$("play").textContent=au.paused?"▶︎ 再生":"⏸ 停止";};
setInterval(()=>{$("time").textContent=fmt(au.currentTime);
  if(au.duration&&document.activeElement!==$("seek"))$("seek").value=au.currentTime/au.duration*1000;},100);
setInterval(render,500);
$("copy").onclick=async()=>{render();try{await navigator.clipboard.writeText($("out").value);alert("コピーしました。チャットに貼ってください");}
  catch(e){const o=$("out");o.focus();o.select();document.execCommand("copy");alert("コピーしました");}};
$("clear").onclick=()=>{if(confirm("タップを全部消しますか？（遅延チェックの結果は残ります）")){S.t=[];S.m={};save();}};
au.currentTime=40;
render();
</script>
</body>
</html>
"""
html = html.replace("__B64__", audio).replace("__BARS__", json.dumps(bars, ensure_ascii=False))
open(OUT, "w", encoding="utf-8").write(html)
print(OUT, len(html) // 1024, "KB,", len(bars), "bars")
