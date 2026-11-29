"""Claude のカット案と、ユーザーが仕上げた .logicx を比べ、どこをどう直したかを書き出す。
次の回の判断基準を直すための材料。

使い方: python3 diff.py N 完成.logicx [--base 案のplaced.json]
出力: {N}_cut/final.json（完成版のリージョン）, {N}_cut/diff.txt
見るのはトラック1・2だけ（3・4はユーザーの保留の置き場）。
"""
import sys, json, argparse, collections
from common import TRACKS, work, load, tc
from logicread import read

ap = argparse.ArgumentParser(); ap.add_argument('n'); ap.add_argument('final'); ap.add_argument('--base'); a = ap.parse_args()
n = a.n
B = load(a.base or work(n, 'placed.json'))
for t in TRACKS:   # genlogic.py と同じ番号（冒頭の無音のリージョンも数える）
    for i, b in enumerate(sorted([b for b in B if b['trk'] == t], key=lambda b: b['pos']), 1): b['name9'] = f'{t}.{i:03d}'
B = [b for b in B if not b.get('silence')]
F = [f for f in read(a.final) if f['tr'] in (1, 2) and f['name'] != '無音']
json.dump(F, open(work(n, 'final.json'), 'w'), ensure_ascii=False)
W = {}
for t in TRACKS:
    J = load(work(n, 'tr', f'{t}.json')); W[t] = [(w['start'], w['end'], w['word']) for s in J['segments'] for w in s.get('words', [])]
def words(t, x0, x1): return ''.join(w[2] for w in W[t] if x0 - 0.05 < (w[0] + w[1])/2 < x1 + 0.05)
def minus(A, Bs):
    res = []
    for u in A:
        cur = [(u['src0'], u['src1'])]
        for v in Bs:
            if v['trk'] != u['trk'] or v['src1'] <= u['src0'] or v['src0'] >= u['src1']: continue
            nxt = []
            for c0, c1 in cur:
                if v['src1'] <= c0 or v['src0'] >= c1: nxt.append((c0, c1)); continue
                if v['src0'] > c0: nxt.append((c0, v['src0']))
                if v['src1'] < c1: nxt.append((v['src1'], c1))
            cur = nxt
        for c0, c1 in cur:
            if c1 - c0 > 0.015:
                kind = '全部' if c0 - u['src0'] < 0.015 and u['src1'] - c1 < 0.015 else '先頭' if c0 - u['src0'] < 0.015 else '末尾' if u['src1'] - c1 < 0.015 else '途中'
                res.append((u['pos'] + c0 - u['src0'], u, kind, c0, c1))
    return sorted(res, key=lambda x: x[0])
out = open(work(n, 'diff.txt'), 'w')
def p(*s): print(*s, file=out)
p(f'案 {len(B)} リージョン {max(b["pos"] + b["src1"] - b["src0"] for b in B)/60:.1f}分 -> 完成 {len(F)} リージョン {max(f["pos"] + f["src1"] - f["src0"] for f in F)/60:.1f}分')
p('\n=== 案から消された音（案の時刻 トラック 案の番号 どこ 秒 名前 | 消えた言葉 / ユニット全体）===')
for pos, u, kind, c0, c1 in minus(B, F):
    p(tc(pos), u['trk'], u['name9'], kind, f'{c1 - c0:.2f}', u.get('name') or '', '|', words(u['trk'], c0, c1) or '(文字なし)', '/', u['text'][:30])
p('\n=== 足された音（完成の時刻 トラック 名前 どこ 秒 | 言葉）===')
for pos, f, kind, c0, c1 in minus(F, B):
    p(tc(pos), f['trk'], f['name'], kind, f'{c1 - c0:.2f}', '|', words(f['trk'], c0, c1) or '(文字なし)')
# 位置: 案と同じ音のリージョンについて、案からのずれ（完成 - 案）の変わり目
M = []
for f in F:
    best = max((b for b in B if b['trk'] == f['trk']), key=lambda b: min(b['src1'], f['src1']) - max(b['src0'], f['src0']))
    if min(best['src1'], f['src1']) - max(best['src0'], f['src0']) <= 0: continue
    M.append(dict(f=f, b=best, d=(f['pos'] - f['src0']) - (best['pos'] - best['src0'])))
p('\n=== ずれの変わり目（完成の時刻 トラック 案の番号 変化 累計 | 言葉）。両トラックで同じ量なら間を詰めた/空けた、片方だけなら重なりをずらした ===')
for t in TRACKS:
    prev = 0
    for m in sorted([m for m in M if m['f']['trk'] == t], key=lambda m: m['f']['pos']):
        if abs(m['d'] - prev) > 0.04: p(tc(m['f']['pos']), t, m['b']['name9'], f"{m['d'] - prev:+.2f}", f"(累計{m['d']:+.2f})", '|', m['b']['text'][:30])
        prev = m['d']
p('\n=== ゲインが変わった所 ===')
for m in M:
    if (m['b'].get('gain') or 0) != m['f']['gain']: p(tc(m['f']['pos']), m['f']['trk'], m['b']['name9'], m['b'].get('gain') or 0, '->', m['f']['gain'], m['b']['text'][:30])
p('\n=== 【要確認】【話題】の行方 ===')
alive = collections.defaultdict(list)
for m in M: alive[id(m['b'])].append(m)
for b in sorted(B, key=lambda b: b['pos']):
    if (b.get('name') or '').startswith(('【要確認】', '【話題】')):
        ms = alive.get(id(b), [])
        p(tc(b['pos']), b['trk'], b['name9'], b['name'], '残した' if ms else '消した', ' '.join(f"ずれ{m['d']:+.2f}" for m in ms), '|', b['text'][:30])
out.close()
print(open(work(n, 'diff.txt')).read())
