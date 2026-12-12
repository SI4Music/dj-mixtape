"use strict";
const el=id=>document.getElementById(id);
const cache=createRecordingSources(), media=new Audio();
let current, take, cursor=0, queued=false, epoch=0, prepared=false;
const clock=s=>Math.floor(s/60)+":"+String(Math.floor(s%60)).padStart(2,"0");
function button(label,fn,parent){
 const b=document.createElement('button');b.textContent=label;b.onclick=fn;el(parent).append(b);return b;
}
function draw(){
 const duration=current.duration;
 el('clock').textContent=clock(cursor)+" / "+clock(duration);
 el('seek').value=cursor;
 const canvas=el('wave'),dpr=window.devicePixelRatio||1,w=canvas.clientWidth,h=canvas.clientHeight;
 canvas.width=w*dpr;canvas.height=h*dpr;
 const g=canvas.getContext('2d');g.scale(dpr,dpr);
 const bins=take.waveform,n=Math.max(1,Math.floor(w/4));
 for(let i=0;i<n;i++){
  let value=0;
  for(let j=Math.floor(i*bins.length/n);j<Math.ceil((i+1)*bins.length/n);j++) value=Math.max(value,bins[j]||0);
  const amp=2+.42*h*Math.sqrt(value/255);g.fillStyle=i/n<cursor/duration?'#bceab4':'#5a7770';
  g.fillRect(i*w/n,h*.5-amp,2.5,amp*2);
 }
 g.fillStyle='#ffbf75';for(const [,s] of current.cues) g.fillRect(s/duration*w,0,1,9);
 g.fillRect(cursor/duration*w,0,1.8,h);
}
async function play(){
 if(!prepared){queued=true;el('status').textContent='Loading audio…';el('play').textContent='Cancel';return}
 const ticket=epoch;
 try{await media.play()}catch{if(ticket===epoch){el('status').textContent='Press Play again, or open the MP3 directly.';el('play').textContent='Play'}}
}
async function selectTake(t,keep){
 if(take===t)return;
 const ticket=++epoch;
 const resume=queued||!media.paused;
 media.pause();queued=resume;prepared=false;take=t;
 if(!keep) cursor=0;
 el('status').textContent='Loading '+t.label+'…';el('file').href=t.src;
 el('level').textContent=t.level.toFixed(1)+' LUFS';
 el('notes').textContent=t.note;
 for(const b of el('takes').children)b.setAttribute('aria-pressed',String(b.dataset.id===t.id));
 history.replaceState(null,'','#'+current.id+'/'+t.id);
 draw();cache.retain(current.takes.map(s=>s.src));
 try{
  const src=await cache.load(t.src);if(ticket!==epoch)return;
  media.onloadedmetadata=()=>{
   if(ticket!==epoch)return;
   prepared=true;media.currentTime=Math.min(cursor,media.duration-.05);
   el('status').textContent=t.label+' · Ready';el('play').textContent='Play';
   if(queued){queued=false;play()}
  };
  media.preload="auto";media.src=src;media.load();
 }catch{if(ticket===epoch)el('status').textContent='Open the MP3 link to play this recording.'}
}
function seek(time){
 cursor=Math.min(Math.max(0,time),current.duration-.03);
 if(prepared)media.currentTime=cursor;
 draw();
}
function session(item,key){
 if(item===current)return;
 current=item;el('title').textContent=item.song;el('credit').textContent=item.artist;
 el('mode').textContent=item.label;el('seek').max=item.duration;
 el('takes').replaceChildren();el('cues').replaceChildren();
 for(const t of item.takes)button(t.label,()=>selectTake(t,true),'takes').dataset.id=t.id;
 for(const [name,t] of item.cues)button(name,()=>{seek(t);play()},'cues');
 for(const b of el('queue').children)b.setAttribute('aria-current',String(b.dataset.id===item.id));
 selectTake(item.takes.find(t=>t.id===key)||item.takes[0],false);
}
media.addEventListener('timeupdate',()=>{if(prepared&&!media.seeking){cursor=media.currentTime;draw()}});
media.onplaying=()=>{el('play').textContent='Pause';el('status').textContent=take.label+' · Playing'};
media.onpause=()=>{el('play').textContent='Play';if(prepared)el('status').textContent=take.label+' · Paused'};
media.onended=()=>seek(0);
media.onerror=()=>{el('status').textContent='Audio unavailable. Try the direct MP3 link.'};
el('play').onclick=()=>{if(queued){queued=false;el('play').textContent='Play'}else if(media.paused)play();else media.pause()};
el('seek').oninput=e=>seek(Number(e.target.value));
window.addEventListener('resize',draw);
for(const [i,s] of sessions.entries()){
 const b=button('',()=>session(s),'queue');b.className="entry";b.dataset.id=s.id;
 b.innerHTML='<span class="number"></span><span><strong></strong><br><span class="small"></span></span><span class="duration"></span>';
 b.querySelector('.number').textContent=String(i+1).padStart(2,"0");
 b.querySelector('strong').textContent=s.song;b.querySelector('.small').textContent=s.artist;b.querySelector('.duration').textContent=clock(s.duration);
}
const [start,version]=location.hash.slice(1).split('/');
session(sessions.find(s=>s.id===start)||sessions[0],version);
