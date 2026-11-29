# 79話: 両トラックを無音で区切った「ユニット」を mix 時刻で作り、文字起こしの単語を付ける
import json,numpy as np,bisect
from lagscan import wav
SR=48000; M="/Users/shidetake/git/gaikiyokufm.github.io/audio/material/"
TR="/private/tmp/claude-501/-Users-shidetake-git-gaikiyokufm-github-io/9ab5ffcf-8cde-4510-94c3-c1690df4c67a/scratchpad/tr79/"
R=[tuple(map(float,l.split())) for l in open('fine79b.txt')]; R=[r for r in R if r[2]>0.6]
RH=[r[0] for r in R]
def lag_h(th):  # hoshi local time -> lag (mix = hoshi + lag)
    i=bisect.bisect(RH,th); c=R[max(0,i-1):i+1]
    return min(c,key=lambda r:abs(r[0]-th))[1]
def db100(x):
    hop=480; n=len(x)//hop; out=np.empty(n,np.float32)
    for i in range(0,n,200000):
        seg=x[i*hop:min(n,i+200000)*hop].astype(np.float32)/32768
        out[i:i+len(seg)//hop]=10*np.log10((seg.reshape(-1,hop)**2).mean(1)+1e-12)
    return out
def segs(db,thr=-42,min_gap=0.35,min_len=0.12,pre=0.05,post=0.12):
    # 語尾の弱い声を落とさないよう、-42dB で見つけた区間の両端を、床ノイズ+8dB を下回るまで伸ばす
    floor=float(np.percentile(db[db>-100],10)); low=max(-54.0,floor+8)
    on0=db>thr; on=on0.copy(); n=len(on)
    idx=np.flatnonzero(np.diff(on0.astype(np.int8))==-1)   # 終わり
    for e in idx:
        k=e+1; lim=min(n,k+60)
        while k<lim and db[k]>low: on[k]=True; k+=1
    idx=np.flatnonzero(np.diff(on0.astype(np.int8))==1)    # 始まり
    for st in idx:
        k=st; lim=max(0,st-20)
        while k>lim and db[k]>low: on[k]=True; k-=1
    print('floor',round(floor,1),'low',round(low,1))
    g=int(min_gap*100); out=[]; i=0
    idx=np.flatnonzero(on)
    if not len(idx): return out
    s=idx[0]; e=idx[0]
    for k in idx[1:]:
        if k-e>g: out.append((s,e+1)); s=k
        e=k
    out.append((s,e+1))
    res=[]
    for s,e in out:
        a=max(0,s/100-pre); b=min(n/100,e/100+post)
        if b-a>=min_len:
            if res and a<=res[-1][1]: res[-1][1]=b
            else: res.append([a,b])
    return res
def words(t):
    try: J=json.load(open(TR+f'{t}.json'))
    except FileNotFoundError: return []
    W=[]
    for s in J['segments']:
        for w in s.get('words',[]): W.append((w['start'],w['end'],w['word']))
    return W
H=wav(M+"79_hide.wav"); S=wav(M+"79_hoshi.wav")
dbH=db100(H); dbS=db100(S)
units=[]
for trk,db,x in (('hide',dbH,H),('hoshi',dbS,S)):
    W=sorted(words(trk)); WS=[w[0] for w in W]
    for a,b in segs(db):
        lag=0.0 if trk=='hide' else lag_h((a+b)/2)
        v=db[int(a*100):int(b*100)]
        ws=[w for w in W[bisect.bisect(WS,a-1):bisect.bisect(WS,b+1)] if a-0.05<=(w[0]+w[1])/2<=b+0.05]
        we=max((w[1] for w in W[bisect.bisect(WS,a-1):bisect.bisect(WS,b+0.1)] if w[1]>a and w[0]<b+0.1),default=0)
        if we+0.1>b:   # 文字起こしの最後の単語が区間より後まで続くなら伸ばす（最大0.5秒）
            b=min(we+0.1,b+0.5)
        units.append(dict(trk=trk,src0=round(a,3),src1=round(b,3),t0=round(a+lag,3),t1=round(b+lag,3),lag=lag,
            peak=round(float(v.max()),1),voiced=round(float((v>-42).mean()*(b-a)),2),text=''.join(w[2] for w in ws).strip()))
# 伸ばした端が同じトラックの次のユニットに食い込まないようにする（同じ音が2回鳴るのを防ぐ）
for t in ('hide','hoshi'):
    L=sorted([u for u in units if u['trk']==t],key=lambda u:u['src0'])
    for a,b in zip(L,L[1:]):
        if a['src1']>b['src0']:
            d=a['src1']-b['src0']; a['src1']=b['src0']; a['t1']=round(a['t1']-d,3)
units.sort(key=lambda u:u['t0'])
for i,u in enumerate(units): u['id']=i
json.dump(units,open('units79.json','w'),ensure_ascii=False,indent=0)
# activity in mix time (100Hz) for overlap checks
T=int(2930*100); act={'hide':np.zeros(T,bool),'hoshi':np.zeros(T,bool)}
act['hide'][:len(dbH)]=dbH[:T]>-42
for u in units:
    if u['trk']=='hoshi':
        a=dbS[int(u['src0']*100):int(u['src1']*100)]>-42; i=int(round(u['t0']*100)); act['hoshi'][i:i+len(a)]=a[:max(0,T-i)]
np.savez('act79.npz',**act)
print(len(units),'units',sum(u['trk']=='hide' for u in units),'hide')
