"""oldpacks_art.py ROM [--addon ADDON.json]
The pictures of the five old-set booster packs (oldpacks_hooks.asm / oldpacks_gfx.py) from the player's own Duel
Masters 2 ROM, which sells the same five sets in its shop. Optional, like oldart_gfx.py: without the Duel Masters 2
ROM the plain packs of oldpacks_gfx.py stay. Nothing of Duel Masters 2 is stored in the tools or in the add-on data:
the patcher page (make_patcher_html.py, addOldPacks) redoes these steps on the player's ROM, and --addon only adds
the addresses below to ADDON.json ("packs").

Duel Masters 2 (found Dec 6 by running its shop in the emulator, emu/ult/shop/dm2run; the shop needs the story
stage 0x02014B9D = 5, the number of unlocked packs - 1 is the u16 at 0x02013DD0):
  0x698A54  LZ sheet, 512 tiles 8bpp (32 tiles wide): the six packs, their small icons, the "?" icon, digits
  0x698974  its palette, 112 colours
  0x69D544  per shop slot a map of 5 x 11 tiles (u16, no flips), 0x6E bytes each: the pack, 40 x 88. Slots 1-5 are
            the sets 1-5 (card ids 1-360); slot 6 is set 6, Invincible Soul, which is Duel Masters 3's first pack.
  A pack uses at most 48 colours. Colour 0 is transparent.
What is made of a pack (all formulas are integer and the same in the page):
  colours   the pack's colours, in the order of their first pixel (rows, then columns), get the entries 1..k
  opening   48 x 88 picture of the opening screen (80 tiles 8bpp, tile 0 empty): the pack in the middle; palette =
            the plain pack's with the entries 1..k
  sprite    the coloured picture of the selected pack on the select screen (frame 0x5F + n of sprite set 4, a
            128 x 40 sheet, see oldpacks_gfx.py): the pack scaled to the box of 32 x 72, source pixel
            (x * 5 // 4, y * 11 // 9); palette entries 1..k (the selection frame, glow and price tag use 0 and 65-79)
  strip     the torn-off strip is hidden (flag STRIP_HIDE, see oldpacks_gfx.py): it is 48 wide and sat on these
            packs, 40 wide with a header of their own, like a lid. Its 16 colours (PK_STRIPPAL) are still set:
            Duel Masters 3's strip colours by brightness -> dark / body / light, body = the average colour of the
            pack's top 8 rows
The grey icons of the packs that are not selected stay the plain ones (their tiles live in the shared name sheet).
New data goes to ART..ART_END, which must be empty."""
import sys, os, struct, json, zlib
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T)
sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress
DM2 = os.path.join(B, "Duel Masters 2 - Kirifuda Shoubu Ver. (Japan).gba")
DM2_SIZE, DM2_CRC = 8388608, 0x4D6A5E1D
D2_SHEET, D2_PAL, D2_MAPS, D2_MAP_STEP = 0x698A54, 0x698974, 0x69D544, 0x6E
PK_AREA = 0xB20000
PK_ART, SET4_NEW, STRIP_PAL, STRIP_HIDE = PK_AREA + 0x840, PK_AREA + 0x1400, PK_AREA + 0x1E00, PK_AREA + 0x1EC0
GREY_ART, ROW2, SEL_PAL, GREY_TILE = PK_AREA + 0x1EA0, PK_AREA + 0x1200, 0x606CB2, 640
ROW_W, ICON_COL = 28, 3
ART, ART_END = PK_AREA + 0xA000, PK_AREA + 0x20000
FRAME_NEW, STRIP_SRC = 0x5F, 0x10
PW, PH, BOX_X, BOX_Y, BOX_W, BOX_H = 40, 88, 8, 4, 32, 72
CONST = {"d2_sheet": D2_SHEET, "d2_pal": D2_PAL, "d2_maps": D2_MAPS, "d2_map_step": D2_MAP_STEP, "pk_art": PK_ART,
         "set4": SET4_NEW, "strip_pal": STRIP_PAL, "strip_hide": STRIP_HIDE, "grey_art": GREY_ART, "row2": ROW2,
         "sel_pal": SEL_PAL, "grey_tile": GREY_TILE, "art": ART, "art_end": ART_END, "frame": FRAME_NEW, "strip_src": STRIP_SRC}

def sheet_xy(x, y):
    if y < 32: return x, y
    if y < 64: return 48 + x, y - 32
    return (96 + x, y - 64) if x < 32 else (96 + x - 32, 16 + y - 64)
def u16(d, a): return struct.unpack_from("<H", d, a)[0]
def u32(d, a): return struct.unpack_from("<I", d, a)[0]
def lum15(c): return (c & 31) * 3 + (c >> 5 & 31) * 6 + (c >> 10 & 31)

def grey_icons(rom, icons, q):
    """the grey icons of the old packs' page (the packs that are not selected), like the game's own grey icons: the
    scaled pack (as the sprite) in background palette 1 of the select screen (15 greys), each pixel the grey nearest in
    brightness (lum15; ties: the lower entry). The 8x8 tiles (shared ones once) go LZ-compressed to q, GREY_ART points at
    them, pk_row unpacks them to BG tile GREY_TILE+ when it draws that page, and the pack cells of the strip map ROW2
    point at them (palette 1)."""
    pal = [u16(rom, SEL_PAL + 32 + 2 * k) for k in range(16)]
    def grey(c):
        L = lum15(c); best, bd = 1, 1 << 30
        for k in range(1, 16):
            d = abs(lum15(pal[k]) - L)
            if d < bd: best, bd = k, d
        return best
    cache = {}; tiles = []; index = {}
    if u32(rom, GREY_ART) != 0: raise SystemExit("old pack art: the grey icon pointer is already set")
    for n, ic in enumerate(icons):
        for ty in range(BOX_H // 8):
            for tx in range(BOX_W // 8):
                t = bytearray(32)
                for y in range(8):
                    for x in range(8):
                        c = ic[ty * 8 + y][tx * 8 + x]
                        if c < 0: v = 0
                        else:
                            if c not in cache: cache[c] = grey(c)
                            v = cache[c]
                        t[y * 4 + x // 2] |= v << (4 * (x & 1))
                t = bytes(t)
                if t not in index: index[t] = len(tiles); tiles.append(t)
                struct.pack_into("<H", rom, ROW2 + 2 * (ty * ROW_W + ICON_COL + 5 * n + tx), 0x1000 | (GREY_TILE + index[t]))
    if GREY_TILE + len(tiles) > 1024: raise SystemExit("old pack art: %d grey icon tiles do not fit" % len(tiles))
    c = compress(b"".join(tiles)); rom[q:q + len(c)] = c; struct.pack_into("<I", rom, GREY_ART, 0x08000000 + q)
    return (q + len(c) + 3) & ~3

def apply(rom, d2):
    sheet2 = lz77(d2, D2_SHEET)[0]
    if any(b != 0xFF for b in rom[ART:ART_END]): raise SystemExit("old pack art: the area 0x%X-0x%X is not empty" % (ART, ART_END))
    q = ART
    icons = []                                                   # per pack 72 rows of 32 15-bit colours, -1 = clear
    for n in range(5):
        m = D2_MAPS + n * D2_MAP_STEP
        src = [[0] * PW for _ in range(PH)]
        for ty in range(11):
            for tx in range(5):
                t = u16(d2, m + 2 * (ty * 5 + tx)) & 1023
                for y in range(8):
                    for x in range(8): src[ty * 8 + y][tx * 8 + x] = sheet2[t * 64 + y * 8 + x]
        remap = {0: 0}; cols = []
        for y in range(PH):
            for x in range(PW):
                v = src[y][x]
                if v not in remap: cols.append(u16(d2, D2_PAL + 2 * v) & 0x7FFF); remap[v] = len(cols)
        if len(cols) > 63: raise SystemExit("old pack art: pack %d has %d colours" % (n + 1, len(cols)))
        # opening screen
        img = bytearray(80 * 64)
        for y in range(PH):
            for x in range(PW):
                X = 4 + x; t = 1 + (y // 8) * 6 + X // 8
                img[t * 64 + (y % 8) * 8 + X % 8] = remap[src[y][x]]
        op = u32(rom, PK_ART + 8 * (5 + n) + 4) - 0x08000000
        pal = bytearray(rom[op:op + 128])
        for i, c in enumerate(cols): struct.pack_into("<H", pal, 2 * (i + 1), c)
        c = compress(bytes(img)); rom[q:q + len(c)] = c; gp = q; q = (q + len(c) + 3) & ~3
        rom[q:q + 128] = pal; struct.pack_into("<II", rom, PK_ART + 8 * (5 + n), 0x08000000 + gp, 0x08000000 + q); q += 128
        # the selected pack's sprite
        rec = SET4_NEW + 12 * (FRAME_NEW + n)
        sg, sp = u32(rom, rec) - 0x08000000, u32(rom, rec + 4) - 0x08000000
        sh = bytearray(lz77(bytes(rom), sg)[0]); spal = bytearray(rom[sp:sp + 160])
        for y in range(BOX_H):
            for x in range(BOX_W):
                sx, sy = sheet_xy(BOX_X + x, BOX_Y + y)
                sh[(sy // 8) * 1024 + (sx // 8) * 64 + (sy % 8) * 8 + sx % 8] = remap[src[y * 11 // 9][x * 5 // 4]]
        for i, c in enumerate(cols): struct.pack_into("<H", spal, 2 * (i + 1), c)
        icons.append([[cols[remap[src[y * 11 // 9][x * 5 // 4]] - 1] if remap[src[y * 11 // 9][x * 5 // 4]] else -1
                       for x in range(BOX_W)] for y in range(BOX_H)])
        c = compress(bytes(sh)); rom[q:q + len(c)] = c; gp = q; q = (q + len(c) + 3) & ~3
        rom[q:q + 160] = spal; struct.pack_into("<II", rom, rec, 0x08000000 + gp, 0x08000000 + q); q += 160
        # the strip's colours
        s = [0, 0, 0]; cnt = 0
        for y in range(8):
            for x in range(PW):
                v = remap[src[y][x]]
                if v:
                    k = cols[v - 1]; s[0] += k & 31; s[1] += k >> 5 & 31; s[2] += k >> 10 & 31; cnt += 1
        body = [v // cnt for v in s] if cnt else [16, 16, 16]
        light = [v + (31 - v) // 2 for v in body]; dark = [v // 2 for v in body]
        bp = u32(rom, SET4_NEW + 12 * STRIP_SRC + 4) - 0x08000000 + 32
        for k in range(1, 16):
            L = lum15(u16(rom, bp + 2 * k))
            a, b, u = (dark, body, 2 * L) if 2 * L < 310 else (body, light, 2 * L - 310)
            ch = [a[i] + (b[i] - a[i]) * u // 310 for i in range(3)]
            struct.pack_into("<H", rom, STRIP_PAL + 32 * n + 2 * k, ch[0] | ch[1] << 5 | ch[2] << 10)
        if q > ART_END: raise SystemExit("old pack art: the area is full")
    q = grey_icons(rom, icons, q)
    if u16(rom, STRIP_HIDE) != 0 or u16(rom, STRIP_HIDE + 2) == 0: raise SystemExit("old pack art: no strip tile list in this ROM")
    struct.pack_into("<H", rom, STRIP_HIDE, 1)             # the strip does not fit these packs: pk_strip hides it
    return q

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    addon = sys.argv[sys.argv.index("--addon") + 1] if "--addon" in sys.argv else None
    if addon: args = [a for a in args if a != addon]
    if not os.path.exists(DM2):
        # --need-dm2 (build.py, after it chose the DM2 path): a ROM that vanished meanwhile is an error, not a skip
        if "--need-dm2" in sys.argv: raise SystemExit("old pack art: the Duel Masters 2 ROM is gone")
        print("old pack art: no Duel Masters 2 ROM in the project folder, skipped (plain packs)"); return
    d2 = open(DM2, "rb").read()
    if len(d2) != DM2_SIZE or zlib.crc32(d2) & 0xffffffff != DM2_CRC: raise SystemExit("old pack art: not the supported Duel Masters 2 dump")
    rom = bytearray(open(args[0], "rb").read())
    q = apply(rom, d2)
    open(args[0], "wb").write(rom)
    if addon and not os.path.exists(addon): raise SystemExit("old pack art: no add-on data %s (oldart_gfx.py --addon first)" % addon)
    if addon:
        a = json.load(open(addon)); a["packs"] = CONST
        a["full_crc"] = "%08X" % (zlib.crc32(rom) & 0xffffffff)        # the page checks its result against the build
        json.dump(a, open(addon, "w"))
    print("old pack art: 5 packs from Duel Masters 2 (data 0x%X-0x%X)" % (ART, q))

if __name__ == "__main__":
    main()
