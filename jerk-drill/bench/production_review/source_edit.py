"""Re-edit original-only stems offline with Rubber Band R3 and a source-time map."""
import argparse
import ctypes as ct
import ctypes.util
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile

SR = 44100
BLOCK = 8192
FINE_STEREO_OFFLINE = 0x20000000 | 0x10000000 | 0x00010000
FLOAT_PTR = ct.POINTER(ct.c_float)
CHANNELS = FLOAT_PTR * 2
STATE = ct.c_void_p
UINT = ct.c_uint


def library():
    lib = ct.CDLL(ctypes.util.find_library("rubberband"))
    signatures = {
        "new": (STATE, UINT, UINT, ct.c_int, ct.c_double, ct.c_double),
        "set_expected_input_duration": (None, STATE, UINT),
        "set_max_process_size": (None, STATE, UINT),
        "set_key_frame_map": (None, STATE, UINT, ct.POINTER(UINT), ct.POINTER(UINT)),
        "study": (None, STATE, CHANNELS, UINT, ct.c_int),
        "process": (None, STATE, CHANNELS, UINT, ct.c_int),
        "available": (ct.c_int, STATE),
        "retrieve": (UINT, STATE, CHANNELS, UINT),
        "get_engine_version": (ct.c_int, STATE),
        "delete": (None, STATE),
    }
    for name, (result, *args) in signatures.items():
        call = getattr(lib, "rubberband_"+name)
        call.restype = result
        call.argtypes = args
    return lib


def pointers(x):
    return CHANNELS(*(c.ctypes.data_as(FLOAT_PTR) for c in x))


def transform(x, frames, src, dst, semitones):
    rb = library()
    x = np.ascontiguousarray(x.T, dtype="float32")
    n = x.shape[1]
    handle = rb.rubberband_new(SR, 2, FINE_STEREO_OFFLINE, frames/n, 2**(semitones/12))
    if not handle or rb.rubberband_get_engine_version(handle)!=3:
        raise RuntimeError("An R3-enabled Rubber Band library is required")
    try:
        rb.rubberband_set_expected_input_duration(handle, n)
        rb.rubberband_set_max_process_size(handle, BLOCK)
        keys = [np.ascontiguousarray(a, dtype=np.uint32) for a in (src, dst)]
        rb.rubberband_set_key_frame_map(handle, len(src), *(a.ctypes.data_as(ct.POINTER(UINT)) for a in keys))
        pieces = []
        tmp = np.empty((2, BLOCK), dtype="float32")
        for phase in (rb.rubberband_study,rb.rubberband_process):
            for i in range(0,n,BLOCK):
                block = x[:,i:i+BLOCK]
                phase(handle, pointers(block), block.shape[1], int(i+BLOCK>=n))
                if phase == rb.rubberband_process:
                    while rb.rubberband_available(handle)>0:
                        count = rb.rubberband_retrieve(handle,pointers(tmp),min(BLOCK,rb.rubberband_available(handle)))
                        pieces.append(tmp[:,:count].copy())
        y = np.concatenate(pieces,axis=1).T
        if abs(len(y)-frames)>SR*.02:
            raise ValueError(f"Stretch duration mismatch {len(y)} / {frames}")
        return np.pad(y[:frames],((0,max(0,frames-len(y))),(0,0)))
    finally:
        rb.rubberband_delete(handle)


def edit(data,score):
    out = np.zeros((score["frames"],2),np.float32)
    mapping=score["source_map"]
    for span in mapping["spans"]:
        start,end=span["at_s"],span["end_s"]
        left=max(0, round((start-.045)*SR))
        right=min(len(out), round((end+.045)*SR))
        knots=np.array(span["offset_anchors"])
        pad=.35
        t=np.r_[left/SR-pad,knots[:,0],right/SR+pad]
        source=span["original_s"]+(t-start)*span["original_seconds_per_target_second"]+np.interp(t,knots[:,0],knots[:,1])
        inp=np.rint(source*SR).astype(int)
        dest=np.rint(t*SR).astype(int)
        if inp[0]<0 or inp[-1]>len(data) or np.any(np.diff(inp)<=0) or np.any(np.diff(dest)<=0):
            raise ValueError("Source map includes non-monotonic or out-of-recording anchors")
        clip=transform(data[inp[0]:inp[-1]],dest[-1]-dest[0],inp[1:-1]-inp[0],dest[1:-1]-dest[0],mapping["pitch_semitones"])
        y=clip[left-dest[0]:right-dest[0]]
        seconds=np.arange(left,right)/SR
        if left:
            y*=np.sin(np.pi/2*np.clip((seconds-start+.045)/.09,0,1))[:,None]**2
        if right<len(out):
            y*=np.sin(np.pi/2*np.clip((end+.045-seconds)/.09,0,1))[:,None]**2
        out[left:right]+=y
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("vocal","music","score","out"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    score=json.loads(a.score.read_text())
    a.out.mkdir(exist_ok=True,parents=True)
    for label,path in (("vocal",a.vocal),("music",a.music)):
        sr,x=wavfile.read(path,mmap=True)
        if sr!=SR or x.ndim!=2 or x.shape[1]!=2 or x.dtype.kind!="f":
            raise ValueError("Use 44.1 kHz floating-point stereo estimates")
        y=edit(x,score)
        wavfile.write(a.out/(label+".wav"),SR,y)
        print(label,len(y),float(np.max(abs(y))),flush=True)
