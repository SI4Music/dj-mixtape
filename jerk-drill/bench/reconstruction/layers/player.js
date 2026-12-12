"use strict";
const $ = id => document.getElementById(id);
const items = JSON.parse($("entries").textContent);
const versions = {target:"Published drill mix", earlier:"Earlier reconstruction", revised:"Revised reconstruction",send:"With vocal send",
  space:"Stereo changes only",layers:"New sounds only",combined:"Stereo + new sounds",edited:"With upper-drum cuts"};
const clock = t => Math.floor(Math.max(0,t)/60)+":"+String(Math.floor(Math.max(0,t))%60).padStart(2,"0");
const nativePlayer = $("full-player"), files = createRecordingSources();
let song, clip, mode, side, blind=false, secret, picked=false, ticket=0;
let ctx, mixes=new Map(), buffers=new Map(), active=false, offset=0, origin=0, useNative=false;
let nativePending=null, listenLog=[], sounding=null, heard={}, lastTick=performance.now();
try{listenLog=JSON.parse(localStorage.getItem("drill-layer-choices")||"[]");}catch{}
$("export").hidden=!listenLog.length;
function position(){
  if(useNative) return nativePending?.when ?? (nativePlayer.currentTime||0);
  return active ? (origin+ctx.currentTime)%clip.length : offset;
}
function halt(){
  for(const source of mixes.keys()){try{source.stop();}catch{}}
  mixes.clear(); active=false;
}
function emit(key,at){
  const node=ctx.createBufferSource(), gain=ctx.createGain();
  node.buffer=buffers.get(key);node.loop=$("loop").checked;node.loopEnd=clip.length;
  node.connect(gain);gain.connect(ctx.destination);
  gain.gain.value=0;gain.gain.linearRampToValueAtTime(1,ctx.currentTime+.012);
  for(const [old,volume] of mixes){
    volume.gain.cancelScheduledValues(ctx.currentTime);volume.gain.setValueAtTime(volume.gain.value,ctx.currentTime);
    volume.gain.linearRampToValueAtTime(0,ctx.currentTime+.012);
    try{old.stop(ctx.currentTime+.014);}catch{}
  }
  mixes.set(node,gain);
  node.onended=()=>{mixes.delete(node);node.disconnect();gain.disconnect();
    if(!mixes.size&&active&&!$("loop").checked){active=false;offset=0;paint();}};
  node.start(0,Math.min(at,clip.length-.01));sounding=key;lastTick=performance.now();origin=at-ctx.currentTime;active=true;paint();
}
function paint(){
  const nowTick=performance.now();
  if(blind&&!picked&&sounding&&((!useNative&&active)||(useNative&&!nativePlayer.paused&&!nativePending&&!nativePlayer.seeking))){
    heard[sounding]=(heard[sounding]||0)+Math.min(.35,(nowTick-lastTick)/1000);
    const ready=["target",secret.A,secret.B].every(k=>(heard[k]||0)>=2);
    for(const b of document.querySelectorAll("[data-choice]"))b.disabled=!ready;
    $("answer").textContent=ready?"Choose the version that follows the release more closely.":"Play the release, A and B for at least two seconds each.";
  }
  lastTick=nowTick;
  $("play").textContent=active?"Pause":"Play";
  if(!clip||useNative)return;
  const now=position();$("seek").value=now;$("position").textContent=clock(now)+" / "+clock(clip.length);
}
function pathKey(){return blind&&side!=="target"?secret[side]:side;}
function paths(){return mode==="full"?song.full.paths:clip.paths;}
function nativeSource(forceReset, resumeOverride){
  const id=++ticket;
  const when=forceReset?0:position(), resume=resumeOverride??(forceReset?false:(nativePending?.resume??!nativePlayer.paused));
  nativePending={when,resume};nativePlayer.pause();nativePlayer.onloadedmetadata=null;
  files.retain(Object.values(paths()));
  files.load(paths()[pathKey()]).then(url=>{
    if(id!==ticket)return;
    nativePlayer.onloadedmetadata=()=>{
      if(id!==ticket)return;
      nativePlayer.currentTime=Math.min(when,Math.max(0,nativePlayer.duration-.05));
      nativePending=null;sounding=pathKey();lastTick=performance.now();
      if(resume)nativePlayer.play().catch(()=>{$("status").textContent="Press play to resume.";});
    };
    nativePlayer.src=url;nativePlayer.load();
  }).catch(()=>{if(id===ticket)$("status").textContent="This recording could not load.";});
}
async function switchTo(label){
  side=label;
  for(const b of $("versions").children)b.setAttribute("aria-pressed",String(b.dataset.side===side));
  if(useNative){nativeSource(false);return;}
  if(!active)return;
  // The versions use a common decoded timeline. Schedule the new sound before stopping the old one.
  const key=pathKey(), id=ticket;
  if(!buffers.has(key))await loadBuffer(key,id);
  if(id===ticket&&key===pathKey()&&active)emit(key,position());
}
async function loadBuffer(key,id){
  const response=await fetch(clip.paths[key]);
  if(!response.ok)throw new Error("Recording unavailable");
  const audio=await ctx.decodeAudioData(await response.arrayBuffer());
  if(id===ticket)buffers.set(key,audio);
}
function useNativeMode(){
  useNative=true;++ticket;halt();$("short").hidden=true;nativePlayer.hidden=false;nativePlayer.loop=mode!=="full"&&$("loop").checked;
  nativeSource(true);
}
async function play(){
  if(active){offset=position();halt();paint();return;}
  const id=ticket,key=pathKey();
  try{
    if(!ctx)ctx=new (window.AudioContext||window.webkitAudioContext)();
    await ctx.resume();
    if(!buffers.has(key)){ $("status").textContent="Loading audio…";await loadBuffer(key,id);}
    if(id!==ticket||key!==pathKey()||active)return;
    $("status").textContent="";emit(key,offset);
  }catch{if(id===ticket){useNativeMode();$("status").textContent="Use the audio controls to play this passage.";}}
}
function button(name,label){
  const b=document.createElement("button");b.type="button";b.dataset.side=name;b.textContent=label;
  b.onclick=()=>switchTo(name).catch(()=>{$("status").textContent="This version could not load.";});$("versions").append(b);
}
function setup(){
  ++ticket;halt();nativePlayer.pause();nativePending=null;nativePlayer.onloadedmetadata=null;
  nativePlayer.removeAttribute("src");nativePlayer.load();files.retain([]);
  buffers=new Map();offset=0;side="target";$("status").textContent="";$("answer").textContent="";picked=false;sounding=null;heard={};lastTick=performance.now();
  clip=mode==="vocal"?song.vocal:song.clips[mode==="full"?0:Number(mode)];useNative=mode==="full"||!(window.AudioContext||window.webkitAudioContext);
  $("seek").max=String(clip.length);$("comment").value="";
  if(mode==="full")blind=false;
  $("short").hidden=useNative;nativePlayer.hidden=!useNative;$("blind").disabled=mode==="full";
  $("blind").setAttribute("aria-pressed",String(blind));$("ballot").hidden=!blind;$("detail").hidden=blind;$("notes").hidden=blind;
  const bit=crypto.getRandomValues(new Uint8Array(1))[0]&1;
  const first=mode==="vocal"?"revised":"earlier",second=mode==="vocal"?"send":song.preferred;
  secret=bit?{A:first,B:second}:{A:second,B:first};
  $("versions").replaceChildren();button("target",versions.target);
  if(blind){button("A","A");button("B","B");}
  else if(mode==="vocal"){button("revised",versions.revised);button("send",versions.send);}
  else if(mode==="full"){button("earlier",versions.earlier);button("revised",versions.revised);}
  else{for(const k of ["earlier","space","layers","combined","edited"])button(k,versions[k]);}
  $("versions").firstChild.setAttribute("aria-pressed","true");
  for(const b of document.querySelectorAll("[data-choice]"))b.disabled=blind;
  $("edition").textContent=song.edition+" · "+(mode==="full"?"Full recording":clock(clip.start)+"–"+clock(clip.start+clip.length)+" on the release");
  $("source").href=song.original;$("release").href=song.release;$("previous").href="../index.html#"+song.id;
  $("score").href=mode==="vocal"?"vocal-send-score.json":"scores/"+song.id+"/"+(song.preferred==="edited"?"edited.json":"combined.json");
  $("notes").textContent=mode==="full"?("Full revision uses "+versions[song.preferred]+". Switch at the same position in the song."):clip.note;
  $("summary").textContent=(mode==="full"?"Full-track": "Passage")+" measurements compare the earlier reconstruction and "+versions[song.preferred]+".";
  $("left-head").textContent=mode==="vocal"?"Revised":"Earlier";$("right-head").textContent=mode==="vocal"?"With vocal send":"Revised";
  const table=$("values");table.replaceChildren();
  if(mode==="vocal")$("summary").textContent="Tail levels relative to the preceding vowel on estimated vocal buses. The published values are "+clip.releaseLevels.join(" and ")+" dB for the early and late windows.";

  const stats=mode==="full"?song.metrics:clip.metrics;
  const fields=mode==="vocal"?[["early","Early vocal tail, dB",1],["late","Late vocal tail, dB",1]]:[["accent_f1","Upper accent F1 (higher)",3],["accent_misses","Missed upper accents",0],
    ["accent_extras","Extra upper accents",0],["width_db","Stereo width error, dB",2],["tail_db","Tail-depth error, dB",2],["transition_db","Change in section levels, error in dB",2]];
  for(const [field,label,digits] of fields){
    const tr=document.createElement("tr"); for(const name of [label,...stats.map(m=>m[field]==null?"—":m[field].toFixed(digits))]){
      const td=document.createElement("td");td.textContent=name;tr.append(td);
    }table.append(tr);
  }
  if(useNative)useNativeMode();
  paint();
}
function selectSong(){
  const [key,number]=location.hash.slice(1).split("/");
  song=items.find(s=>s.id===key)||items[0];$("song").value=song.id;
  $("passage").replaceChildren();
  song.clips.forEach((c,i)=>$("passage").add(new Option(clock(c.start)+"–"+clock(c.start+c.length)+" · "+(c.reason.startsWith("previous")?"earlier diagnostic":"release change"),String(i))));
  if(song.vocal)$("passage").add(new Option(clock(song.vocal.start)+" · vocal tail trial","vocal"));
  if(song.full)$("passage").add(new Option("Full song · "+clock(song.duration),"full"));
  mode=number==="full"&&song.full?"full":number==="vocal"&&song.vocal?"vocal":String(Math.max(0,Math.min(song.clips.length-1,(parseInt(number)||1)-1)));
  $("passage").value=mode;setup();
}
$("play").onclick=play;$("seek").oninput=()=>{offset=Number($("seek").value);if(active)emit(pathKey(),offset);paint();};
$("loop").onchange=()=>{for(const node of mixes.keys())node.loop=$("loop").checked;};
$("blind").onclick=()=>{blind=!blind;setup();};
$("song").onchange=()=>{location.hash=$("song").value;};
$("passage").onchange=()=>{const v=$("passage").value;location.hash=song.id+"/"+(["full","vocal"].includes(v)?v:Number(v)+1);};
for(const b of document.querySelectorAll("[data-choice]"))b.onclick=()=>{
  if(picked)return;picked=true;const chosen=b.dataset.choice;
  const row={song:song.song,case_id:song.id,excerpt_start_s:clip.start,passage:mode,choice:chosen==="tie"?"tie":secret[chosen],mapping:{...secret},seconds_played:{...heard},note:$("comment").value.trim(),playback_system:$("device").value||"unspecified",at:new Date().toISOString()};
  listenLog.push(row);try{localStorage.setItem("drill-layer-choices",JSON.stringify(listenLog));}catch{}
  $("answer").textContent="A was "+versions[secret.A]+". B was "+versions[secret.B]+". Choice saved in this browser.";
  $("export").hidden=false;for(const v of document.querySelectorAll("[data-choice]"))v.disabled=true;
};
$("export").onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(listenLog,null,2)],{type:"application/json"}));
  const a=document.createElement("a");a.href=url;a.download="drill-listening-choices.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
for(const s of items)$("song").add(new Option(s.song+" · "+s.artist,s.id));
window.addEventListener("hashchange",selectSong);selectSong();setInterval(paint,140);
