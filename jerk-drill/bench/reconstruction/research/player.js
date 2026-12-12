"use strict";
const by=id=>document.getElementById(id);
const songs=JSON.parse(by("research-data").textContent);
const native=by("audio"), sources=createRecordingSources();
const names={target:"Published drill mix",earlier:"Earlier reconstruction",revised:"Revised reconstruction",reshape:"Reshaped low end",with_pulses:"With new kick pulses",pulse:"New kick pulses only"};
const clock=s=>Math.floor(Math.max(0,s)/60)+":"+String(Math.floor(Math.max(0,s))%60).padStart(2,"0");
let song,mode,side="target",switchId=0,ctx,cache=new Map(),voices=new Set(),playing=false,position=0,origin=0,heard={},sounding=null;
let useNative=false,nativePending=null,sequence=[],trial=0,votes=[],sessionLog=[],lastTick=performance.now();
try{sessionLog=JSON.parse(localStorage.getItem("drill-academic-listening-v1")||"[]");}catch{}
by("export").hidden=!sessionLog.length;
function random(n){const a=new Uint32Array(1);crypto.getRandomValues(a);return a[0]%n;}
function shuffle(list){for(let i=list.length-1;i>0;i--){const j=random(i+1);[list[i],list[j]]=[list[j],list[i]];}return list;}
function labels(){return {R:"target",...sequence[trial]?.map};}
function path(label){return (mode==="full"?song.full:song.clip).paths[mode==="blind"?labels()[label]:label];}
function at(){if(useNative)return nativePending?.at??(native.currentTime||0);
 return playing?Math.max(0,(ctx.currentTime+origin)%12):position;}
function stop(){
 for(const v of voices){v.src.onended=null;try{v.src.stop();}catch{}v.src.disconnect();v.gain.disconnect();}
 voices.clear();playing=false;sounding=null;
}
function tick(){
 const now=performance.now();
 if(mode==="blind"&&trial<3&&sounding&&((useNative&&!native.paused&&!native.seeking&&!nativePending)||(!useNative&&playing))){
   heard[sounding]=(heard[sounding]||0)+Math.min(.35,(now-lastTick)/1000);
 }
 lastTick=now;
 if(mode==="blind"&&trial<3)by("vote").disabled=!(["R","A","B"].every(k=>(heard[k]||0)>=2)&&by("pocket").value&&by("vocal").value);
 by("play").textContent=playing?"Pause":"Play";
 if(!useNative){const t=at();by("seek").value=t;by("clock").textContent=clock(t)+" / 0:12";}
}
async function buffer(label){
 const file=path(label);if(!cache.has(file)){
   const promise=fetch(file).then(r=>{if(!r.ok)throw Error("Audio unavailable");return r.arrayBuffer();}).then(b=>ctx.decodeAudioData(b));
   cache.set(file,promise);promise.catch(()=>cache.delete(file));
 }return cache.get(file);
}
function emit(buf,label,where){
 const src=ctx.createBufferSource(),gain=ctx.createGain(),now=ctx.currentTime,entry={src,gain};
 src.buffer=buf;src.loop=by("loop").checked;src.loopEnd=12;src.connect(gain);gain.connect(ctx.destination);
 gain.gain.setValueAtTime(0,now);gain.gain.linearRampToValueAtTime(1,now+.012);
 for(const old of voices){
   old.gain.gain.cancelScheduledValues(now);old.gain.gain.setValueAtTime(old.gain.gain.value,now);
   old.gain.gain.linearRampToValueAtTime(0,now+.012);try{old.src.stop(now+.015);}catch{}
 }
 voices.add(entry);src.onended=()=>{voices.delete(entry);src.disconnect();gain.disconnect();
   if(!voices.size&&playing&&!by("loop").checked){playing=false;position=0;sounding=null;tick();}};
 const offset=Math.min(Math.max(where,0),11.999);
 src.start(0,offset);origin=offset-now;playing=true;sounding=label;lastTick=performance.now();tick();
}
function nativeLoad(reset){
 const stamp=++switchId, start=reset?0:at(),resume=!reset&&(nativePending?.resume??!native.paused);
 const file=path(side);nativePending={at:start,resume};native.pause();native.onloadedmetadata=null;
 sources.retain(Object.values(mode==="full"?song.full.paths:song.clip.paths));
 sources.load(file).then(url=>{
   if(stamp!==switchId)return;
   native.onloadedmetadata=()=>{
     if(stamp!==switchId)return;
     native.currentTime=Math.min(start,Math.max(0,native.duration-.04));
     nativePending=null;sounding=side;lastTick=performance.now();
     if(resume)native.play().catch(()=>{by("status").textContent="Press play to resume.";});
   };native.src=url;native.load();
 }).catch(()=>{if(stamp===switchId)by("status").textContent="This recording could not load.";});
}
function nativeMode(){
 useNative=true;stop();by("transport").hidden=true;native.hidden=false;native.loop=mode!=="full"&&by("loop").checked;nativeLoad(true);
}
function mark(){for(const b of document.querySelectorAll("[data-version]"))b.setAttribute("aria-pressed",String(b.dataset.version===side));}
async function select(label){
 side=label;mark();if(useNative){nativeLoad(false);return;}
 const stamp=++switchId;if(!playing)return;
 try{const b=await buffer(label);if(stamp===switchId&&playing)emit(b,label,at());}
 catch{if(stamp===switchId)by("status").textContent="This version could not load.";}
}
async function playback(){
 if(playing){position=at();stop();tick();return;}
 const id=++switchId, label=side;
 try{if(!ctx)ctx=new (window.AudioContext||window.webkitAudioContext)();await ctx.resume();
   by("status").textContent="Loading…";const b=await buffer(label);
   if(id===switchId){by("status").textContent="";emit(b,label,position);}
 }catch{if(id===switchId){nativeMode();by("status").textContent="Use the audio controls to play.";}}
}
function button(parent,key,label){
 const b=document.createElement("button");b.type="button";b.textContent=label;b.dataset.version=key;b.onclick=()=>select(key);parent.append(b);
}
function startSequence(){
 sequence=shuffle([{kind:"main",pair:["earlier","revised"]},{kind:"identity",pair:["target","target"]},{kind:"timing",pair:["target","foil"]}])
 .map(t=>{const [A,B]=shuffle(t.pair.slice());return {kind:t.kind,map:{A,B}};});trial=0;votes=[];
}
function show(){
 ++switchId;stop();native.pause();native.onloadedmetadata=null;native.removeAttribute("src");native.load();sources.retain([]);
 cache=new Map();nativePending=null;heard={};lastTick=performance.now();position=0;side=mode==="blind"?"R":"target";
 const isBlind=mode==="blind";useNative=mode==="full"||!(window.AudioContext||window.webkitAudioContext);
 by("transport").hidden=useNative;native.hidden=!useNative;by("study").hidden=isBlind;by("ballot").hidden=!isBlind;
 by("status").textContent="";by("outcome").textContent="";by("versions").replaceChildren();by("component").replaceChildren();
 for(const k of ["blind","full","excerpt"])by(k).setAttribute("aria-pressed",String(mode===k));
 by("full").disabled=!song.full;by("edition").textContent=song.edition+" · "+(mode==="full"?"Full song":clock(song.start)+"–"+clock(song.start+12));
 by("case-note").textContent=mode==="full"?song.full_note:song.note;
 if(isBlind){
   by("trial-heading").textContent="Listening trial "+(trial+1)+" of 3";by("pocket").value="";by("vocal").value="";by("note").value="";
   for(const key of ["R","A","B"])button(by("versions"),key,key==="R"?"Published reference":key);
 }else{
   for(const key of ["target","earlier","revised"])button(by("versions"),key,names[key]);
   if(mode==="excerpt"){const used=new Set(["earlier","target","revised"].map(k=>song.clip.paths[k]));
     for(const key of ["reshape","with_pulses","pulse"]){const file=song.clip.paths[key];if(file&&!used.has(file)){button(by("component"),key,names[key]);used.add(file);}}}
 }
 by("old-room").href="../index.html#"+song.id;by("release").href=song.release;by("score").href="scores/"+song.id+"/mix-score.json";
 mark();if(useNative)nativeMode();tick();
}
function route(){
 const [id,view]=location.hash.slice(1).split("/");song=songs.find(s=>s.id===id)||songs[0];by("song").value=song.id;
 mode=view==="full"&&song.full?"full":view==="blind"?"blind":"excerpt";if(mode==="blind")startSequence();show();
}
for(const s of songs)by("song").add(new Option(s.song+" · "+s.artist,s.id));
for(const key of ["pocket","vocal"]){for(const [value,label] of [["","Choose a response"],["A","A"],["B","B"],["tie","Equally close / clear"],["unsure","Unsure"]]){
 by(key).add(new Option(label,value));}by(key).onchange=tick;}
by("vote").onclick=()=>{
 if(by("vote").disabled||trial>=3)return;const info=sequence[trial];
 const response={case_id:song.id,song:song.song,start_s:song.start,type:info.kind,orientation:info.map,
   pocket:by("pocket").value,vocal:by("vocal").value,note:by("note").value.trim(),device:by("device").value,seconds_heard:{...heard}};
 votes.push(response);trial++;
 if(trial<3){show();return;}
 stop();native.pause();by("versions").replaceChildren();by("ballot").hidden=true;by("transport").hidden=true;native.hidden=true;
 const id=votes.find(v=>v.type==="identity"),foil=votes.find(v=>v.type==="timing"),main=votes.find(v=>v.type==="main");
 const timing=foil.orientation[foil.pocket]==="target";const verdict=main.orientation[main.pocket]||main.pocket;
 by("outcome").textContent="Your timing choice on the mix comparison was "+(names[verdict]||verdict)+
 ". On identical audio you chose "+id.pocket+". On the delayed-low comparison you "+(timing?"picked the unshifted release.":"did not identify the unshifted release.")+" Responses are stored in this browser.";
 sessionLog.push({time:new Date().toISOString(),trials:votes});try{localStorage.setItem("drill-academic-listening-v1",JSON.stringify(sessionLog));}catch{}
 by("export").hidden=false;by("status").textContent="Select Blind listening to start another block.";
};
by("export").onclick=()=>{const u=URL.createObjectURL(new Blob([JSON.stringify(sessionLog,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=u;a.download="drill-research-responses.json";a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);};
by("song").onchange=()=>{location.hash=by("song").value;};
for(const v of ["excerpt","full","blind"])by(v).onclick=()=>{const h="#"+song.id+"/"+v;if(location.hash===h)route();else location.hash=h;};
by("play").onclick=playback;by("seek").oninput=async()=>{const t=Number(by("seek").value),i=++switchId;position=t;
 if(playing){const label=side;const b=await buffer(label);if(i===switchId&&playing)emit(b,label,t);}tick();};
by("loop").onchange=()=>{for(const v of voices)v.src.loop=by("loop").checked;};
window.addEventListener("hashchange",route);route();setInterval(tick,100);
