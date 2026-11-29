import sys,numpy as np
from scipy.signal import fftconvolve, butter, sosfiltfilt
from lagscan import wav,SR
M="/Users/shidetake/git/gaikiyokufm.github.io/audio/material/"
N=sys.argv[1]; coarse=sys.argv[2]; win=float(sys.argv[3]) if len(sys.argv)>3 else 5; hop=float(sys.argv[4]) if len(sys.argv)>4 else 5
t_from=float(sys.argv[5]) if len(sys.argv)>5 else 0; t_to=float(sys.argv[6]) if len(sys.argv)>6 else 1e9
h=wav(M+f"{N}_hide.wav"); m=wav(M+f"{N}_mix.wav"); s=wav(M+f"{N}_hoshi.wav")
sos=butter(4,[200,3400],btype='band',fs=SR,output='sos')
C=[tuple(map(float,l.split())) for l in open(coarse)]
C=[(t,L) for t,L,q,q2 in C if q-q2>0.15]
def coarse_lag(t):
    return min(C,key=lambda c:abs(c[0]-t))[1]
S=0.08
for t0 in np.arange(max(0,t_from),min(len(s)/SR-win,t_to),hop):
    a=s[int(t0*SR):int((t0+win)*SR)].astype(np.float32)
    if a.std()<200: continue
    L=coarse_lag(t0); i0=int((t0+L-S)*SR); i1=int((t0+L+win+S)*SR)
    if i0<0 or i1>min(len(m),len(h)): continue
    b=m[i0:i1].astype(np.float32)-h[i0:i1].astype(np.float32)
    a=sosfiltfilt(sos,a); b=sosfiltfilt(sos,b)
    c=fftconvolve(b,a[::-1],'valid')
    k=int(np.argmax(np.abs(c)))
    q=abs(c[k])/(np.linalg.norm(a)*np.linalg.norm(b[k:k+len(a)])+1e-9)
    print(f"{t0:8.2f} {(i0+k)/SR-t0:10.5f} {q:.3f}")
