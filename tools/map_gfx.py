"""map_gfx.py ROM [OUT.gba]
English town-map location labels. Each map area has its own LZ77 sprite block; the label is a group of
sprites whose tiles use only transparent, white (15) and one outline color. tools/maplabels.json (made by
maplabel_layouts.py from emu dumps) gives, per block, the label's tiles and their position in the label.
The label is redrawn with the 12x16 English font (ink 15, outline = the label's outline color), centered
over the cells that have their own tiles; pixels that would fall on shared blank cells are reported."""
import sys, os, struct, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free
from sprite_gfx import thin_width
from build_font_vwf8 import F as THIN

NAMES = {0x1274DC: "My House", 0x124E58: "Koron-Koron", 0x124298: "Duel Temple", 0x127D54: "DM Center",
         0x12669C: "Duel Park", 0x125948: "Root's Lab", 0x128C34: "Duel Dome"}
# Duel Dome (0x128C34, from the PSP savestate 1 dump): two 32x16 sprites at block tiles 80-87 / 112-119, dark
# text (15) with a white outline (14) over the dome's highlight pixels (kept); all its cells are label cells

def patch(rom, entry, word):
    addr = entry["block"]; data, clen = lz77(bytes(rom), addr); data = bytearray(data)
    cells = {}
    for t, x, y in entry["cells"]: cells[(x, y)] = t
    bottom = [t for (x, y), t in cells.items() if y == 8]
    lo, hi = min(bottom) - 16, max(bottom) + 16
    own = {k: t for k, t in cells.items() if lo <= t <= hi or entry.get("all_own")}   # label tiles
    W = max(x for x, y in cells) + 8
    cnt = {}
    for t in set(own.values()):
        for b in data[t * 32:t * 32 + 32]:
            for v in (b & 15, b >> 4):
                if v not in (0, 15): cnt[v] = cnt.get(v, 0) + 1
    outline = max(cnt, key=cnt.get) if cnt else 14
    for t in set(own.values()):
        cs = set()
        for b in data[t * 32:t * 32 + 32]: cs |= {b & 15, b >> 4}
        if cs <= {0, 15, outline}: data[t * 32:t * 32 + 32] = bytes(32)
        else:                                   # shared with other art: remove only the label's pixels
            for i in range(t * 32, t * 32 + 32):
                lo4, hi4 = data[i] & 15, data[i] >> 4
                if lo4 in (15, outline): lo4 = 0
                if hi4 in (15, outline): hi4 = 0
                data[i] = lo4 | hi4 << 4
            print("note: tile %d of block 0x%X is shared with other art" % (t, addr))
    def put(x, y, v):
        t = own.get((x // 8 * 8, y // 8 * 8))
        if t is None or not (0 <= x < W): return False
        i = t * 32 + (y % 8) * 4 + (x % 8) // 2
        data[i] = (data[i] & 0x0F) | (v << 4) if x & 1 else (data[i] & 0xF0) | v
        return True
    # thin 5x7 font in the bottom row (y 8-14), 1-px outline, centered
    w = thin_width(word); x0 = max(0, (W - w) // 2); ink = set(); x = x0
    for c in word:
        if c == ' ': x += 3; continue
        g = THIN[c]
        for yy, row in enumerate(g):
            for xx, cc in enumerate(row):
                if cc == '#': ink.add((x + xx, 8 + entry.get("yoff", 0) + yy))
        x += max(len(r) for r in g) + 1
    for (px, py) in ink:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (px + dx, py + dy)
                if q not in ink: put(q[0], q[1], outline)
    lost = sum(1 for (px, py) in ink if not put(px, py, 15))
    if lost or w > W: print("WARNING label %r: %d px wide (%d), %d ink pixels lost" % (word, w, W, lost))
    c = compress(bytes(data))
    if len(c) <= clen:
        rom[addr:addr + len(c)] = c; where = "in place"
    else:
        p = find_free(rom, len(c)); rom[p:p + len(c)] = c; n = 0
        old = struct.pack("<I", 0x08000000 + addr); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
        while i >= 0:
            if i % 4 == 0: rom[i:i + 4] = new; n += 1
            i = rom.find(old, i + 4)
        where = "moved to 0x%X (%d pointers)" % (p, n)
    print("map label %-12s block 0x%X %d px, %s" % (word, addr, W, where))

def main():
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    for e in json.load(open(os.path.join(T, "maplabels.json"))):
        patch(rom, e, NAMES[e["block"]])
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
