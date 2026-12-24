"""race_gfx.py ROM [OUT.gba]
Race-name images (race select / card lists): 53 LZ blocks listed by the pointer table at 0x2082EC (entry 0
blank), each a 96x16 strip (12 tiles top row, 12 bottom) with light stripes (even rows 14, odd rows 15, a 2-px
color-13 edge at both ends on even rows) and dark text (color 1). Every strip is regenerated with the English race name in
the 12x16 English font (1-px letter gap), recompressed and stored in place or moved (table entry updated)."""
import sys, os, struct, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free

TABLE = 0x2082EC
NAMES = [None, "Angel Command", "Starlight Tree", "Initiate", "Berserker", "Guardian", "Light Bringer",
         "Mecha Thunder", "Leviathan", "Cyber Virus", "Liquid People", "Gel Fish", "Fish", "Cyber Lord",
         "Cyber Cluster", "Demon Command", "Living Dead", "Ghost", "Parasite Worm", "Dark Lord", "Chimera",
         "Brain Jacker", "Hedrian", "Armored Dragon", "Armored Wyvern", "Dragonoid", "Human", "Armorloid",
         "Rock Beast", "Machine Eater", "Fire Bird", "Horned Beast", "Giant Insect", "Beast Folk",
         "Colony Beetle", "B. Mushroom", "Tree Folk", "Giant", "Rainbow Phantom", "Gladiator", "Sea Hacker",
         "Earth Eater", "Devil Mask", "Death Puppet", "Dune Gecko", "Xenoparts", "Mystery Totem", "Snow Faerie",
         "Survivor", "Mecha Del Sol", "Zombie Dragon", "Volcano Dragon", "Earth Dragon"]
FONT = open(os.path.join(B, "build", "en_font.bin"), "rb").read()
WID = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths.json"))).items()}

def strip(word):
    img = [[(13 if x < 2 or x > 93 else 14) if y % 2 == 0 else 15 for x in range(96)] for y in range(16)]
    w = sum(WID.get(ord(c), 12) - 1 for c in word) + 1
    if w > 94: print("WARNING race %r is %d px (94 max)" % (word, w))
    x = 2 + max(0, (94 - w) // 2)
    for c in word:
        g = FONT[ord(c) * 96:ord(c) * 96 + 96]
        for y in range(16):
            for xx in range(12):
                b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                if v == 15 and x + xx < 96: img[y][x + xx] = 1
        x += WID.get(ord(c), 12) - 1
    data = bytearray(24 * 32)
    for y in range(16):
        for x in range(96):
            t = (y // 8) * 12 + x // 8; i = t * 32 + (y % 8) * 4 + (x % 8) // 2
            data[i] |= img[y][x] << (4 * (x & 1))
    return bytes(data)

# race select dialog (LZ 0x9C5A8, 2D tile sheet 32 tiles wide): 種族セレクト title and the A:けってい hint.
# Text is dark (1) with a light outline (12) on an ornamented gradient bar.
DIALOG = 0x9C5A8

def dialog(rom):
    from build_font_vwf8 import F as THIN
    data, clen = lz77(bytes(rom), DIALOG); data = bytearray(data); nt = len(data) // 32
    def idx(X, Y): return ((Y // 8) * 32 + X // 8) * 32 + (Y % 8) * 4 + (X % 8) // 2
    def get(X, Y): b = data[idx(X, Y)]; return (b >> 4) if X & 1 else b & 15
    def put(X, Y, v):
        i = idx(X, Y); data[i] = (data[i] & 0x0F) | (v << 4) if X & 1 else (data[i] & 0xF0) | v
    def erase(x0, x1, y0, y1):          # row-wise interpolation between the box edges
        for y in range(y0, y1 + 1):
            a, b = get(x0 - 1, y), get(x1 + 1, y)
            for x in range(x0, x1 + 1):
                put(x, y, int(round(a + (b - a) * (x - x0 + 1) / (x1 - x0 + 2))))
    # title: 12x16 English font, dark ink with light outline
    erase(21, 104, 28, 43)
    word = "Race Select"; w = sum(WID.get(ord(c), 12) - 1 for c in word) + 1; x = 21 + (84 - w) // 2
    for c in word:
        g = FONT[ord(c) * 96:ord(c) * 96 + 96]
        for y in range(16):
            for xx in range(12):
                b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                if v == 15: put(x + xx, 28 + y, 1)
                elif v == 8: put(x + xx, 28 + y, 12)
        x += WID.get(ord(c), 12) - 1
    # hint: thin font with outline
    erase(72, 121, 66, 75)
    word = "A: OK"; ink = set(); x = 72 + (50 - (sum(max(len(r) for r in THIN[c]) + 1 if c != ' ' else 3 for c in word) - 1)) // 2
    for c in word:
        if c == ' ': x += 3; continue
        for yy, r in enumerate(THIN[c]):
            for xx, cc in enumerate(r):
                if cc == '#': ink.add((x + xx, 67 + yy))
        x += max(len(r) for r in THIN[c]) + 1
    for (px, py) in ink:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if (px + dx, py + dy) not in ink: put(px + dx, py + dy, 12)
    for (px, py) in ink: put(px, py, 1)
    c = compress(bytes(data))
    if len(c) <= clen: rom[DIALOG:DIALOG + len(c)] = c; where = "in place"
    else:
        p = find_free(rom, len(c)); rom[p:p + len(c)] = c; n = 0
        old = struct.pack("<I", 0x08000000 + DIALOG); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
        while i >= 0:
            if i % 4 == 0: rom[i:i + 4] = new; n += 1
            i = rom.find(old, i + 4)
        where = "moved to 0x%X (%d pointers)" % (p, n)
    print("race select dialog: %s" % where)

def main():
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    dialog(rom)
    moved = 0
    for i, name in enumerate(NAMES):
        if not name: continue
        addr = struct.unpack_from("<I", rom, TABLE + 4 * i)[0] - 0x08000000
        old, clen = lz77(bytes(rom), addr)
        assert len(old) == 24 * 32, hex(addr)
        c = compress(strip(name))
        if len(c) <= clen: rom[addr:addr + len(c)] = c
        else:
            p = find_free(rom, len(c)); rom[p:p + len(c)] = c
            struct.pack_into("<I", rom, TABLE + 4 * i, 0x08000000 + p); moved += 1
    print("race name images: %d redrawn, %d moved" % (len(NAMES) - 1, moved))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
