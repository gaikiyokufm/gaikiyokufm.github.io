import json,collections
B=json.load(open('base79.json')); F=json.load(open('final79.json'))
def fmt(t): return '%d:%05.2f'%divmod(t,60)
M=[]
for f in F:
    if f['name']=='無音': continue
    best=None;bo=0
    for b in B:
        if b['trk']!=f['trk'] or b.get('silence'): continue
        o=min(b['src1'],f['src1'])-max(b['src0'],f['src0'])
        if o>bo: bo=o;best=b
    if best is None: print('unmatched',f); continue
    dl=(f['pos']-f['src0'])-(best['pos']-best['src0'])
    M.append(dict(f=f,b=best,d=dl))
M.sort(key=lambda m:m['f']['pos'])
prev=None
print('=== 時間のずれが変わった所（同じトラック内） ===')
for t in ('hide','hoshi'):
    L=[m for m in M if m['f']['trk']==t]; p=0
    for m in L:
        if abs(m['d']-p)>0.04: print(t,fmt(m['f']['pos']),m['b']['name9'],'%+.2f'%(m['d']-p),'(累計%+.2f)'%m['d'],m['b']['text'][:25])
        p=m['d']
print('=== ゲイン ===')
for m in M:
    gb=m['b'].get('gain') or 0; gf=m['f']['gain']
    if gb!=gf: print(fmt(m['f']['pos']),m['f']['trk'],m['b']['name9'],gb,'->',gf,m['b']['text'][:30])
print('=== 名前（要確認など）の行方 ===')
names=collections.defaultdict(list)
for m in M: names[id(m['b'])].append(m)
for b in B:
    nm=b.get('name') or ''
    if nm.startswith('【'):
        ms=names.get(id(b),[])
        print(fmt(b['pos']),b['trk'],b['name9'],nm,'残' if ms else '消', ['%+.2f'%m['d'] for m in ms], m['f']['name'] if ms else '', '|',b['text'][:30])
