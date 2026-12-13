"""chapter_gfx.py ROM [OUT.gba]
Chapter title cards. All five cards use one LZ tileset (0x6531F0, 1024 tiles: background art 0-0x2DC, Duel
Masters logo 0x2DD-0x307, Japanese title glyphs 0x308-0x3FF) and raw 30x20 tilemaps from the table at
0x6C1FE4 (entries 0-4 background, 5-9 text layer, palette 2). The text layers are rebuilt: "Chapter N"
on tile rows 7-8 and the English subtitle on rows 10-11, drawn with the 12x16 English font in the cards'
black letters (color 1) with a light rim in the gradient colors of the Japanese glyphs.
New tiles are deduplicated and stored in the old glyph range; the logo cells are kept."""
import sys, os, struct, json, collections
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free

BLOCK = 0x6531F0; MAPS = 0x6C1FE4
GLYPH_FIRST, GLYPH_LAST = 0x308, 0x3FF
TITLES = ["Become the Best Duelist!", "The Mysterious Man", "My Name Is Sign", "Gyujiro Strikes Back",
          "The Final Battle"]
FONT = open(os.path.join(B, "build", "en_font.bin"), "rb").read()
WID = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths.json"))).items()}

def px(d, t, x, y): b = d[t * 32 + y * 4 + x // 2]; return (b >> 4) if x & 1 else b & 15

def gradient(d, maps):
    """most common fill color per pixel row of a 24-row Japanese text band (rows 7-9 of chapter 1)"""
    rows = [collections.Counter() for _ in range(24)]
    for ty in range(7, 10):
        for tx in range(30):
            t = maps[0][ty * 30 + tx] & 0x3FF
            for y in range(8):
                for x in range(8):
                    v = px(d, t, x, y)
                    if v not in (0, 1): rows[(ty - 7) * 8 + y][v] += 1
    return [r.most_common(1)[0][0] if r else 15 for r in rows]

def draw(img, word, y0, grad):
    """bold black letters (each stroke doubled to the right) with a 1-px light rim in the gold gradient"""
    w = sum(WID.get(ord(c), 12) for c in word) + 1
    x = (240 - w) // 2; ink = set()
    for c in word:
        g = FONT[ord(c) * 96:ord(c) * 96 + 96]
        for y in range(16):
            for xx in range(12):
                b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                if v == 15: ink.add((x + xx, y0 + y)); ink.add((x + xx + 1, y0 + y))
        x += WID.get(ord(c), 12)
    for (px_, py) in ink:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (px_ + dx, py + dy)
                if q not in ink and 0 <= q[0] < 240: img[q[1]][q[0]] = grad[min(23, 4 + q[1] - y0)]
    for (px_, py) in ink: img[py][px_] = 1

BG_LAST = 0x2DC              # background art tiles 0-0x2DC (tile 0 stays blank: the text layer's empty cell)
GLOW_Y0, GLOW_Y1 = 24, 112   # rows of the card that hold the title glow (the logo glow below is kept)

def compose(rom, data, k):
    """chapter k's background layer as a 240x160 image of color indices, and its palette bits"""
    p = struct.unpack_from("<I", rom, MAPS + 4 * k)[0] - 0x08000000
    img = [[0] * 240 for _ in range(160)]; pal = 0
    for ty in range(20):
        for tx in range(30):
            e = struct.unpack_from("<H", rom, p + 2 * (ty * 30 + tx))[0]; t = e & 0x3FF; pal = e & 0xF000
            hf, vf = e >> 10 & 1, e >> 11 & 1
            for y in range(8):
                for x in range(8):
                    img[ty * 8 + y][tx * 8 + x] = px(data, t, 7 - x if hf else x, 7 - y if vf else y)
    return p, pal, img

def rebuild_background(rom, data, texts):
    """The background art has a white glow shaped like each Japanese title. Remove it (per pixel, the
    darkest value of the five cards: their glows are in different places; palette indices are ordered by
    brightness) and paint a soft glow around the English title instead."""
    bgs = [compose(rom, data, k) for k in range(5)]
    clean = [[min(b[2][y][x] for b in bgs) for x in range(240)] for y in range(160)]
    tiles = {bytes(32): 0}; nxt = 1
    for k, (p, pal, bg) in enumerate(bgs):
        img = [row[:] for row in bg]
        dist = [[99.0] * 240 for _ in range(160)]
        for y in range(160):
            for x in range(240):
                if texts[k][y][x] == 1:
                    for dy in range(-10, 11):
                        for dx in range(-10, 11):
                            X, Y = x + dx, y + dy
                            if 0 <= X < 240 and GLOW_Y0 <= Y < GLOW_Y1:
                                dd = (dx * dx + dy * dy) ** 0.5
                                if dd < dist[Y][X]: dist[Y][X] = dd
        for y in range(GLOW_Y0, GLOW_Y1):
            for x in range(240):
                v = clean[y][x]; dd = dist[y][x]
                if dd < 99:
                    g = 15 if dd <= 3 else max(0, int(round(15 - (dd - 3) * 1.6)))
                    v = max(v, g)
                img[y][x] = v
        m = []
        for ty in range(20):
            for tx in range(30):
                cell = bytearray(32)
                for y in range(8):
                    for x in range(8):
                        cell[y * 4 + x // 2] |= img[ty * 8 + y][tx * 8 + x] << (4 * (x & 1))
                cell = bytes(cell)
                if cell not in tiles:
                    if nxt > BG_LAST: raise SystemExit("chapter cards: background needs more than %d tiles" % BG_LAST)
                    tiles[cell] = nxt; nxt += 1
                m.append(pal | tiles[cell])
        for i, v in enumerate(m): struct.pack_into("<H", rom, p + 2 * i, v)
    for cell, t in tiles.items(): data[t * 32:t * 32 + 32] = cell
    for t in range(nxt, BG_LAST + 1): data[t * 32:t * 32 + 32] = bytes(32)
    print("chapter cards: background rebuilt with %d tiles (old title glows replaced)" % nxt)

def main():
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    data, clen = lz77(bytes(rom), BLOCK); data = bytearray(data)
    mp = [struct.unpack_from("<I", rom, MAPS + 4 * (5 + k))[0] - 0x08000000 for k in range(5)]
    maps = [[struct.unpack_from("<H", rom, p + 2 * i)[0] for i in range(600)] for p in mp]
    grad = gradient(data, maps)
    tiles = {}; free = list(range(GLYPH_FIRST, GLYPH_LAST + 1))
    newmaps = []; texts = []
    for k in range(5):
        img = [[0] * 240 for _ in range(160)]
        draw(img, "Chapter %d" % (k + 1), 56, grad)
        draw(img, TITLES[k], 80, grad)
        m = list(maps[k])
        for ty in range(7, 13):
            for tx in range(30):
                cell = bytearray(32)
                for y in range(8):
                    for x in range(8):
                        v = img[ty * 8 + y][tx * 8 + x]
                        cell[y * 4 + x // 2] |= v << (4 * (x & 1))
                cell = bytes(cell)
                if not any(cell): m[ty * 30 + tx] = 0; continue
                if cell not in tiles:
                    if not free: raise SystemExit("chapter cards: out of tiles")
                    tiles[cell] = free.pop(0)
                m[ty * 30 + tx] = 0x2000 | tiles[cell]
        newmaps.append(m)
        texts.append(img)
    rebuild_background(rom, data, texts)
    for cell, t in tiles.items(): data[t * 32:t * 32 + 32] = cell
    for t in free: data[t * 32:t * 32 + 32] = bytes(32)
    for p, m in zip(mp, newmaps):
        for i, v in enumerate(m): struct.pack_into("<H", rom, p + 2 * i, v)
    c = compress(bytes(data))
    if len(c) <= clen: rom[BLOCK:BLOCK + len(c)] = c; where = "in place"
    else:
        p = find_free(rom, len(c)); rom[p:p + len(c)] = c; n = 0
        old = struct.pack("<I", 0x08000000 + BLOCK); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
        while i >= 0:
            if i % 4 == 0: rom[i:i + 4] = new; n += 1
            i = rom.find(old, i + 4)
        where = "moved to 0x%X (%d pointers)" % (p, n)
    print("chapter cards: %d title tiles, %d -> %d bytes, %s" % (len(tiles), clen, len(c), where))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
