"use strict";
const get=id=>document.getElementById(id);
const cuts=window.productionRoom.cuts, soundFiles=window.productionRoom.sounds;
const names={skip:"Skip",turn:"Turn",glass:"Glass · previous",release:"Published mix",even:"Even · control",automatic:"Auto draft"};
const time=t=>Math.floor(Math.max(0,t)/60)+":"+String(Math.floor(Math.max(0,t))%60).padStart(2,"0");
let current,view,side,initialSide="skip",playing=false,offset=0,origin=0,bufferCache=new Map(),voice,ctx,stamp=0,sounding;
let nativeMode=false,nativeTransition=null,heard={},trials=[],trial=0,responses=[],last=performance.now();
const media=get("native"),storage=createRecordingSources(),storeKey="drill-production-study-v1";
let history=[];
try{history=JSON.parse(localStorage.getItem(storeKey)||"[]");}catch{}
get("export").hidden=!history.length;
function pauseIsolated(){for(const a of get("stems").querySelectorAll("audio"))a.pause();}
media.addEventListener("play",pauseIsolated);
const random=n=>crypto.getRandomValues(new Uint32Array(1))[0]%n;
function shuffle(items){for(let i=items.length-1;i>0;i--){const j=random(i+1);[items[i],items[j]]=[items[j],items[i]];}return items;}
function position(){
 if(nativeMode)return nativeTransition?.at??media.currentTime??0;
 if(!playing)return offset;
 const t=ctx.currentTime-origin;
 return get("loop").checked?t%current.length:Math.min(t,current.length);
}
function halt(){
 if(voice){voice.source.onended=null;try{voice.source.stop();}catch{}voice.source.disconnect();voice.gain.disconnect();voice=null;}
 playing=false;sounding=null;
}
function path(key){return current.paths[view==="blind"?(key==="R"?"release":trials[trial].map[key]):key];}
function tick(){
 const now=performance.now();
 if(view==="blind"&&trial<trials.length&&sounding&&((nativeMode&&!media.paused&&!media.seeking&&!nativeTransition)||(!nativeMode&&playing))){
   heard[sounding]=(heard[sounding]||0)+Math.min(.3,(now-last)/1000);
 }
 last=now;
 if(view==="blind"&&trial<trials.length)get("vote").disabled=!(["A","B","R"].every(k=>(heard[k]||0)>=2)&&["idea","match","words"].every(k=>get(k).value));
 if(!nativeMode){const t=position();get("seek").value=t;get("clock").textContent=time(current.start+t)+" / "+time(current.start+current.length);}
 get("play").textContent=playing?"Pause":"Play";
}
async function buffer(label){
 const url=path(label);
 if(!bufferCache.has(url)){
  const promise=fetch(url).then(r=>{if(!r.ok)throw Error("Missing recording");return r.arrayBuffer();}).then(v=>ctx.decodeAudioData(v));
  bufferCache.set(url,promise);promise.catch(()=>bufferCache.delete(url));
 }
 return bufferCache.get(url);
}
function sound(buf,where,label){
 const now=ctx.currentTime,gain=ctx.createGain(),source=ctx.createBufferSource(),previous=voice;
 source.buffer=buf;source.loop=get("loop").checked;source.loopEnd=current.length;
 gain.gain.setValueAtTime(0,now);gain.gain.linearRampToValueAtTime(1,now+.012);source.connect(gain);gain.connect(ctx.destination);
 if(previous){previous.source.onended=()=>{previous.source.disconnect();previous.gain.disconnect();};
  previous.gain.gain.cancelScheduledValues(now);previous.gain.gain.setValueAtTime(previous.gain.gain.value,now);
  previous.gain.gain.linearRampToValueAtTime(0,now+.012);try{previous.source.stop(now+.015);}catch{}}
 const t=Math.max(0,Math.min(where,current.length-.01));voice={source,gain};
 source.onended=()=>{if(voice?.source===source){source.disconnect();gain.disconnect();voice=null;playing=false;offset=0;sounding=null;tick();}};
 source.start(0,t);origin=now-t;playing=true;sounding=label;last=performance.now();tick();
}
function loadNative(reset){
 const id=++stamp,at=reset?0:position(),resume=!reset&&(nativeTransition?.resume??!media.paused);
 const target=path(side);
 nativeTransition={at,resume};media.pause();media.onloadedmetadata=null;
 storage.retain(Object.values(current.paths));storage.load(target).then(url=>{
  if(stamp!==id)return;
  media.onloadedmetadata=()=>{if(stamp!==id)return;media.currentTime=Math.min(at,Math.max(0,media.duration-.04));nativeTransition=null;
   sounding=side;last=performance.now();if(resume)media.play().catch(()=>{get("status").textContent="Press play to resume.";});};
  media.src=url;media.load();
 }).catch(()=>{if(stamp===id)get("status").textContent="The recording could not be loaded.";});
}
async function choose(label){
 side=label;for(const b of get("sides").children)b.setAttribute("aria-pressed",String(b.dataset.side===label));
 if(nativeMode){loadNative(false);return;}
 if(!playing)return;
 const id=++stamp;try{const b=await buffer(label);if(id===stamp&&playing)sound(b,position(),label);}
 catch{if(id===stamp)get("status").textContent="The recording could not be loaded.";}
}
async function play(){
 pauseIsolated();
 if(playing){++stamp;offset=position();halt();tick();return;}
 const id=++stamp,label=side;get("status").textContent="Loading…";try{
  if(!ctx)ctx=new (window.AudioContext||window.webkitAudioContext)();await ctx.resume();
  const b=await buffer(label);if(id===stamp){get("status").textContent="";sound(b,offset,label);}
 }catch{if(id===stamp){nativeMode=true;get("transport").hidden=true;media.hidden=false;loadNative(true);get("status").textContent="Use the audio controls to play.";}}
}
function sequence(){
 const pairs=[{type:"previous",pair:["glass","skip"]},{type:"rhythm",pair:["even","skip"]},{type:"identity",pair:["skip","skip"]}];
 if(get("cut").value!=="break")pairs.push({type:"alternate",pair:["turn","skip"]});
 if(get("cut").value==="hook")pairs.push({type:"automatic",pair:["automatic","skip"]});
 trials=shuffle(pairs)
 .map(e=>{const [A,B]=shuffle(e.pair.slice());return {type:e.type,map:{A,B}};});trial=0;responses=[];
}
function display(){
 ++stamp;halt();media.pause();media.onloadedmetadata=null;media.removeAttribute("src");media.load();nativeTransition=null;storage.retain([]);
 pauseIsolated();
 bufferCache=new Map();offset=0;heard={};last=performance.now();
 const blind=view==="blind";side=blind?"R":initialSide;current=cuts[get("cut").value];nativeMode=current.full||!(window.AudioContext||window.webkitAudioContext);
 get("transport").hidden=nativeMode;media.hidden=!nativeMode;media.loop=!current.full&&get("loop").checked;
 get("seek").max=current.length;get("compare").setAttribute("aria-pressed",String(!blind));get("blind").setAttribute("aria-pressed",String(blind));
 get("sounds").hidden=blind;get("listen-notes").hidden=blind;get("ballot").hidden=!blind;get("status").textContent="";get("result").textContent="";
 get("edition").textContent=current.label;get("cue-note").textContent=current.note+(get("cut").value==="break"?" Skip and Turn share the solo. The drum comparison here uses Even.":"");get("sides").replaceChildren();
 const offered=blind?["R","A","B"]:Object.keys(current.paths).filter(key=>!(key==="turn"&&get("cut").value==="break"));
 if(side==="turn"&&get("cut").value==="break")side="skip";
 for(const key of offered){const b=document.createElement("button");b.type="button";b.textContent=blind?(key==="R"?"R · Published reference":key):names[key];
  b.dataset.side=key;b.setAttribute("aria-pressed",String(key===side));b.onclick=()=>choose(key);get("sides").append(b);}
 if(blind){get("trial").textContent="Comparison "+(trial+1)+" of "+trials.length;for(const k of ["idea","match","words"])get(k).value="";}
 if(nativeMode)loadNative(true);tick();
}
function route(){
 let [key,mode]=location.hash.slice(1).split("/");if(!Object.hasOwn(cuts,key))key="hook";
 view=mode==="blind"?"blind":"compare";if(key==="full"&&view==="blind")key="hook";
 initialSide=Object.hasOwn(cuts[key].paths,mode)?mode:"skip";get("cut").value=key;if(view==="blind")sequence();display();
}
function nav(key,mode){const h="#"+key+"/"+mode;if(location.hash===h)route();else location.hash=h;}
for(const [key,cut] of Object.entries(cuts))get("cut").add(new Option(cut.label,key));
get("cut").onchange=()=>nav(get("cut").value,get("cut").value==="full"?"compare":view);
get("compare").onclick=()=>nav(get("cut").value,"compare");get("blind").onclick=()=>nav(get("cut").value==="full"?"hook":get("cut").value,"blind");
get("play").onclick=play;get("loop").onchange=()=>{if(voice)voice.source.loop=get("loop").checked;media.loop=!current.full&&get("loop").checked;};
get("seek").oninput=async()=>{const t=Number(get("seek").value),id=++stamp;offset=t;if(playing){const label=side,b=await buffer(label);if(stamp===id&&playing)sound(b,t,label);}tick();};
for(const k of ["idea","match","words"]){for(const [label,v] of [["Choose",""],["A","A"],["B","B"],["Tie","tie"],["Unsure","unsure"]])get(k).add(new Option(label,v));get(k).onchange=tick;}
get("ballot").onsubmit=ev=>{
 ev.preventDefault();if(get("vote").disabled||trial>=trials.length)return;
 responses.push({...trials[trial],seconds:{...heard},idea:get("idea").value,match:get("match").value,words:get("words").value});trial++;
 if(trial<trials.length){display();return;}
 ++stamp;halt();media.pause();sounding=null;get("sides").replaceChildren();get("transport").hidden=true;media.hidden=true;get("ballot").hidden=true;
 history.push({cut:get("cut").value,at:new Date().toISOString(),trials:responses});try{localStorage.setItem(storeKey,JSON.stringify(history));}catch{}
 get("result").textContent="Block complete. Your responses and the randomized identities are available in the download.";get("export").hidden=false;
};
get("export").onclick=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(history,null,2)],{type:"application/json"})),a=document.createElement("a");
 a.href=url;a.download="rhythm-listening.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
for(const asset of soundFiles){const tile=document.createElement("div"),label=document.createElement("label"),a=document.createElement("audio");
 label.textContent=asset.name;label.htmlFor="asset-"+asset.id;a.id=label.htmlFor;a.src=asset.path;a.controls=true;a.preload="none";a.onplay=()=>{++stamp;if(playing){offset=position();halt();}media.pause();for(const other of get("stems").querySelectorAll("audio"))if(other!==a)other.pause();};
 tile.append(label,a);get("stems").append(tile);}
window.addEventListener("hashchange",route);route();setInterval(tick,100);
