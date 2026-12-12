"""Describe broad spectral balance and match it with a bounded, smooth EQ."""
import numpy as np
from scipy.fft import rfft
from scipy.signal import firwin2, oaconvolve, windows

EDGES=np.array([28,90,210,480,1050,2350,5200,10000,19500])


def broad_shape(x,rate):
    n=4096
    starts=np.linspace(0,max(0,len(x)-n),min(320,max(1,len(x)//n))).astype(int)
    block=np.stack([x[i:i+n] for i in starts])
    if block.shape[1]<n:block=np.pad(block,((0,0),(0,n-block.shape[1]),(0,0)))
    spec=np.mean(abs(rfft(block*windows.hann(n,sym=False).astype("float32")[None,:,None],axis=1))**2,axis=(0,2))
    f=np.fft.rfftfreq(n,1/rate)
    power=np.array([spec[(f>=lo)&(f<hi)].sum() for lo,hi in zip(EDGES,EDGES[1:])],dtype=float)
    return 10*np.log10(np.maximum(power/max(power.sum(),1e-12),1e-9))


def broad_eq(x,profile,rate):
    current=broad_shape(x,rate)
    target=np.asarray(profile["octave_band_db"])
    adjustment=np.clip((target-current)*.79,-7,7)
    # Extremely faint bands should not drive a large boost.
    adjustment[(current < -46)&(target < -36)]=0
    freq=np.r_[0,np.sqrt(EDGES[1:]*EDGES[:-1]),rate/2]
    gains=10**(np.r_[adjustment[0],adjustment,adjustment[-1]]/20)
    kernel=firwin2(1025,freq,gains,fs=rate).astype("float32")
    return oaconvolve(x,kernel[:,None],mode="same",axes=0).astype("float32",copy=False)
