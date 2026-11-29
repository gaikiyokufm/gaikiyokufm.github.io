"""両トラックの生録音を最後まで文字起こしする（単語ごとの時刻つき）。
使い方: python3 transcribe.py N
出力: {N}_cut/tr/hide.json, hoshi.json（時刻はそれぞれの録音の時刻）
whisper large で 1トラック十数分かかる。できているトラックは飛ばす。
"""
import os, json
import mlx_whisper
from common import REPO, TRACKS, src, work, ep

n = ep()
prompt = open(os.path.join(REPO, 'whisper_prompt.txt')).read()
os.makedirs(work(n, 'tr'), exist_ok=True)
for t in TRACKS:
    o = work(n, 'tr', f'{t}.json')
    if os.path.exists(o): print('skip', o); continue
    r = mlx_whisper.transcribe(src(n, t), path_or_hf_repo='mlx-community/whisper-large-v3-mlx', language='ja',
                               word_timestamps=True, condition_on_previous_text=False, initial_prompt=prompt, verbose=None)
    json.dump(r, open(o, 'w'), ensure_ascii=False); print('done', o)
