# placed79.json -> AAF (2 plain audio tracks, linked to external wavs)
import aaf2,json,subprocess,sys
M="/Users/shidetake/git/gaikiyokufm.github.io/audio/material/"
SR=48000
out=sys.argv[1]
P=json.load(open('placed79.json'))
def meta(p): return json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-show_format','-show_streams',p]))
with aaf2.open(out,'w') as f:
    mm={}; FULL={}; import collections; cnt=collections.Counter()
    for t in ('hide','hoshi'):
        p=M+f'79_{t}.wav'
        mobs=f.content.create_ama_link(p,meta(p))
        mm[t]=mobs[1]; mobs[0].name=f'79_{t}'; FULL[t]=int(float(meta(p)['streams'][0]['duration_ts']))
    comp=f.create.CompositionMob('79_cut'); comp.usage='Usage_TopLevel'; f.content.mobs.append(comp)
    for t,label in (('hide','Hide'),('hoshi','Hoshi')):
        slot=comp.create_sound_slot(edit_rate=SR); slot['SlotName'].value=label
        seq=f.create.Sequence(media_kind='sound'); slot.segment=seq
        cur=0
        for u in sorted([u for u in P if u['trk']==t and not u.get('silence')],key=lambda u:u['pos']):
            st=int(round(u['pos']*SR)); s0=int(round(u['src0']*SR)); ln=int(round((u['src1']-u['src0'])*SR))
            if st>cur: seq.components.append(f.create.Filler('sound',st-cur))
            elif st<cur: ln-= (cur-st); s0+= (cur-st)
            if ln<=0: continue
            cnt[t]+=1
            m=f.create.MasterMob(u.get('name') or f"{t}.{cnt[t]:03d}"); f.content.mobs.append(m)
            sl=m.create_sound_slot(edit_rate=SR); sl.segment=mm[t].create_source_clip(slot_id=1,start=0,length=FULL[t])
            c=m.create_source_clip(slot_id=1,start=s0,length=ln)
            seq.components.append(c); cur=st+ln if st>=cur else cur+ln
print('ok')
