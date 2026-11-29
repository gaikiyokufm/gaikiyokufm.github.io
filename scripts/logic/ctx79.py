import json,sys
B=[b for b in json.load(open('base79.json')) if not b.get('silence')]; F=json.load(open('final79.json'))
def fmt(t): return '%d:%05.2f'%divmod(t,60)
fin={}
for b in B:
    ms=[f for f in F if f['trk']==b['trk'] and min(b['src1'],f['src1'])-max(b['src0'],f['src0'])>0.02]
    fin[id(b)]=ms
B.sort(key=lambda b:b['pos'])
for nm in sys.argv[1:]:
    i=next(k for k,b in enumerate(B) if b['name9']==nm)
    print('-----',nm)
    for b in B[max(0,i-5):i+5]:
        ms=fin[id(b)]
        st='DEL' if not ms else ' '.join('f%s'%fmt(f['pos']+(b['src0']-f['src0']) if False else f['pos']) for f in ms)
        print(' ',fmt(b['pos']),'-',fmt(b['pos']+b['src1']-b['src0']),b['name9'],st,'|',b['text'][:45])
