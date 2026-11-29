import json,collections
B=[u for u in json.load(open('base79.json'))]
F=json.load(open('final79.json'))
U=json.load(open('units79.json')); UD={u['id']:u for u in U}
def fmt(t): return '%d:%05.2f'%divmod(t,60)
def iv(L):  # source intervals per track
    out=collections.defaultdict(list)
    for u in L:
        if u.get('silence') or u.get('name')=='無音': continue
        out[u['trk']].append((u['src0'],u['src1'],u))
    for t in out: out[t].sort(key=lambda x:x[0])
    return out
IB=iv(B); IF=iv(F)
def minus(A,Bs):  # A intervals minus union of Bs
    res=[]
    for a0,a1,u in A:
        cur=[(a0,a1)]
        for b0,b1,_ in Bs:
            if b1<=a0 or b0>=a1: continue
            nxt=[]
            for c0,c1 in cur:
                if b1<=c0 or b0>=c1: nxt.append((c0,c1)); continue
                if b0>c0: nxt.append((c0,b0))
                if b1<c1: nxt.append((b1,c1))
            cur=nxt
        for c0,c1 in cur:
            if c1-c0>0.015: res.append((c0,c1,u,a0,a1))
    return res
def words(t,a,b):
    return ''.join(u['text'] for u in U if u['trk']==t and u['src0']<b and u['src1']>a)
print('=== Claude のリージョンから消えた音 ===')
rm=[]
for t in ('hide','hoshi'):
    for c0,c1,u,a0,a1 in minus(IB[t],IF[t]):
        kind='全部' if c0-a0<0.015 and a1-c1<0.015 else '先頭' if c0-a0<0.015 else '末尾' if a1-c1<0.015 else '途中'
        rm.append((u['pos']+(c0-a0),t,u.get('name9'),kind,c1-c0,u.get('name') or '',u['text'],u['id']))
for x in sorted(rm,key=lambda x:x[0]): print(fmt(x[0]),x[1],x[2],x[3],'%.2f'%x[4],x[5],'|',x[6][:40],x[7])
print('=== 足された音 ===')
for t in ('hide','hoshi'):
    for c0,c1,f,a0,a1 in minus(IF[t],IB[t]):
        kind='全部' if c0-a0<0.015 and a1-c1<0.015 else '先頭' if c0-a0<0.015 else '末尾' if a1-c1<0.015 else '途中'
        us=[(u['id'],u['text']) for u in U if u['trk']==t and u['src0']<c1 and u['src1']>c0]
        print(fmt(f['pos']+(c0-a0)),t,f['name'],kind,'%.2f'%(c1-c0),us)
