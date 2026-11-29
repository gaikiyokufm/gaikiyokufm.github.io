import numpy as np
from xml.sax.saxutils import quoteattr as qa
SR=48000
def T(sec): return f"{int(round(sec*SR))}/{SR}s"
def strip_silence(x, t0, t1, thr_db=-42, min_gap=0.35, min_len=0.12, pre=0.05, post=0.12):
    """return list of (start,end) seconds of non-silent parts within [t0,t1] of 16bit array x"""
    hop=480
    seg=x[int(t0*SR):int(t1*SR)].astype(np.float32)/32768
    n=len(seg)//hop
    db=10*np.log10((seg[:n*hop].reshape(n,hop)**2).mean(1)+1e-12)
    on=db>thr_db
    out=[];i=0
    while i<n:
        if on[i]:
            j=i
            while j<n and (on[j] or (j+int(min_gap*100)<n and on[j:j+int(min_gap*100)].any())): j+=1
            s=t0+i/100-pre; e=t0+j/100+post
            if e-s>=min_len: out.append([max(t0,s),min(t1,e)])
            i=j
        else: i+=1
    m=[]
    for s,e in out:
        if m and s<=m[-1][1]: m[-1][1]=max(m[-1][1],e)
        else: m.append([s,e])
    return m
def write(path, assets, clips, markers, total, name="gaikiyoku"):
    """assets: {id:(name,abs_path,duration)}; clips: dict(asset, offset, start, dur, name, role, lane)"""
    L=['<?xml version="1.0" encoding="UTF-8"?>','<!DOCTYPE fcpxml>','<fcpxml version="1.10">',' <resources>',
       '  <format id="fmt" name="FFVideoFormat1080p25" frameDuration="1/25s" width="1920" height="1080"/>']
    for aid,(an,ap,ad) in assets.items():
        L.append(f'  <asset id={qa(aid)} name={qa(an)} start="0s" duration="{T(ad)}" hasAudio="1" hasVideo="0" audioSources="1" audioChannels="1" audioRate="48000">')
        L.append(f'   <media-rep kind="original-media" src={qa("file://"+ap)}/>')
        L.append('  </asset>')
    L+=[' </resources>',f' <library><event name={qa(name)}><project name={qa(name)}>',
        f'  <sequence format="fmt" duration="{T(total)}" tcStart="0s" tcFormat="NDF" audioLayout="stereo" audioRate="48k">','   <spine>',
        f'    <gap name="Gap" offset="0s" start="0s" duration="{T(total)}">']
    for mk in markers:
        tag='chapter-marker' if mk.get('chapter') else 'marker'
        L.append(f'     <{tag} start="{T(mk["t"])}" duration="1/{SR}s" value={qa(mk["text"])}/>')
    for c in sorted(clips,key=lambda c:c['offset']):
        L.append(f'     <asset-clip ref={qa(c["asset"])} lane="{c["lane"]}" offset="{T(c["offset"])}" start="{T(c["start"])}" duration="{T(c["dur"])}" name={qa(c["name"])} audioRole={qa(c["role"])}/>')
    L+=['    </gap>','   </spine>','  </sequence>',' </project></event></library>','</fcpxml>']
    open(path,'w').write('\n'.join(L)+'\n')
