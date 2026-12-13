"""render_big.py ROM OUTDIR BASEHEX - render 12x16 4bpp font (96 bytes/glyph), 4 pages of 256"""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from png import write_png
d=open(sys.argv[1],'rb').read(); O=sys.argv[2]; base=int(sys.argv[3],16)
S=2; cw=12*S+3; ch=16*S+3
for page in range(4):
    W=16*cw; H=16*ch; px=bytearray([70])*(W*H)
    for i in range(256):
        g=d[base+(page*256+i)*96:][:96]; cx,cy=(i%16)*cw,(i//16)*ch
        for y in range(16):
            for x in range(12):
                b=g[y*6+x//2]; v=(b>>4) if x&1 else (b&15)
                v=255-v*17 if v else 0
                v=255 if v else 0
                for sy in range(S):
                    for sx in range(S): px[(cy+y*S+sy)*W+cx+x*S+sx]=v
    write_png(os.path.join(O,f"big_{base:X}_p{page}.png"),W,H,bytes(px))
