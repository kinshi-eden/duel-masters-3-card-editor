"""menu_gfx.py ROM [OUT.gba] [--png DIR]
English labels for the side menus (home, shop, deck library, link, arena, card fusion, auto).
Each menu = LZ77 tileset (label strip, loaded at BG tile 0) + 1-3 raw 9x10 tilemaps (u16 tile numbers);
every label is a 2-row band (72 x 16 px). The labels are re-rendered with the English 12x16 font
(build/en_font.bin, 1 px letter gap), cut into tiles (duplicates shared, blank = tile 0) and the tileset
is recompressed (in place when it fits, else into free space with the asset pointer moved)."""
import sys, os, struct, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free

MW, MH = 9, 10
MENUS = {  # tileset: [(tilemap, [labels top to bottom]), ...]
    0x6395F4: [(0x639850, ["Deck Library", "Rules", "Keywords", "Back"])],
    0x636D30: [(0x637128, ["Buy Packs", "Free Duel", "Back"]),
               (0x6371DC, ["Buy Packs", "Free Duel", "Monthly Cup", "Back"]),
               (0x637290, ["Monthly Cup", "Spring Cup", "Summer Cup", "Autumn Cup", "Winter Cup"])],
    0x6325A8: [(0x632824, ["Card Fusion", "Badge Trade", "Back"])],
    0x6348C0: [(0x6349D8, ["Auto", "Back"])],
    0x630580: [(0x6307E8, ["Deck", "Status", "Save", "Next Week", "Back"])],
    0x62DE44: [(0x62E2D8, ["Link Duel", "Link Trade", "Password", "Rival Level", "Back"]),
               (0x62E38C, ["GBA OK", "No GBA", "Duel Record", "Back"]),
               (0x62E440, ["Card Trade", "Deck Trade", "Back"])],
    0x62BE44: [(0x62C090, ["Battle Arena", "How It Works", "Back"]),
               (0x62C144, ["Battle Arena", "Limited", "How It Works", "Back"])],
}
INK = 15                     # white in the menu strips' palette (13/14 are edge shades; plain white reads best)
YSHIFT = 2                   # the English font sits 2 px lower than the Japanese labels
MAXTILES = 128               # BG tiles 0x80+ hold the menu frame

FONT = open(os.path.join(B, "build", "en_font.bin"), "rb").read()
WID = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths.json"))).items()}

def text_px(s): return sum(WID.get(ord(c), 12) - 1 for c in s) + 1

def render(label, left=None):
    """72x16 image of color indices, text centered (or starting at x = left)"""
    img = [[0] * 72 for _ in range(16)]
    w = text_px(label); x0 = max(0, (72 - w) // 2) if left is None else left
    if w > 72: print("WARNING label %r is %d px (72 max)" % (label, w))
    x = x0
    for c in label:
        g = FONT[ord(c) * 96:ord(c) * 96 + 96]
        for y in range(16):
            for xx in range(12):
                b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                yy = y - YSHIFT
                if x + xx < 72 and v == 15 and 0 <= yy < 16:
                    img[yy][x + xx] = INK
        x += WID.get(ord(c), 12) - 1
    return img

def tile_bytes(img, cx, cy):
    out = bytearray(32)
    for y in range(8):
        for x in range(8):
            v = img[cy * 8 + y][cx * 8 + x]
            out[y * 4 + x // 2] |= v << (4 * (x & 1))
    return bytes(out)

def build(rom, ts_addr, maps, left=None):
    old, clen = lz77(bytes(rom), ts_addr)
    tiles = [bytes(32)]; index = {bytes(32): 0}; newmaps = []
    for (maddr, labels) in maps:
        mp = [0] * (MW * MH)
        for li, label in enumerate(labels):
            img = render(label, left)
            for cy in range(2):
                for cx in range(MW):
                    tb = tile_bytes(img, cx, cy)
                    if tb not in index: index[tb] = len(tiles); tiles.append(tb)
                    mp[(li * 2 + cy) * MW + cx] = index[tb]
        newmaps.append((maddr, mp))
    if len(tiles) > min(MAXTILES, len(old) // 32) and left is None:
        # not enough tiles: left-align so labels with the same first word share tiles
        return build(rom, ts_addr, maps, left=4)
    if len(tiles) > min(MAXTILES, len(old) // 32): raise SystemExit("menu 0x%X needs %d tiles (max %d)" % (ts_addr, len(tiles), MAXTILES))
    data = b"".join(tiles)
    return data, clen, newmaps, len(old) // 32

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rom = bytearray(open(args[0], "rb").read()); outp = args[1] if len(args) > 1 else args[0]
    for ts_addr, maps in MENUS.items():
        data, clen, newmaps, oldn = build(rom, ts_addr, maps)
        for maddr, mp in newmaps:
            for i, v in enumerate(mp): struct.pack_into("<H", rom, maddr + 2 * i, v)
        c = compress(data)
        assert lz77(bytes(c) + b"\0" * 8, 0)[0] == data
        if len(c) <= clen:
            rom[ts_addr:ts_addr + len(c)] = c; where = "in place"
        else:
            p = find_free(rom, len(c))
            rom[p:p + len(c)] = c; where = "moved to 0x%X" % p
            old = struct.pack("<I", 0x08000000 + ts_addr); new = struct.pack("<I", 0x08000000 + p); n = 0
            i = rom.find(old)
            while i >= 0:
                if i % 4 == 0 and i >= 0x200000: rom[i:i + 4] = new; n += 1
                i = rom.find(old, i + 4)
            where += " (%d pointers)" % n
        print("menu 0x%X: %d -> %d tiles, %d -> %d bytes, %s" % (ts_addr, oldn, len(data) // 32, clen, len(c), where))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
