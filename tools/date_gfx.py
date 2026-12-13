"""date_gfx.py ROM [OUT.gba]
Date box (4月 第1週): the month and week digits are drawn by code next to fixed glyph tiles 月 第 週.
Without moving the digits, the glyphs become 3x5 capitals: 月 -> MO, 第 -> WK, 週 -> (blank), so the box reads
"4MO WK1". Same tiles in both versions: home/menu frame (LZ 0x62B568, tiles 0x1F 0x20 0x21) and the town-map
sprite box (LZ 0x12CEF8, tiles 35 37 39). Each tile row has its own background (gradient) color."""
import sys, os, struct
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free

TINY = {'M': ["#.#", "###", "###", "#.#", "#.#"], 'O': ["###", "#.#", "#.#", "#.#", "###"],
        'W': ["#.#", "#.#", "###", "###", "#.#"], 'K': ["#.#", "##.", "#..", "##.", "#.#"]}
BLOCKS = {0x62B568: (0x1F, 0x20, 0x21), 0x12CEF8: (35, 37, 39)}
WORDS = ("MO", "WK", "")
ROWBG = (2, 2, 3, 3, 4, 4, 5, 5)   # the box's vertical gradient behind the glyphs

def px(d, t, x, y): b = d[t * 32 + y * 4 + x // 2]; return (b >> 4) if x & 1 else b & 15
def setp(d, t, x, y, v):
    i = t * 32 + y * 4 + x // 2; d[i] = (d[i] & 0x0F) | (v << 4) if x & 1 else (d[i] & 0xF0) | v

def tile(d, t, word):
    for y in range(8):
        for x in range(8): setp(d, t, x, y, ROWBG[y])
    x = (8 - (4 * len(word) - 1)) // 2 if word else 0
    for ch in word:
        for yy, r in enumerate(TINY[ch]):
            for xx, cc in enumerate(r):
                if cc == '#': setp(d, t, x + xx, 1 + yy, 15)
        x += 4

def main():
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    for addr, tiles in BLOCKS.items():
        data, clen = lz77(bytes(rom), addr); data = bytearray(data)
        for t, w in zip(tiles, WORDS): tile(data, t, w)
        c = compress(bytes(data))
        if len(c) <= clen: rom[addr:addr + len(c)] = c; where = "in place"
        else:
            p = find_free(rom, len(c)); rom[p:p + len(c)] = c; n = 0
            old = struct.pack("<I", 0x08000000 + addr); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
            while i >= 0:
                if i % 4 == 0: rom[i:i + 4] = new; n += 1
                i = rom.find(old, i + 4)
            where = "moved to 0x%X (%d pointers)" % (p, n)
        print("date box 0x%X: %s" % (addr, where))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
