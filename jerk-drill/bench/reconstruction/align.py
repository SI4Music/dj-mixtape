"""Map the separated vocal in a released arrangement back to the source performance."""
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.signal import stft
import soxr

RATE = 12000
STEP = .06


def normalize(rows):
    rows = rows - rows.mean(axis=1, keepdims=True)
    return (rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-6)).astype("float32")


def voice_features(audio, rate):
    mono = soxr.resample(audio.mean(axis=1), rate, RATE)
    freq, _, z = stft(mono, RATE, nperseg=2048, noverlap=2048-round(STEP*RATE))
    mag = np.abs(z).astype("float32")
    selected = (freq >= 135) & (freq <= 2800)
    pitches = np.rint(69+12*np.log2(freq[selected]/440)).astype(int) % 12
    narrow = mag[selected]
    peaks = np.maximum(0, narrow - .5*(np.roll(narrow, 2, axis=0)+np.roll(narrow, -2, axis=0)))
    chroma = np.stack([peaks[pitches == note].sum(0) for note in range(12)], axis=1)
    edges = np.geomspace(130, 4800, 15)
    bands = np.stack([mag[(freq >= lo) & (freq < hi)].mean(0) for lo, hi in zip(edges, edges[1:])], axis=1)
    level = 10*np.log10(np.mean(mag[selected]**2, axis=0) + 1e-14)
    weight = np.clip((level - np.percentile(level, 90) + 30)/26, .015, 1).astype("float32")
    return normalize(np.sqrt(chroma+1e-8)), normalize(np.log(bands+5e-5)), weight


def similarities(original, target, index, semitones):
    sc, sb, sw = original
    tc, tb, _ = target
    tonal = np.roll(tc[index], -semitones, axis=1) @ sc.T
    color = tb[index] @ sb.T
    return (.78*tonal + .22*color)*np.sqrt(sw)[None, :]


def window_scores(rows, offsets, weights, speed):
    size = rows.shape[1]
    score = np.zeros(size, dtype="float32")
    weights = weights / max(1e-6, weights.sum())
    for row, delta, weight in zip(rows, np.rint(offsets*speed).astype(int), weights):
        if delta < 0:
            score[-delta:] += weight*row[:size+delta]
        elif delta > 0:
            score[:-delta] += weight*row[delta:]
        else:
            score += weight*row
    return score


def estimate_transform(original, target):
    weights = target[2]
    # Search independent vocal windows across the release. Titles, old cue proposals,
    # target duration and catalogue genre supply no tempo or pitch answer.
    span = np.arange(-32, 33, 3)
    windows = np.array_split(np.arange(35, len(weights)-35), min(17, max(2, len(weights)//95)))
    centers = [int(w[np.argmax(np.convolve(weights, np.ones(31)/31, mode="same")[w])]) for w in windows if len(w)]
    indices = np.asarray(centers)[:, None] + span
    coarse = np.arange(.60, 1.91, .05)

    def search(shifts, speeds):
        best = (-np.inf, 1., 0)
        for shift in shifts:
            matrix = similarities(original, target, indices.ravel(), shift)
            rows = matrix.reshape(len(centers), len(span), -1)
            for speed in speeds:
                maxima = [float(window_scores(r, span, weights[i], speed).max()) for r, i in zip(rows, indices)]
                # Highly altered and instrumental passages should not dictate the common transform.
                quality = float(np.mean(np.sort(maxima)[len(maxima)//4:]))
                if quality > best[0]:
                    best = quality, float(speed), int(shift)
        return best

    _, speed, shift = search(range(-5, 7), coarse)
    return search([shift], np.arange(max(.55, speed-.055), speed+.056, .005))


def articulation(audio, rate):
    mono=soxr.resample(audio.mean(1),rate,RATE)
    f,_,z=stft(mono,RATE,nperseg=512,noverlap=392)
    mag=abs(z)
    edges=(150,350,720,1400,2400,4200)
    level=np.stack([np.log(np.mean(mag[(f>=lo)&(f<hi)]**2,axis=0)+1e-9)
                    for lo,hi in zip(edges,edges[1:])],axis=1)
    return np.clip((level-gaussian_filter1d(level,26,axis=0))/(level.std(0)+.2),-3,3)


def refine_spans(spans, original, target, rate):
    source=articulation(original,rate);ref=articulation(target,rate)
    for span in spans:
        first,last=span["at_s"],span["end_s"]
        if last-first<1.5:continue
        centers=np.arange(first+.58,last-.57,1.5)
        offsets=[]
        for t in centers:
            ids=np.arange(round((t-.55)*100),round((t+.55)*100),2)
            origin=np.rint((span["original_s"]+(ids/100-first)*span["original_seconds_per_target_second"])*100).astype(int)
            if origin[0]<24 or origin[-1]>=len(source)-24 or ids[0]<0 or ids[-1]>=len(ref):
                offsets.append(np.nan);continue
            query=ref[ids];query=query-query.mean(0)
            windows=source[origin[None,:]+np.arange(-21,22)[:,None]]
            windows-=windows.mean(1,keepdims=True)
            corr=(windows*query[None]).sum((1,2))/(np.linalg.norm(query)*np.sqrt((windows**2).sum((1,2)))+1e-8)
            best=int(np.argmax(corr))
            offsets.append((best-21)/100 if corr[best]>=.48 else np.nan)
        valid=np.isfinite(offsets)
        if np.count_nonzero(valid)<2:continue
        fitted=median_filter(np.interp(centers,centers[valid],np.array(offsets)[valid]),size=3)
        span["offset_anchors"]=[[round(float(t),3),round(float(d),3)] for t,d in zip(centers,fitted)]


def map_performance(source_audio, target_audio, rate):
    source, target = voice_features(source_audio, rate), voice_features(target_audio, rate)
    transform_score, speed, shift = estimate_transform(source, target)
    duration = len(target_audio)/rate
    centers = np.arange(0, len(target[2]), 20)
    span = np.arange(-32, 33, 2)
    scores = []
    for center in centers:
        idx = center+span
        valid = (idx>=0) & (idx<len(target[2]))
        idx = idx[valid]
        weights = target[2][idx]
        curve = window_scores(similarities(source,target,idx,shift), span[valid], weights, speed)
        scores.append(curve * min(1., float(weights.mean())/.45))
    scores = np.stack(scores)
    previous = scores[0].copy()
    back = np.zeros(scores.shape, dtype="int32")
    positions = np.arange(len(previous))
    for i in range(1,len(centers)):
        predicted = positions - round((centers[i]-centers[i-1])*speed)
        best_index = int(np.argmax(previous))
        continuation = np.full(len(previous), previous[best_index]-.80, dtype="float32")
        parent = np.full(len(previous), best_index, dtype="int32")
        for error in range(-4, 5):
            candidate = predicted+error
            valid = (candidate>=0) & (candidate<len(previous))
            take = np.flatnonzero(valid)
            offered = previous[candidate[take]]-.038*abs(error)
            use = offered>continuation[take]
            dest = take[use]
            continuation[dest] = offered[use]
            parent[dest] = candidate[dest]
        previous = continuation+scores[i]
        back[i] = parent
    path = np.empty(len(centers), dtype=int)
    path[-1] = np.argmax(previous)
    for i in range(len(centers)-1,0,-1):
        path[i-1] = back[i,path[i]]
    tt = centers*STEP
    offset = path*STEP - speed*tt
    breaks = np.r_[0,np.where(abs(np.diff(offset))>.70)[0]+1,len(tt)]
    spans = []
    for a,b in zip(breaks, breaks[1:]):
        begin = 0 if a==0 else (tt[a-1]+tt[a])/2
        end = duration if b==len(tt) else (tt[b-1]+tt[b])/2
        # A robust linear fit removes frame-to-frame jitter before splicing a vocal.
        local_speed = speed
        if b-a>=4:
            fit = np.polyfit(tt[a:b]-tt[a], path[a:b]*STEP, 1)[0]
            local_speed = float(np.clip(fit, speed*.95, speed*1.05))
        intercept = np.median(path[a:b]*STEP-local_speed*tt[a:b])
        spans.append({"at_s":round(begin,4),"end_s":round(end,4),
                      "original_s":round(float(intercept+begin*local_speed),4),
                      "original_seconds_per_target_second":round(local_speed,6),
                      "vocal_match":round(float(np.median(scores[np.arange(a,b),path[a:b]])),4)})
    refine_spans(spans,source_audio,target_audio,rate)
    return {"global_speed":round(speed,6),"pitch_semitones":shift,"anchor_similarity":round(transform_score,4),
            "spans":spans,"status":"automatic vocal correspondence; lyric confirmation pending"}
