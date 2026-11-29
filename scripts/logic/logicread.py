"""Logic が保存した .logicx の ProjectData から、トラック1・2のリージョンの並びを読む（書き戻しもできる）。"""
import os, struct
SR = 48000
G = {0: 'hide', 4: 'hoshi'}   # AuFl/AuRg のグループ番号 -> トラック

def u32(b, o): return struct.unpack_from('<I', b, o)[0]
def chunks(d):
    o = 0x18; out = []
    while o + 0x24 <= len(d):
        tag = d[o:o+4][::-1].decode('latin1'); ln = struct.unpack_from('<Q', d, o+0x1c)[0]
        out.append([tag, bytearray(d[o:o+0x24]), bytearray(d[o+0x24:o+0x24+ln])]); o += 0x24 + ln
    assert o == len(d), 'parse error'
    return out
def pdata(bundle): return os.path.join(bundle, 'Alternatives/000/ProjectData')
def load(bundle):
    d = open(pdata(bundle), 'rb').read(); return d, chunks(d)
def regions(C):
    """{(グループ, 番号): dict(st, ln（サンプル）, name, chunk=Cの添字)}"""
    R = {}
    for i, (t, h, b) in enumerate(C):
        if t == 'AuRg':
            n = struct.unpack_from('<H', b, 0x4a)[0]
            R[(u32(h, 10), u32(h, 14))] = dict(st=struct.unpack_from('<Q', b, 4)[0] >> 16, ln=struct.unpack_from('<Q', b, 0x14)[0] >> 16,
                                              name=b[0x4c:0x4c+n].decode('utf-8', 'replace'), chunk=i)
    return R
def arrange(C):
    """アレンジのイベント列（80 byte ずつ、先頭 0x24 00）がある EvSq の添字"""
    return [k for k, (t, h, b) in enumerate(C) if t == 'EvSq' and len(b) > 16 and b[:2] == b'\x24\x00'][0]
def events(C):
    k = arrange(C); b = C[k][2]; out = []
    for j in range(len(b) // 80):
        e = b[j*80:(j+1)*80]
        if e[:2] != b'\x24\x00': continue
        out.append(dict(j=j, pos=int.from_bytes(e[2:8], 'little')/65536/1920 - 18.0, tr=e[0x14], idx=u32(e, 0x28), grp=u32(e, 0x2c),
                        gain=struct.unpack_from('b', e, 0x34)[0], raw=bytes(e)))
    return k, out
def read(bundle):
    """トラック1・2 のリージョンを placed.json と同じ形（trk pos src0 src1 name gain）で返す"""
    d, C = load(bundle); R = regions(C); _, E = events(C); out = []
    for e in E:
        if e['grp'] not in G: continue
        r = R[(e['grp'], e['idx'])]
        out.append(dict(trk=G[e['grp']], tr=e['tr'], pos=e['pos'], src0=r['st']/SR, src1=(r['st'] + r['ln'])/SR, name=r['name'], gain=e['gain']))
    return sorted(out, key=lambda u: u['pos'])
def dump(d, C):
    """chunks を ProjectData のバイト列に戻す（長さを書き直す）"""
    data = bytearray()
    for t, h, b in C:
        h = bytearray(h); struct.pack_into('<Q', h, 0x1c, len(b)); data += h + b
    hdr = bytearray(d[:0x18]); struct.pack_into('<I', hdr, 0x10, len(data))
    return bytes(hdr + data)
