import sys,numpy as np
from lagscan import wav,env,ncc,SR
M="/Users/shidetake/git/gaikiyokufm.github.io/audio/material/"
N=sys.argv[1]; tgt=sys.argv[2] if len(sys.argv)>2 else f"{N}_hoshi.wav"
h=wav(M+f"{N}_hide.wav"); m=wav(M+f"{N}_mix.wav")
n=min(len(h),len(m))
ref=(m[:n].astype(np.int32)-h[:n].astype(np.int32)).astype(np.float32)
fr=100; er=env(ref,fr); es=env(wav(M+tgt),fr)
win=20
for t0 in np.arange(0,len(es)/fr-win,10):
    a=es[int(t0*fr):int((t0+win)*fr)]
    if a.std()<0.15: continue
    r=ncc(a,er); k=int(np.argmax(r)); 
    # second best away from k
    r2=r.copy(); r2[max(0,k-200):k+200]=-9; 
    print(f"{t0:8.1f} {k/fr-t0:9.2f} {r[k]:.2f} {r2.max():.2f}")
