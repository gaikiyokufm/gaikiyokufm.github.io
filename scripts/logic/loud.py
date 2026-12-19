# 笑い声などで極端に大きくなった所を見つけ、前後の谷で区切って下げるゲインを決める
import numpy as np
SR=48000; H=0.02
def rms(x,a,b):
    n=int(H*SR); s=x[int(a*SR):int(b*SR)].astype(np.float64)/32768; m=len(s)//n
    return 10*np.log10((s[:m*n].reshape(m,n)**2).mean(1)+1e-12)
def find(x,a,b,hot,target=-22.0,search=0.8,dip=-40.0,merge=0.5):
    """[a,b] 内の大きな所 [(s,e,gain_db,ok)]。ok=False は前後に谷が見つからなかった所"""
    r=rms(x,a,b)
    if not len(r): return []
    # 100ms 平均で hot を超える所
    k=5; sm=np.convolve(10**(r/10),np.ones(k)/k,'same'); sm=10*np.log10(sm+1e-12)
    over=sm>hot; out=[]; i=0; n=len(r)
    while i<n:
        if not over[i]: i+=1; continue
        j=i
        while j<n and over[j]: j+=1
        pk=float(np.percentile(r[i:j],95))
        lvl=dip   # 谷とみなす音量（普段の声より十分小さい所）
        # 前後に谷を探す
        lo=i
        while lo>0 and i-lo<search/H and r[lo]>lvl: lo-=1
        hi=j
        while hi<n-1 and hi-j<search/H and r[hi]>lvl: hi+=1
        ok=(lo==0 or r[lo]<=lvl) and (hi==n-1 or r[hi]<=lvl)
        g=int(np.clip(round(target-pk),-15,-3))
        if pk>hot: out.append((a+lo*H,a+(hi+1)*H,g,ok,round(pk,1)))
        i=hi+1
    # 重なりをまとめる
    m=[]
    for s,e,g,ok,pk in out:
        if m and s<=m[-1][1]+merge: m[-1]=(m[-1][0],max(e,m[-1][1]),min(g,m[-1][2]),ok and m[-1][3],max(pk,m[-1][4]))
        else: m.append((s,e,g,ok,pk))
    return m

def clips(x,a,b,full=32767,run=2):
    """[a,b] 内で音が上限に張り付いた所 [(時刻（秒）, 続いたサンプル数)]（run 個以上続くもの）"""
    s=np.abs(x[int(a*SR):int(b*SR)].astype(np.int32))>=full
    if not s.any(): return []
    d=np.diff(np.concatenate([[0],s.astype(np.int8),[0]])); st=np.flatnonzero(d==1); en=np.flatnonzero(d==-1)
    return [(a+(p+q)/2/SR,int(q-p)) for p,q in zip(st,en) if q-p>=run]

def find_clip(x,a,b,target,dip,minrun=480,minor=None,search=0.8,merge=0.3):
    """耳で分かるほど割れている所（上限に張り付いた状態が minrun サンプル=10ms 以上続く所）だけを
    前後の谷で区切る [(s,e,gain_db,ok,pk)]。gain は区切った所の大きさ（95%値）を target まで下げる量（-3〜-12dB）。
    それより短い張り付きは聞いても分からない（82話で最長5msの所をユーザーが聞いて、割れていないと判断）ので
    下げず、minor に (時刻, 最長の張り付き ms) を足すだけにする"""
    c=clips(x,a,b)
    if not c: return []
    grp=[[c[0][0],c[0][0],c[0][1]]]
    for t,k in c[1:]:
        if t-grp[-1][1]<=merge: grp[-1][1]=t; grp[-1][2]=max(grp[-1][2],k)
        else: grp.append([t,t,k])
    if minor is not None: minor+=[(c0,k*1000/SR) for c0,c1,k in grp if k<minrun]
    grp=[g for g in grp if g[2]>=minrun]
    if not grp: return []
    r=rms(x,a,b); n=len(r)
    if not n: return []
    out=[]
    for c0,c1,_ in grp:
        i=min(n-1,int((c0-a)/H)); j=min(n-1,int((c1-a)/H))
        lo=i
        while lo>0 and i-lo<search/H and r[lo]>dip: lo-=1
        hi=j
        while hi<n-1 and hi-j<search/H and r[hi]>dip: hi+=1
        ok=(lo==0 or r[lo]<=dip) and (hi==n-1 or r[hi]<=dip)
        pk=float(np.percentile(r[lo:hi+1],95))
        g=int(np.clip(round(target-pk),-12,-3))
        s,e=a+lo*H,a+(hi+1)*H
        if out and s<=out[-1][1]: out[-1]=(out[-1][0],max(e,out[-1][1]),min(g,out[-1][2]),ok and out[-1][3],max(pk,out[-1][4]))
        else: out.append((s,e,g,ok,pk))
    return out
