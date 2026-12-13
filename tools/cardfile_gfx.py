"""cardfile_gfx.py ROM [OUT.gba]
Card file with 10 pages ("old cards - phase 2", NOTES.md): pages 0-4 as in the original (one per civilization: sets
#1-#4 = DM-06..09, promos, 12 Extra Pack cards), pages 5-9 = the old cards (sets DM-01..DM-05, ids 1-360) of each
civilization. The code side is in oldcards_p2.asm (struct moved to 0x02028000, page count, table pointers, the
page hook cf_page_hook); this step writes the tables that code reads, to fixed addresses in the free area behind the
list tables of cardlist_gfx.py, and draws the set labels:
  CF_GRID    u16[10][18][10] card ids (0 = no cell). Pages 0-4 = the original grid 0x6B390E, so the offsets of the
             five hidden promo cells that the game adds at run time stay valid. Pages 5-9: set k in rows SETS[k]
             (3 rows for DM-01, 2 rows for the others, one empty row between sets, as on the original pages);
             creatures in columns 0-6, spells in columns 8-9, in id order.
             The 60 Extra Pack cards are on both kinds of page: their EX rows on pages 0-4 are left alone (nothing
             changes for a collection without old cards) and the old pages show the complete sets.
             The game's own loop (0x08057074) copies pages 0-4 to RAM as before; cf_page_hook copies pages 5-9
             when an old page is shown for the first time (it tests the first cell of page 5, which holds a card).
  CF_CELLS   21 cell records (1 tile + palette): page * 2 = not seen, page * 2 + 1 = seen, 20 = empty cell
  CF_LABELS  11 civilization labels (3x2 cells) for the icon box at the bottom: pages 5-9 = the labels of 0-4
  CF_ANIM    icon animation numbers, index (direction - 1) * 16 + page: pages 5-9 = those of 0-4
  CF_SETMAPS 10 pointers to the set-label columns of a page (3 x 20 cells at BG 2 row 2):
             pages 0-4 CF_NEWMAP = the first 3 columns of the original 14 x 20 map 0x62A9F8 (#1-#4, PR, EX; its other
             columns are empty), pages 5-9 CF_OLDMAP with DM-01 .. DM-05 next to the rows of each set.
             The game still draws the original map when the screen opens; cf_page_hook draws a page's map over it
             when the labels on screen are not the page's (screen opened on an old page, page change 4 <-> 5, 9 <-> 0)
  CF_TILES   the tiles of those labels (4bpp, CF_NTILES tiles). cf_page_hook copies them to the BG tiles CF_TILE0..
             in VRAM, which the card file sheet (LZ, pointer at 0x57D44; 128 tiles) leaves blank and unused. The
             sheet itself is not changed (a different LZ block also shifted the screen's frame timing).
The labels use thin 6-pixel letters in the sheet's white (colour 15). The label column is only 16 pixels wide (the
cell to its left lies under the frame of BG 1), so a label is two lines, "DM" over "01", centred in the rows of
its set."""
import sys, os, struct
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77

DB = 0x213EA0
GRID0, CELLS0, LABELS0, ANIM0, SETMAPS0 = 0x6B390E, 0x62B530, 0x62B4E8, 0x6B3904, 0x6B38F0     # original tables
CF_GRID, CF_CELLS, CF_LABELS, CF_ANIM, CF_SETMAPS, CF_NEWMAP, CF_OLDMAP = 0xB16000, 0xB16E10, 0xB16E40, 0xB16EC8, 0xB16EE8, 0xB16F10, 0xB16F88
CF_TILES, CF_TILE0, CF_NTILES = 0xB17000, 0x52, 13          # as in oldcards_p2.asm
CF_END = CF_TILES + 32 * CF_NTILES
SHEET_PTR = 0x57D44                    # literal of the sheet (imgtext.py moves the sheet)
MAPS = ((0x62A548, 600), (0x62A098, 600)) + tuple((0x62A9F8 + 0x230 * k, 280) for k in range(5))    # maps using the sheet
# pointer literals set by oldcards_p2.asm: the tables written here are only reachable through them
LITERALS = ((0x5714C, CF_GRID), (0x571FC, CF_CELLS), (0x57278, CF_CELLS), (0x572D8, CF_LABELS), (0x57310, CF_LABELS),
            (0x57D60, CF_LABELS), (0x572E0, CF_ANIM))
SETS = [(1, 120, 0, 3), (121, 180, 4, 2), (181, 240, 7, 2), (241, 300, 10, 2), (301, 360, 13, 2)]    # ids lo-hi, first row, rows

GLYPH = {"D": ["###.", "#..#", "#..#", "#..#", "#..#", "###."], "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#"],
         "0": [".##.", "#..#", "#..#", "#..#", "#..#", ".##."],
         "1": ["..#.", ".##.", "..#.", "..#.", "..#.", ".###"], "2": [".##.", "#..#", "...#", "..#.", ".#..", "####"],
         "3": ["###.", "...#", ".##.", "...#", "...#", "###."], "4": ["#..#", "#..#", "#..#", "####", "...#", "...#"],
         "5": ["####", "#...", "###.", "...#", "#..#", ".##."]}
def label_bits(n, rows):
    """16 x (8 * rows) pixels: 'DM' over '0n', centred in the two label columns and in the rows of the set"""
    h = 8 * rows; bits = [[0] * 16 for _ in range(h)]
    def put(text, x, y):
        for ch in text:
            g = GLYPH[ch]
            for yy in range(6):
                for k, c in enumerate(g[yy]):
                    if c == "#": bits[y + yy][x + k] = 1
            x += len(g[0]) + 1
    y = (h - 14) // 2
    put("DM", 3, y); put("0%d" % n, 4, y + 8)
    return bits

def tile_of(bits, col, row):
    """4bpp tile (colour 15) of cell (col, row) of the label bitmap"""
    d = bytearray(32)
    for y in range(8):
        for x in range(8):
            if bits[row * 8 + y][col * 8 + x]: d[y * 4 + x // 2] |= 15 << (4 * (x & 1))
    return bytes(d)

def main():
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    jp = open(os.path.join(B, "Duel Masters 3.gba"), "rb").read()
    u16s = lambda r, a, n: list(struct.unpack_from("<%dH" % n, r, a))
    for a, v in LITERALS:
        if struct.unpack_from("<I", rom, a)[0] != 0x08000000 + v:
            raise SystemExit("card file: literal 0x%X does not point to 0x%X (oldcards_p2.asm and this step disagree)" % (a, v))
    vwf = bytes(rom[0x7B6000:0x7BC000])     # cf_page_hook's own literals (in the VWF area)
    for v in (0x08000000 + CF_SETMAPS, 0x08000000 + CF_TILES, 0x06000000 + 32 * CF_TILE0, 0x08000000 + CF_GRID + 1800):
        if struct.pack("<I", v) not in vwf: raise SystemExit("card file: cf_page_hook does not use 0x%08X (oldcards_p2_code.asm and this step disagree)" % v)
    if rom[0x570D2:0x570D4] != bytes([0x04, 0x28]):       # cmp r0, #4
        raise SystemExit("card file: the grid copy loop 0x57074 is expected to copy pages 0-4 (cf_page_hook copies 5-9)")
    if len(rom) < 0x1000000 or rom[CF_GRID:CF_END] != b"\xFF" * (CF_END - CF_GRID):
        raise SystemExit("card file: area 0x%X-0x%X is not free" % (CF_GRID, CF_END))
    for a, n in ((GRID0, 1800), (CELLS0, 22), (LABELS0, 72), (ANIM0, 10), (SETMAPS0, 20)):
        assert rom[a:a + n] == jp[a:a + n], "card file table 0x%X was changed before this step" % a

    # grid
    grid = u16s(jp, GRID0, 900) + [0] * 900
    placed = []
    for civ in range(5):
        for lo, hi, r0, nr in SETS:
            ids = [i for i in range(lo, hi + 1) if jp[DB + 32 * i] == civ]
            cr = [i for i in ids if jp[DB + 32 * i + 2] != 1]; sp = [i for i in ids if jp[DB + 32 * i + 2] == 1]
            if len(cr) > 7 * nr or len(sp) > 2 * nr:
                raise SystemExit("card file: civilization %d, ids %d-%d: %d creatures / %d spells do not fit %d rows" % (civ, lo, hi, len(cr), len(sp), nr))
            for k, i in enumerate(cr): grid[(5 + civ) * 180 + (r0 + k // 7) * 10 + k % 7] = i
            for k, i in enumerate(sp): grid[(5 + civ) * 180 + (r0 + k // 2) * 10 + 8 + k % 2] = i
            placed += ids
    assert sorted(placed) == list(range(1, 361)), "old pages: every id 1-360 exactly once"
    for p in range(10):                     # every page: the cursor's home cell (row 0, column 0) holds a card
        assert grid[p * 180], "card file page %d has no card in its first cell" % p
    rom[CF_GRID:CF_GRID + 3600] = struct.pack("<1800H", *grid)
    cells = u16s(jp, CELLS0, 11)
    rom[CF_CELLS:CF_CELLS + 42] = struct.pack("<21H", *(cells[:10] * 2 + cells[10:]))
    rom[CF_LABELS:CF_LABELS + 132] = jp[LABELS0:LABELS0 + 60] * 2 + jp[LABELS0 + 60:LABELS0 + 72]
    an = jp[ANIM0:ANIM0 + 10]
    rom[CF_ANIM:CF_ANIM + 32] = an[:5] * 2 + bytes(6) + an[5:] * 2 + bytes(6)
    maps0 = struct.unpack_from("<5I", jp, SETMAPS0)
    assert maps0 == tuple(0x0862A9F8 + 0x230 * k for k in range(5))
    nmap = u16s(rom, 0x62A9F8, 280)         # the original label map (the game has five identical copies, uses the first)
    assert all(u16s(rom, 0x62A9F8 + 0x230 * k, 280) == nmap for k in range(5)) and not any(nmap[r * 14 + c] for r in range(20) for c in range(3, 14))
    rom[CF_NEWMAP:CF_NEWMAP + 120] = struct.pack("<60H", *[nmap[r * 14 + c] for r in range(20) for c in range(3)])
    rom[CF_SETMAPS:CF_SETMAPS + 40] = struct.pack("<10I", *((0x08000000 + CF_NEWMAP,) * 5 + (0x08000000 + CF_OLDMAP,) * 5))

    # set labels DM-01 .. DM-05: tiles (copied to VRAM tiles CF_TILE0.. by cf_page_hook), then the map of the old pages
    sheet = lz77(bytes(rom), struct.unpack_from("<I", rom, SHEET_PTR)[0] - 0x08000000)[0]
    used = {v & 0x3FF for a, n in MAPS for v in u16s(rom, a, n)} | {v & 0x3FF for v in u16s(rom, CELLS0, 11) + u16s(rom, LABELS0, 36)}
    for t in range(CF_TILE0, CF_TILE0 + CF_NTILES):
        if t in used or any(sheet[t * 32:t * 32 + 32]) or t * 32 >= len(sheet):
            raise SystemExit("card file: tile 0x%X of the sheet is not blank and unused" % t)
    tiles = {}
    def tile(data):
        if data not in tiles:
            if len(tiles) == CF_NTILES: raise SystemExit("card file: the set labels need more than %d tiles" % CF_NTILES)
            tiles[data] = CF_TILE0 + len(tiles)
        return tiles[data]
    omap = [0] * 60                     # 3 x 20; map row = grid row + 1; labels in columns 1-2 (column 0 is under the frame of BG 1)
    for k, (lo, hi, r0, nr) in enumerate(SETS):
        bits = label_bits(k + 1, nr)
        for r in range(nr):
            for c in range(2):
                data = tile_of(bits, c, r)
                if any(data): omap[(r0 + 1 + r) * 3 + 1 + c] = tile(data)
    rom[CF_OLDMAP:CF_OLDMAP + 120] = struct.pack("<60H", *omap)
    rom[CF_TILES:CF_END] = b"".join(sorted(tiles, key=tiles.get)).ljust(32 * CF_NTILES, b"\0")
    print("card file: 10 pages (old pages: %s cards), tables 0x%X-0x%X, %d label tiles for BG tiles 0x%X.."
          % ("/".join(str(sum(1 for v in grid[(5 + c) * 180:(6 + c) * 180] if v)) for c in range(5)), CF_GRID, CF_END, len(tiles), CF_TILE0))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
