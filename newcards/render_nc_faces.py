"""render_nc_faces.py ROM OUT.png [ID ...] - a sheet of new-card faces (+ small duel picture and list thumbnail below
each) from a ROM made by build_new.py, read through its moved tables (build/nc/DM3_NC.gba.json). Default ids: the
first 12 new cards. For checking the share build and the patcher page's pictures."""
import sys, os, json, struct
D = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(D); sys.path.insert(0, os.path.join(P, "tools")); sys.path.insert(0, D)
from lzscan import lz77
from face import pix, rgb
from PIL import Image
rom = open(sys.argv[1], "rb").read()
J = json.load(open(os.path.join(P, "build", "nc", "DM3_NC.gba.json")))
ids = [int(v) for v in sys.argv[3:]] or [c[0] for c in J["cards"][:12]]
DUELPAL = bytearray(512)
for _k, _v in json.load(open(os.path.join(D, "duel_colours.json"))).items(): struct.pack_into("<H", DUELPAL, 2 * int(_k), _v)
def drgb(v):
    c = struct.unpack_from("<H", DUELPAL, 2 * v)[0]
    return ((c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8)
u32 = lambda a: struct.unpack_from("<I", rom, a)[0]
sheet = Image.new("RGB", (112 * len(ids), 147 + 40), (40, 40, 40))
for k, i in enumerate(ids):
    a, p = u32(J["pairs"] + 8 * (i - 1)) - 0x08000000, u32(J["pairs"] + 8 * (i - 1) + 4) - 0x08000000
    d = lz77(rom, a)[0]; pal = rom[p:p + 224]
    im = Image.new("RGB", (104, 147))
    for (x, y), v in pix(d).items():
        if 0 <= x < 104 and 0 <= y < 147: im.putpixel((x, y), rgb(pal, v))
    sheet.paste(im, (112 * k, 0))
    sm = lz77(rom, u32(J["small"] + 4 * i) - 0x08000000)[0]
    s = Image.new("RGB", (24, 16))
    for t, (ty, tx) in enumerate([(0, 8), (0, 16), (8, 0), (8, 8), (8, 16)]):
        for y in range(8):
            for x in range(8): s.putpixel((tx + x, ty + y), drgb(sm[t * 64 + y * 8 + x]))
    sheet.paste(s.resize((48, 32), Image.NEAREST), (112 * k, 150))
sheet.save(sys.argv[2]); print("wrote", sys.argv[2], ids)
