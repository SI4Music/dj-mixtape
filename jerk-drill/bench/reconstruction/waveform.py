"""Check sample identity and the gain-fitted stereo residual on the release timeline."""
import hashlib
import math

import numpy as np
import soundfile as sf


def waveform_check(target, candidate):
    xx=xy=yy=0.
    exact=True
    th,ch=hashlib.sha256(),hashlib.sha256()
    with sf.SoundFile(target) as ref,sf.SoundFile(candidate) as out:
        if (ref.frames,ref.samplerate,ref.channels)!=(out.frames,out.samplerate,out.channels):
            raise ValueError("Waveform timelines or channel layouts differ")
        frames=ref.frames
        for y in ref.blocks(blocksize=65536,dtype="float32",always_2d=True):
            x=out.read(len(y),dtype="float32",always_2d=True)
            exact=exact and np.array_equal(x,y)
            th.update(y.astype("<f4",copy=False).tobytes());ch.update(x.astype("<f4",copy=False).tobytes())
            x=x.astype("float64").ravel();y=y.astype("float64").ravel()
            xx+=float(x@x);xy+=float(x@y);yy+=float(y@y)
    if not xx or not yy:raise ValueError("Silent recording in sample comparison")
    gain=max(0.,xy/xx)
    relative=max(0.,(yy-2*gain*xy+gain*gain*xx)/yy)
    return {"sample_identical":bool(exact),"frames":frames,"target_pcm_sha256":th.hexdigest(),
            "reconstruction_pcm_sha256":ch.hexdigest(),"fitted_positive_gain":round(gain,7),
            "stereo_sample_correlation":round(xy/math.sqrt(xx*yy),6),
            "gain_fitted_residual_db":None if relative==0 else round(10*math.log10(relative),4)}
