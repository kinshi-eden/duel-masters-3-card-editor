"""nameentry_gfx.py ROM [OUT.gba]
Name-entry screen frame (LZ 0x61233C, BG tiles): title 名前入力 -> "Enter Name" (other modes of the same frame:
"Trump Card Message", "Deck Name", "Password"), tabs かな -> "Hira",
カナ -> "Kata", 記号 -> "Sym" (ABC unchanged). Text areas have alternating-row stripes (even rows 2, odd 1);
the old text is replaced by stripes and the English is drawn in white with the thin 5x7 font."""
import sys, os, struct
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free
from build_font_vwf8 import F as THIN
from sprite_gfx import thin_width

BLOCK = 0x61233C
TITLE = ([0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A], [0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2A])
# title of the trump-card message editor (same frame, キリフダメッセージ), tiles from the screen's tilemap
MSG_TITLE = ([0x2D8, 0x2D9, 0x2DA, 0x2DB, 0x2DC, 0x2DD, 0x2FB, 0x2FD, 0x308, 0x309, 0x30A, 0x30B],
             [0x30C, 0x30D, 0x30E, 0x30F, 0x326, 0x365, 0x366, 0x367, 0x368, 0x369, 0x36A, 0x36B])
# title of the deck-name editor (DECK MENU > DECK NAME, same frame, デッキ名): BG 3 map rows 0-1, columns 12-17
# (RAM dump of the screen, Dec 5); the stripe tiles 0x307 / 0x327 left and right of it are shared filler
DECK_TITLE = ([0x037, 0x04F, 0x128, 0x129, 0x12A, 0x12B], [0x20E, 0x213, 0x298, 0x299, 0x2BA, 0x2BB])
# password-screen title パスワード (tiles from the screen's tilemap)
PW_TITLE = ([0x310, 0x311, 0x312, 0x313, 0x314, 0x315, 0x324, 0x325], [0x316, 0x317, 0x318, 0x319, 0x31A, 0x31B, 0x31C, 0x31D])
PW_SHEET_SLOT = 0x7B5FFC   # word set by vwf.asm (default: the name-entry sheet), pointer to the password sheet
TABS = [((0x2E, 0x2F, 0x30), "abc"), ((0x15, 0x16, 0x17), "Kata"), ((0x34, 0x35, 0x36), "Sym")]
# the selected tab is drawn on top as sprites from LZ 0x1213CC (transparent background, white text)
SEL_BLOCK = 0x1213CC
SEL_TABS = [((10, 11, 12), "abc"), ((13, 14, 15), "Kata"), ((19, 20, 21), "Sym")]

def setp(d, t, x, y, v):
    i = t * 32 + y * 4 + x // 2; d[i] = (d[i] & 0x0F) | (v << 4) if x & 1 else (d[i] & 0xF0) | v

class Strip:
    """a strip of tiles: rows = list of tile lists (each 8 px tall), addressed in pixels"""
    def __init__(self, d, rows): self.d, self.rows = d, rows
    def put(self, x, y, v):
        r = self.rows[y // 8]
        if 0 <= x < 8 * len(r): setp(self.d, r[x // 8], x % 8, y % 8, v)

def stripes(s, x0, x1, y0, y1):
    for y in range(y0, y1):
        for x in range(x0, x1): s.put(x, y, 2 if y % 2 == 0 else 1)

def text(s, x, y, word, color=15):
    for c in word:
        if c == ' ': x += 3; continue
        g = THIN[c]
        for yy, r in enumerate(g):
            for xx, cc in enumerate(r):
                if cc == '#': s.put(x + xx, y + yy, color)
        x += max(len(r) for r in g) + 1

def store(rom, addr, data, clen, name):
    c = compress(bytes(data))
    if len(c) <= clen: rom[addr:addr + len(c)] = c; where = "in place"
    else:
        p = find_free(rom, len(c)); rom[p:p + len(c)] = c; n = 0
        old = struct.pack("<I", 0x08000000 + addr); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
        while i >= 0:
            if i % 4 == 0: rom[i:i + 4] = new; n += 1
            i = rom.find(old, i + 4)
        where = "moved to 0x%X (%d pointers)" % (p, n)
    print("%s: %d -> %d bytes, %s" % (name, clen, len(c), where))

# lowercase keyboard: the かな tab's glyphs あ..の + は are codes 0x61-0x7A (= ASCII a-z; the dialogue VWF already
# shows those codes as English lowercase), redrawn as a-z in the keyboard style (1-px white stroke 15, outline 14,
# 16x16 cell = 2x2 tiles, capitals use rows 3-12). The name line copies the same tiles. し (l) has the shared blank
# tile 0 as its top right: l stays in the left half.
LOWER_TILES = [(0x018, 0x019, 0x038, 0x039), (0x01A, 0x01B, 0x03A, 0x03B), (0x01C, 0x01D, 0x03C, 0x03D),
    (0x01E, 0x01F, 0x03E, 0x03F), (0x040, 0x041, 0x060, 0x061), (0x042, 0x043, 0x062, 0x063),
    (0x044, 0x045, 0x064, 0x065), (0x046, 0x047, 0x066, 0x067), (0x048, 0x049, 0x068, 0x069),
    (0x04A, 0x04B, 0x06A, 0x06B), (0x04C, 0x04D, 0x06C, 0x06D), (0x04E, 0x000, 0x06E, 0x06F),
    (0x050, 0x051, 0x070, 0x071), (0x052, 0x053, 0x072, 0x073), (0x054, 0x055, 0x074, 0x075),
    (0x056, 0x057, 0x076, 0x077), (0x058, 0x059, 0x078, 0x079), (0x05A, 0x05B, 0x07A, 0x07B),
    (0x05C, 0x05D, 0x07C, 0x07D), (0x05E, 0x05F, 0x07E, 0x07F), (0x080, 0x081, 0x0A0, 0x0A1),
    (0x082, 0x083, 0x0A2, 0x0A3), (0x084, 0x085, 0x0A4, 0x0A5), (0x086, 0x087, 0x0A6, 0x0A7),
    (0x088, 0x089, 0x0A8, 0x0A9), (0x08A, 0x08B, 0x0AA, 0x0AB)]
B3 = ["", "", ""]
LOWER = {   # rows 3-14 of the cell (x-height rows 6-12, descenders 13-14)
 "a": B3 + [".####.", ".....#", ".#####", "#....#", "#....#", "#...##", ".###.#"],
 "b": ["#.....", "#.....", "#.....", "#.###.", "##...#", "#....#", "#....#", "#....#", "##...#", "#.###."],
 "c": B3 + [".####.", "#....#", "#.....", "#.....", "#.....", "#....#", ".####."],
 "d": [".....#", ".....#", ".....#", ".###.#", "#...##", "#....#", "#....#", "#....#", "#...##", ".###.#"],
 "e": B3 + [".####.", "#....#", "#....#", "######", "#.....", "#....#", ".####."],
 "f": ["..###.", ".#...#", ".#....", "####..", ".#....", ".#....", ".#....", ".#....", ".#....", ".#...."],
 "g": B3 + [".###.#", "#...##", "#....#", "#....#", "#....#", "#...##", ".###.#", ".....#", ".####."],
 "h": ["#.....", "#.....", "#.....", "#.###.", "##...#", "#....#", "#....#", "#....#", "#....#", "#....#"],
 "i": ["", ".#..", "", "##..", ".#..", ".#..", ".#..", ".#..", ".#..", "###."],
 "j": ["", "...#", "", "..##", "...#", "...#", "...#", "...#", "...#", "...#", "#..#", ".##."],
 "k": ["#....", "#....", "#....", "#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
 "l": ["##.", ".#.", ".#.", ".#.", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
 "m": B3 + ["###.##.", "#..#..#", "#..#..#", "#..#..#", "#..#..#", "#..#..#", "#..#..#"],
 "n": B3 + ["#.###.", "##...#", "#....#", "#....#", "#....#", "#....#", "#....#"],
 "o": B3 + [".####.", "#....#", "#....#", "#....#", "#....#", "#....#", ".####."],
 "p": B3 + ["#.###.", "##...#", "#....#", "#....#", "#....#", "##...#", "#.###.", "#.....", "#....."],
 "q": B3 + [".###.#", "#...##", "#....#", "#....#", "#....#", "#...##", ".###.#", ".....#", ".....#"],
 "r": B3 + ["#.###.", "##...#", "#.....", "#.....", "#.....", "#.....", "#....."],
 "s": B3 + [".####.", "#....#", "#.....", ".####.", ".....#", "#....#", ".####."],
 "t": ["", ".#....", ".#....", "####..", ".#....", ".#....", ".#....", ".#....", ".#...#", "..###."],
 "u": B3 + ["#....#", "#....#", "#....#", "#....#", "#....#", "#...##", ".###.#"],
 "v": B3 + ["#....#", "#....#", "#....#", ".#..#.", ".#..#.", "..##..", "..##.."],
 "w": B3 + ["#.....#", "#.....#", "#..#..#", "#..#..#", "#..#..#", "#.#.#.#", ".#...#."],
 "x": B3 + ["#....#", ".#..#.", "..##..", "..##..", "..##..", ".#..#.", "#....#"],
 "y": B3 + ["#....#", "#....#", "#....#", "#....#", "#....#", "#...##", ".###.#", ".....#", ".####."],
 "z": B3 + ["######", "....#.", "...#..", "..#...", ".#....", "#.....", "######"]}

def lower_glyph(data, tiles, rows, x0=None):
    w = max(len(r) for r in rows)
    if x0 is None: x0 = (16 - w) // 2
    ink = {(x0 + x, 3 + y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "#"}
    ring = {(x + dx, y + dy) for (x, y) in ink for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - ink
    for k, t in enumerate(tiles):
        if t: data[t * 32:t * 32 + 32] = bytes(32)
    for pts, v in ((ring, 14), (ink, 15)):
        for (x, y) in pts:
            t = tiles[(y // 8) * 2 + x // 8]
            if t == 0: raise SystemExit("name entry: %r needs the shared blank tile" % rows)
            setp(data, t, x % 8, y % 8, v)

DEFAULT_NAME = 0x6AD8F8   # 8 bytes, padded with spaces (0x20); read via pointer at 0x40D2C

def main():
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    # default player name ショウ -> Sho (lowercase = the abc tab, codes 0x61-0x7A)
    rom[DEFAULT_NAME:DEFAULT_NAME + 8] = b"Sho     "
    sel, sclen = lz77(bytes(rom), SEL_BLOCK); sel = bytearray(sel)
    for tiles, word in SEL_TABS:
        for t in tiles: sel[t * 32:t * 32 + 32] = bytes(32)
        text(Strip(sel, [list(tiles)]), (24 - thin_width(word)) // 2, 0, word)
    store(rom, SEL_BLOCK, sel, sclen, "name entry selected tabs")
    data, clen = lz77(bytes(rom), BLOCK); data = bytearray(data)
    s = Strip(data, list(TITLE))
    stripes(s, 0, 64, 4, 13)
    text(s, (64 - thin_width("Enter Name")) // 2, 5, "Enter Name")
    s = Strip(data, list(MSG_TITLE))
    stripes(s, 0, 96, 4, 13)
    text(s, (96 - thin_width("Trump Card Message")) // 2, 5, "Trump Card Message")
    s = Strip(data, list(DECK_TITLE))
    stripes(s, 0, 48, 4, 13)
    text(s, (48 - thin_width("Deck Name")) // 2, 5, "Deck Name")
    s = Strip(data, list(PW_TITLE))
    stripes(s, 0, 64, 4, 13)
    text(s, (64 - thin_width("Password")) // 2, 5, "Password")
    # password screen: same frame, original hiragana glyphs, tab 0 labelled Hira (vwf.asm kb_load picks the sheet
    # by mode 0x0201DE44 == 2 and reads its address from PW_SHEET_SLOT)
    pw = bytearray(data)
    for tiles, word in [(TABS[0][0], "Hira")] + TABS[1:]:
        s = Strip(pw, [list(tiles)])
        stripes(s, 0, 24, 0, 7)
        text(s, (24 - thin_width(word)) // 2, 0, word)
    c = compress(bytes(pw)); p = find_free(rom, len(c)); rom[p:p + len(c)] = c
    assert struct.unpack_from("<I", rom, PW_SHEET_SLOT)[0] == 0x0861233C, "name entry: PW_SHEET_SLOT not from vwf.asm"
    struct.pack_into("<I", rom, PW_SHEET_SLOT, 0x08000000 + p)
    print("password keyboard sheet: %d bytes at 0x%X" % (len(c), p))
    for tiles, word in TABS:
        s = Strip(data, [list(tiles)])
        stripes(s, 0, 24, 0, 7)
        text(s, (24 - thin_width(word)) // 2, 0, word)
    for c, tiles in zip("abcdefghijklmnopqrstuvwxyz", LOWER_TILES):
        lower_glyph(data, tiles, LOWER[c], 4 if c == "l" else None)
    store(rom, BLOCK, data, clen, "name entry frame")
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
