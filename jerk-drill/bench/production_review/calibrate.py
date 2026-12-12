"""Learn a multi-label attack detector, tune on validation only and measure transfer."""
from pathlib import Path
import argparse
import json
import warnings
import numpy as np
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.exceptions import ConvergenceWarning

from audit import extract_drums, actual_notes, times, decode, match, table
from drum_roles import NAMES, RATE, HOP, features, predict, onsets, detect


def electronic(kits, seed):
    # A new, irregular multi-label score for each kit, including rolls and unisons.
    rng = np.random.default_rng(933+seed)
    length = 24
    track = np.zeros((length*RATE,2),np.float32)
    answer = {}
    grid = np.arange(.3,length-.6,60/rng.uniform(95,165)/4)
    for name, density, level in zip(NAMES, (.27,.21,.47), (1.,.72,.38)):
        shot = decode(kits / f"{name}-{seed:02}.wav")
        shot = shot[max(0,np.flatnonzero(abs(shot[:,0])>.04)[0]-12):]
        shot = shot / np.max(abs(shot)) * level
        selected = grid[rng.uniform(size=len(grid))<density]
        answer[name] = []
        for t in selected:
            k = int((t+rng.uniform(-.007,.007))*RATE)
            track[k:k+len(shot)] += shot*rng.uniform(.3,1.)
            answer[name].append(k/RATE)
        answer[name] = np.array(answer[name])
    return track, answer


def tasks(corpus,kits,split):
    for row in json.loads((corpus/"manifest.json").read_text())["episodes"]:
        if row["role"]==split:
            f = corpus/row["local_id"]
            yield "gmd",row["id"],decode(f/"kit.wav"),actual_notes(f/"events.mid")
    for n in {"training":range(12),"validation":range(12,16),"test":range(16,24)}[split]:
        yield "d1d",str(n),*electronic(kits,n)


def train(corpus,kits):
    xs,ys=[],[]
    rng = np.random.default_rng(347)
    for domain,idx,audio,events in tasks(corpus,kits,"training"):
        x,_ = features(audio)
        labels = np.zeros((len(x),3),dtype=bool)
        for i,name in enumerate(NAMES):
            frames = np.rint(events[name]*RATE/HOP).astype(int)
            for j in range(-2,3):
                labels[(frames+j).clip(0,len(x)-1),i]=True
        ids = labels.any(axis=1) | (rng.random(len(x))<.29)
        xs.append(x[ids])
        ys.append(labels[ids])
    x=np.vstack(xs)
    scaler=StandardScaler().fit(x)
    net=MLPClassifier(hidden_layer_sizes=(56,24), random_state=465, batch_size=512,
                      max_iter=24, learning_rate_init=.002)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=ConvergenceWarning)
        net.fit(scaler.transform(x), np.vstack(ys))
    def arr(a):
        return np.round(a.astype(float),6).tolist()
    return dict(version=1, roles=list(NAMES),mean=arr(scaler.mean_),scale=arr(scaler.scale_),
                layers=[dict(weights=arr(w),bias=arr(b)) for w,b in zip(net.coefs_,net.intercepts_)])


def trim(x, dur):
    return x[(x>=.10)&(x<dur-.10)]


def tune(model,corpus,kits):
    streams = []
    for domain,idx,audio,events in tasks(corpus,kits,"validation"):
        streams.append((events,predict(features(audio)[0],model),len(audio)/RATE))
    model["thresholds"]={}
    for i,name in enumerate(NAMES):
        def score(t):
            total, hit = 0,0
            for gold,probs,dur in streams:
                y=trim(onsets(probs[:,i],name,t)*HOP/RATE,dur)
                g=trim(gold[name],dur)
                total+=len(y)+len(g)
                hit+=match(g,y,.02)["hits"]
            return 2*hit/total
        model["thresholds"][name] = max([q/100 for q in range(10,86,5)],key=score)


def test(path,corpus,kits,out):
    rows=[]
    for domain,idx,audio,events in tasks(corpus,kits,"test"):
        for version,proposed in [("old",extract_drums(audio)[0]), ("roles",detect(audio,path))]:
            for name, est in times(proposed).items():
                for ms in (20,50):
                    truth, guess = [trim(x,len(audio)/RATE) for x in (events[name],est)]
                    rows.append(dict(domain=domain,case=idx,version=version,role=name,ms=ms,
                                     **match(truth,guess,ms/1000)))
    table(out/"roles-by-track.csv",rows)
    report = []
    for domain,ver,role,ms in sorted({(r['domain'],r['version'],r['role'],r['ms']) for r in rows}):
        subset = [r for r in rows if (r["domain"],r["version"],r["role"],r["ms"])==(domain,ver,role,ms)]
        a,b,h=[sum(r[k] for r in subset) for k in ("n_reference","n_predicted","hits")]
        report.append(dict(domain=domain,version=ver,role=role,ms=ms,reference=a,predicted=b,
                           hits=h,extra=b-h,missed=a-h,precision=round(h/max(1,b),4),
                           recall=round(h/max(1,a),4),f1=round(2*h/(a+b),4)))
    table(out/"roles.csv",report)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("corpus","kits","out","model"):
        p.add_argument("--"+key, type=Path,required=True)
    args=p.parse_args()
    net=train(args.corpus,args.kits)
    tune(net,args.corpus,args.kits)
    args.model.write_text(json.dumps(net,separators=(",",":"),allow_nan=False)+"\n")
    print(net["thresholds"],flush=True)
    test(args.model,args.corpus,args.kits,args.out)
