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
<title>REDLINE 頭タップ</title>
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
<h1>REDLINE 頭タップ</h1>
<div class="sub" id="intro">音源は入っています。イヤホン推奨。記録はこのページに残るので、途中でやめても大丈夫です。</div>
<div class="row hide" id="pick"><label style="background:#2a1118;border:2px solid var(--red);border-radius:12px;padding:12px 16px;font-size:16px;font-weight:700">🎵 本番の音源を選ぶ<input type="file" id="file" accept="audio/*,video/*" style="display:none"></label><span id="fname" class="sub"></span></div>
<div class="sub" id="st" style="color:#e0b050">音源を準備中…</div>
<div class="tabs"><button id="t1" class="on">① 曲の始まり</button><button id="t2">② 小節の頭</button></div>

<div id="p1">
  <div class="sub">「0:30から再生」→ 曲が始まった瞬間に大きいボタン。何回かくり返すと平均を取ります（3〜5回）。</div>
  <div class="row"><button id="h_play">▶︎ 0:30から再生</button><span id="time1" class="sub"></span></div>
  <button class="big" id="h_tap">曲の始まり！<small>押すと止まって記録されます</small></button>
  <div class="list" id="h_list"></div>
</div>

<div id="p2" class="hide">
  <div class="sub">表示されている小節の <b>1拍目</b> で叩いてください。ずれたら「↶戻す」。始める場所は下で選べます。遅く再生しても大丈夫です。</div>
  <div class="row">
    <select id="b_act"><option value="1">ACT1</option><option value="2">ACT2</option><option value="3">ACT3</option></select>
    <select id="b_bar"></select>
    <button id="b_go">ここから</button>
  </div>
  <div class="row">
    <button id="b_play">▶︎ 再生</button><button id="b_back">-5秒</button>
    速度 <select id="rate"><option>1</option><option>0.9</option><option>0.75</option><option>0.5</option></select>
    <span id="time">0:00.0</span>
  </div>
  <div class="row"><input type="range" id="seek" min="0" max="1000" value="0"></div>
  <div id="next"></div>
  <button class="big" id="b_tap">小節の頭</button>
  <div class="row"><button id="b_undo">↶ 戻す</button><button id="b_skip">1小節とばす →</button><span class="sub" id="b_count"></span></div>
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
  return me;})();
{const b=$("b64").textContent.trim();
 if(b){const bin=atob(b),u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);au.load(u.buffer);}
 else{$("pick").classList.remove("hide");$("intro").textContent="最初に本番の音源（mp3）を選んでください。記録はこのページに残ります。";st("音源を選んでください");
  $("file").onchange=async e=>{const f=e.target.files[0];if(f){$("fname").textContent=f.name;au.load(await f.arrayBuffer());}};}}
const S=JSON.parse(localStorage.getItem("redlineHead")||'{"heads":[],"bars":[],"pos":0}');
const save=()=>{localStorage.setItem("redlineHead",JSON.stringify(S));render();};
const fmt=s=>{s=Math.max(0,s||0);return Math.floor(s/60)+":"+(s%60).toFixed(2).padStart(5,"0");};
const lab=i=>{const b=BARS[i];return b?`ACT${b[0]}${b[2]?" "+b[2]:""} ${b[1]}小節目`:"おわり";};
function render(){
  const h=S.heads;
  let txt=h.map((t,i)=>`${i+1}回目 ${fmt(t)}`).join("<br>");
  if(h.length>1){const m=h.reduce((a,b)=>a+b)/h.length,sd=Math.sqrt(h.reduce((a,b)=>a+(b-m)**2,0)/h.length);
    txt+=`<br><b>平均 ${fmt(m)}</b>（ばらつき ±${(sd*1000).toFixed(0)}ms）`;}
  $("h_list").innerHTML=txt||"まだありません";
  const b=BARS[S.pos];
  $("next").innerHTML=b?`次: ${lab(S.pos)} <span>${b[3]}</span>`:"最後まで叩きました";
  $("b_count").textContent=`${S.bars.length} 小節 記録`;
  $("out").value="REDLINE_HEAD v2\n"+h.map(t=>`${t.toFixed(3)} HEAD`).join("\n")+(h.length?"\n":"")+
    S.bars.slice().sort((a,b)=>a[0]-b[0]).map(x=>`${x[0].toFixed(3)} BAR ${x[1]} ${x[2]}`).join("\n");
}
// tabs
$("t1").onclick=()=>{$("t1").classList.add("on");$("t2").classList.remove("on");$("p1").classList.remove("hide");$("p2").classList.add("hide");au.pause();};
$("t2").onclick=()=>{$("t2").classList.add("on");$("t1").classList.remove("on");$("p2").classList.remove("hide");$("p1").classList.add("hide");au.pause();};
const flash=el=>{el.classList.add("flash");setTimeout(()=>el.classList.remove("flash"),90);};
const down=(el,f)=>el.addEventListener("pointerdown",e=>{e.preventDefault();f();});
// ① song start
$("h_play").onclick=()=>{if(!au.src)return alert("先に音源を選んでね");au.playbackRate=1;au.currentTime=30;au.play();};
down($("h_tap"),()=>{if(au.paused)return;S.heads.push(+au.currentTime.toFixed(3));au.pause();flash($("h_tap"));save();});
// ② bar heads
for(let a=1;a<=3;a++){}
function fillBars(){const a=+$("b_act").value;$("b_bar").innerHTML=BARS.map((b,i)=>b[0]===a?`<option value="${i}">${b[2]?b[2]+" ":""}${b[1]}小節</option>`:"").join("");}
$("b_act").onchange=fillBars;fillBars();
$("b_go").onclick=()=>{S.pos=+$("b_bar").value;au.currentTime=Math.max(0,BARS[S.pos][4]-4);save();};
$("b_play").onclick=()=>{if(au.paused){au.play();}else au.pause();};
$("b_back").onclick=()=>{au.currentTime=Math.max(0,au.currentTime-5);};
$("rate").onchange=e=>{au.playbackRate=+e.target.value;};
$("seek").oninput=e=>{if(au.duration)au.currentTime=e.target.value/1000*au.duration;};
down($("b_tap"),()=>{if(au.paused||S.pos>=BARS.length)return;const b=BARS[S.pos];
  S.bars=S.bars.filter(x=>!(x[1]===b[0]&&x[2]===b[1]));S.bars.push([+au.currentTime.toFixed(3),b[0],b[1]]);S.pos++;flash($("b_tap"));save();});
$("b_undo").onclick=()=>{if(S.pos>0)S.pos--;const b=BARS[S.pos];S.bars=S.bars.filter(x=>!(x[1]===b[0]&&x[2]===b[1]));save();};
$("b_skip").onclick=()=>{if(S.pos<BARS.length)S.pos++;save();};
au.onchange=()=>{$("b_play").textContent=au.paused?"▶︎ 再生":"⏸ 停止";};
setInterval(()=>{$("time").textContent=fmt(au.currentTime);$("time1").textContent=fmt(au.currentTime);
  if(au.duration&&document.activeElement!==$("seek"))$("seek").value=au.currentTime/au.duration*1000;},100);
document.addEventListener("keydown",e=>{if(e.code==="Space"){e.preventDefault();
  ($("p1").classList.contains("hide")?$("b_tap"):$("h_tap")).dispatchEvent(new PointerEvent("pointerdown"));}});
$("copy").onclick=async()=>{try{await navigator.clipboard.writeText($("out").value);alert("コピーしました。チャットに貼ってください");}
  catch(e){const o=$("out");o.focus();o.select();document.execCommand("copy");alert("コピーしました");}};
$("clear").onclick=()=>{if(confirm("記録を全部消しますか？")){S.heads=[];S.bars=[];S.pos=0;save();}};
render();
</script>
</body>
</html>
"""
html = html.replace("__B64__", audio).replace("__BARS__", json.dumps(bars, ensure_ascii=False))
open(OUT, "w", encoding="utf-8").write(html)
print(OUT, len(html) // 1024, "KB,", len(bars), "bars")
