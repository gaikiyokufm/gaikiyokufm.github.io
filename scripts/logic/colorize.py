"""名前の先頭が【要確認】/【話題】のリージョンに色を付けた .logicx のコピーを作る。
使い方: python3 colorize.py IN.logicx OUT.logicx
AuRg データ +3 の1バイトが色番号（0x10=色なし, 0x49=赤, 0x50=緑）。上位ビット0x80は保持。"""
import sys,os,shutil,struct
RULES=[('【要確認】',0x49),('【話題】',0x50)]
src,dst=sys.argv[1:3]
if os.path.exists(dst): sys.exit(dst+' already exists')
shutil.copytree(src,dst)
p=os.path.join(dst,'Alternatives/000/ProjectData')
d=bytearray(open(p,'rb').read())
o=0x18; n=0
while o+0x24<=len(d):
    tag=d[o:o+4][::-1].decode('latin1'); ln=struct.unpack_from('<Q',d,o+0x1c)[0]; b=o+0x24
    if tag=='AuRg':
        name=d[b+0x4c:b+0x4c+d[b+0x4a]].decode('utf-8','replace')
        for pre,c in RULES:
            if name.startswith(pre):
                d[b+3]=(d[b+3]&0x80)|c; n+=1; print(hex(c),name)
    o=b+ln
assert o==len(d)
open(p,'wb').write(d)
print(n,'regions colored ->',dst)
