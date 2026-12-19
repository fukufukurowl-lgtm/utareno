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
  <b>機械のズレチェック（マイクを使います）</b>
  <div class="sub">こちらが電子音を鳴らすので、それに合わせて下のボタンを<b>爪でコツッと音が出るように</b>叩いてください（4回の準備のあと16回）。マイクで「音が実際に鳴った時刻」と「指が画面に当たった音の時刻」を録って、スマホが音を出すまでの遅れと、タップを受け取るまでの遅れを測ります。あなたのリズムのくせとは別に出ます。<b>イヤホンではなくスピーカーで</b>、静かな所でどうぞ。</div>
  <div class="row"><button id="c_start">▶︎ チェック開始</button><span class="sub" id="c_n"></span></div>
  <button class="big" id="c_tap" style="height:22vh;min-height:130px">ここを爪で叩く</button>
  <div class="list" id="c_res"></div>
  <label class="sub" style="display:block;margin-top:6px"><input type="checkbox" id="c_use"> 測った機械のズレを小節タップの時刻から差し引く</label>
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
// ---- mechanical latency check (analysis in latency_core.js)
__LATCORE__
const CAL={on:false,clicks:[],taps:[],chunks:[],t0:null,stream:null,proc:null};
function click(ctx,t){const o=ctx.createOscillator(),g=ctx.createGain();o.frequency.value=LAT.CLICK_HZ;
  g.gain.setValueAtTime(0.0001,t);g.gain.exponentialRampToValueAtTime(0.9,t+0.002);g.gain.exponentialRampToValueAtTime(0.0001,t+0.045);
  o.connect(g);g.connect(ctx.destination);o.start(t);o.stop(t+0.05);}
$("c_start").onclick=async()=>{
  if(CAL.on)return;au.pause();const ctx=au.ctx();$("c_res").textContent="";
  try{CAL.stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}});}
  catch(e){$("c_res").textContent="マイクが使えませんでした（"+e.name+"）。このページをSafariで開いてマイクを許可してください。";return;}
  const src=ctx.createMediaStreamSource(CAL.stream),proc=ctx.createScriptProcessor(1024,1,1);
  CAL.chunks=[];CAL.t0=null;CAL.taps=[];CAL.clicks=[];CAL.proc=proc;
  proc.onaudioprocess=e=>{if(CAL.t0===null)CAL.t0=e.playbackTime;CAL.chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));};
  src.connect(proc);proc.connect(ctx.destination);
  const t0=ctx.currentTime+1.0,iv=0.6;
  for(let k=0;k<20;k++){click(ctx,t0+k*iv);CAL.clicks.push(t0+k*iv);}
  CAL.on=true;$("c_n").textContent="鳴っています…";
  setTimeout(calDone,(1.0+20*iv+0.8)*1000);};
$("c_tap").addEventListener("pointerdown",e=>{e.preventDefault();if(!CAL.on)return;
  CAL.taps.push(au.ctx().currentTime);flash($("c_tap"));$("c_n").textContent=CAL.taps.length+" 回";});
function calDone(){
  CAL.on=false;$("c_n").textContent="";
  try{CAL.proc.disconnect();CAL.stream.getTracks().forEach(t=>t.stop());}catch(e){}
  const n=CAL.chunks.reduce((a,c)=>a+c.length,0),x=new Float32Array(n);let o=0;for(const c of CAL.chunks){x.set(c,o);o+=c.length;}
  const ctx=au.ctx(),r=LAT.analyze(x,ctx.sampleRate,CAL.t0,CAL.clicks,CAL.taps.filter(t=>t>CAL.clicks[3]+0.3));
  const ms=v=>isNaN(v)?"—":(v>=0?"+":"")+(v*1000).toFixed(0)+"ms";
  if(r.clicksHeard>=10&&r.tapsHeard>=8&&Math.max(r.spreadOut,r.spreadTap)>0.03){$("c_res").innerHTML=`測った値のばらつきが大きすぎて（±${(Math.max(r.spreadOut,r.spreadTap)*1000).toFixed(0)}ms）信用できません。周りの音が入ったか、叩く音が小さいかもしれません。静かな所で、スピーカーの音量を上げて、爪で強めにもう一度どうぞ。`;return;}
  if(r.clicksHeard<10||r.tapsHeard<8){$("c_res").innerHTML=`うまく録れませんでした（電子音 ${r.clicksHeard}/${r.clicks}、タップの音 ${r.tapsHeard}/${r.taps}）。スピーカーで、音量を上げて、爪で強めに叩いてもう一度どうぞ。`;return;}
  const rep=au.lat();
  S.mech=(S.mech||[]);S.mech.push(r.total);const m=LAT.median(S.mech);
  S.lat=(m-rep)*1000;S.latSd=Math.max(r.spreadOut,r.spreadTap)*1000;
  $("c_res").innerHTML=`<b>機械のズレ: ${ms(r.total)}</b>（タップの時刻が、実際に音が鳴った時より ${ms(r.total)} ずれて記録される）<br>`+
    `　内訳の目安: 音が出てマイクに届くまで ${ms(r.out)}／画面に当たってからタップとして届くまで ${ms(r.tap)}（マイク分は合計で打ち消し）<br>`+
    `　ページがもともと差し引いている分（スマホの申告）: ${ms(rep)} → <b>補正しきれていない分 ${ms(r.total-rep)}</b><br>`+
    `　あなた自身のタイミング（音が鳴った瞬間と指が当たった瞬間の差）: ${ms(r.human)}<br>`+
    `<span class="sub">電子音 ${r.clicksHeard}/${r.clicks}・タップの音 ${r.tapsHeard}/${r.taps} 検出、ばらつき ±${(Math.max(r.spreadOut,r.spreadTap)*1000).toFixed(0)}ms／これまで ${S.mech.length}回: ${S.mech.map(ms).join(", ")}</span>`;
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
html = html.replace("__LATCORE__", open("latency_core.js", encoding="utf-8").read().replace("if (typeof module", "if (false && typeof module")).replace("__B64__", audio).replace("__BARS__", json.dumps(bars, ensure_ascii=False))
open(OUT, "w", encoding="utf-8").write(html)
print(OUT, len(html) // 1024, "KB,", len(bars), "bars")
