"""両トラックを無音で区切った「ユニット」を作り、mix の時刻と文字起こしの単語を付ける。

使い方: python3 units.py N
入力: {N}_cut/sync.txt（sync.py）, {N}_cut/tr/*.json（transcribe.py）
出力: {N}_cut/units.json   ユニットの一覧（id は mix 時刻順。decisions.json はこの id を使う）
      {N}_cut/act.npz      mix 時刻 100Hz の「声がある」フラグ（重なりの判定用）
      {N}_cut/read.txt     読むための全文（id mix時刻 話者 文字）。Claude はこれを読んで decisions.json を書く
      {N}_cut/hints.txt    言い直しの候補（同じ話者が数秒以内に同じ語句を繰り返している所）
      {N}_cut/decisions.json  なければ空のひな形を作る
"""
import os, re, json, bisect
import numpy as np
from common import SR, TRACKS, wav, src, work, ep, save, tc

n = ep()
R = [tuple(map(float, l.split())) for l in open(work(n, 'sync.txt'))]; R = [r for r in R if r[2] > 0.6]
RH = [r[0] for r in R]
def lag_h(th):   # hoshi の録音の時刻 -> lag（mix = hoshi + lag）
    i = bisect.bisect(RH, th); c = R[max(0, i-1):i+1]
    return min(c, key=lambda r: abs(r[0] - th))[1]

def db100(x):
    hop = 480; m = len(x) // hop; out = np.empty(m, np.float32)
    for i in range(0, m, 200000):
        seg = x[i*hop:min(m, i+200000)*hop].astype(np.float32) / 32768
        out[i:i+len(seg)//hop] = 10*np.log10((seg.reshape(-1, hop)**2).mean(1) + 1e-12)
    return out

def segs(db, thr=-42, min_gap=0.35, min_len=0.12, pre=0.05, post=0.12):
    # 語尾の弱い声を落とさないよう、-42dB で見つけた区間の両端を、床ノイズ+8dB を下回るまで伸ばす
    floor = float(np.percentile(db[db > -100], 10)); low = max(-54.0, floor + 8)
    on0 = db > thr; on = on0.copy(); m = len(on)
    for e in np.flatnonzero(np.diff(on0.astype(np.int8)) == -1):    # 終わり（最大0.6秒）
        k = e + 1; lim = min(m, k + 60)
        while k < lim and db[k] > low: on[k] = True; k += 1
    for st in np.flatnonzero(np.diff(on0.astype(np.int8)) == 1):    # 始まり（最大0.2秒）
        k = st; lim = max(0, st - 20)
        while k > lim and db[k] > low: on[k] = True; k -= 1
    print('floor', round(floor, 1), 'low', round(low, 1))
    g = int(min_gap*100); out = []
    idx = np.flatnonzero(on)
    if not len(idx): return out
    s = e = idx[0]
    for k in idx[1:]:
        if k - e > g: out.append((s, e + 1)); s = k
        e = k
    out.append((s, e + 1))
    res = []
    for s, e in out:
        a = max(0, s/100 - pre); b = min(m/100, e/100 + post)
        if b - a >= min_len:
            if res and a <= res[-1][1]: res[-1][1] = b
            else: res.append([a, b])
    return res

def words(t):
    J = json.load(open(work(n, 'tr', f'{t}.json')))
    return sorted((w['start'], w['end'], w['word']) for s in J['segments'] for w in s.get('words', []))

DB = {}; units = []
for t in TRACKS:
    db = DB[t] = db100(wav(src(n, t)))
    W = words(t); WS = [w[0] for w in W]
    prev_b = 0.0
    for a, b in segs(db):
        near = W[bisect.bisect(WS, a - 1):bisect.bisect(WS, b + 1)]
        # 頭: 区間の頭にかかる単語の大半が区間より前にある（＝頭が切れて、その単語が文字から落ちる）なら、
        # その単語の始まりまで伸ばす（最大0.3秒。79話「一人で」の「一」）。whisper の単語の始まりは早めに出がちなので、
        # 単語が区間にかかっているだけでは伸ばさない。伸ばした長さは lead に残し、build.py は無音を詰めるとき声の頭（src0 + lead）で測る
        ws = min((w[0] for w in near if w[0] < a < w[1] and (w[0] + w[1]) / 2 < a and w[0] > prev_b), default=None)
        a0 = a
        if ws is not None: a = min(a, max(ws - 0.02, a - 0.3, prev_b))
        txt = ''.join(w[2] for w in near if a - 0.05 <= (w[0] + w[1]) / 2 <= b + 0.05).strip()
        # 終わり: 区間の後まで続く単語があれば、その終わりまで伸ばす（最大0.5秒）
        we = max((w[1] for w in near if w[1] > a and w[0] < b + 0.1), default=0)
        if we + 0.1 > b: b = min(we + 0.1, b + 0.5)
        lag = 0.0 if t == 'hide' else lag_h((a + b) / 2)
        v = db[int(a*100):int(b*100)]
        units.append(dict(trk=t, lead=round(a0 - a, 3), src0=round(a, 3), src1=round(b, 3), t0=round(a + lag, 3), t1=round(b + lag, 3), lag=lag,
                          peak=round(float(v.max()), 1), voiced=round(float((v > -42).mean() * (b - a)), 2), text=txt))
        prev_b = b
# 伸ばした端が同じトラックの次のユニットに食い込まないようにする（同じ音が2回鳴るのを防ぐ）
for t in TRACKS:
    L = sorted([u for u in units if u['trk'] == t], key=lambda u: u['src0'])
    for x, y in zip(L, L[1:]):
        if x['src1'] > y['src0']:
            d = x['src1'] - y['src0']; x['src1'] = y['src0']; x['t1'] = round(x['t1'] - d, 3)
units.sort(key=lambda u: u['t0'])
for i, u in enumerate(units): u['id'] = i
save(units, work(n, 'units.json'))

# 重なりの判定用: mix 時刻で声がある所
T = int(max(u['t1'] for u in units) + 5) * 100
act = {t: np.zeros(T, bool) for t in TRACKS}
act['hide'][:min(T, len(DB['hide']))] = DB['hide'][:T] > -42
for u in units:
    if u['trk'] == 'hoshi':
        x = DB['hoshi'][int(u['src0']*100):int(u['src1']*100)] > -42; i = int(round(u['t0']*100))
        if i < 0: x, i = x[-i:], 0  # mix の録音開始より前の声（星川さんが先に録り始めた回）
        act['hoshi'][i:i+len(x)] = x[:max(0, T - i)]
np.savez(work(n, 'act.npz'), **act)

with open(work(n, 'read.txt'), 'w') as f:
    for u in units:
        if u['text']: f.write(f"{u['id']:4d} {u['t0']:7.1f} {'H' if u['trk'] == 'hide' else '星'} {u['text']}\n")

# 言い直しの候補: 同じ話者の続くユニットで、前の終わりと後ろの頭に同じ語句（4文字以上）がある
def norm(s): return re.sub(r'[、。,.!?！？\s…ー〜]', '', s)
def common(x, y):
    best = ''
    for i in range(len(x)):
        for j in range(i + len(best) + 1, len(x) + 1):
            if x[i:j] in y: best = x[i:j]
            else: break
    return best
with open(work(n, 'hints.txt'), 'w') as f:
    f.write('# 言い直しの候補（前の id, 後ろの id, mix時刻, 繰り返した語句）。前の言いかけを消し、言い直した方を残すことが多い\n')
    for t in TRACKS:
        L = [u for u in units if u['trk'] == t and norm(u['text'])]
        for x, y in zip(L, L[1:]):
            if y['t0'] - x['t1'] > 6: continue
            c = common(norm(x['text'])[-12:], norm(y['text'])[:15])
            if len(c) >= 4 and not re.fullmatch(r'(そう|はい|うん|ね|なんか|あの|えー|ああ|あー)+', c):
                f.write(f"{x['id']:4d} {y['id']:4d} {tc(x['t0'])} {t} 「{c}」  {x['text'][-20:]} / {y['text'][:20]}\n")

if not os.path.exists(work(n, 'decisions.json')):
    save(dict(show=[None, None], cut=[], drop=[], keep=[], topics=[], check=[], trim={}), work(n, 'decisions.json'))
print(len(units), 'units', sum(u['trk'] == 'hide' for u in units), 'hide ->', work(n, ''))
