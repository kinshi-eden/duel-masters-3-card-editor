"""animview.py SHEET_LZ FRAMELIST_ADDR FRAME OUT.png - compose one frame of a duel effect animation
(frame: count byte + 7-byte OBJ entries: y, attr0 hi, x, attr1 hi, tile lo, tile hi, ?) from a 2D sheet"""
import sys, os, struct
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from textgfx import Sheet
from montage import write_rgb
SIZES = {(0, 0): (8, 8), (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64), (1, 0): (16, 8), (1, 1): (32, 8),
         (1, 2): (32, 16), (1, 3): (64, 32), (2, 0): (8, 16), (2, 1): (8, 32), (2, 2): (16, 32), (2, 3): (32, 64)}

def entries(rom, fa):
    n = rom[fa]; out = []
    for k in range(n):
        y, a0, x, a1, tl, th, _ = rom[fa + 1 + 7 * k:fa + 8 + 7 * k]
        y = y - 256 if y > 127 else y
        xx = x | ((a1 & 1) << 8); xx = xx - 512 if xx > 255 else xx
        w, h = SIZES[(a0 >> 6, a1 >> 6)]
        out.append(dict(x=xx, y=y, w=w, h=h, tile=tl | ((th & 3) << 8), hf=a1 >> 4 & 1, vf=a1 >> 5 & 1))
    return out

def compose(rom, sheet, ents, scale=3):
    W, H = 256, 160; img = [[(30, 30, 60)] * W for _ in range(H)]
    for e in ents:
        tx, ty = e["tile"] % 32, e["tile"] // 32
        for yy in range(e["h"]):
            for xx in range(e["w"]):
                sx = xx if not e["hf"] else e["w"] - 1 - xx; sy = yy if not e["vf"] else e["h"] - 1 - yy
                v = sheet.get(tx * 8 + sx, ty * 8 + sy)
                X, Y = e["x"] + 128 + xx, e["y"] + 80 + yy
                if v and 0 <= X < W and 0 <= Y < H: img[Y][X] = (v * 16, v * 16, v * 16)
    return [[p for p in r for _ in range(scale)] for r in img for _ in range(scale)]

if __name__ == "__main__":
    rom = open(os.path.join(os.path.dirname(T), "Duel Masters 3.gba"), "rb").read()
    sh = Sheet(rom, int(sys.argv[1], 16)); fl = int(sys.argv[2], 16); f = int(sys.argv[3])
    fa = struct.unpack_from("<I", rom, fl + 4 * f)[0] - 0x08000000
    ents = entries(rom, fa)
    for e in ents: print(e)
    img = compose(rom, sh, ents); write_rgb(sys.argv[4], len(img[0]), len(img), img)
