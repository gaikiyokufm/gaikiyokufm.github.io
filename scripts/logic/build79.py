# 79話のカット案: units79.json + decisions79.json -> FCPXML とレポート
import json,re,numpy as np,collections
from fcpxml import write, SR
M="/Users/shidetake/git/gaikiyokufm.github.io/audio/material/"
U=json.load(open('units79.json')); D=json.load(open('decisions79.json'))
act=np.load('act79.npz'); ACT={k:act[k] for k in ('hide','hoshi')}
OTHER={'hide':'hoshi','hoshi':'hide'}
AIZ=set('はい うん ええ えー そう そうそう そうね そうですね そうなんだ そうなんですね なるほど へー へえ ああ あー おお おー ほう ほー いいね いいですね たしかに 確かに うんうん はいはい ね ねー まあ ふーん ふん んー うーん おーい ほんとに 本当に まじか マジか'.split())
def norm(s): return re.sub(r'[、。,.!?！？\s…ー〜]','',s)
BASE=sorted({norm(a) for a in AIZ}|{'あ','う','え','お','ん','へ','ほ','なるほどね','そうなんだ','ほんと','本当','すげ','まじで','マジで','確かにな','いいね'},key=len,reverse=True)
def is_aiz(u):
    t=norm(u['text'])
    if not t: return False
    if u['t1']-u['t0']>1.6: return False
    for b in BASE: t=t.replace(b,'')
    return t==''
def other_speaking(u,win=1.5,need=0.25):
    o=ACT[OTHER[u['trk']]]; a=int(u['t0']*100); b=int(u['t1']*100)
    before=o[max(0,a-int(win*100)):a].sum()/100; after=o[b:b+int(win*100)].sum()/100; during=o[a:b].sum()/100
    return (before>=need and after>=need) or during>=0.5*(u['t1']-u['t0'])
S0,S1=D['show']
for k,(a,b) in D.get('trim',{}).items():   # ユニットの端を mix 時刻で切り詰める
    u=next(x for x in U if x['id']==int(k))
    if a is not None: u['src0']+=a-u['t0']; u['t0']=a
    if b is not None: u['src1']-=u['t1']-b; u['t1']=b
# 無音で区切ったとき切れ目なく続いている（伸ばした端を次の頭で止めた）文字なしの断片は、隣の発言にくっつける。
# 弱い語尾（「気がす|る」）や弱い頭が、文字なし＝雑音として消されるのを防ぐ
MAN=set(D.get('drop',[]))|set(D.get('keep',[]))
merged=set(); MERGELOG=[]
for t in ('hide','hoshi'):
    L=sorted([u for u in U if u['trk']==t],key=lambda u:u['src0'])
    i=0
    while i<len(L)-1:
        a,b=L[i],L[i+1]
        if b['src0']-a['src1']<0.02 and not (a['id'] in MAN or b['id'] in MAN) and bool(norm(a['text']))!=bool(norm(b['text'])):
            if norm(a['text']):   # 後ろの文字なしを前へ
                d=b['src1']-a['src1']; a['src1']=b['src1']; a['t1']=round(a['t1']+d,3); keep_,gone=a,b
            else:                 # 前の文字なしを後ろへ
                d=b['src0']-a['src0']; b['src0']=a['src0']; b['t0']=round(b['t0']-d,3); keep_,gone=b,a
            keep_['peak']=max(a['peak'],b['peak']); keep_['voiced']=round(a['voiced']+b['voiced'],2)
            merged.add(gone['id']); MERGELOG.append((t,keep_['id'],gone['id'])); L.pop(i if gone is a else i+1)
            continue
        i+=1
U=[u for u in U if u['id'] not in merged]
print("merged",len(MERGELOG))
def in_ranges(t0,t1,R):
    for r in R:
        if min(t1,r[1])-max(t0,r[0])>0.5*(t1-t0): return r
    return None
log=collections.Counter(); dropped=[]
cand=[]
aiz_seen=collections.Counter()
for u in U:
    if u['t1']<=S0 or u['t0']>=S1: continue
    if u['id'] in D.get('keep',[]): cand.append(u); continue
    if u['id'] in D.get('drop',[]): log['手動で削除']+=1; dropped.append((u,'手動')); continue
    if in_ranges(u['t0'],u['t1'],D['cut']): log['カット範囲']+=1; continue
    if is_aiz(u):
        if other_speaking(u):
            aiz_seen[u['trk']]+=1
            if aiz_seen[u['trk']]%4!=0: log['あいづち削除']+=1; dropped.append((u,'あいづち')); continue
            log['あいづち残す']+=1
    elif not norm(u['text']):
        if other_speaking(u) and u['peak']<-26: log['聞き手の雑音削除']+=1; dropped.append((u,'雑音')); continue
        if u['voiced']<0.3 and u['peak']<-30: log['小さな雑音削除']+=1; dropped.append((u,'雑音')); continue
    cand.append(u)
cand.sort(key=lambda u:u['t0'])
T=int(4000*100); TLV={'hide':np.zeros(T,bool),'hoshi':np.zeros(T,bool)}
G=1.0-0.05-cand[0]['t0']
last_end=-1e9; own_end={'hide':-1e9,'hoshi':-1e9}; own_prev_t1={'hide':None,'hoshi':None}
placed=[]; prev_t1_all=None; checks=[]
def voiced(u):  # voiced frames of u in mix time
    return ACT[u['trk']][int(round(u['t0']*100)):int(round(u['t1']*100))]
for u in cand:
    nat=u['t0']+G
    # pause shortening (nobody speaking)
    if placed and nat>last_end:
        cut_between=any(prev_t1_all<=r[0] and r[1]<=u['t0']+0.5 for r in D['cut'])
        s=nat-last_end+0.17
        if cut_between: tgt=min(s,0.45)
        elif s>=1.5: tgt=0.55+0.15*min(1,(s-1.5)/2)
        elif s>=1.2: tgt=0.85
        else: tgt=s
        G-=(s-tgt); nat=u['t0']+G
    pos=nat
    if own_prev_t1[u['trk']] is not None:
        pos=max(pos,own_end[u['trk']]+min(max(0,u['t0']-own_prev_t1[u['trk']]),0.3))
    v=voiced(u); L=len(v); o=TLV[OTHER[u['trk']]]
    def ov(p):
        i=int(round(p*100)); return int((v & o[i:i+L]).sum())
    if ov(pos)>=15:
        if not norm(u['text']) and u['voiced']<1.0 and u['id'] not in D.get('keep',[]):
            log['重なった雑音削除']+=1; dropped.append((u,'雑音')); continue
        if is_aiz(u) and u['id'] not in D.get('keep',[]):
            log['重なったあいづち削除']+=1; dropped.append((u,'重なり')); continue
        p=pos; ok=False
        while p<pos+2.0:
            p+=0.05
            if ov(p)==0: ok=True; break
        if ok:
            log['重なりを後ろにずらした']+=1; pos=p+0.08
        else:
            log['重なり残す(要確認)']+=1; u['name']='【要確認】声が重なる'
    i=int(round(pos*100)); TLV[u['trk']][i:i+L]|=v
    u2=dict(u,pos=pos); placed.append(u2)
    own_end[u['trk']]=pos+(u['t1']-u['t0']); own_prev_t1[u['trk']]=u['t1']
    last_end=max(last_end,pos+(u['t1']-u['t0'])); prev_t1_all=u['t1'] if prev_t1_all is None else max(prev_t1_all,u['t1'])
# names
topics=sorted(D.get('topics',[]))
named=set()
for t,title in topics:
    u=min(placed,key=lambda u:abs(u['t0']-t) if u['t0']>=t-0.5 else 1e9)
    u['name']=f"【話題】{title}"; named.add(u['id'])
for u in placed:
    if u.get('name'): named.add(u['id'])
for a,b,why,*trk in D.get('check',[]):
    c=[u for u in placed if u['t1']>a and u['t0']<b and (not trk or u['trk']==trk[0])]
    if c: c[0]['name']=f"【要確認】{why}"; named.add(c[0]['id'])
# 息を吸う音・鼻をすする音を削る（リージョンの端なら端を詰め、途中なら分割してその部分を抜く）
from breath import find as find_breath
from lagscan import wav as _wav
XW={'hide':_wav(M+'79_hide.wav'),'hoshi':_wav(M+'79_hoshi.wav')}
newp=[]
for u in placed:
    runs=find_breath(XW[u['trk']],u['src0'],u['src1'],hf_min=-6,vo_max=0.4,min_len=0.15,gap=0.02)
    if not runs: newp.append(u); continue
    if any(k=='all' for *_,k,vb,va in [(r[0],r[1],r[2],r[3],r[4]) for r in runs]):
        log['息・鼻すすりだけのリージョン削除']+=1; continue
    cuts=[]  # 残す区間を src で
    a=u['src0']; b=u['src1']; keep=[]
    cur=a
    for s_,e_,k,vb,va in runs:
        if k=='head': cur=min(va-0.02,e_+0.01); log['息・鼻すすり(先頭)']+=1
        elif k=='tail': keep.append((cur,max(vb+0.02,s_-0.01))); cur=None; log['息・鼻すすり(末尾)']+=1; break
        else: keep.append((cur,max(vb+0.02,s_-0.01))); cur=min(va-0.02,e_+0.01); log['息・鼻すすり(途中で分割)']+=1
    if cur is not None: keep.append((cur,b))
    for j,(x0,x1) in enumerate(keep):
        if x1-x0<0.05: continue
        v=dict(u); v['pos']=u['pos']+(x0-u['src0']); v['t0']=u['t0']+(x0-u['src0']); v['t1']=u['t1']-(u['src1']-x1)
        v['src0']=x0; v['src1']=x1
        if j>0: v.pop('name',None)
        newp.append(v)
placed=newp
# 笑い声などで極端に大きい所: 前後の谷で区切って、その部分のリージョンのゲインを下げる
from loud import find as find_loud
newp=[]
for u in placed:
    bursts=find_loud(XW[u['trk']],u['src0'],u['src1'],hot=-17)
    if not bursts: newp.append(u); continue
    if any(not b[3] for b in bursts):
        if u['src1']-u['src0']<3.0:
            g=min(b[2] for b in bursts); v=dict(u,gain=g)
            if not v.get('name'): v['name']=f"【音量】{g}dB"
            newp.append(v); log['大きい音(リージョンごと下げた)']+=1
        else:
            u['name']=u.get('name') or '【要確認】大きい音'; newp.append(u); log['大きい音(谷がなく要確認)']+=1
        continue
    cut=[]; cur=u['src0']
    for s_,e_,g,ok,pk in bursts:
        s_=max(s_,u['src0']); e_=min(e_,u['src1'])
        if s_-cur>=0.05: cut.append((cur,s_,0))
        cut.append((s_,e_,g)); cur=e_; log['大きい音(区切って下げた)']+=1
    if u['src1']-cur>=0.05: cut.append((cur,u['src1'],0))
    for j,(x0,x1,g) in enumerate(cut):
        v=dict(u); v['pos']=u['pos']+(x0-u['src0']); v['t0']=u['t0']+(x0-u['src0']); v['t1']=u['t1']-(u['src1']-x1)
        v['src0']=x0; v['src1']=x1
        if j>0: v.pop('name',None)
        if g:
            v['gain']=g
            if not v.get('name'): v['name']=f"【音量】{g}dB"
        newp.append(v)
placed=newp
# 冒頭の無音: 最初のリージョンを 0秒まで前に伸ばす（書き出しで頭の1秒が消えないように）
# 冒頭の無音: 0秒から最初の声までを完全な無音のリージョンで埋める（書き出しで頭の1秒が消えないように）
# 無音の素材は genlogic.py がプロジェクト内の音声の末尾に足す
first=min(placed,key=lambda u:u['pos'])
if first['pos']>0.01:
    placed.append(dict(trk=first['trk'],id=-1,pos=0.0,silence=True,dur=first['pos'],src0=0.0,src1=0.0,t0=0.0,t1=0.0,text='',name='無音'))
cnt=collections.Counter(); clips=[]
for u in placed:
    if u.get('silence'): continue
    cnt[u['trk']]+=1
    nm=u.get('name',f"{u['trk']}.{cnt[u['trk']]:03d}")
    clips.append(dict(asset=u['trk'],offset=u['pos'],start=u['src0'],dur=u['src1']-u['src0'],name=nm,role=u['trk'],lane=-1 if u['trk']=='hide' else -2))
total=max(c['offset']+c['dur'] for c in clips)+1
H=M+'79_hide.wav'; S=M+'79_hoshi.wav'
import subprocess
dur=lambda p: float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p]))
write(M+'79_cut.fcpxml',{'hide':('79_hide',H,dur(H)),'hoshi':('79_hoshi',S,dur(S))},clips,[],total)
def tc(x): return f"{int(x//60)}:{x%60:04.1f}"
with open('report79.txt','w') as f:
    f.write(f"本編 mix {tc(S0)}〜{tc(S1)} ({(S1-S0)/60:.1f}分) -> 完成 {total/60:.1f}分\n")
    for k,v in log.items(): f.write(f"{k}: {v}\n")
    f.write("\n話題の頭:\n")
    for u in placed:
        if u.get('name','').startswith('【話題】'): f.write(f"  {tc(u['pos'])} {u['name']}\n")
    f.write("\n音量を下げた所:\n")
    for u in placed:
        if u.get('gain'): f.write(f"  {tc(u['pos'])} {u['trk']} {u['gain']}dB 「{u['text'][:30]}」\n")
    f.write("\n要確認:\n")
    for u in placed:
        if u.get('name','').startswith('【要確認】'): f.write(f"  {tc(u['pos'])} {u['trk']} {u['name']} 「{u['text'][:40]}」\n")
json.dump([dict(u) for u in placed],open('placed79.json','w'),ensure_ascii=False)
json.dump([dict(u,why=w) for u,w in dropped],open('dropped79.json','w'),ensure_ascii=False)
print(open('report79.txt').read())
