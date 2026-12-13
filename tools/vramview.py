"""vramview.py DUMP.bin OUTPREFIX - render each enabled 4bpp BG layer of an emu_run 'ram' dump (gray, by color
index) to OUTPREFIX_bgN.png (256x256, first screen block) and print the layer setup.
Dump layout: EWRAM 0x40000, IWRAM 0x8000, VRAM 0x18000, palette 0x400, IO 0x60, OAM 0x400."""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from png import write_png
VOFF = 0x48000; IOOFF = VOFF + 0x18000 + 0x400

def layers(d):
    io = d[IOOFF:IOOFF + 0x60]; disp = struct.unpack_from("<H", io, 0)[0]; out = []
    for bg in range(4):
        cnt = struct.unpack_from("<H", io, 8 + 2 * bg)[0]
        out.append(dict(bg=bg, on=disp >> (8 + bg) & 1, cb=(cnt >> 2 & 3) * 0x4000, sb=(cnt >> 8 & 31) * 0x800,
                        bpp8=cnt >> 7 & 1, size=cnt >> 14, prio=cnt & 3))
    return out

def entry(V, L, tx, ty):
    return struct.unpack_from("<H", V, L["sb"] + 2 * (ty * 32 + tx))[0]

def pixel_tile(V, L, t, x, y):
    b = V[L["cb"] + t * 32 + y * 4 + x // 2]; return (b >> 4) if x & 1 else b & 15

def render(d, L):
    V = d[VOFF:VOFF + 0x18000]; img = bytearray(256 * 256)
    for ty in range(32):
        for tx in range(32):
            e = entry(V, L, tx, ty); t = e & 0x3FF; hf, vf = e >> 10 & 1, e >> 11 & 1
            if L["cb"] + t * 32 + 32 > len(V): continue
            for y in range(8):
                for x in range(8):
                    v = pixel_tile(V, L, t, 7 - x if hf else x, 7 - y if vf else y)
                    img[(ty * 8 + y) * 256 + tx * 8 + x] = v * 17
    return bytes(img)

if __name__ == "__main__":
    d = open(sys.argv[1], "rb").read()
    for L in layers(d):
        print(L)
        if L["on"] and not L["bpp8"]: write_png("%s_bg%d.png" % (sys.argv[2], L["bg"]), 256, 256, render(d, L))
