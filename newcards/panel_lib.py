"""panel_lib.py - the card-detail panel sets of a ROM (see tools/panel_gfx.py): per variant v = civilization * 2 +
(1 spell): LZ tileset (256 4bpp tiles at BG tile 0x100, palette bank 0), palette (16 colours), 30 x 21 map and the
piece tables digits (12) / rarity (5 x 6) / set (7 x 5) / survivor (5)."""
import sys, os, struct
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(P, "tools"))
from lzscan import lz77
TS, MAP = 0x6ACB24, 0x6ACB74
PIECES = (("map", 630), ("digits", 12), ("rarity", 30), ("set", 35), ("surv", 5))
def load(rom, v):
    u = lambda a: struct.unpack_from("<I", rom, a)[0] - 0x08000000
    s = {"tiles": lz77(bytes(rom), u(TS + 8 * v))[0], "pal": bytes(rom[u(TS + 8 * v + 4):u(TS + 8 * v + 4) + 32])}
    for j, (name, n) in enumerate(PIECES):
        a = u(MAP + 20 * v + 4 * j); s[name] = list(struct.unpack_from("<%dH" % n, rom, a))
    return s
def rgb(pal, i):
    c = struct.unpack_from("<H", pal, 2 * i)[0]; return ((c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8)
def render(s, pal2=None):
    """the 30 x 21 map as an image (tiles < 0x100 grey; palette bank 11 = pal2)"""
    from PIL import Image
    im = Image.new("RGB", (240, 168), (90, 90, 90))
    for k, e in enumerate(s["map"]):
        t, bank = e & 0x3FF, e >> 12
        if t < 0x100: continue
        pal = pal2 if bank == 11 else s["pal"]; d = s["tiles"][(t - 0x100) * 32:(t - 0x100) * 32 + 32]
        for y in range(8):
            for x in range(8):
                yy, xx = (7 - y if e & 0x800 else y), (7 - x if e & 0x400 else x)
                b = d[yy * 4 + xx // 2]; p = (b >> 4) if xx & 1 else b & 15
                im.putpixel((k % 30 * 8 + x, k // 30 * 8 + y), rgb(pal, p))
    return im
if __name__ == "__main__":
    rom = open(sys.argv[1], "rb").read()
    from PIL import Image
    sh = Image.new("RGB", (480, 168 * 5))
    for v in range(10): sh.paste(render(load(rom, v)), (240 * (v % 2), 168 * (v // 2)))
    sh.save(sys.argv[2])
