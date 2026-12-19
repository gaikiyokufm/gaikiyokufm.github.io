"""カット案 (placed.json) から .logicx を直接作る。
土台は同じフォルダの base.logicx（template に小さな AAF を読み込んでトラック1・2へ移し、Logic で保存したお手本から作った
最小のプロジェクト。音声なし）。音声ファイル登録 (AuFl)・リージョン定義 (AuRg)・アレンジの配置 (EvSq) だけを差し替える。
template のプラグインやミキサーの設定が変わったら、base.logicx も作り直す（README）。

使い方: python3 genlogic.py N            -> audio/material/{N}.logicx（ユーザーの他の回と同じ名前。あれば止まる）
        python3 genlogic.py N --out X.logicx --placed other.json
"""
import sys, os, struct, shutil, subprocess, json, uuid, random, argparse, plistlib
from common import MAT, TRACKS, src, work

SR = 48000
COLORS = [('【要確認】', 0x49), ('【話題】', 0x50)]   # 赤, 緑 (0x10 = 色なし)。名前で決まる色が優先
SHIFTED = 0x54   # 重なりを避けてずらしたリージョン（placed の shifted）
GAINED = 0x4c    # 音割れで音量を下げたリージョン（placed の gain）
TL0 = 18.0          # Logic 内部位置での曲の頭（秒）
TRACK = {'hide': 1, 'hoshi': 2}
GRP = {'hide': 0, 'hoshi': 4}

ap = argparse.ArgumentParser()
ap.add_argument('n'); ap.add_argument('--out'); ap.add_argument('--placed')
ap.add_argument('--ref', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'base.logicx'))
ap.add_argument('--pad-silence', type=float, default=2.0, help='音声の末尾に足す無音（秒）')
a = ap.parse_args()
a.placed = a.placed or work(a.n, 'placed.json')
a.out = a.out or os.path.join(MAT, f"{a.n}.logicx")
WAV = {t: src(a.n, t) for t in TRACKS}

def chunks(d):
    o = 0x18; out = []
    while o + 0x24 <= len(d):
        tag = d[o:o+4][::-1].decode('latin1'); ln = struct.unpack_from('<Q', d, o+0x1c)[0]
        out.append([tag, bytearray(d[o:o+0x24]), bytearray(d[o+0x24:o+0x24+ln])]); o += 0x24 + ln
    assert o == len(d), 'parse error'
    return out
def u32(b, o): return struct.unpack_from('<I', b, o)[0]
def pad2(n): return n + (n & 1)

ref = open(os.path.join(a.ref, 'Alternatives/000/ProjectData'), 'rb').read()
C = chunks(ref)

# --- お手本からひな形を取る
aufl = {u32(h, 4+6): (h, b) for t, h, b in C if t == 'AuFl'}   # h はタグ込みのヘッダ
aurg = {(u32(h, 4+6), u32(h, 4+10)): (h, b) for t, h, b in C if t == 'AuRg'}
ev_i = None
for i, (t, h, b) in enumerate(C):
    if t == 'EvSq' and len(b) > 16 and b[:2] == b'\x24\x00':
        ev_i = i
assert ev_i is not None
evb = C[ev_i][2]
ev_tpl = {evb[k*80+0x14]: bytes(evb[k*80:(k+1)*80]) for k in range(len(evb)//80) if evb[k*80:k*80+2] == b'\x24\x00'}
ev_end = bytes(evb[(len(evb)//80)*80:])
assert set(ev_tpl) == {1, 2}

def wavinfo(p):
    h = open(p, 'rb').read(4096); i = h.find(b'data')
    size = os.path.getsize(p); dlen = struct.unpack_from('<I', h, i+4)[0]
    return size, i + 8, dlen // 2

# --- AuFl
def make_aufl(t):
    h, b = aufl[GRP[t]]; b = bytearray(b)
    n0 = struct.unpack_from('<H', b, 8)[0]; tail = b[10+2*n0:]
    name = os.path.basename(WAV[t]); nm = name.encode('utf-16-le')
    size, off, ns = wavinfo(WAV[t])
    nb = bytearray(b[:8]) + struct.pack('<H', len(name)) + nm + tail
    T = 10 + 2*len(name)
    struct.pack_into('<I', nb, T+0x196, size)
    struct.pack_into('<I', nb, T+0x1d0, off)
    struct.pack_into('<I', nb, T+0x1d4, ns)
    struct.pack_into('<I', nb, T+0x211, ns*2 + 2048)
    return bytearray(h), nb, ns

# --- AuRg
ts0 = uuid.uuid1().time
cnt = [0]
def ids():
    cnt[0] += 1; ts = ts0 + cnt[0]*997
    tl, tm, th = ts & 0xffffffff, (ts >> 32) & 0xffff, (ts >> 48) & 0x0fff
    u = struct.pack('>IHH', tl, tm, 0x1000 | th) + bytes(random.getrandbits(8) for _ in range(8))
    return ts.to_bytes(8, 'little'), u
def make_rg(t, idx, start, length, name, color=0x10, full=False):
    h, b = aurg[(GRP[t], 0 if full else 1)]
    h = bytearray(h); struct.pack_into('<I', h, 4+10, idx)
    n0 = struct.unpack_from('<H', b, 0x4a)[0]
    head = bytearray(b[:0x4a]); tail = bytearray(b[0x4c+pad2(n0):])
    nm = name.encode('utf-8')
    head[3] = (head[3] & 0x80) | color
    struct.pack_into('<Q', head, 4, int(round(start)) << 16)
    struct.pack_into('<Q', head, 0x14, int(round(length)) << 16)
    if not full:
        tsb, u = ids(); head[0x2a:0x32] = tsb
        k = tail.find(b'\xff\xff\xff\xff', 0x50)   # UUID は ffffffff の直前 16 byte
        tail[k-16:k] = u
        struct.pack_into('<H', tail, 0x30, idx)   # Logic が保存時に入れるリージョン番号
    body = head + struct.pack('<H', len(nm)) + nm + (b'\0' if len(nm) & 1 else b'') + tail
    return h, body

P = json.load(open(a.placed))
for t in ('hide', 'hoshi'):   # 同じ音源区間を2回使っていないか
    L = sorted([u for u in P if u['trk'] == t and not u.get('silence')], key=lambda u: u['src0'])
    bad = [(x.get('id'), y.get('id')) for x, y in zip(L, L[1:]) if x['src1'] > y['src0'] + 1e-6]
    assert not bad, f'{t}: source overlap {bad[:5]}'
# --- バンドルを作る。音声はプロジェクト内に複製（APFS のクローンなので容量はほぼ増えない）し、
#     末尾に完全な無音を足す（冒頭を埋める無音リージョンの素材。元の録音ファイルは変えない）
if os.path.exists(a.out): sys.exit(a.out + ' がもうある（ユーザーが編集中かもしれない）。--out で別の名前にする')
shutil.copytree(a.ref, a.out, ignore=shutil.ignore_patterns('Project File Backups', 'Autosave', 'Undo Data.nosync', '*.wav'))
alt = os.path.join(a.out, 'Alternatives/000')
os.makedirs(os.path.join(alt, 'Undo Data.nosync'), exist_ok=True)
media = os.path.join(a.out, 'Media/Audio Files'); os.makedirs(media, exist_ok=True)
SIL = {}
for t in ('hide', 'hoshi'):
    dst = os.path.join(media, os.path.basename(WAV[t]))
    subprocess.run(['cp', '-c', WAV[t], dst], check=True)
    size, off, ns = wavinfo(dst)
    assert size == off + ns*2, 'data チャンクが最後でない wav は未対応'
    pad = int(a.pad_silence*SR)
    with open(dst, 'r+b') as w:
        w.seek(off-4); w.write(struct.pack('<I', (ns+pad)*2))
        w.seek(4); w.write(struct.pack('<I', size + pad*2 - 8))
        w.seek(0, 2); w.write(b'\0' * (pad*2))
    SIL[t] = ns / SR          # 無音の始まり（秒）
    WAV[t] = dst
out_aufl = {}; out_rg = {'hide': [], 'hoshi': []}; events = []
for t in ('hide', 'hoshi'):
    h, b, ns = make_aufl(t)
    stem = os.path.splitext(os.path.basename(WAV[t]))[0]
    out_rg[t].append(make_rg(t, 0, 0, ns, stem, full=True))
    L = sorted([u for u in P if u['trk'] == t], key=lambda u: u['pos'])
    for k, u in enumerate(L, 1):
        nm = u.get('name') or f"{t}.{k:03d}"
        col = next((c for p, c in COLORS if nm.startswith(p)), SHIFTED if u.get('shifted') else GAINED if u.get('gain') else 0x10)
        col = u.get('color', col)
        if u.get('silence'):
            assert u['dur'] <= a.pad_silence
            s0 = SIL[t]*SR; ln = u['dur']*SR
        else:
            s0 = u['src0']*SR; ln = (u['src1']-u['src0'])*SR
        out_rg[t].append(make_rg(t, k, s0, ln, nm, col))
        events.append((u['pos'], t, k, u.get('gain', 0)))
    struct.pack_into('<I', b, 10 + 2*len(os.path.basename(WAV[t])) + 0x1fc, len(out_rg[t]))
    out_aufl[t] = (h, b)

ev = bytearray()
for pos, t, k, gain in sorted(events):
    e = bytearray(ev_tpl[TRACK[t]])
    if gain:   # リージョンのゲイン（dB、整数）。Logic で -6dB にして保存した差分から
        e[0x0d] = 1; e[0x34] = gain & 0xff
    p = int(round((TL0 + pos) * 1920 * 65536))
    e[2:8] = p.to_bytes(6, 'little')
    struct.pack_into('<I', e, 0x28, k); struct.pack_into('<I', e, 0x2c, GRP[t])
    ev += e
ev += ev_end

# --- 組み立て（AuFl/AuRg は元の位置に、hide→hoshi の順で）
new = []; done = False
for t, h, b in C:
    if t in ('AuFl', 'AuRg'):
        if not done:
            for tr in ('hide', 'hoshi'):
                new.append(['AuFl', *out_aufl[tr]])
                for rh, rb in out_rg[tr]: new.append(['AuRg', rh, rb])
            done = True
        continue
    new.append([t, h, b])
new[[i for i, c in enumerate(new) if c[0] == 'EvSq' and c[2] is evb][0]][2] = ev
data = bytearray()
for t, h, b in new:
    h = bytearray(h); struct.pack_into('<Q', h, 0x1c, len(b)); data += h + b
hdr = bytearray(ref[:0x18]); struct.pack_into('<I', hdr, 0x10, len(data))
blob = bytes(hdr + data)
assert len(chunks(blob)) == len(new)

open(os.path.join(alt, 'ProjectData'), 'wb').write(blob)
mp = os.path.join(alt, 'MetaData.plist'); md = plistlib.load(open(mp, 'rb'))
md['AudioFiles'] = [f"Audio Files/{os.path.basename(WAV[t])}" for t in ('hide', 'hoshi')]
md['UnusedAudioFiles'] = []
plistlib.dump(md, open(mp, 'wb'))
ip = os.path.join(a.out, 'Resources/ProjectInformation.plist'); info = plistlib.load(open(ip, 'rb'))
info['VariantNames'] = {'0': os.path.splitext(os.path.basename(a.out.rstrip('/')))[0]}
plistlib.dump(info, open(ip, 'wb'))
print('wrote', a.out, len(blob), 'bytes;', {t: len(out_rg[t]) for t in out_rg}, 'regions;', len(events), 'events')
