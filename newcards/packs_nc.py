"""packs_nc.py - three booster packs for the new cards, DM-10 to DM-12, in the shop (pack numbers 11-13, a third page of the
Buy Packs screen after the old sets' packs of tools/oldpacks_hooks.asm). Called by build_new.py for both ROMs with the same layout;
hide = True: the ROM for players who add only the old cards, whose shop has no way to that page.
DM-09 is the game's own pack Invincible Blood (ids 601-660); the two new cards of that set go into it.
apply() copies the tables that go by pack number to longer ones at the end of the ROM's data and adds the three packs: names
(drawn into the two sheets of the shop like tools/imgtext.py pack_table does it, same wording as the old packs of this
language), descriptions, a plain design like the old packs' (the patcher page replaces it, patcher_page.html ncPacks),
then assembles packs_nc.asm. It returns the addresses for the page.
Each set must have a card of every rarity: the game draws a rarity first, then a card of it."""
import sys, os, re, json, struct, subprocess
D = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(D), "tools")
sys.path.insert(0, T)
import oldpacks_gfx as op, oldpacks_art as oa
from textgfx import Sheet, EN_FONT, EN_WID
from panel_gfx import compress
from lzscan import lz77
SETS = ["DM-10", "DM-11", "DM-12"]; CODES = ["DM-09"] + SETS
# the English sets' names, in two parts when the description needs the first line too
TITLES = [(" Shockwaves", "of the Shattered Rainbow."), ("", "Blastosplosion of Gigantic Rage."), (" Thrash", "of the Hybrid Megacreatures.")]
HUES = [((27, 9, 18), (31, 20, 26), (15, 3, 9)), ((15, 16, 18), (25, 26, 28), (7, 8, 9)), ((22, 20, 4), (30, 29, 13), (12, 10, 1))]
SHEETS = [(0x4BC08, 640), (0x4B2CC, 1000)]                 # select screen, opening screen: (a pointer to the tile sheet, its tile limit)
MASTER_LIT, TEXT_BANK = 0x3BB4, 0x0F
OLD_SEL, OLD_OPEN = 11, 10                                 # entries of the tables by slot (0-10) and by pack number - 1
POS = [(0x5700, 0x3F00), (0x7F00, 0x3F00), (0xA700, 0x3F00)]                         # the three middle places
ICON_COL = 8                                               # the column of their first grey icon in the strip

def apply(rom, setof, first, seen, hide):
    """rom: bytearray; setof: {card id: "DM-09"}; first: id of the first new card; seen: RAM address of the seen flags"""
    u32 = lambda a: struct.unpack_from("<I", rom, a)[0]; G = 0x08000000
    last = max(setof); ids = range(first, last + 1)
    if sorted(setof) != list(ids) or set(setof.values()) != set(CODES): raise SystemExit("new packs: a new card has no set (card_sets.json)")
    end = len(rom)
    while rom[end - 1] == 0xFF: end -= 1
    at = [(end + 0x10) & ~0xF]; start = at[0]
    def put(data):
        a = at[0]; rom[a:a + len(data)] = data; at[0] = (a + len(data) + 3) & ~3; return a
    def lit(sites, old, new):
        for s in sites:
            if u32(s - G) != G + old: raise SystemExit("new packs: literal 0x%08X is not 0x%08X" % (s, G + old))
            struct.pack_into("<I", rom, s - G, G + new)
    # the cards' sets
    db = u32(0x4A8A8) - G
    for k, s in enumerate(SETS):
        have = [sum(1 for i in ids if setof[i] == s and rom[db + 32 * i + 5] == r) for r in range(5)]
        if not all(have) or max(have) > 120: raise SystemExit("new packs: %s has %s cards by rarity" % (s, have))
    sets = put(bytes(1 + CODES.index(setof[i]) for i in ids))
    counts = put(bytes(sum(1 for i in ids if setof[i] == s) for s in SETS))
    # names: new tiles at the end of the two sheets
    names = [op.NAMES[0].replace("DM-01", s) for s in SETS]
    recs = []
    for (ptr, limit), table, n in zip(SHEETS, (op.NAMES_S, op.NAMES_O), (OLD_SEL, OLD_OPEN)):
        sheet = u32(ptr) - G; s = Sheet(rom, sheet); old = bytes(rom[table:table + 64 * n]); new = bytearray(old)
        # the blank cells at the end of the last old pack's name
        e = struct.unpack_from("<32H", old, 64 * (n - 1)); tile = lambda t: [[s.get((t % 32) * 8 + x, (t // 32) * 8 + y) for x in range(8)] for y in range(8)]
        bg = [tile(e[15] & 0x3FF), tile(e[31] & 0x3FF)]
        index = {bytes(sum(tile(t), [])): t for r in range(n) for t in [v & 0x3FF for v in struct.unpack_from("<32H", old, 64 * r)]}
        for name in names:
            im = [[bg[y // 8][y % 8][x % 8] for x in range(128)] for y in range(16)]; x = 6
            for ch in name:
                g = EN_FONT[ord(ch) * 96:ord(ch) * 96 + 96]
                for y in range(16):
                    for xx in range(12):
                        b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                        if v == 15 and x + xx < 128: im[y][x + xx] = 15
                x += EN_WID.get(ord(ch), 12) - 1
            if x > 124: raise SystemExit("new packs: %r is %d px wide (max 124)" % (name, x))
            for c in range(32):
                px = bytes(im[8 * (c // 16) + y][8 * (c % 16) + x] for y in range(8) for x in range(8))
                if px not in index:
                    t = index[px] = s.nt; s.data.extend(bytes(s.tile_bytes)); s.nt += 1
                    for k, v in enumerate(px): s.put((t % 32) * 8 + k % 8, (t // 32) * 8 + k // 8, v)
                new += struct.pack("<H", (e[c] & 0xFC00) | index[px])
        if s.nt > limit: raise SystemExit("new packs: sheet 0x%X has %d tiles (max %d)" % (sheet, s.nt, limit))
        p = put(compress(bytes(s.data))); a = struct.pack("<I", G + sheet); i = rom.find(a); k = 0
        while i >= 0:
            if i % 4 == 0: struct.pack_into("<I", rom, i, G + p); k += 1
            i = rom.find(a, i + 4)
        if not k: raise SystemExit("new packs: nothing points at the sheet 0x%X" % sheet)
        recs.append(put(bytes(new)))
    lit((0x0804B380, 0x0804B678, 0x0804BC14), op.NAMES_S, recs[0]); lit((0x0804B2E0,), op.NAMES_O, recs[1])
    A = op.PK_AREA
    def longer(off, size, more, sites):
        new = put(bytes(rom[A + off:A + off + size]) + more); lit(sites, A + off, new); return new
    longer(0x800, 4 * OLD_SEL, b"".join(struct.pack("<2H", *p) for p in POS), (0x0804B45C, 0x0804BC38))
    longer(0x8C0, OLD_OPEN, bytes([6] * len(SETS)), (0x0804A5BC, 0x0804B304))
    # descriptions: the old sets' wording with another number
    master = u32(MASTER_LIT) - G; old = u32(master + 4 * TEXT_BANK) - G; text = u32(old + 4) - G
    head = bytes(rom[text:text + 60]).split(b"\xFA")[0]
    if head.count(b"2") != 1: raise SystemExit("new packs: the description of set 2 is not as expected: %r" % head)
    tx = [u32(old + 4 * k) for k in range(5)] + [G + put(head.replace(b"2", b"%d" % int(s[3:])) + a.encode() + b"\xFA" + b.encode() + b"\xFC") for s, (a, b) in zip(SETS, TITLES)]
    struct.pack_into("<I", rom, master + 4 * TEXT_BANK, G + put(struct.pack("<%dI" % len(tx), *tx)))
    # the plain packs: sprite frames 0x64-0x66, opening pictures, strip colours, grey icons
    set4, lay4 = u32(op.MASTER + 16) - G, u32(op.MASTER + 40) - G; n0 = op.SET_FRAMES + 5
    if set4 != op.SET4_NEW or lay4 != op.LAY4_NEW: raise SystemExit("new packs: sprite set 4 is not the old packs'")
    src = struct.unpack_from("<IIHH", rom, set4 + 12 * op.FRAME_SRC); sheet = lz77(bytes(rom), src[0] - G)[0]; spal = bytes(rom[src[1] - G:src[1] - G + 32 * src[3]])
    art0, third0 = A + 0x840, A + 0x890; opal = bytes(rom[u32(art0 + 4) - G:u32(art0 + 4) - G + 128]); third = u32(third0 + 4 * 5)
    col = lambda pal, hue: [struct.pack_into("<H", pal, 2 * k, op.rgb15(c)) for k, c in ((op.EDGE, (3, 3, 4)), (op.BODY, hue[0]), (op.LIGHT, hue[1]), (op.DARK, hue[2]), (op.BAND, (30, 30, 30)), (op.INK, (4, 4, 6)))]
    frames, arts, strips = b"", b"", b""
    strip = bytes(rom[struct.unpack_from("<I", rom, set4 + 12 * op.STRIP_SRC + 4)[0] - G + 32:][:32])
    for k, s in enumerate(SETS):
        num = int(s[3:]); p = op.pack(op.PIC_W, op.PIC_H, num); sh = bytearray(sheet); pl = bytearray(spal); col(pl, HUES[k])
        for y in range(op.PIC_H):
            for x in range(op.PIC_W):
                sx, sy = op.sheet_xy(op.PIC_X + x, op.PIC_Y + y); sh[(sy // 8) * 1024 + (sx // 8) * 64 + (sy % 8) * 8 + sx % 8] = p[y][x]
        frames += struct.pack("<IIHH", G + put(compress(bytes(sh))), G + put(pl), src[2], src[3])
        p = op.pack(48, 88, num); img = bytearray(80 * 64); pl = bytearray(opal); col(pl, HUES[k])
        for y in range(88):
            for x in range(48): img[(1 + y // 8 * 6 + x // 8) * 64 + (y % 8) * 8 + x % 8] = p[y][x]
        arts += struct.pack("<II", G + put(compress(bytes(img))), G + put(pl))
        pl = bytearray(strip); body, light, dark = HUES[k]
        for j in range(1, 16):
            t = op.lum15(struct.unpack_from("<H", strip, 2 * j)[0]) / 310.0; a, b, u = (dark, body, t * 2) if t < 0.5 else (body, light, t * 2 - 1)
            struct.pack_into("<H", pl, 2 * j, op.rgb15(tuple(int(round(a[i] + (b[i] - a[i]) * u)) for i in range(3))))
        strips += pl
    new4 = put(bytes(rom[set4:set4 + 12 * n0]) + frames); newl = put(bytes(rom[lay4:lay4 + 12 * n0]) + bytes(rom[lay4 + 12 * op.FRAME_SRC:lay4 + 12 * op.FRAME_SRC + 12]) * len(SETS))
    struct.pack_into("<I", rom, op.MASTER + 16, G + new4); struct.pack_into("<I", rom, op.MASTER + 40, G + newl)
    art = longer(0x840, 8 * OLD_OPEN, arts, (0x0804B2E8,)); longer(0x890, 4 * OLD_OPEN, struct.pack("<I", third) * len(SETS), (0x0804B2EC,))
    a = [A + i for i in range(0, 0x800, 4) if u32(A + i) == G + op.STRIP_PAL]
    if len(a) != 1: raise SystemExit("new packs: %d literals of the strip colours" % len(a))
    strip_pal = put(bytes(rom[op.STRIP_PAL:op.STRIP_PAL + 160]) + strips); struct.pack_into("<I", rom, a[0], G + strip_pal)
    pal = [struct.unpack_from("<H", rom, op.SEL_PAL + 32 + 2 * k)[0] for k in range(16)]; order = sorted(range(1, 16), key=lambda k: op.lum15(pal[k])); pick = lambda f: order[min(14, int(f * 14))]
    shade = {op.EDGE: pick(0.0), op.DARK: pick(0.3), op.BODY: pick(0.5), op.LIGHT: pick(0.75), op.BAND: pick(1.0), op.INK: pick(0.1), op.CLEAR: 0}
    blank = struct.unpack_from("<H", rom, op.ICON_MAP + 2 * (op.ROW_Y * 30 + 8))[0]; row = [blank] * (op.ROW_W * op.ROW_H); tiles = {}
    for k, s in enumerate(SETS):
        p = op.pack(32, 72, int(s[3:]))
        for ty in range(9):
            for tx in range(4):
                px = [shade[p[ty * 8 + y][tx * 8 + x]] for y in range(8) for x in range(8)]; t = bytes(px[i] | px[i + 1] << 4 for i in range(0, 64, 2))
                row[ty * op.ROW_W + ICON_COL + 5 * k + tx] = 0x1000 | oa.GREY_TILE + tiles.setdefault(t, len(tiles))
    grey = put(struct.pack("<I", G + put(compress(b"".join(tiles))))); row3 = put(struct.pack("<%dH" % len(row), *row))
    # the code
    old = {n: u32(a - G) for n, a in (("BASE", 0x0804A800), ("TOTAL", 0x0804B5BC), ("RANGE", 0x0804B5E4), ("FRAME_B", 0x0804BB80), ("KEYS", 0x0804B8C8), ("LEFT", 0x0804B8E4), ("RIGHT", 0x0804B914))}
    if any(not G + A < v < G + A + 0x800 for v in old.values()): raise SystemExit("new packs: the hooks of the old packs are not as expected")
    r = [m.start() for m in re.finditer(re.escape(bytes.fromhex("00b584b06120")), bytes(rom[A:A + 0x800]))]          # push {lr} / sub sp,#16 / mov r0,#97
    if len(r) != 1: raise SystemExit("new packs: pk_row not found")
    old["ROW"] = G + A + r[0] + 1
    size = 0x400; code = put(b"\0" * size); f = os.path.join(D, "_packs_%d" % os.getpid())
    open(f + ".in", "wb").write(rom)
    equ = dict({"OLD_" + k: v for k, v in old.items()}, NC_HIDE=int(hide), NC_FIRST=first, NC_LAST=last, NC_SEEN=seen, NP_BLOOD=sum(v == CODES[0] for v in setof.values()), NP_SETS=G + sets, NP_COUNTS=G + counts, NP_GREY=G + grey, NP_ROW3=G + row3, NP_CODE=G + code, NP_SIZE=size)
    q = subprocess.run([os.path.join(T, "armips", "armips.exe"), os.path.join(D, "packs_nc.asm"), "-strequ", "IN", f + ".in", "-strequ", "OUT", f + ".out"] + [x for k, v in equ.items() for x in ("-equ", k, str(v))], capture_output=True, text=True)
    done = open(f + ".out", "rb").read() if os.path.exists(f + ".out") else b""
    for e in (".in", ".out"):
        if os.path.exists(f + e): os.remove(f + e)
    said = (q.stdout + q.stderr).strip()
    if q.returncode or len(done) != len(rom) or said: raise SystemExit("new packs: armips failed\n" + said[-800:])
    rom[:] = done
    print("new packs: %s; data 0x%X-0x%X" % (", ".join("%s %d cards" % (s, rom[counts + k]) for k, s in enumerate(SETS)), start, at[0]))
    return dict({k: v for k, v in oa.CONST.items() if not k.startswith("d2_")}, pk_art=art, set4=new4, strip_pal=strip_pal, row3=row3, grey3=grey, col3=ICON_COL, new=len(SETS))

if __name__ == "__main__":                                 # packs_nc.py ROM OUT [--hide] : on a finished ROM, for a quick test
    spec = json.load(open(os.environ.get("NC_SPEC") or os.path.join(D, "cards_spec.json"), encoding="utf-8")); cs = json.load(open(os.path.join(D, "card_sets.json"), encoding="utf-8"))
    rom = bytearray(open(sys.argv[1], "rb").read()); info = apply(rom, {c["id"]: cs[c["full"]] for c in spec}, 697, 0x02038000, "--hide" in sys.argv)
    open(sys.argv[2], "wb").write(rom); json.dump(info, open(sys.argv[2] + ".json", "w"))
