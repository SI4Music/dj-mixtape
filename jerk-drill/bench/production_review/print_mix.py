"""Print the worked chart using only time-edited original stems and fresh drum shots."""
from pathlib import Path
import argparse
import json
import hashlib

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.ndimage import uniform_filter1d, maximum_filter1d

SR=44100
BEAT=60/110
BAR=4*BEAT
UNIT=BAR/16
TAU=2*np.pi


def read(path):
    x,sr=sf.read(path,dtype="float32")
    if sr!=SR or not np.isfinite(x).all():
        raise ValueError(path)
    return x


def filt(x,hz,kind="lowpass",order=2):
    f=signal.butter(order,hz,btype=kind,output="sos",fs=SR)
    return signal.sosfilt(f,x,axis=0).astype("float32")


def level(x,db):
    return x*(10**(db/20)/max(1e-7,np.sqrt(np.mean(x*x))))


def at(bus,seconds,clip,pan=0):
    k=round(seconds*SR)
    n=min(len(clip),len(bus)-k)
    if k<0 or n<=0:
        raise ValueError("Event outside performance")
    x=clip[:n]
    if x.ndim==1:
        x=x[:,None]*np.sqrt([1-pan,1+pan])
    bus[k:k+n]+=x


def curve(n,points):
    x,y=zip(*points)
    return np.interp(np.arange(n)/SR,x,y).astype("float32")[:,None]


def gate(t,duration,attack=.004,release=.032):
    return np.sin(np.pi/2*np.clip(np.minimum(t/attack,(duration-t)/release),0,1))**2


def resample(x,semitones):
    return signal.resample(x, round(len(x)*2**(-semitones/12)), axis=0)


def space(x,size=.8):
    # Early reflections, decorrelated dark late field and predelay.
    y=np.zeros_like(x)
    m=x.mean(axis=1)
    rng=np.random.default_rng(400)
    t=np.arange(round(SR*size))/SR
    for ch in (0,1):
        tail=filt(rng.standard_normal(len(t)),(320,6800),"bandpass")*np.exp(-6*t/size)
        tail*=np.clip(t/.018,0,1)
        tail/=np.sqrt(np.sum(tail**2))
        ir=np.pad(tail,(round((.033+ch*.006)*SR),0))
        for tm,vol in ((.048,.26),(.061,.24),(.088,.16)):
            ir[round((tm+.009*ch)*SR)]+=vol
        y[:,ch]=signal.oaconvolve(m,ir.astype("float32"))[:len(y)]
    return y


def echo(src,step,amount):
    y=np.zeros_like(src)
    x=filt(src,(330,5700),"bandpass")
    for j,g in enumerate((1,.53,.33,.18)):
        i=round(step*(j+1)*SR)
        y[i:]+=x[:-i,::-1 if j%2==0 else 1]*(amount*g)*np.array([1.3,.68][::1 if j%2==0 else -1])
    return y


def performance(vocal,music):
    n=len(vocal)
    # The unfaded lead in the source starts a new phrase in both the solo and the tail.
    v=filt(vocal,100,"highpass")
    v+=.27*filt(v,(2200,6800),"bandpass")
    v-=.10*filt(v,(185,470),"bandpass")
    # A gentle linked compressor for sustained vowels. Smooth sibilants separately.
    env=np.sqrt(np.maximum(1e-9,uniform_filter1d((v*v).mean(1),round(.065*SR))))
    v*=np.minimum(1,(.143/env)**.47)[:,None]
    ess=filt(v,6050,"highpass")
    brightness=np.sqrt(np.maximum(1e-9,uniform_filter1d((ess*ess).mean(1),round(.014*SR))))
    v-=ess*np.clip((brightness-.018)*10,0,.42)[:,None]
    v*=curve(n,[(0,0),(2.36,0),(2.51,.31),(8,.42),(16.3,.55),(19.5,.73),
                (68,.73),(71.09,.74),(71.81,0),(108.91,0),(109.08,.73),(160.5,.73),
                (162,.79),(176.4,.78),(176.8,.72),(195.32,.71),(196.71,0)])
    sx=space(v,1.08)*.103+echo(v,.75*BEAT,.045)
    send=np.zeros_like(v)
    for t in (18.7,26.56,35.54,53.15,70.94,116.06,125.04,142.77,159.92,175.76,195.23):
        i,j=round((t-.33)*SR),round(t*SR)
        send[i:j]=v[i:j]*gate(np.arange(j-i)/SR,.33,.03,.018)[:,None]
    sx+=echo(send,.75*BEAT,.28)
    m=filt(music,132,"highpass")
    m+=(m-m.mean(axis=1,keepdims=True))*.115
    m*=curve(n,[(0,0),(1.63,0),(2.21,.55),(10,.55),(19.4,.68),(71.44,.68),
                (73.28,0),(108.46,0),(109.1,.68),(160.95,.68),(162,.64),(176.82,.71),
                (194.87,.68),(196.33,0)])
    intensity=np.clip(uniform_filter1d(env,round(SR*.12))/.18,0,1)
    m-=.16*filt(m,(1250,4400),"bandpass")*intensity[:,None]
    return v,sx,m


def calendar(e):
    return e["bar"]*BAR+e["slot"]*UNIT+e.get("lag",0)


def solo(vocal,score):
    bus=np.zeros_like(vocal)
    # The same held C4 that enters the first hook becomes a short pitched instrument.
    sample=vocal[round(19.972*SR):round(20.832*SR)].mean(1)
    for e in score["melody"]:
        d=e["gate"]*UNIT
        t=np.arange(round(d*SR))/SR
        a=calendar(e)
        key=e["key"]
        f=440*2**((key-69)/12)
        phase=TAU*f*t
        if e["voice"]=="vowel":
            x=resample(sample,key-60)[:len(t)]
            t=t[:len(x)]
            x=level(filt(x,5800),-21.3)+.044*np.cos(phase[:len(x)]*2)*np.exp(-18*t)
            x=x*gate(t,min(d,len(t)/SR),.013,.058)*(.74+.34*np.exp(-6*t))
        elif e["voice"]=="keys":
            x=.8*np.sin(phase+.82*np.sin(2*phase)*np.exp(-7*t))+.45*np.sin(phase*1.002)+.28*np.sin(phase*1.997)
            x=level(x,-30)*gate(t,d,.082,.21)*(.48+.63*np.exp(-2*t))
        else:
            # A rounded low note carries a second, shorter note at the predicted octave.
            pluck=e["voice"]=="pluck"
            x=np.sin(phase+.68*np.exp(-12*t)*np.sin(2*phase))+.45*np.sin(phase*1.996)
            x+=.3*np.sin(phase*1.006)+.16*np.exp(-9*t)*np.sin(phase*4.01)
            x=level(x,-23 if not pluck else -25)*gate(t,d,.006,.039)*np.exp((-3 if not pluck else -8)*t)
        at(bus,a,x*e["velocity"],e["pan"])
    # Reverse the vowel as an inhale into the vocal. Avoid an unrelated riser.
    for beatbar,gain in ((1,.75),(9,.67),(34,.58),(42,.42),(50,.72),(81,.47)):
        t=np.arange(len(sample))/SR
        at(bus,beatbar*BAR-len(t)/SR-.008,level(sample[::-1],-24)*gain*t**2*gate(t,len(t)/SR,.015,.035),.19)
    # Decorrelated offbeat chord stabs answer the sampled vowel. Suppress the centre.
    shine=np.zeros_like(vocal)
    for e in score["melody"]:
        if e["voice"]!="keys":
            continue
        for j in (2,6,10,14):
            t=np.arange(round(.246*SR))/SR
            freq=440*2**((e["key"]-57)/12)
            channel=[]
            for side in (-1,1):
                ph=TAU*freq*(1+.0045*side)*t+side*e["key"]
                y=sum(np.sin(i*ph+.065*i)*np.exp(-i*t*.86)/i**.67 for i in range(1,min(29,int(15700/freq))))
                channel.append(y)
            x=np.column_stack(channel)*gate(t,.246,.008,.055)[:,None]*np.exp(-6*t[:,None])
            at(shine,calendar(e)+j*UNIT,level(x,-39 if e["bar"]<42 else -37))
    bus+=shine
    melody=bus+echo(bus,.75*BEAT,.22)+.24*space(bus,1.45)
    # A broad upper halo during the solo. Keep the sub and the vowel body central.
    side=.5*(melody[:,0]-melody[:,1])
    wide=filt(side,415,"highpass")*curve(len(bus),[(73,0),(74.18,.95),(106,.95),(109.07,0)])[:,0]
    melody[:,0]+=wide
    melody[:,1]-=wide
    return melody


def drums(kits):
    def sample(kind,k):
        return read(kits/f"{kind}-{k:02}.wav")
    def transient(x,d,peak,decay):
        y=x[:round(SR*d)]
        t=np.arange(len(y))/SR
        y*=np.exp(-decay*t)*gate(t,d,.00034,.02)
        return y/max(abs(y))*peak
    kick=sample("kick",2)
    kick=transient(kick,.161,.31,9.)
    clap=filt(sample("snare",3),1040,"highpass")
    lag=round(SR*.009)
    clap[lag:]+=.39*filt(sample("snare",2),850,"highpass")[:len(clap)-lag]
    hat=filt(sample("hat",2),6000,"highpass")
    tick=filt(sample("hat",0),7200,"highpass")
    return {"kick":kick,"clap":transient(clap,.175,.229,1.2),
            "hat":transient(hat,.093,.385,2.),"edge":transient(tick,.078,.355,2.),
            "rim":transient(sample("snare",7),.081,.118,8.)}


def bass(e):
    d=e["gate"]*UNIT
    t=np.arange(round(d*SR))/SR
    pitch=e["key"]+e["bend"]*np.clip((t-d*.62)/(.29*d),0,1)
    semis=pitch+np.exp(-t/.024)*2.28
    phase=TAU*np.cumsum(440*2**((semis-69)/12))/SR
    if e.get("shape")=="pluck":
        phase+=np.deg2rad({32:300,34:240,31:300,24:90}[e["key"]])
    mid=.35 if not e.get("octave") else 1.57
    y=np.sin(phase)+mid*np.sin(phase*2-.24)+.136*np.sin(phase*3+.06)+.058*np.sin(phase*4)
    envelope=gate(t,d,.009,min(.041,d*.27))*(.78+.33*np.exp(-5*t))
    shape=e.get("shape","hold")
    if shape=="pluck":
        # The loud part lasts about a sixteenth. The tail length follows the root.
        attack=gate(t,d,.004,.013)
        z=np.clip((t-.095)/max(.08,d-.095),0,1)
        envelope=attack*(1+.19*np.exp(-30*t))*(1-z**1.35)**1.6
    elif shape=="reply":
        envelope=gate(t,d,.011,.065)*np.exp(-4.4*t)
    elif shape=="octave":
        octave=np.interp(t/UNIT,[0,4,6,10,12,15.7],[1.1,1.1,.48,.48,1.1,1.1])
        y=(1.45-octave)*np.sin(phase)+octave*np.sin(phase*2-.24)+.25*np.sin(phase*3)
        envelope=gate(t,d,.071,.21)*(.97-.09*np.cos(t*TAU/BEAT))
    return .416*np.tanh(1.25*y)*envelope


def band(score,style,palette):
    n=score["frames"]
    kit=np.zeros((n,2),"float32")
    sub=np.zeros_like(kit)
    for e in score["variations"][style]:
        v=e["velocity"]
        a=calendar(e)
        name=e["voice"]
        if name=="sub":
            at(sub,a,bass(e)*v)
        else:
            shot="edge" if name=="hat" and e["slot"] in (0,3,6) else name
            at(kit,a,palette[shot]*v,e.get("pan",0))
    # Independent left and right air tails soften the repeated centre ticks.
    rng=np.random.default_rng(314)
    for e in score["variations"][style]:
        if e["voice"] not in ("hat","clap"):
            continue
        a=calendar(e)
        d=.14 if e["voice"]=="clap" or e["slot"] in (6,14) else .047
        t=np.arange(round(SR*d))/SR
        air=filt(rng.normal(size=(len(t),2)),(7350,16200),"bandpass")
        air*=gate(t,d,.0008,.022)[:,None]*np.exp(-4.8*t[:,None]/d)
        at(kit,a+.001,air*e["velocity"]*(.196 if 34<=e["bar"]<49 else .135))
    return kit,sub


def master(mix):
    # A sectional low-pass and a stereo-linked lookahead peak guard on the sum.
    blend=curve(len(mix),[(0,0),(161,0),(161.56,1),(176.51,1),(176.74,0)])
    x=mix*(1-blend)+filt(mix,3140,"lowpass",6)*blend
    end=len(mix)/SR
    x*=curve(len(mix),[(0,0),(.003,1),(196,1),(198,.33),(end-.2,0)])
    peak=maximum_filter1d(np.max(abs(x),axis=1),size=round(.018*SR))
    protect=np.minimum(1.,.82/np.maximum(.0001,peak))
    x*=uniform_filter1d(protect,round(.009*SR))[:,None]
    return np.tanh(x*1.19)*.95


def print_session(source,kits,score,out):
    out.mkdir(exist_ok=True,parents=True)
    vocal=read(source/"vocal.wav")
    music=read(source/"music.wav")
    if vocal.shape!=music.shape or vocal.shape!=(score["frames"],2) or score["bpm"]!=110:
        raise ValueError("Wrong edit or bar grid")
    lead,space_,bed=performance(vocal,music)
    motif=solo(vocal,score)
    palette=drums(kits)
    fixed={"lead":lead,"sends":space_,"backing":bed,"motif":motif}
    common=sum(fixed.values())
    files={}
    def write(path,x):
        if not np.isfinite(x).all() or np.max(abs(x))>1.:
            raise ValueError(path)
        dest=out/(path+".wav")
        sf.write(dest,x,SR,subtype="PCM_24")
        files[path]=hashlib.sha256(dest.read_bytes()).hexdigest()
    for name,x in fixed.items():
        write(name,x)
    for style in score["variations"]:
        kit,sub=band(score,style,palette)
        write(style+"-drums",kit)
        write(style+"-bass",sub)
        mix=master(common+kit+sub)
        write(style,mix)
        print(style,len(mix),np.max(abs(mix)),np.std(mix),flush=True)
    (out/"hashes.json").write_text(json.dumps(files,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("score","source","kits","out"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    print_session(a.source,a.kits,json.loads(a.score.read_text()),a.out)
