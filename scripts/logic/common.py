"""カット編集スクリプトの共通部分: 置き場所と音声の読み込み。

素材 audio/material/{N}_hide.wav, {N}_hoshi.wav, {N}_mix.wav
作業 audio/material/{N}_cut/   （git 管理外。途中のデータはすべてここに置く）
"""
import os, sys, json
import numpy as np

SR = 48000
TRACKS = ('hide', 'hoshi')
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
MAT = os.path.join(REPO, 'audio', 'material')
OTHER = {'hide': 'hoshi', 'hoshi': 'hide'}

def wav(path):
    """16bit モノラル wav を memmap で返す（data チャンクを探す）"""
    b = open(path, 'rb').read(4096); i = b.find(b'data')
    return np.memmap(path, dtype='<i2', mode='r', offset=i + 8)

def src(n, t):
    """素材の wav（t = hide | hoshi | mix）"""
    return os.path.join(MAT, f'{n}_{t}.wav')

def work(n, *p):
    """作業フォルダの中のパス。フォルダは必要なら作る"""
    d = os.path.join(MAT, f'{n}_cut'); os.makedirs(d, exist_ok=True)
    return os.path.join(d, *p)

def ep():
    """コマンドラインの最初の引数を回の番号として返す"""
    if len(sys.argv) < 2 or not sys.argv[1].isdigit(): sys.exit(f'使い方: python3 {os.path.basename(sys.argv[0])} 回の番号 ...')
    return sys.argv[1]

def load(path): return json.load(open(path))
def save(obj, path): json.dump(obj, open(path, 'w'), ensure_ascii=False, indent=0)
def tc(x): return f"{int(x // 60)}:{x % 60:05.2f}"
