# 息を吸う音・鼻をすする音を見つける
# 特徴: 3kHz 以上の成分が 100-1500Hz より強い（声は逆に -15〜-35dB）、ある程度の音量、0.18秒以上続く、
#       声との間に小さな無音の谷がある（谷がない＝子音「す」「し」などの可能性）
import numpy as np
SR = 48000; HOP = 0.02; WIN = 0.04
def frames(x, a, b):
    n = int(WIN*SR); h = int(HOP*SR)
    s = x[int(a*SR):int(b*SR)].astype(np.float64)/32768
    m = (len(s)-n)//h + 1
    if m <= 0: return np.zeros(0), np.zeros(0), np.zeros(0)
    idx = np.arange(n)[None, :] + h*np.arange(m)[:, None]
    F = s[idx]; F = F - F.mean(1, keepdims=True)
    db = 10*np.log10((F**2).mean(1) + 1e-12)
    sp = np.abs(np.fft.rfft(F*np.hanning(n), axis=1))**2; f = np.fft.rfftfreq(n, 1/SR)
    hf = 10*np.log10(sp[:, f > 3000].sum(1)/(sp[:, (f > 100) & (f < 1500)].sum(1) + 1e-12) + 1e-12)
    # 声らしさ: 8kHz に落として 70-400Hz の自己相関の山
    d = F[:, :n - n % 6].reshape(m, -1, 6).mean(2); d = d - d.mean(1, keepdims=True)
    L = d.shape[1]; Fd = np.fft.rfft(d, 2*L, axis=1); ac = np.fft.irfft(np.abs(Fd)**2, axis=1)[:, :L]
    ac = ac/(ac[:, :1] + 1e-12); vo = ac[:, 8000//400:8000//70].max(1)
    return db, hf, vo
def find(x, a, b, min_len=0.18, gap=0.04, hf_min=0.0, vo_max=1.0, hf_max=15.0):
    """[a,b] 内の息・鼻すすりの区間 [(s,e,kind)] を返す。kind = 'head' | 'tail' | 'mid' | 'all'"""
    db, hf, vo = frames(x, a, b)
    if not len(db): return []
    t = a + np.arange(len(db))*HOP + WIN/2
    noisy = (db > -56) & (hf > hf_min) & (vo < vo_max)
    voiced = (db > -46) & (hf < -10) & (vo >= 0.35)
    # 1フレームの途切れは埋める
    nz = noisy.copy(); nz[1:-1] |= noisy[:-2] & noisy[2:]
    out = []; i = 0; n = len(nz)
    vidx = np.flatnonzero(voiced)
    while i < n:
        if not nz[i]: i += 1; continue
        j = i
        while j < n and nz[j]: j += 1
        s, e = t[i]-HOP/2, t[j-1]+HOP/2
        # 高い音だけに極端に偏った短い雑音は「ち」「し」「つ」などの子音（促音の無音の後の「チ」も谷ができるので注意）
        if e - s >= min_len and not voiced[i:j].any() and float(np.median(hf[i:j])) <= hf_max:
            before = vidx[vidx < i]; after = vidx[vidx >= j]
            # 声との間に、はっきりした無音の谷が必要（「〜す」「〜し」の無声の語尾は声から谷なしで続く）
            med = float(np.median(db[i:j])); thr = min(-52.0, med - 12)
            def dip(lo, hi): return lo < hi and db[lo:hi].min() <= thr
            ok_b = (not len(before)) or (s - (t[before[-1]]+HOP/2) >= gap and dip(before[-1]+1, i+1))
            ok_a = (not len(after)) or ((t[after[0]]-HOP/2) - e >= gap and dip(j-1, after[0]))
            if ok_b and ok_a:
                kind = 'all' if not len(vidx) else 'head' if not len(before) else 'tail' if not len(after) else 'mid'
                vb = t[before[-1]]+HOP/2 if len(before) else None
                va = t[after[0]]-HOP/2 if len(after) else None
                out.append((s, e, kind, vb, va))
        i = j
    return out
