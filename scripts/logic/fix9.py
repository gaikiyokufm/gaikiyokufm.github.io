# ユーザーが編集した edit9 の複製に、edit10 で戻した端（語尾・頭）を足す
import json,struct,os,subprocess,sys
from rd import *
SR=48000; G={0:'hide',4:'hoshi'}; GR={'hide':0,'hoshi':4}
SRC='/Users/shidetake/git/gaikiyokufm.github.io/audio/material/79_edit9.logicx'
DST='/Users/shidetake/git/gaikiyokufm.github.io/audio/material/79_edit9_fix.logicx'
assert not os.path.exists(DST)
d,C=load(SRC+'/Alternatives/000/ProjectData')
R=regions(C); k,E=events(C)
body={}
for i,(t,h,b) in enumerate(C):
    if t=='AuRg': body[(u32(h,10),u32(h,14))]=i
Q=json.load(open('placed79_v9.json')); P=json.load(open('placed79.json'))
def num(L):
    out={}
    for t in ('hide','hoshi'):
        for n,u in enumerate(sorted([u for u in L if u['trk']==t],key=lambda u:u['pos']),1): out[id(u)]=f'{t}.{n:03d}'
    return out
NQ=num(Q)
tg=[]
for u in P:
    if u.get('silence'): continue
    qs=[q for q in Q if q.get('id')==u['id'] and q['trk']==u['trk'] and not q.get('silence')]
    if not qs: continue
    qa=min(qs,key=lambda x:x['src0']); qb=max(qs,key=lambda x:x['src1'])
    if u['src1']>qb['src1']+0.01 and u['src0']<qb['src1']: tg.append((qb,'tail',u['src1']-qb['src1'],u['text']))
    if u['src0']<qa['src0']-0.01 and u['src1']>qa['src0']: tg.append((qa,'head',qa['src0']-u['src0'],u['text']))
def span(e):
    r=R[(e['grp'],e['idx'])]; return e['pos'],e['pos']+r['ln']/SR,r['st']/SR,(r['st']+r['ln'])/SR
done=[]; skip=[]
evb=C[k][2]
for q,kind,dd,text in tg:
    nm=NQ[id(q)]
    cand=[e for e in E if G.get(e['grp'])==q['trk'] and abs(R[(e['grp'],e['idx'])]['st']/SR-q['src0'])<0.001 and abs((R[(e['grp'],e['idx'])]['st']+R[(e['grp'],e['idx'])]['ln'])/SR-q['src1'])<0.001]
    if len(cand)!=1: skip.append((nm,kind,dd,text,'あなたが切ったか消したリージョン')); continue
    e=cand[0]; p0,p1,s0,s1=span(e)
    n0,n1,m0,m1=(p0,p1+dd,s0,s1+dd) if kind=='tail' else (p0-dd,p1,s0-dd,s1)
    hit=[x for x in E if x is not e and x['trk']==e['trk'] and span(x)[0]<n1-0.001 and span(x)[1]>n0+0.001]
    if hit: skip.append((nm,kind,dd,text,'隣のリージョンにぶつかる')); continue
    hs=[x for x in E if x is not e and x['grp']==e['grp'] and span(x)[2]<m1-0.001 and span(x)[3]>m0+0.001]
    if hs: skip.append((nm,kind,dd,text,'その音を別のリージョンで使っている')); continue
    # 書き換え
    ci=body[(e['grp'],e['idx'])]; b=C[ci][2]
    st=int(round(m0*SR)); ln=int(round((m1-m0)*SR))
    struct.pack_into('<Q',b,4,st<<16); struct.pack_into('<Q',b,0x14,ln<<16)
    R[(e['grp'],e['idx'])].update(st=st,ln=ln)
    if kind=='head':
        raw=bytearray(e['raw']); p=int(round((18.0+n0)*1920*65536)); raw[2:8]=p.to_bytes(6,'little')
        evb[e['j']*80:(e['j']+1)*80]=raw; e['raw']=bytes(raw); e['pos']=n0
    done.append((nm,kind,dd,text,R[(e['grp'],e['idx'])]['name'],e['trk']))
data=bytearray()
for t,h,b in C:
    h=bytearray(h); struct.pack_into('<Q',h,0x1c,len(b)); data+=h+b
hdr=bytearray(d[:0x18]); struct.pack_into('<I',hdr,0x10,len(data)); blob=bytes(hdr+data)
assert len(blob)==len(d) and len(chunks(blob))==len(C)
subprocess.run(['cp','-cR',SRC,DST],check=True)
open(DST+'/Alternatives/000/ProjectData','wb').write(blob)
print('DONE',len(done))
for x in done: print(' ',x[4],'(edit9での番号',x[0]+')' if x[4]!=x[0] else ')','先頭' if x[1]=='head' else '末尾','+%.2f秒'%x[2],x[3][:15],'trk',x[5])
print('SKIP',len(skip))
for x in skip: print(' ',x[0],'先頭' if x[1]=='head' else '末尾','+%.2f秒'%x[2],x[3][:15],x[4])
