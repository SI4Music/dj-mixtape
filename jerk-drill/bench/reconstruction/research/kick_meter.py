"""A MIDI-labelled kick probe with performer-disjoint fitting, validation and testing."""
import argparse
import json
from pathlib import Path

import mido
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from audio_common import SR,RATE,STEP,channels,db,decode,legacy,match,mono8,save,table


def labels(path):
    now=0.;notes=[]
    for message in mido.MidiFile(path):
        now+=message.time
        if message.type=='note_on' and message.velocity and message.note in (35,36):
            notes.append(now)
    return np.array(notes,dtype='float64')


def bass_challenge(n,seed,level):
    """A separately generated gliding and rearticulated bass part, with no kick events."""
    rng=np.random.default_rng(seed)
    sustain=np.zeros(n,'float32')
    p=int(.14*RATE)
    while p<n:
        length=int(rng.uniform(.13,.61)*RATE); t=np.arange(min(length,n-p))/RATE
        f=rng.choice([32.7,36.71,41.20,43.65,49.,55.,61.74,65.41])
        bend=rng.choice([0,0,3,-5])
        ph=2*np.pi/RATE*np.cumsum(f*2**(bend/12*np.clip(t/max(length/RATE,.01),0,1)))
        a=rng.uniform(.010,.080)
        env=np.minimum(1,t/a)*np.clip((length/RATE-t)/.055,0,1)*np.exp(-t*1.8)
        sustain[p:p+len(t)]=(.90*np.sin(ph)+.24*np.sin(2*ph)+.11*np.sin(3*ph))*env
        p+=length+int(rng.uniform(.012,.16)*RATE)
    return sustain*(level/max(np.sqrt(np.mean(sustain**2)),1e-6))


def embeddings(mono):
    energy=channels(mono)
    lev=np.maximum(db(energy)-np.percentile(db(energy),90,axis=0),-46).astype('float32')
    offsets=np.array([-8,-3,0,3,6,11,18])
    padded=np.pad(lev,((8,18),(0,0)),mode='edge')
    views=[padded[8+i:8+i+len(lev)] for i in offsets]
    return np.concatenate([*views, views[3]-views[0], views[4]-views[1],views[5]-views[3]],axis=1)


class Meter:
    def __init__(self,model):
        self.mean=np.asarray(model['mean'],'float32');self.scale=np.asarray(model['scale'],'float32')
        self.weights=np.asarray(model['weights'],'float32')
        self.bias=model['bias'];self.threshold=model['threshold']

    def prob(self,f):
        return expit(((f-self.mean)/self.scale)@self.weights+self.bias)

    def hits(self,p,threshold=None):
        score=gaussian_filter1d(p,.65)
        peaks=find_peaks(score,height=self.threshold if threshold is None else threshold,distance=12,prominence=.11)[0]
        return (peaks+.5)*STEP

    def detect(self,mono):
        return self.hits(self.prob(embeddings(mono)))


def trimmed(hits,duration):
    return hits[(hits>=.10)&(hits<duration-.10)]


def run(corpus,out):
    import soxr
    manifest=json.loads((corpus/'manifest.json').read_text());material=[];train_x=[];train_y=[]
    for item in manifest['episodes']:
        folder=corpus/item['local_id']
        x=decode(folder/'kit.wav');dry=mono8(x);gold=trimmed(labels(folder/'events.mid'),len(dry)/RATE)
        seed=int(item['local_id'][:8],16)
        bed=bass_challenge(len(dry),seed,np.sqrt(np.mean(dry**2))*.95)
        for name,a in [('drum_kit',dry),('kit_plus_bass',dry+bed),('bass_only',bed)]:
            truth=gold if name!='bass_only' else np.empty(0)
            f=embeddings(a)
            duration=len(a)/RATE
            if item['role']=='training':
                sample=np.arange(len(f));t=(sample+.5)*STEP
                if len(truth):
                    indices=np.searchsorted(truth,t)
                    distance=np.minimum(abs(t-truth[np.clip(indices-1,0,len(truth)-1)]),abs(t-truth[np.clip(indices,0,len(truth)-1)]))
                else:distance=np.full(len(f),1.)
                pos=distance<=.010
                neg=(distance>.028)&(sample%(7 if name!='bass_only' else 20)==0)
                mask=(pos|neg)&(t>.1)&(t<duration-.1)
                train_x.append(f[mask]);train_y.append(pos[mask])
            else:
                if name=='drum_kit':
                    old=legacy(x)
                else:
                    z=soxr.resample(bed,RATE,SR)
                    z=np.pad(z,(0,max(0,len(x)-len(z))))[:len(x)]
                    old=legacy(x+z[:,None] if name=='kit_plus_bass' else z[:,None])
                material.append((item,name,duration,truth,f,old))
    features=np.concatenate(train_x);targets=np.concatenate(train_y)
    sc=StandardScaler().fit(features)
    classifier=LogisticRegression(C=.15,max_iter=350,class_weight='balanced',random_state=8)
    classifier.fit(sc.transform(features),targets)
    model=dict(mean=sc.mean_.tolist(),scale=sc.scale_.tolist(),weights=classifier.coef_[0].tolist(),
               bias=float(classifier.intercept_[0]),threshold=.50)
    meter=Meter(model)
    bank=[(item,name,dur,gold,meter.prob(f),old) for item,name,dur,gold,f,old in material]
    def objective(th):
        vals=[]
        for item,name,dur,g,p,_ in bank:
            if item['role']!='validation':continue
            h=trimmed(meter.hits(p,th),dur)
            if name=='bass_only':vals.append(max(0,1-2*len(h)/dur))
            else:vals.append(match(g,h,.020)['f1'] or 0)
        return float(np.mean(vals))
    grid=[round(float(t),2) for t in np.arange(.35,.951,.05)]
    scores=[objective(t) for t in grid]
    model['threshold']=grid[int(np.argmax(scores))];model['validation_grid']=dict(zip(grid,scores))
    model['feature_step_ms']=5;model['midi_kick_notes']=[35,36]
    save(out/'kick-model.json',model);meter=Meter(model)
    results=[]
    for item,name,dur,g,p,old in bank:
        for kind,h in [('legacy_low_peak',old),('labelled_kick_probe',meter.hits(p))]:
            for ms in (20,50):
                results.append(dict(performance=item['id'],drummer=item['drummer'],role=item['role'],condition=name,
                                    detector=kind,tolerance_ms=ms,duration_s=round(dur,3),**match(g,trimmed(h,dur),ms/1000)))
    table(out/'kit-calibration.csv',results)
    table(out/'kit-manifest.csv',[{k:v for k,v in i.items() if k!='local_id'} for i in manifest['episodes']])
    print('Training frames',len(targets),'threshold',model['threshold'],'validation performances',len(set(i['id'] for i,_,_,_,_,_ in bank if i['role']=='validation')))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('corpus','out'):parser.add_argument('--'+k,type=Path,required=True)
    a=parser.parse_args();run(a.corpus,a.out)
