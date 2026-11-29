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
