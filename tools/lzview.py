"""lzview.py ROM ADDR OUT.png [COLS] - decompress a GBA LZ77 block of 4bpp tiles and save it as a gray PNG"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from png import write_png
from lzscan import lz77
rom = open(sys.argv[1], "rb").read(); a = int(sys.argv[2], 16)
data, clen = lz77(rom, a)
cols = int(sys.argv[4]) if len(sys.argv) > 4 else 32
n = len(data) // 32; rows = (n + cols - 1) // cols; S = 2
W, H = cols * 8 * S, rows * 8 * S
img = bytearray(W * H)
for t in range(n):
    tx, ty = t % cols, t // cols
    for y in range(8):
        for x in range(8):
            b = data[t*32 + y*4 + x//2]; v = (b >> 4) if x & 1 else b & 15
            for sy in range(S):
                for sx in range(S): img[((ty*8+y)*S+sy)*W + (tx*8+x)*S+sx] = v * 17
write_png(sys.argv[3], W, H, bytes(img)); print(len(data), "bytes,", n, "tiles, compressed", clen)
