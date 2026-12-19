"""カット案を作る: units.json と decisions.json から、リージョンの並び（placed.json）を決める。

使い方: python3 build.py N
入力: {N}_cut/units.json, act.npz（units.py）, decisions.json（Claude が read.txt を読んで書く）
出力: {N}_cut/placed.json   リージョンの並び（genlogic.py の入力）
      {N}_cut/dropped.json  消したユニットと理由
      {N}_cut/report.txt    ユーザーに渡す報告（話題の頭、音割れで下げた所、要確認）

decisions.json（時刻は mix の秒、id は units.json の id）:
  show    [始まり, 終わり]   本編の範囲。終わりは「ありがとうございました」「お疲れ様です」まで含める
  cut     [[a, b], ...]      まるごと切る範囲（脱線など）
  drop    [id, ...]          手で消すユニット（言い直しの言いかけ、本名、つぶやきなど）
  keep    [id, ...]          自動で消されても残すユニット
  topics  [[時刻, 題], ...]  話題の頭（緑）
  check   [[a, b, 理由] または [a, b, 理由, 'hide'|'hoshi'], ...]  迷った所（赤）
  trim    {id: [新しい始まり|null, 新しい終わり|null]}  ユニットの端を詰める
"""
import re, json, collections
import numpy as np
from common import SR, TRACKS, OTHER, wav, src, work, ep, load, save, tc
from breath import find as find_breath
from loud import find_clip, rms as rms_db

SHIFT_MAX = 3.0   # 重なりを避けるために後ろへずらす上限（秒）。79話でユーザーは 0.4〜2.6秒ずらしていた

n = ep()
U = load(work(n, 'units.json')); D = load(work(n, 'decisions.json'))
act = np.load(work(n, 'act.npz')); ACT = {k: act[k] for k in TRACKS}
assert None not in D['show'], 'decisions.json の show（本編の範囲）を書く'
AIZ = set('はい うん ええ えー そう そうそう そうね そうですね そうなんだ そうなんですね なるほど へー へえ ああ あー おお おー ほう ほー いいね いいですね たしかに 確かに うんうん はいはい ね ねー まあ ふーん ふん んー うーん おーい ほんとに 本当に まじか マジか'.split())
def norm(s): return re.sub(r'[、。,.!?！？\s…ー〜]', '', s)
BASE = sorted({norm(a) for a in AIZ} | {'あ', 'う', 'え', 'お', 'ん', 'へ', 'ほ', 'なるほどね', 'そうなんだ', 'ほんと', '本当', 'すげ', 'まじで', 'マジで', '確かにな', 'いいね'}, key=len, reverse=True)
def is_aiz(u):   # あいづちだけのユニットか
    t = norm(u['text'])
    if not t or u['t1'] - u['t0'] > 1.6: return False
    for b in BASE: t = t.replace(b, '')
    return t == ''
def other_speaking(u, win=1.5, need=0.25):   # 相手が話している最中か
    o = ACT[OTHER[u['trk']]]; a = int(u['t0']*100); b = int(u['t1']*100)
    before = o[max(0, a - int(win*100)):a].sum()/100; after = o[b:b + int(win*100)].sum()/100; during = o[a:b].sum()/100
    return (before >= need and after >= need) or during >= 0.5*(u['t1'] - u['t0'])

S0, S1 = D['show']
KEEP = set(D.get('keep', [])); DROP = set(D.get('drop', []))
for k, (a, b) in D.get('trim', {}).items():   # ユニットの端を mix 時刻で切り詰める
    u = next(x for x in U if x['id'] == int(k))
    if a is not None: u['src0'] += a - u['t0']; u['t0'] = a; u['lead'] = 0
    if b is not None: u['src1'] -= u['t1'] - b; u['t1'] = b

# 無音で区切ったとき切れ目なく続いている（伸ばした端を次の頭で止めた）文字なしの断片は、隣の発言にくっつける。
# 弱い語尾（「気がす|る」）や弱い頭が、文字なし＝雑音として消されるのを防ぐ
merged = set()
for t in TRACKS:
    L = sorted([u for u in U if u['trk'] == t], key=lambda u: u['src0']); i = 0
    while i < len(L) - 1:
        a, b = L[i], L[i+1]
        if b['src0'] - a['src1'] < 0.02 and not ({a['id'], b['id']} & (KEEP | DROP)) and bool(norm(a['text'])) != bool(norm(b['text'])):
            if norm(a['text']):
                d = b['src1'] - a['src1']; a['src1'] = b['src1']; a['t1'] = round(a['t1'] + d, 3); keep_, gone = a, b
            else:
                d = b['src0'] - a['src0']; b['src0'] = a['src0']; b['t0'] = round(b['t0'] - d, 3); b['lead'] = 0; keep_, gone = b, a
            keep_['peak'] = max(a['peak'], b['peak']); keep_['voiced'] = round(a['voiced'] + b['voiced'], 2)
            merged.add(gone['id']); L.pop(i if gone is a else i + 1); continue
        i += 1
U = [u for u in U if u['id'] not in merged]

def in_ranges(t0, t1, R):
    return next((r for r in R if min(t1, r[1]) - max(t0, r[0]) > 0.5*(t1 - t0)), None)
log = collections.Counter(); dropped = []; cand = []; aiz_seen = collections.Counter()
log['断片を隣の発言にくっつけた'] = len(merged)
for u in U:
    if u['t1'] <= S0 or u['t0'] >= S1: continue
    if u['id'] in KEEP: cand.append(u); continue
    if u['id'] in DROP: log['手動で削除'] += 1; dropped.append((u, '手動')); continue
    if in_ranges(u['t0'], u['t1'], D['cut']): log['カット範囲'] += 1; continue
    if is_aiz(u):
        if other_speaking(u):   # 相手の話の途中のあいづちは、4回に1回だけ残す
            aiz_seen[u['trk']] += 1
            if aiz_seen[u['trk']] % 4 != 0: log['あいづち削除'] += 1; dropped.append((u, 'あいづち')); continue
            log['あいづち残す'] += 1
    elif not norm(u['text']):
        if other_speaking(u) and u['peak'] < -26: log['聞き手の雑音削除'] += 1; dropped.append((u, '雑音')); continue
        if u['voiced'] < 0.3 and u['peak'] < -30: log['小さな雑音削除'] += 1; dropped.append((u, '雑音')); continue
    cand.append(u)
cand.sort(key=lambda u: u['t0'])

# 並べる: 無音を詰め、重なりは消すかずらす
T = int(max(u['t1'] for u in U) + 60) * 100; TLV = {t: np.zeros(T, bool) for t in TRACKS}
def lead(u): return u.get('lead', 0)  # リージョンの頭から声の頭まで（units.py が頭を伸ばした分）
G = 1.0 - 0.05 - cand[0]['t0'] - lead(cand[0])          # 最初の声が 1秒に来るように
last_end = -1e9; own_end = {t: -1e9 for t in TRACKS}; own_prev_t1 = {t: None for t in TRACKS}
placed = []; prev_t1_all = None; last_own = {t: None for t in TRACKS}; push = None
def voiced(u): return ACT[u['trk']][int(round(u['t0']*100)):int(round(u['t1']*100))]
for u in cand:   # 位置は声の頭で決め、リージョンはその lead 前から置く
    nat = u['t0'] + lead(u) + G
    if placed and nat > last_end:   # 2人とも話していない間を詰める
        cut_between = any(prev_t1_all <= r[0] and r[1] <= u['t0'] + 0.5 for r in D['cut'])
        s = nat - last_end + 0.17
        if cut_between: tgt = min(s, 0.45)
        elif s >= 1.5: tgt = 0.55 + 0.15*min(1, (s - 1.5)/2)
        elif s >= 1.2: tgt = 0.85
        else: tgt = s
        G -= s - tgt; nat = u['t0'] + lead(u) + G
    if push and u['t0'] < push[1]: nat += push[0]
    pos = nat
    # 元の録音で前の発言がすべて終わってから話し始めた（順番に話した）なら、前の発言が後ろへずれていても、その後に置く
    # （ずらした発言に次の発言が食い込み、順番が入れ替わるのを防ぐ）
    if placed and u['t0'] + lead(u) >= prev_t1_all:
        pos = max(pos, last_end + min(u['t0'] + lead(u) - prev_t1_all, 0.3))
        # 後ろに回した分は、この発言の途中に始まった相手の発言にも引き継ぐ（ほぼ同時に話し始めた相手と順番が入れ替わらないように）
        if pos > nat: push = (pos - nat, u['t1'])
    if own_prev_t1[u['trk']] is not None:
        pos = max(pos, own_end[u['trk']] + min(max(0, u['t0'] + lead(u) - own_prev_t1[u['trk']]), 0.3), own_end[u['trk']] + lead(u))
    pos -= lead(u)
    v = voiced(u); L = len(v); o = TLV[OTHER[u['trk']]]
    def ov(p):
        i = int(round(p*100)); return int((v & o[i:i+L]).sum())
    if ov(pos) >= 15:
        if not norm(u['text']) and u['voiced'] < 1.0 and u['id'] not in KEEP:
            log['重なった雑音削除'] += 1; dropped.append((u, '雑音')); continue
        if is_aiz(u) and u['id'] not in KEEP:
            log['重なったあいづち削除'] += 1; dropped.append((u, '重なり')); continue
        # 相手のリージョンが、こちらの切れ目なく続く発言の途中に割り込んでいるなら、相手の方を後ろへ回す
        # （80話: 星「お|めでとうございます」の間に hide「ありがとうございます」が入り、こちらをずらすと ありがとう→おめでとう になった）
        pr = last_own[u['trk']]; w = last_own[OTHER[u['trk']]]
        if (pr and w and u['t0'] - pr['t1'] < 0.3 and pr['t0'] < w['t0'] < u['t0'] + 0.3 and w['t1'] - w['t0'] <= 3.0
                and w['id'] not in KEEP):
            wv = voiced(w); wi = int(round(w['pos']*100)); o[wi:wi+len(wv)] &= ~wv
            if ov(pos) == 0:
                np_ = pos + (u['t1'] - u['t0']) + 0.08; wi = int(round(np_*100)); o[wi:wi+len(wv)] |= wv
                w['shifted'] = round(w.get('shifted', 0) + np_ - w['pos'], 2); w['pos'] = np_
                own_end[w['trk']] = np_ + (w['t1'] - w['t0']); last_end = max(last_end, own_end[w['trk']])
                log['割り込んだ相手を後ろへ回した'] += 1
            else:
                o[wi:wi+len(wv)] |= wv
    if ov(pos) >= 15:
        p = pos; ok = False
        while p < pos + SHIFT_MAX:
            p += 0.05
            if ov(p) == 0: ok = True; break
        if ok: log['重なりを後ろにずらした'] += 1; u['shifted'] = round(p + 0.08 - pos, 2); pos = p + 0.08
        else: log['重なり残す(要確認)'] += 1; u['name'] = '【要確認】声が重なる'
    i = int(round(pos*100)); TLV[u['trk']][i:i+L] |= v
    placed.append(dict(u, pos=pos)); last_own[u['trk']] = placed[-1]
    own_end[u['trk']] = pos + (u['t1'] - u['t0']); own_prev_t1[u['trk']] = u['t1']
    last_end = max(last_end, pos + (u['t1'] - u['t0'])); prev_t1_all = u['t1'] if prev_t1_all is None else max(prev_t1_all, u['t1'])

# 最初のリージョンは頭を伸ばさない（本編の前の物音が入らないように。冒頭は無音のリージョンで埋める）
u = min(placed, key=lambda u: u['pos'])
if lead(u): u['src0'] += lead(u); u['t0'] += lead(u); u['pos'] += lead(u); u['lead'] = 0

# 名前: 話題の頭と要確認
for t, title in sorted(D.get('topics', [])):
    u = min(placed, key=lambda u: abs(u['t0'] + lead(u) - t) if u['t0'] + lead(u) >= t - 0.5 else 1e9)
    u['name'] = f"【話題】{title}"
for a, b, why, *trk in D.get('check', []):
    c = [u for u in placed if u['t1'] > a and u['t0'] + lead(u) < b and (not trk or u['trk'] == trk[0])]
    if c: c[0]['name'] = f"【要確認】{why}"
    else: print('check に当たるリージョンがない:', a, b, why)

for u in placed:   # ずらしたリージョン（genlogic.py が色を付ける）
    if u.get('shifted') and not u.get('name'): u['name'] = f"【ずらし】+{u['shifted']:.1f}秒"

def piece(u, x0, x1, keep_name):
    v = dict(u); v['pos'] = u['pos'] + (x0 - u['src0']); v['t0'] = u['t0'] + (x0 - u['src0']); v['t1'] = u['t1'] - (u['src1'] - x1)
    v['src0'] = x0; v['src1'] = x1
    if not keep_name: v.pop('name', None)
    return v
X = {t: wav(src(n, t)) for t in TRACKS}
# 息を吸う音・鼻をすする音を削る（リージョンの端なら端を詰め、途中なら分割してその部分を抜く）
newp = []
for u in placed:
    runs = find_breath(X[u['trk']], u['src0'], u['src1'], hf_min=-6, vo_max=0.4, min_len=0.15, gap=0.02)
    if not runs: newp.append(u); continue
    if any(r[2] == 'all' for r in runs): log['息・鼻すすりだけのリージョン削除'] += 1; continue
    keep = []; cur = u['src0']
    for s_, e_, k, vb, va in runs:
        if k == 'head': cur = min(va - 0.02, e_ + 0.01); log['息・鼻すすり(先頭)'] += 1
        elif k == 'tail': keep.append((cur, max(vb + 0.02, s_ - 0.01))); cur = None; log['息・鼻すすり(末尾)'] += 1; break
        else: keep.append((cur, max(vb + 0.02, s_ - 0.01))); cur = min(va - 0.02, e_ + 0.01); log['息・鼻すすり(途中で分割)'] += 1
    if cur is not None: keep.append((cur, u['src1']))
    newp += [piece(u, x0, x1, j == 0) for j, (x0, x1) in enumerate(keep) if x1 - x0 >= 0.05]
placed = newp
# 耳で分かるほど音が割れている所（元の録音で上限に張り付いた状態が 10ms 以上続く所）だけ、前後の谷で区切ってリージョンのゲインを下げる。
# 声の大きさをそろえるのは後処理（Auphonic）でやるので、大きいだけの所は下げない（82話でユーザーの指示）。
# 谷と下げる先は話者ごとの声の大きさから決める（録音レベルは回ごと・人ごとに違う）:
# 谷 = 声のある 20ms の音量の中央値 -8dB、下げる先 = 95% 値
LEVEL = {}
for t in TRACKS:
    r = np.concatenate([rms_db(X[t], u['src0'], u['src1']) for u in placed if u['trk'] == t and not u.get('silence')] or [np.zeros(0)])
    v = r[r > -45]; LEVEL[t] = (float(np.median(v)), float(np.percentile(v, 95))) if len(v) else (-32.0, -23.0)
log_level = {t: f"中央値 {LEVEL[t][0]:.1f} / 95% {LEVEL[t][1]:.1f}" for t in TRACKS}
newp = []; minor_clips = []
for u in placed:
    med, p95 = LEVEL[u['trk']]
    mn = []
    bursts = find_clip(X[u['trk']], u['src0'], u['src1'], target=p95, dip=med - 8, minor=mn)
    minor_clips += [(u['pos'] + t - u['src0'], u['trk'], ms, u['text']) for t, ms in mn]
    if not bursts: newp.append(u); continue
    if any(not b[3] for b in bursts):   # 谷が見つからない
        if u['src1'] - u['src0'] < 3.0:
            g = min(b[2] for b in bursts); v = dict(u, gain=g)
            if not v.get('name'): v['name'] = f"【音割れ】{g}dB"
            newp.append(v); log['音割れ(リージョンごと下げた)'] += 1
        else:
            u['name'] = u.get('name') or '【要確認】音割れ'; newp.append(u); log['音割れ(谷がなく要確認)'] += 1
        continue
    cut = []; cur = u['src0']
    for s_, e_, g, ok, pk in bursts:
        s_ = max(s_, u['src0']); e_ = min(e_, u['src1'])
        if s_ - cur >= 0.05: cut.append((cur, s_, 0))
        cut.append((s_, e_, g)); cur = e_; log['音割れ(区切って下げた)'] += 1
    if u['src1'] - cur >= 0.05: cut.append((cur, u['src1'], 0))
    for j, (x0, x1, g) in enumerate(cut):
        v = piece(u, x0, x1, j == 0)
        if g:
            v['gain'] = g
            if not v.get('name'): v['name'] = f"【音割れ】{g}dB"
        newp.append(v)
placed = newp
# 冒頭の無音: 0秒から最初の声までを完全な無音のリージョンで埋める（書き出しで頭の1秒が消えないように）
# 無音の素材は genlogic.py がプロジェクト内の音声の末尾に足す
first = min(placed, key=lambda u: u['pos'])
if first['pos'] > 0.01:
    placed.append(dict(trk=first['trk'], id=-1, pos=0.0, silence=True, dur=first['pos'], src0=0.0, src1=0.0, t0=0.0, t1=0.0, text='', name='無音'))

total = max(u['pos'] + u['src1'] - u['src0'] for u in placed if not u.get('silence'))
with open(work(n, 'report.txt'), 'w') as f:
    f.write(f"本編 mix {tc(S0)}〜{tc(S1)} ({(S1 - S0)/60:.1f}分) -> 完成 {total/60:.1f}分\n")
    f.write("普段の声の大きさ(dB): " + ", ".join(f"{t} {v}" for t, v in log_level.items()) + "\n")
    for k, v in log.items(): f.write(f"{k}: {v}\n")
    f.write("\n話題の頭:\n")
    for u in sorted(placed, key=lambda u: u['pos']):
        if u.get('name', '').startswith('【話題】'): f.write(f"  {tc(u['pos'])} {u['name']}\n")
    f.write("\n音割れで下げた所:\n")
    for u in sorted(placed, key=lambda u: u['pos']):
        if u.get('gain'): f.write(f"  {tc(u['pos'])} {u['trk']} {u['gain']}dB 「{u['text'][:30]}」\n")
    f.write("\n短い音割れ（10ms 未満。聞いても分からないので下げていない）:\n")
    for p, t, ms, tx in sorted(minor_clips): f.write(f"  {tc(p)} {t} 最長 {ms:.1f}ms 「{tx[:30]}」\n")
    f.write("\n要確認:\n")
    for u in sorted(placed, key=lambda u: u['pos']):
        if u.get('name', '').startswith('【要確認】'): f.write(f"  {tc(u['pos'])} {u['trk']} {u['name']} 「{u['text'][:40]}」\n")
json.dump(placed, open(work(n, 'placed.json'), 'w'), ensure_ascii=False)
json.dump([dict(u, why=w) for u, w in dropped], open(work(n, 'dropped.json'), 'w'), ensure_ascii=False)
print(open(work(n, 'report.txt')).read())
