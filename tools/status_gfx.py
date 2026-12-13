"""status_gfx.py ROM [OUT.gba]
Status screen (home menu > Status, 3 pages). One 4bpp LZ tileset (0x624EF4, 288 tiles, decompressed straight
to VRAM 0x0000 and 0x4000; both have room up to 512 tiles) and raw 30x20 maps: 0x625B10 frame (title),
0x625FC0 page 1, 0x626470 page 2 (rival grid), 0x626920 page 3. Labels are white (15) on dark stripes (rows
alternate 2/1). The rank title under the portrait comes from a table of 20 records x 10 tile ids at 0x6272D6
(transparent background, white letters).
New tiles are appended to the tileset (deduplicated); maps and the title table are rewritten."""
import sys, os, struct, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free
from cardlist_gfx import G as TINY
from build_font_vwf8 import F as THIN

BLOCK = 0x624EF4
FRAME, P1, P2, P3 = 0x625B10, 0x625FC0, 0x626470, 0x626920
TITLES = 0x6272D6
EN_FONT = open(os.path.join(B, "build", "en_font.bin"), "rb").read()
EN_WID = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths.json"))).items()}
RANKS = ["ROOKIE DUELIST", "NOVICE DUELIST", "SKILLED DUELIST", "TOURNAMENT PLAYER", "FIFTY OVER",
         "TOURNAMENT WINNER"] + ["CIV PLAYER %d" % i for i in range(1, 6)] + ["DM CHAMP", "COLLECTION MASTER"] + \
        ["CIV WINNER %d" % i for i in range(1, 5)] + ["CIV MASTER", "FIVE MASTER", "DUEL MASTER"]

def bold_font(rom):
    """the bold 8x8 capitals of the list font (as used by ID/DP here), trimmed to their columns"""
    f, _ = lz77(bytes(rom), 0x5FAA9C); out = {}
    for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        t = 0xAD + i
        rows = [[1 if ((f[t * 32 + y * 4 + x // 2] >> (4 * (x & 1))) & 15) == 15 else 0 for x in range(8)] for y in range(1, 8)]
        cols = [x for x in range(8) if any(r[x] for r in rows)]
        out[ch] = ["".join("#" if r[x] else "." for x in range(cols[0], cols[-1] + 1)) for r in rows]
    return out

def layout(word, font, gap, space):
    """list of (x, glyph rows) and total width"""
    x = 0; out = []
    for c in word:
        if c == ' ': x += space; continue
        g = font.get(c)
        if g is None: return None, 999
        out.append((x, g)); x += max(len(r) for r in g) + gap
    return out, x - gap

def fit(word, width, fonts):
    for name, font, gap, space in fonts:
        l, w = layout(word, font, gap, space)
        if l is not None and w <= width: return name, l, w
    raise SystemExit("status: %r does not fit in %d px" % (word, width))

class Tiles:
    def __init__(self, data):
        self.d = bytearray(data); self.index = {}
        for t in range(len(self.d) // 32): self.index.setdefault(bytes(self.d[t * 32:t * 32 + 32]), t)
    def px(self, t, x, y): return (self.d[t * 32 + y * 4 + x // 2] >> (4 * (x & 1))) & 15
    def tile(self, img, x0):
        """8x8 tile from img (rows of color indices) at column x0 -> tile id (new or existing)"""
        c = bytearray(32)
        for y in range(8):
            for x in range(8): c[y * 4 + x // 2] |= img[y][x0 + x] << (4 * (x & 1))
        c = bytes(c)
        if c not in self.index:
            self.index[c] = len(self.d) // 32; self.d += c
        return self.index[c]

def strip(tiles, ids):
    """image (8 rows) of the given tile ids side by side"""
    return [[tiles.px(t, x, y) for t in ids for x in range(8)] for y in range(8)]

def label(rom, tiles, fonts, mp, row, col, bg_ids, word, keep_right=0, align="center", pad=0):
    """draw word over the tiles bg_ids (map cells row/col..) between pad px from the left and keep_right px
    from the right"""
    img = strip(tiles, bg_ids); width = 8 * len(bg_ids) - keep_right - pad
    name, l, w = fit(word, width, fonts)
    x0 = pad + ((width - w + 1) // 2 if align == "center" else 0)
    for x, g in l:
        for y, r in enumerate(g):
            for xx, c in enumerate(r):
                if c == '#': img[y][x0 + x + xx] = 15
    for k in range(len(bg_ids)):
        struct.pack_into("<H", rom, mp + 2 * (row * 30 + col + k),
                         (struct.unpack_from("<H", rom, mp + 2 * (row * 30 + col + k))[0] & 0xFC00) | tiles.tile(img, 8 * k))
    return name

def title(rom, tiles):
    """STATUS in the 12x16 English font over the 8x2 title tiles (frame map rows 0-1, cols 11-18)"""
    ids = [[struct.unpack_from("<H", rom, FRAME + 2 * (r * 30 + c))[0] & 0x3FF for c in range(11, 19)] for r in (0, 1)]
    img = strip(tiles, ids[0]) + strip(tiles, ids[1])
    for y in range(16):                       # background: the most common non-text color of each row
        vals = [v for v in img[y] if v not in (15, 7)]
        bgc = max(set(vals), key=vals.count) if vals else img[y][0]
        img[y] = [bgc] * 64
    word = "STATUS"; w = sum(EN_WID.get(ord(c), 12) - 1 for c in word) + 1; x = (64 - w) // 2
    for c in word:
        g = EN_FONT[ord(c) * 96:ord(c) * 96 + 96]
        for y in range(16):
            for xx in range(12):
                b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                if v == 15 and 0 <= x + xx < 64: img[y][x + xx] = 15
        x += EN_WID.get(ord(c), 12) - 1
    for r in (0, 1):
        for k in range(8):
            a = FRAME + 2 * (r * 30 + 11 + k)
            struct.pack_into("<H", rom, a, (struct.unpack_from("<H", rom, a)[0] & 0xFC00) | tiles.tile(img[8 * r:8 * r + 8], 8 * k))

def main():
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    data, clen = lz77(bytes(rom), BLOCK); n0 = len(data) // 32
    tiles = Tiles(data)
    BOLD = bold_font(rom)
    fonts = [("bold", BOLD, 1, 3), ("thin", THIN, 1, 3), ("tiny", TINY, 1, 3)]
    small = [("thin", THIN, 1, 3), ("tiny", TINY, 1, 3)]
    used = {}
    title(rom, tiles)
    F = 0x020                                            # plain striped box fill
    used["BADGES"] = label(rom, tiles, fonts, P1, 11, 17, [F] * 6, "BADGES")
    # ARENA WINS: also uses the stripes inside the box end pieces (cols 16 and 23)
    used["ARENA WINS"] = label(rom, tiles, fonts, P1, 15, 16, [0x04D] + [F] * 6 + [0x04E], "ARENA WINS", pad=5, keep_right=5)
    for row in (13, 17):                                 # units 個 / 回 after the numbers: dropped
        for c in (26, 27): struct.pack_into("<H", rom, P1 + 2 * (row * 30 + c), F)
    # page 2: right box header VS.ライバルトータル -> VS. ALL RIVALS (box end piece back in col 27)
    used["ALL RIVALS"] = label(rom, tiles, fonts, P2, 14, 20, [F] * 7, "ALL RIVALS", align="left", pad=2)
    struct.pack_into("<H", rom, P2 + 2 * (14 * 30 + 27), 0x05A)
    for b in (2, 18):                                    # both boxes: 0 戦 0 勝 / 勝率 0.0%
        used["DUEL"] = label(rom, tiles, [("tiny", TINY, 1, 3)], P2, 16, b + 4, [F, F], "DUEL")
        used["WIN"] = label(rom, tiles, [("tiny", TINY, 1, 3)], P2, 16, b + 9, [F, 0x07B], "WIN", keep_right=2, pad=2, align="left")
        used["RATE"] = label(rom, tiles, [("tiny", TINY, 1, 3)], P2, 17, b + 1, [F, F, F], "RATE", align="left")
    # page 3: パズルカード
    used["PUZZLE CARDS"] = label(rom, tiles, fonts, P3, 3, 2, [F] * 6, "PUZZLE CARDS")
    # rank titles: 10 tiles, white on transparent
    for k, word in enumerate(RANKS):
        name, l, w = fit(word, 80, small)
        img = [[0] * 80 for _ in range(8)]; x0 = (80 - w) // 2
        for x, g in l:
            for y, r in enumerate(g):
                for xx, c in enumerate(r):
                    if c == '#': img[1 + y][x0 + x + xx] = 15
        for j in range(10):
            t = tiles.tile(img, 8 * j)
            struct.pack_into("<H", rom, TITLES + 20 * k + 2 * j, 0 if not any(any(r[8 * j:8 * j + 8]) for r in img) else t)
        used[word] = name
    nt = len(tiles.d) // 32
    if nt > 512: raise SystemExit("status: %d tiles (512 max)" % nt)
    c = compress(bytes(tiles.d))
    if len(c) <= clen: rom[BLOCK:BLOCK + len(c)] = c; where = "in place"
    else:
        p = find_free(rom, len(c)); rom[p:p + len(c)] = c; n = 0
        old = struct.pack("<I", 0x08000000 + BLOCK); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
        while i >= 0:
            if i % 4 == 0: rom[i:i + 4] = new; n += 1
            i = rom.find(old, i + 4)
        where = "moved to 0x%X (%d pointers)" % (p, n)
    print("status screen: %d -> %d tiles, %s; fonts: %s" % (n0, nt, where,
          ", ".join("%s=%s" % (k, v) for k, v in used.items() if not k[-1].isdigit() or k.endswith(" 1"))))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
