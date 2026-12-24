"""sprite_gfx.py ROM [OUT.gba]
English text in the duel sprite sheets (LZ77, 4bpp, 2D layout 32 tiles wide):
  0x6D8A84 (768 tiles): step banners エンド アンタップ ドロー マナチャージ メイン コスト アタック ターゲット ブロック
  0x08B8DC (512 tiles): マナチャージ banner, 酔い (summoning sickness), パワーアップ, パワーアップ&酔い,
                        あと N まい (cards left), 相手をまっています (link: waiting)
Banners: striped boxes (alternating rows); the old text is erased by restoring each row's stripe color and the
English word is drawn centered with the 12x16 English font (ink 15, outline 13).
The ブロック banner is shown as sheet cols 16-19 followed by cols 14-15 (seen in OBJ VRAM), so its English
word is drawn on a 48-px canvas and split the same way.
Small overlays use the thin 5x7 font. Sheets are recompressed in place or moved (pointers updated)."""
import sys, os, struct, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free
from build_font_vwf8 import F as THIN

FONT = open(os.path.join(B, "build", "en_font.bin"), "rb").read()
WID = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths.json"))).items()}

def getpx(d, X, Y):
    t = (Y // 8) * 32 + X // 8; b = d[t * 32 + (Y % 8) * 4 + (X % 8) // 2]; return (b >> 4) if X & 1 else b & 15
def setpx(d, X, Y, v):
    t = (Y // 8) * 32 + X // 8; i = t * 32 + (Y % 8) * 4 + (X % 8) // 2
    d[i] = (d[i] & 0x0F) | (v << 4) if X & 1 else (d[i] & 0xF0) | v

def big_width(word): return sum(WID.get(ord(c), 12) - 1 for c in word) + 1

def big_canvas(word, W, ink=15, outline=13):
    """16 x W canvas (None = transparent) with the word centered"""
    cv = [[None] * W for _ in range(16)]
    x = max(0, (W - big_width(word)) // 2)
    for c in word:
        g = FONT[ord(c) * 96:ord(c) * 96 + 96]
        for y in range(16):
            for xx in range(12):
                b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                if v in (15, 8) and 0 <= x + xx < W: cv[y][x + xx] = ink if v == 15 else outline
        x += WID.get(ord(c), 12) - 1
    return cv

def thin_width(s): return sum(max(len(r) for r in THIN[c]) + 1 if c != ' ' else 3 for c in s) - 1

def thin_draw(d, x, y, s, color, outline=None):
    ink = set()
    for c in s:
        if c == ' ': x += 3; continue
        g = THIN[c]
        for yy, row in enumerate(g):
            for xx, cc in enumerate(row):
                if cc == '#': ink.add((x + xx, y + yy))
        x += max(len(r) for r in g) + 1
    if outline is not None:
        for (px, py) in ink:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (px + dx, py + dy)
                    if q not in ink: setpx(d, q[0], q[1], outline)
    for (px, py) in ink: setpx(d, px, py, color)

def erase_stripes(d, x0, x1, y0, y1, stripes):
    for Y in range(y0, y1):
        vals = [getpx(d, X, Y) for X in range(x0, x1 + 1) if getpx(d, X, Y) in stripes]
        s = max(set(vals), key=vals.count) if vals else None
        if s is None: continue
        for X in range(x0, x1 + 1):
            if getpx(d, X, Y) != 0: setpx(d, X, Y, s)

def banner(d, x0, x1, y0, word, stripes=(10, 11)):
    erase_stripes(d, x0, x1, y0, y0 + 16, stripes)
    cv = big_canvas(word, x1 - x0 + 1)
    for y in range(16):
        for x in range(x1 - x0 + 1):
            if cv[y][x] is not None: setpx(d, x0 + x, y0 + y, cv[y][x])

def split_banner(d, parts, y0, word, stripes=(10, 11)):
    """parts: [(x0, x1), ...] in display order; the word is laid out across them as one canvas"""
    for x0, x1 in parts: erase_stripes(d, x0, x1, y0, y0 + 16, stripes)
    W = sum(x1 - x0 + 1 for x0, x1 in parts); cv = big_canvas(word, W); off = 0
    for x0, x1 in parts:
        for y in range(16):
            for x in range(x1 - x0 + 1):
                if cv[y][off + x] is not None: setpx(d, x0 + x, y0 + y, cv[y][off + x])
        off += x1 - x0 + 1

def fill(d, x0, x1, y0, y1, v):
    for Y in range(y0, y1 + 1):
        for X in range(x0, x1 + 1): setpx(d, X, Y, v)

def box_lines(d, x0, x1, y0, y1, bg, fg, lines):
    fill(d, x0, x1, y0, y1, bg)
    h = 8 * len(lines); ys = y0 + (y1 - y0 + 1 - h) // 2
    for i, s in enumerate(lines):
        thin_draw(d, x0 + (x1 - x0 + 1 - thin_width(s)) // 2, ys + 8 * i, s, fg)

def sheet1(d):
    for x0, x1, y0, w in [(40, 87, 128, "End"), (96, 159, 128, "Untap"), (168, 207, 128, "Draw"),
                          (32, 95, 144, "Mana"), (112, 159, 144, "Main"), (168, 207, 144, "Cost"),
                          (0, 49, 160, "Attack"), (50, 108, 160, "Target")]:
        banner(d, x0, x1, y0, w)
    split_banner(d, [(128, 159), (112, 127)], 160, "Block")

def sheet2(d):
    banner(d, 128, 191, 0, "Mana")
    box_lines(d, 40, 71, 80, 95, 15, 12, ["Sick"])                       # 酔い (summoning sickness)
    box_lines(d, 0, 31, 96, 127, 15, 12, ["Power", "Up"])                # パワーアップ
    box_lines(d, 32, 63, 96, 127, 14, 15, ["Power", "Up &", "Sick"])     # パワーアップ & 酔い
    # あと N まい -> "N left": あと (x88-103; x84-87 is the card outline) blank, まい (x104-119) "left"
    fill(d, 88, 119, 80, 89, 0)
    thin_draw(d, 104 + (16 - thin_width("left")) // 2, 81, "left", 1, outline=15)
    # 相手をまっています -> Waiting...
    erase_stripes(d, 131, 219, 106, 118, (10, 11, 12))
    cv = big_canvas("Waiting...", 88, ink=15, outline=13)
    for y in range(16):
        for x in range(88):
            if cv[y][x] is not None and 104 + y - 1 <= 118: setpx(d, 131 + x, 104 + y - 1, cv[y][x])

SHEETS = [(0x6D8A84, sheet1), (0x08B8DC, sheet2)]

# Uncompressed step banners copied to OBJ VRAM during duels: 64x16 each (8 tiles top row, 8 tiles bottom row)
RAW_BANNERS = 0x2089DC
RAW_WORDS = ["Untap", "Draw", "Mana", "Main", "Cost", "Target", "Select", "Evolve", "Confirm", "Attack",
             "Block", "End"]

def raw_banners(rom):
    for i, word in enumerate(RAW_WORDS):
        a = RAW_BANNERS + 512 * i
        # map the 16 tiles onto a 2-tile-row, 32-tile-wide scratch sheet so the sheet helpers can be reused
        buf = bytearray(64 * 32)
        for k in range(16):
            tx, ty = k % 8, k // 8
            buf[(ty * 32 + tx) * 32:(ty * 32 + tx) * 32 + 32] = rom[a + k * 32:a + k * 32 + 32]
        banner(buf, 0, 63, 0, word)
        for k in range(16):
            tx, ty = k % 8, k // 8
            rom[a + k * 32:a + k * 32 + 32] = buf[(ty * 32 + tx) * 32:(ty * 32 + tx) * 32 + 32]

def main():
    args = sys.argv[1:]
    rom = bytearray(open(args[0], "rb").read()); outp = args[1] if len(args) > 1 else args[0]
    raw_banners(rom); print("raw step banners: %d" % len(RAW_WORDS))
    for addr, fn in SHEETS:
        data, clen = lz77(bytes(rom), addr); data = bytearray(data)
        fn(data)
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
        print("sprite sheet 0x%X: %d -> %d bytes, %s" % (addr, clen, len(c), where))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
