import struct,sys,collections
def chunks(d):
    o=0x18; out=[]
    while o+0x24<=len(d):
        tag=d[o:o+4][::-1].decode('latin1'); ln=struct.unpack_from('<Q',d,o+0x1c)[0]
        out.append([tag,bytearray(d[o:o+0x24]),bytearray(d[o+0x24:o+0x24+ln])]); o+=0x24+ln
    assert o==len(d); return out
def u32(b,o): return struct.unpack_from('<I',b,o)[0]
def load(p):
    d=open(p,'rb').read(); C=chunks(d); return d,C
def regions(C):
    R={}
    for t,h,b in C:
        if t=='AuRg':
            g=u32(h,4+6); i=u32(h,4+10)
            st=struct.unpack_from('<Q',b,4)[0]>>16; ln=struct.unpack_from('<Q',b,0x14)[0]>>16
            n=struct.unpack_from('<H',b,0x4a)[0]; nm=b[0x4c:0x4c+n].decode('utf-8','replace')
            R[(g,i)]=dict(st=st,ln=ln,name=nm,flag=b[0])
    return R
def evsqs(C):
    out=[]
    for k,(t,h,b) in enumerate(C):
        if t=='EvSq' and len(b)>16 and b[:2]==b'\x24\x00': out.append(k)
    return out
def events(C):
    k=evsqs(C)[0]; b=C[k][2]; out=[]
    for j in range(len(b)//80):
        e=b[j*80:(j+1)*80]
        if e[:2]!=b'\x24\x00': continue
        pos=int.from_bytes(e[2:8],'little')/65536/1920-18.0
        out.append(dict(j=j,pos=pos,trk=e[0x14],idx=u32(e,0x28),grp=u32(e,0x2c),raw=bytes(e)))
    return k,out
