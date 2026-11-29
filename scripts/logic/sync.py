"""星川さんの録音と mix のずれ（mix = hoshi + lag）の地図を作る。
mix から hide を引いた残り（= hoshi のリモート音声）と hoshi のローカル録音を合わせる。
星川さんの PC は音飛びして途中でずれが変わるので、区間ごとに測る。

使い方: python3 sync.py N [--from 秒 --to 秒]
出力: {N}_cut/sync_coarse.txt（10秒ごと、hoshi時刻 lag 相関 2番目の相関）
      {N}_cut/sync.txt       （1秒ごと、hoshi時刻 lag 相関。相関 > 0.6 の行を units.py が使う）
45分の回で数分かかる。
"""
import sys, argparse
import numpy as np
from scipy.signal import fftconvolve, butter, sosfiltfilt
from common import SR, wav, src, work, ep
from lagscan import env, ncc

n = ep()
ap = argparse.ArgumentParser(); ap.add_argument('n'); ap.add_argument('--from', dest='t0', type=float, default=0)
ap.add_argument('--to', dest='t1', type=float, default=1e9); a = ap.parse_args()
h = wav(src(n, 'hide')); m = wav(src(n, 'mix')); s = wav(src(n, 'hoshi'))

# 1) 粗く: 20秒の包絡線を mix 全体から探す
L = min(len(h), len(m))
ref = (m[:L].astype(np.int32) - h[:L].astype(np.int32)).astype(np.float32)
fr = 100; er = env(ref, fr); es = env(s, fr); win = 20
coarse = []
for t0 in np.arange(0, len(es)/fr - win, 10):
    x = es[int(t0*fr):int((t0+win)*fr)]
    if x.std() < 0.15: continue          # 無音
    r = ncc(x, er); k = int(np.argmax(r))
    r2 = r.copy(); r2[max(0, k-200):k+200] = -9
    coarse.append((t0, k/fr - t0, float(r[k]), float(r2.max())))
with open(work(n, 'sync_coarse.txt'), 'w') as f:
    for c in coarse: f.write('%8.1f %9.2f %.2f %.2f\n' % c)
C = [(t, lg) for t, lg, q, q2 in coarse if q - q2 > 0.15]   # 2番目の候補よりはっきり良いものだけ
assert C, '粗い同期が取れない'

# 2) 細かく: 2秒の波形（声の帯域）を、粗いずれの ±80ms で合わせる
sos = butter(4, [200, 3400], btype='band', fs=SR, output='sos')
S = 0.08; win = 2.0; hop = 1.0
out = open(work(n, 'sync.txt'), 'w'); good = 0
for t0 in np.arange(max(0, a.t0), min(len(s)/SR - win, a.t1), hop):
    x = s[int(t0*SR):int((t0+win)*SR)].astype(np.float32)
    if x.std() < 200: continue
    lg = min(C, key=lambda c: abs(c[0] - t0))[1]
    i0 = int((t0 + lg - S)*SR); i1 = int((t0 + lg + win + S)*SR)
    if i0 < 0 or i1 > L: continue
    y = m[i0:i1].astype(np.float32) - h[i0:i1].astype(np.float32)
    x = sosfiltfilt(sos, x); y = sosfiltfilt(sos, y)
    c = fftconvolve(y, x[::-1], 'valid'); k = int(np.argmax(np.abs(c)))
    q = abs(c[k]) / (np.linalg.norm(x) * np.linalg.norm(y[k:k+len(x)]) + 1e-9)
    out.write(f"{t0:8.2f} {(i0+k)/SR - t0:10.5f} {q:.3f}\n"); good += q > 0.6
out.close()
# ずれが変わった所（音飛び）を表示
R = [tuple(map(float, l.split())) for l in open(work(n, 'sync.txt'))]; G = [r for r in R if r[2] > 0.6]
print(f'{len(R)} 点のうち相関 > 0.6 が {len(G)} 点')
lags = np.array([g[1] for g in G]); ts = np.array([g[0] for g in G])
med = np.array([np.median(lags[max(0, i-5):i+6]) for i in range(len(lags))])
prev = med[0]; print(f'  hoshi {ts[0]:7.1f}秒〜  lag {prev:+.3f}')
for i in range(1, len(med)):
    if abs(med[i] - prev) > 0.04: print(f'  hoshi {ts[i]:7.1f}秒〜  lag {med[i]:+.3f}'); prev = med[i]
