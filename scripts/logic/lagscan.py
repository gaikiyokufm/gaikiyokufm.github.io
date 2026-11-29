import sys,numpy as np
from scipy.signal import resample_poly, fftconvolve
SR=48000
def wav(path):
    b=open(path,'rb').read(4096); i=b.find(b'data'); return np.memmap(path,dtype='<i2',mode='r',offset=i+8)
def env(x,fr=100):
    hop=SR//fr; n=len(x)//hop
    e=np.empty(n,np.float32)
    for i in range(0,n,100000):
        seg=x[i*hop:min(n,i+100000)*hop].astype(np.float32)
        e[i:i+len(seg)//hop]=np.log10((seg.reshape(-1,hop)**2).mean(1)+1e2)
    return e
def ncc(a,b):
    # correlate a (short) within b (long); return normalized corr per lag
    a=(a-a.mean())/(a.std()+1e-9)
    c=fftconvolve(b,a[::-1],mode='valid')
    s=np.convolve(b,np.ones(len(a)),'valid'); s2=np.convolve(b*b,np.ones(len(a)),'valid')
    sd=np.sqrt(np.maximum(s2-s*s/len(a),1e-9))
    return c/sd/np.sqrt(len(a))
def scan(src,ref,win=20,hop=10,search=5,fr=100,init=None):
    """lag such that ref_time = src_time + lag (seconds)"""
    es,er=env(src,fr),env(ref,fr)
    out=[]
    lag=init
    for t0 in np.arange(0,len(es)/fr-win,hop):
        a=es[int(t0*fr):int((t0+win)*fr)]
        if a.std()<0.15: continue  # silence
        sr=search if lag is not None else 600
        c=(lag or 0)
        lo=max(0,int((t0+c-sr)*fr)); hi=min(len(er),int((t0+c+sr+win)*fr))
        if hi-lo<=len(a): continue
        r=ncc(a,er[lo:hi]); k=int(np.argmax(r)); q=float(r[k])
        L=(lo+k)/fr-t0
        if q<0.5 and lag is not None:  # retry wider
            lo=max(0,int((t0+c-60)*fr)); hi=min(len(er),int((t0+c+60+win)*fr))
            r=ncc(a,er[lo:hi]); k=int(np.argmax(r)); q2=float(r[k])
            if q2>q: q=q2; L=(lo+k)/fr-t0
        out.append((t0,L,q))
        if q>0.6: lag=L
    return out
if __name__=='__main__':
    src,ref=wav(sys.argv[1]),wav(sys.argv[2])
    for t0,L,q in scan(src,ref):
        print(f"{t0:8.1f} {L:9.3f} {q:.2f}")
