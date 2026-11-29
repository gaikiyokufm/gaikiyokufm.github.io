"""音量の包絡線と正規化相互相関（同期のずれを測る道具）"""
import numpy as np
from scipy.signal import fftconvolve
from common import SR, wav   # wav はほかのスクリプトがここから import していた名残

def env(x, fr=100):
    hop = SR // fr; n = len(x) // hop
    e = np.empty(n, np.float32)
    for i in range(0, n, 100000):
        seg = x[i*hop:min(n, i+100000)*hop].astype(np.float32)
        e[i:i+len(seg)//hop] = np.log10((seg.reshape(-1, hop)**2).mean(1) + 1e2)
    return e

def ncc(a, b):
    """短い a を長い b の中で滑らせた正規化相関"""
    a = (a - a.mean()) / (a.std() + 1e-9)
    c = fftconvolve(b, a[::-1], mode='valid')
    s = np.convolve(b, np.ones(len(a)), 'valid'); s2 = np.convolve(b*b, np.ones(len(a)), 'valid')
    sd = np.sqrt(np.maximum(s2 - s*s/len(a), 1e-9))
    return c / sd / np.sqrt(len(a))
