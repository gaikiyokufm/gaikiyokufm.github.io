"""カット案 (placed.json) を AAF に書く。.logicx の直接生成がうまくいかないときの保険。
Logic で読み込むと新しい普通のトラックになり、リージョン名は付くが色は付かない（Logic が色を読まない）。
pyaaf2 が要る（pip install pyaaf2）。

使い方: python3 aaf.py N  -> audio/material/{N}_cut.aaf
"""
import os, json, subprocess, collections
import aaf2
from common import SR, MAT, TRACKS, src, work, ep, load

n = ep(); P = load(work(n, 'placed.json')); out = os.path.join(MAT, f'{n}_cut.aaf')
def meta(p): return json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-of', 'json', '-show_format', '-show_streams', p]))
with aaf2.open(out, 'w') as f:
    mm = {}; FULL = {}; cnt = collections.Counter()
    for t in TRACKS:
        p = src(n, t); mobs = f.content.create_ama_link(p, meta(p))
        mm[t] = mobs[1]; mobs[0].name = f'{n}_{t}'; FULL[t] = int(float(meta(p)['streams'][0]['duration_ts']))
    comp = f.create.CompositionMob(f'{n}_cut'); comp.usage = 'Usage_TopLevel'; f.content.mobs.append(comp)
    for t, label in (('hide', 'Hide'), ('hoshi', 'Hoshi')):
        slot = comp.create_sound_slot(edit_rate=SR); slot['SlotName'].value = label
        seq = f.create.Sequence(media_kind='sound'); slot.segment = seq; cur = 0
        for u in sorted([u for u in P if u['trk'] == t and not u.get('silence')], key=lambda u: u['pos']):
            st = int(round(u['pos']*SR)); s0 = int(round(u['src0']*SR)); ln = int(round((u['src1'] - u['src0'])*SR))
            if st > cur: seq.components.append(f.create.Filler('sound', st - cur))
            elif st < cur: ln -= cur - st; s0 += cur - st
            if ln <= 0: continue
            cnt[t] += 1
            # クリップごとに MasterMob を作り、ファイルの SourceMob に直接つなぐ（MasterMob を挟むと Logic がエラー 0x80000004）
            m = f.create.MasterMob(u.get('name') or f"{t}.{cnt[t]:03d}"); f.content.mobs.append(m)
            sl = m.create_sound_slot(edit_rate=SR); sl.segment = mm[t].create_source_clip(slot_id=1, start=0, length=FULL[t])
            seq.components.append(m.create_source_clip(slot_id=1, start=s0, length=ln)); cur = max(cur, st) + ln
print('wrote', out)
