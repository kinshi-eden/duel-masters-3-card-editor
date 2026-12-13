"""render.py ROM OUT.png OFFSET LENGTH MODE [opts]
MODE strip1:BPR:COLH  - 1bpp rows of BPR bytes (MSB-left), strip wrapped every COLH rows
MODE strip1l:BPR:COLH - same, LSB-left
MODE tile4:TPR         - GBA 4bpp 8x8 tiles, TPR tiles per row
MODE tile1:TPR         - 1bpp 8x8 tiles (8 bytes), TPR per row
Prefix offset with 'lz' to decompress a GBA LZ77 block first."""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from png import write_png
from lzscan_lib import lz10
rom=open(sys.argv[1],'rb').read(); out=sys.argv[2]
offs=sys.argv[3]; n=int(sys.argv[4],16)
if offs.startswith('lz'): data=lz10(rom,int(offs[2:],16))[0][:n]
else: o=int(offs,16); data=rom[o:o+n]
mode=sys.argv[5].split(':')
SC=2
def save(w,h,px):
    big=bytearray(w*SC*h*SC)
    for y in range(h):
        row=px[y*w:(y+1)*w]
        r2=bytes(v for v in row for _ in range(SC))
        for k in range(SC): big[(y*SC+k)*w*SC:(y*SC+k+1)*w*SC]=r2
    write_png(out,w*SC,h*SC,bytes(big))
if mode[0] in('strip1','strip1l'):
    bpr=int(mode[1]); colh=int(mode[2]); rows=len(data)//bpr
    cols=(rows+colh-1)//colh; cw=bpr*8+4; w=cols*cw; h=colh
    px=bytearray([60])*(w*h)
    for r in range(rows):
        c,y=divmod(r,colh)
        for bi in range(bpr):
            b=data[r*bpr+bi]
            for k in range(8):
                bit=(b>>(7-k))&1 if mode[0]=='strip1' else (b>>k)&1
                px[y*w+c*cw+bi*8+k]=255 if bit else 0
    save(w,h,px)
elif mode[0] in ('tile4','tile1'):
    tpr=int(mode[1]); tb=32 if mode[0]=='tile4' else 8
    nt=len(data)//tb; rows=(nt+tpr-1)//tpr; w=tpr*8; h=rows*8
    px=bytearray(w*h)
    for t in range(nt):
        tx,ty=t%tpr,t//tpr
        for y in range(8):
            for x in range(8):
                if tb==32:
                    b=data[t*32+y*4+x//2]; v=(b>>4) if x&1 else (b&15); v*=17
                else:
                    v=255 if (data[t*8+y]>>(7-x))&1 else 0
                px[(ty*8+y)*w+tx*8+x]=v
    save(w,h,px)
