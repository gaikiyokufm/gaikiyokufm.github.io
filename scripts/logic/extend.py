"""ユーザーが編集中の .logicx の複製に、新しいカット案で伸びた端（語尾・頭）を足す。
スクリプトを直して案を作り直したが、ユーザーがもう古い版を編集し始めていたときに使う。

使い方: python3 extend.py 編集中.logicx 古いplaced.json 新しいplaced.json 出力.logicx
- ユーザーが手を入れていない（音源の範囲が古い案と同じ）リージョンだけを伸ばす
- 伸ばすと同じトラックの隣、またはもう一方のトラックの声と重なる所、同じ音を別のリージョンで使っている所は伸ばさず一覧に出す
- 先頭を伸ばすときは、音の位置がずれないようにリージョンの位置も前へ動かす
- 編集中のファイルそのものは変えない
"""
import sys, os, json, struct, subprocess
from logicread import SR, G, load, regions, events, dump, chunks, pdata
src_b, old_p, new_p, dst_b = sys.argv[1:5]
assert not os.path.exists(dst_b), dst_b + ' がもうある'
d, C = load(src_b); R = regions(C); k, E = events(C)
Q = json.load(open(old_p)); P = json.load(open(new_p))
def num(L):
    out = {}
    for t in ('hide', 'hoshi'):
        for i, u in enumerate(sorted([u for u in L if u['trk'] == t], key=lambda u: u['pos']), 1): out[id(u)] = f'{t}.{i:03d}'
    return out
NQ = num(Q)
tg = []   # (古い案のリージョン, head|tail, 秒, 文字)
for u in P:
    if u.get('silence'): continue
    qs = [q for q in Q if q.get('id') == u['id'] and q['trk'] == u['trk'] and not q.get('silence')]
    if not qs: continue
    qa = min(qs, key=lambda x: x['src0']); qb = max(qs, key=lambda x: x['src1'])
    if u['src1'] > qb['src1'] + 0.01 and u['src0'] < qb['src1']: tg.append((qb, 'tail', u['src1'] - qb['src1'], u['text']))
    if u['src0'] < qa['src0'] - 0.01 and u['src1'] > qa['src0']: tg.append((qa, 'head', qa['src0'] - u['src0'], u['text']))
def span(e):
    r = R[(e['grp'], e['idx'])]; return e['pos'], e['pos'] + r['ln']/SR, r['st']/SR, (r['st'] + r['ln'])/SR
LIVE = [e for e in E if e['tr'] in (1, 2) and e['grp'] in G]   # トラック3・4（保留の置き場）は見ない
evb = C[k][2]; done = []; skip = []
for q, kind, dd, text in tg:
    nm = NQ[id(q)]
    cand = [e for e in LIVE if G[e['grp']] == q['trk'] and abs(span(e)[2] - q['src0']) < 0.001 and abs(span(e)[3] - q['src1']) < 0.001]
    if len(cand) != 1: skip.append((nm, kind, dd, text, 'あなたが手を入れたリージョン')); continue
    e = cand[0]; p0, p1, s0, s1 = span(e)
    n0, n1, m0, m1 = (p0, p1 + dd, s0, s1 + dd) if kind == 'tail' else (p0 - dd, p1, s0 - dd, s1)
    a0, a1 = (p1, n1) if kind == 'tail' else (n0, p0)    # 新しく鳴る区間
    if any(x is not e and x['tr'] == e['tr'] and span(x)[0] < n1 - 0.001 and span(x)[1] > n0 + 0.001 for x in LIVE):
        skip.append((nm, kind, dd, text, '同じトラックの隣のリージョンにぶつかる')); continue
    if any(x['tr'] != e['tr'] and span(x)[0] < a1 - 0.05 and span(x)[1] > a0 + 0.05 for x in LIVE):
        skip.append((nm, kind, dd, text, 'もう一方のトラックと重なる')); continue
    if any(x is not e and x['grp'] == e['grp'] and span(x)[2] < m1 - 0.001 and span(x)[3] > m0 + 0.001 for x in LIVE):
        skip.append((nm, kind, dd, text, 'その音を別のリージョンで使っている')); continue
    b = C[R[(e['grp'], e['idx'])]['chunk']][2]
    st = int(round(m0*SR)); ln = int(round((m1 - m0)*SR))
    struct.pack_into('<Q', b, 4, st << 16); struct.pack_into('<Q', b, 0x14, ln << 16)
    R[(e['grp'], e['idx'])].update(st=st, ln=ln)
    if kind == 'head':
        raw = bytearray(e['raw']); raw[2:8] = int(round((18.0 + n0)*1920*65536)).to_bytes(6, 'little')
        evb[e['j']*80:(e['j']+1)*80] = raw; e['raw'] = bytes(raw); e['pos'] = n0
    done.append((nm, kind, dd, text))
blob = dump(d, C)
assert len(blob) == len(d) and len(chunks(blob)) == len(C)
subprocess.run(['cp', '-cR', src_b, dst_b], check=True)
open(pdata(dst_b), 'wb').write(blob)
side = {'head': '先頭', 'tail': '末尾'}
print(f'伸ばした {len(done)}（番号は古い案の番号）')
for nm, kind, dd, text in done: print(f'  {nm} {side[kind]} +{dd:.2f}秒 {text[:20]}')
print(f'伸ばせなかった {len(skip)}')
for nm, kind, dd, text, why in skip: print(f'  {nm} {side[kind]} +{dd:.2f}秒 {text[:20]}  {why}')
