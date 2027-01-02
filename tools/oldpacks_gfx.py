"""oldpacks_gfx.py ROM
Graphics and tables of the old-set booster packs (oldpacks_hooks.asm, pack numbers 6-10 = DM-01 to DM-05).
The packs have a plain design of their own (pack(): a foil pack in one colour with a label band), drawn here; no
picture of the game or of another game is used for them.
  imgtext.py (earlier build step) calls grey_row() and draws the pack names: both add tiles to the Buy Packs sheet
      and write to the tables below (NAMES_S slots 6-10, NAMES_O packs 6-10, ROW2).
  this step copies the game's own records into the long tables (after imgtext.py has drawn the English names):
      select screen   0x0860A5EA, 5 x 0x40 (slot 0 deck case, 1-4 the set packs) -> NAMES_S slots 0-5
      opening screen  0x0860CBF8, 5 x 0x40 (packs 1-4, Extra Pack)               -> NAMES_O packs 1-5
      ROW1            the strip of the game's five grey icons (cut from map 0x0860A78A: x 4-28, y 3-11), to put
                      it back when the player leaves the old packs' page."""
import sys, os, struct
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
PK_AREA = 0xB20000
NAMES_S, NAMES_O = PK_AREA + 0x900, PK_AREA + 0xC00
ROW1, ROW2 = PK_AREA + 0x1000, PK_AREA + 0x1200           # 25 x 9 map entries each
SEL, OPEN, REC = 0x60A5EA, 0x60CBF8, 0x40
ICON_MAP, ROW_X, ROW_Y, ROW_W, ROW_H = 0x60A78A, 1, 3, 28, 9          # the deck case icon is 7 tiles wide (x 1-7)
ICON_COL = 3                                               # the first pack icon of the strip: column 3 (x 4), then every 5
# sprite frames: the coloured picture of the selected pack is a frame of sprite set 4 (master table 0x0816FB8C:
# entry 4 -> 95 records of 12 bytes: picture (LZ, 128 x 40 8bpp sheet), palette, u16 tiles, u16 palettes of 16;
# entry 10 -> 95 layout records of 12 bytes as well: pointer to the animation table, pointer to the piece table, a
# third pointer; read at 0x08002594 / 0x080025BC / 0x080025E4). Frames 0x3D-0x41 are the deck case and the four
# packs. The old packs get the frames 0x5F-0x63 in longer copies of both tables.
MASTER, SET_FRAMES, FRAME_SRC, FRAME_NEW = 0x16FB8C, 95, 0x3E, 0x5F
# frame 0x10 of the set is the opening screen's sheet (4bpp, 7 palettes): the strip torn off the pack, the "NEW!"
# label, the glow. A pack's strip is two animations (3/4, 6/7, 8/9, ...: whole, tearing). The first pack's uses
# palette 0 of the frame, which the label uses too; the second pack's (pieces 24-27) is the only user of palette 1.
# All 16 sprite palettes are taken on that screen (0-3 frame 0x2D, 4-10 frame 0x10, 11-15 the five card
# thumbnails), and a frame number of its own would load its palettes a second time (table of loaded frames
# 0x020100A4, 0x080019B8; 7 more ran over into the background's colours). So the old packs show the second pack's
# strip (animations 6/7 in PK_FRAMES) and pk_strip (oldpacks_hooks.asm) overwrites the loaded palette 1 of the
# frame with the pack's colours from STRIP_PAL: the game's own colours by brightness -> dark / body / light.
STRIP_SRC, STRIP_PAL = 0x10, PK_AREA + 0x1E00
# With the pack pictures from Duel Masters 2 (oldpacks_art.py: 40 pixels wide, with a header of their own) the
# strip, 48 wide, sat on the pack like a lid. STRIP_HIDE: u16 flag (set by oldpacks_art.py), then (first tile,
# tiles) of every tile row of the sprites of the second pack's strip pieces 24-27, end 0xFFFF: pk_strip clears those tiles in video
# memory when the flag is set, so the strip is invisible and the pack stays whole.
STRIP_HIDE = PK_AREA + 0x1EC0
# sprite sizes in tiles (width, height) by (shape, size); the game uses the 2D tile mapping: a sprite's rows are
# 32 tiles apart, so the list has one entry per row
OBJ_TILES = {(0, 0): (1, 1), (0, 1): (2, 2), (0, 2): (4, 4), (0, 3): (8, 8), (1, 0): (2, 1), (1, 1): (4, 1), (1, 2): (4, 2), (1, 3): (8, 4),
             (2, 0): (1, 2), (2, 1): (1, 4), (2, 2): (2, 4), (2, 3): (4, 8)}
SET4_NEW, LAY4_NEW, GFX = PK_AREA + 0x1400, PK_AREA + 0x1900, PK_AREA + 0x2000
PIC_X, PIC_Y, PIC_W, PIC_H = 8, 4, 32, 72                  # the pack inside the selection frame of the 48 x 80 sprite
# one colour per set: (body, light, dark) as 5-bit r, g, b
HUES = [((24, 6, 6), (31, 16, 14), (14, 2, 3)), ((5, 20, 8), (15, 28, 15), (2, 11, 4)), ((6, 11, 26), (15, 20, 31), (2, 5, 15)),
        ((17, 7, 23), (25, 16, 30), (9, 3, 13)), ((27, 15, 3), (31, 23, 11), (16, 8, 1))]
def rgb15(c): return c[0] | c[1] << 5 | c[2] << 10
def sheet_xy(x, y):
    """pixel of the 48 x 80 sprite -> pixel of its 128 x 40 sheet (the sprite is six pieces of the sheet)"""
    if y < 32: return x, y
    if y < 64: return 48 + x, y - 32
    return (96 + x, y - 64) if x < 32 else (96 + x - 32, 16 + y - 64)
SEL_PAL = 0x606CB2                                         # 10 x 16 colours; the grey icons use palette 1
NAMES = ["DM-01 Booster", "DM-02 Booster", "DM-03 Booster", "DM-04 Booster", "DM-05 Booster"]

# 5x7 letters for the label
FONT = {"D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."], "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
        "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."], "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
        "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"], "3": [".###.", "#...#", "....#", "..##.", "....#", "#...#", ".###."],
        "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."], "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
        "9": [".###.", "#...#", "#...#", ".####", "....#", "#...#", ".###."]}
# logical colours of the design
CLEAR, EDGE, BODY, LIGHT, DARK, BAND, INK = range(7)

def pack(w, h, number):
    """the plain pack, w x h pixels of logical colours: crimped top and bottom edge, a light stripe down the left,
    a darker right side, and a band with "DM" and the set number"""
    p = [[CLEAR] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            crimp = 0
            if y < 3 or y >= h - 3: crimp = 1 if (x // 2 + (y if y < 3 else h - 1 - y)) % 2 else 0     # zigzag teeth
            if crimp and (y == 0 or y == h - 1): continue
            c = BODY
            if x < 1 or x >= w - 1 or y < 1 or y >= h - 1: c = EDGE
            elif y == 3 or y == h - 4: c = DARK                                                      # the seal lines
            elif w // 8 <= x < w // 8 + max(2, w // 12): c = LIGHT
            elif x >= w - w // 5: c = DARK
            p[y][x] = c
    by0, by1 = h * 3 // 8, h * 3 // 8 + (24 if w < 40 else 32)
    for y in range(by0, by1):
        for x in range(1, w - 1): p[y][x] = EDGE if y in (by0, by1 - 1) else BAND
    def text(s, y0, scale):
        tw = len(s) * 6 * scale - scale; x0 = (w - tw) // 2
        for k, ch in enumerate(s):
            for yy, row in enumerate(FONT[ch]):
                for xx, c in enumerate(row):
                    if c == "#":
                        for dy in range(scale):
                            for dx in range(scale): p[y0 + yy * scale + dy][x0 + (k * 6 + xx) * scale + dx] = INK
    if w < 40: text("DM", by0 + 3, 1); text("%02d" % number, by0 + 13, 1)
    else: text("DM", by0 + 4, 1); text("%02d" % number, by0 + 14, 2)
    return p

def lum15(c): return (c & 31) * 3 + (c >> 5 & 31) * 6 + (c >> 10 & 31)

def grey_row(rom, s, more, out):
    """the strip of five grey packs for the old packs' page: tiles into the sheet `s` (new tiles from more()),
    25 x 9 map entries (palette 1, like the game's grey icons) to `out`"""
    pal = [struct.unpack_from("<H", rom, SEL_PAL + 32 + 2 * k)[0] for k in range(16)]
    order = sorted(range(1, 16), key=lambda k: lum15(pal[k]))            # palette 1 from dark to light (0 = clear)
    pick = lambda f: order[min(14, int(f * 14))]
    shade = {EDGE: pick(0.0), DARK: pick(0.3), BODY: pick(0.5), LIGHT: pick(0.75), BAND: pick(1.0), INK: pick(0.1), CLEAR: 0}
    blank = struct.unpack_from("<H", rom, ICON_MAP + 2 * (ROW_Y * 30 + 8))[0]               # the gap between two icons
    ent = [[blank] * ROW_W for _ in range(ROW_H)]; cells = {}
    for n in range(5):
        p = pack(32, 72, n + 1)
        for ty in range(9):
            for tx in range(4):
                px = tuple(tuple(shade[p[ty * 8 + y][tx * 8 + x]] for x in range(8)) for y in range(8))
                if px not in cells:
                    t = cells[px] = more()
                    for y in range(8):
                        for x in range(8): s.put((t % s.cols) * 8 + x, (t // s.cols) * 8 + y, px[y][x])
                ent[ty][ICON_COL + 5 * n + tx] = 0x1000 | cells[px]
    if any(rom[out:out + ROW_W * ROW_H * 2]): raise SystemExit("old packs: the strip table is not empty")
    for y in range(ROW_H):
        for x in range(ROW_W): struct.pack_into("<H", rom, out + 2 * (y * ROW_W + x), ent[y][x])
    return len(cells)

def sprite_frames(rom):
    """frames 0x5F-0x63 of sprite set 4: the sheet of the first set pack (frame 0x3E: selection frame, glow and the
    150 DP tag) with the plain pack drawn inside the frame, and its palette with the entries 1-6 set to the pack's
    colours (the frame, glow and tag use 0 and 65-79 only)"""
    from lzscan import lz77
    from panel_gfx import compress
    s4 = struct.unpack_from("<I", rom, MASTER + 16)[0] - 0x08000000
    lay = struct.unpack_from("<I", rom, MASTER + 40)[0] - 0x08000000
    if s4 >= PK_AREA or lay >= PK_AREA: raise SystemExit("old packs: sprite set 4 is already extended")
    if any(rom[SET4_NEW:SET4_NEW + 1200]) or any(rom[LAY4_NEW:LAY4_NEW + 1200]) or rom[GFX:GFX + 0x8000] != b"\xff" * 0x8000:
        raise SystemExit("old packs: the sprite tables / graphics area are not empty")
    g, pal, tiles, npal = struct.unpack_from("<IIHH", rom, s4 + 12 * FRAME_SRC)
    sheet = lz77(bytes(rom), g - 0x08000000)[0]; palette = bytes(rom[pal - 0x08000000:pal - 0x08000000 + 32 * npal])
    if len(sheet) != 5120 or npal != 5: raise SystemExit("old packs: frame 0x%X of set 4 is not a pack sprite" % FRAME_SRC)
    used = {sheet[(sy // 8) * 1024 + (sx // 8) * 64 + (sy % 8) * 8 + sx % 8]
            for y in range(80) for x in range(48) if not (PIC_X <= x < PIC_X + PIC_W and PIC_Y <= y < PIC_Y + PIC_H)
            for sx, sy in [sheet_xy(x, y)]} | {sheet[(y // 8) * 1024 + (x // 8) * 64 + (y % 8) * 8 + x % 8] for y in range(16, 40) for x in range(112, 128)} \
           | {sheet[4 * 1024 + (x // 8) * 64 + (y % 8) * 8 + x % 8] for y in range(8) for x in range(128)}
    if used & set(range(1, 7)): raise SystemExit("old packs: the selection frame or price tag uses palette entries 1-6")
    rom[SET4_NEW:SET4_NEW + 12 * SET_FRAMES] = rom[s4:s4 + 12 * SET_FRAMES]
    rom[LAY4_NEW:LAY4_NEW + 12 * SET_FRAMES] = rom[lay:lay + 12 * SET_FRAMES]
    q = GFX
    for n in range(5):
        p = pack(PIC_W, PIC_H, n + 1); sh = bytearray(sheet)
        for y in range(PIC_H):
            for x in range(PIC_W):
                sx, sy = sheet_xy(PIC_X + x, PIC_Y + y)
                sh[(sy // 8) * 1024 + (sx // 8) * 64 + (sy % 8) * 8 + sx % 8] = p[y][x]       # logical colour = palette entry
        body, light, dark = HUES[n]; pl = bytearray(palette)
        for k, c in ((EDGE, (3, 3, 4)), (BODY, body), (LIGHT, light), (DARK, dark), (BAND, (30, 30, 30)), (INK, (4, 4, 6))):
            struct.pack_into("<H", pl, 2 * k, rgb15(c))
        c = compress(bytes(sh)); rom[q:q + len(c)] = c; gp = q; q = (q + len(c) + 3) & ~3
        rom[q:q + len(pl)] = pl; pp = q; q += len(pl)
        f = SET_FRAMES + n
        if f != FRAME_NEW + n: raise SystemExit("old packs: frame numbering")
        struct.pack_into("<IIHH", rom, SET4_NEW + 12 * f, 0x08000000 + gp, 0x08000000 + pp, tiles, npal)
        rom[LAY4_NEW + 12 * f:LAY4_NEW + 12 * f + 12] = rom[lay + 12 * FRAME_SRC:lay + 12 * FRAME_SRC + 12]
    g, pal, tiles, npal = struct.unpack_from("<IIHH", rom, s4 + 12 * STRIP_SRC)
    palette = bytes(rom[pal - 0x08000000 + 32:pal - 0x08000000 + 64])                # palette 1 of the frame
    if npal != 7: raise SystemExit("old packs: frame 0x%X of set 4 is not the opening sheet" % STRIP_SRC)
    for n in range(5):
        body, light, dark = HUES[n]; pl = bytearray(palette)
        for k in range(1, 16):
            t = lum15(struct.unpack_from("<H", palette, 2 * k)[0]) / 310.0
            a, b, u = (dark, body, t * 2) if t < 0.5 else (body, light, t * 2 - 1)
            struct.pack_into("<H", pl, 2 * k, rgb15(tuple(int(round(a[i] + (b[i] - a[i]) * u)) for i in range(3))))
        if any(rom[STRIP_PAL + 32 * n:STRIP_PAL + 32 * n + 32]): raise SystemExit("old packs: the strip palettes are not empty")
        rom[STRIP_PAL + 32 * n:STRIP_PAL + 32 * n + 32] = pl
    pt = struct.unpack_from("<I", rom, lay + 12 * STRIP_SRC + 4)[0] - 0x08000000
    runs = set()
    for piece in range(24, 28):
        a = struct.unpack_from("<I", rom, pt + 4 * piece)[0] - 0x08000000
        for i in range(rom[a]):
            e = rom[a + 1 + 7 * i:a + 8 + 7 * i]
            if e[5] >> 4 != 1 or e[6] != 0xFF: raise SystemExit("old packs: strip piece %d is not what it was" % piece)
            w, h = OBJ_TILES[(e[1] >> 6, e[3] >> 6)]
            for r in range(h): runs.add(((e[4] | (e[5] & 3) << 8) + 32 * r, w))
    tb = struct.pack("<H", 0) + b"".join(struct.pack("<HH", t, c) for t, c in sorted(runs)) + struct.pack("<H", 0xFFFF)
    if len(tb) > 0x100 or any(rom[STRIP_HIDE:STRIP_HIDE + len(tb)]): raise SystemExit("old packs: no room for the strip tile list")
    rom[STRIP_HIDE:STRIP_HIDE + len(tb)] = tb
    struct.pack_into("<I", rom, MASTER + 16, 0x08000000 + SET4_NEW)
    struct.pack_into("<I", rom, MASTER + 40, 0x08000000 + LAY4_NEW)
    return q

def open_art(rom, q):
    """the picture of the pack on the opening screen, by pack number - 1 in PK_ART (picture, palette) and PK_THIRD
    (map): an LZ picture of 80 tiles 8bpp (tile 0 empty), 64 colours, a map of 6 x 12 tiles whose first row is
    empty. The old packs (entries 5-9) get the plain pack, 48 x 88, in the palette of the first set pack with the
    entries 1-6 replaced."""
    from panel_gfx import compress
    art, third = PK_AREA + 0x840, PK_AREA + 0x890
    pal0 = struct.unpack_from("<I", rom, art + 4)[0] - 0x08000000
    palette = bytes(rom[pal0:pal0 + 128])
    for n in range(5):
        p = pack(48, 88, n + 1); img = bytearray(80 * 64); mp = [0] * 6
        for ty in range(11):
            for tx in range(6):
                t = 1 + ty * 6 + tx; mp.append(t)
                for y in range(8):
                    for x in range(8): img[t * 64 + y * 8 + x] = p[ty * 8 + y][tx * 8 + x]
        body, light, dark = HUES[n]; pl = bytearray(palette)
        for k, c in ((EDGE, (3, 3, 4)), (BODY, body), (LIGHT, light), (DARK, dark), (BAND, (30, 30, 30)), (INK, (4, 4, 6))):
            struct.pack_into("<H", pl, 2 * k, rgb15(c))
        c = compress(bytes(img)); rom[q:q + len(c)] = c; gp = q; q = (q + len(c) + 3) & ~3
        rom[q:q + 128] = pl; pp = q; q += 128
        rom[q:q + 144] = struct.pack("<72H", *mp); mq = q; q += 144
        struct.pack_into("<II", rom, art + 8 * (5 + n), 0x08000000 + gp, 0x08000000 + pp)
        struct.pack_into("<I", rom, third + 4 * (5 + n), 0x08000000 + mq)
    if q > GFX + 0x8000: raise SystemExit("old packs: graphics area is full")
    return q

def main():
    rom = bytearray(open(sys.argv[1], "rb").read())
    if any(rom[NAMES_S:NAMES_S + 6 * REC]) or any(rom[NAMES_O:NAMES_O + 5 * REC]) or any(rom[ROW1:ROW1 + 2 * ROW_W * ROW_H]):
        raise SystemExit("old packs: the tables are not empty (step run twice?)")
    if not any(rom[NAMES_S + 6 * REC:NAMES_S + 11 * REC]) or not any(rom[NAMES_O + 5 * REC:NAMES_O + 10 * REC]) or not any(rom[ROW2:ROW2 + 2 * ROW_W * ROW_H]):
        raise SystemExit("old packs: imgtext.py has not drawn the old packs' names and strip")
    for slot, src in enumerate([0, 1, 2, 3, 4, 0]):
        rom[NAMES_S + slot * REC:NAMES_S + (slot + 1) * REC] = rom[SEL + src * REC:SEL + (src + 1) * REC]
    for k in range(5):
        rom[NAMES_O + k * REC:NAMES_O + (k + 1) * REC] = rom[OPEN + k * REC:OPEN + (k + 1) * REC]
    for y in range(ROW_H):
        a = ICON_MAP + 2 * ((ROW_Y + y) * 30 + ROW_X)
        rom[ROW1 + 2 * y * ROW_W:ROW1 + 2 * (y + 1) * ROW_W] = rom[a:a + 2 * ROW_W]
    q = sprite_frames(rom)
    q = open_art(rom, q)
    open(sys.argv[1], "wb").write(rom)
    print("old packs: name tables for 11 slots / 10 packs, icon strips, 5 sprite frames, 5 opening pictures (data to 0x%X)" % q)

if __name__ == "__main__":
    main()
