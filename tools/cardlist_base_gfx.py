"""cardlist_base_gfx.py ROM [OUT.gba]
The list step of the TRANSLATION-ONLY ROM (build.py build_rom(base=True)): the version of cardlist_gfx.py from before
the old cards were added (Dec 5). It rewrites the 395 original rows in place; cardlist_gfx.py, used for the ROM with
the old cards, writes new tables for all 695 cards instead. Since Dec 6 it also applies cardlist_gfx.kana_romaji().
English card names in the card lists that use the list font (LZ 0x5FAA9C, 512 4bpp tiles; card file bottom bar,
deck edit list, deck menu). The lists are precomposed u16 tile rows:
  A: 0x60175E, 395 x 27 cells (card file bar): cost, name 4-14, power 15-18, icons, race 23-25, civ
  B: 0x5FBAB0, 395 x 30 cells (deck edit list): name 5-14, cost 18 / power 19-21, icons, race 26-28, civ
  deck menu strings 0x606ABC.. (TOTAL, set names)
The font has 8x8 kana and capitals only, so the English names use a 3x7 font with two letters per tile. The
pair tiles go to free slots: blank tiles, the pre-drawn tiny race tiles (races are rewritten with pair tiles
too) and kana tiles (rarest first; plain hiragana/katakana last, they are also used by the deck-name keyboard)."""
import sys, os, struct, json, itertools, collections
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free
from cardface_gfx import load_names

FONT = 0x5FAA9C
A_ROWS, A_LEN, A_NAME, A_RACE, A_POW = 0x60175E, 27, range(4, 15), range(23, 26), range(15, 19)
B_ROWS, B_LEN, B_NAME, B_RACE, B_POW = 0x5FBAB0, 30, range(5, 15), range(26, 29), range(18, 22)
NROWS = 395
DB = 0x213EA0
SPACE = 0xCE
SPELL_JP = [0x7F, 0x40, 0x2D, 0x38]      # じゅもん

G = {
 'A': [".#.", "#.#", "#.#", "###", "#.#", "#.#", "#.#"], 'B': ["##.", "#.#", "#.#", "##.", "#.#", "#.#", "##."],
 'C': [".##", "#..", "#..", "#..", "#..", "#..", ".##"], 'D': ["##.", "#.#", "#.#", "#.#", "#.#", "#.#", "##."],
 'E': ["###", "#..", "#..", "##.", "#..", "#..", "###"], 'F': ["###", "#..", "#..", "##.", "#..", "#..", "#.."],
 'G': [".##", "#..", "#..", "#.#", "#.#", "#.#", ".##"], 'H': ["#.#", "#.#", "#.#", "###", "#.#", "#.#", "#.#"],
 'I': ["###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"], 'J': ["..#", "..#", "..#", "..#", "..#", "#.#", ".#."],
 'K': ["#.#", "#.#", "##.", "#..", "##.", "#.#", "#.#"], 'L': ["#..", "#..", "#..", "#..", "#..", "#..", "###"],
 'M': ["#.#", "###", "###", "#.#", "#.#", "#.#", "#.#"], 'N': ["##.", "#.#", "#.#", "#.#", "#.#", "#.#", "#.#"],
 'O': [".#.", "#.#", "#.#", "#.#", "#.#", "#.#", ".#."], 'P': ["##.", "#.#", "#.#", "##.", "#..", "#..", "#.."],
 'Q': [".#.", "#.#", "#.#", "#.#", "#.#", "##.", ".##"], 'R': ["##.", "#.#", "#.#", "##.", "#.#", "#.#", "#.#"],
 'S': [".##", "#..", "#..", ".#.", "..#", "..#", "##."], 'T': ["###", ".#.", ".#.", ".#.", ".#.", ".#.", ".#."],
 'U': ["#.#", "#.#", "#.#", "#.#", "#.#", "#.#", "###"], 'V': ["#.#", "#.#", "#.#", "#.#", "#.#", ".#.", ".#."],
 'W': ["#.#", "#.#", "#.#", "#.#", "###", "###", "#.#"], 'X': ["#.#", "#.#", ".#.", ".#.", ".#.", "#.#", "#.#"],
 'Y': ["#.#", "#.#", "#.#", ".#.", ".#.", ".#.", ".#."], 'Z': ["###", "..#", "..#", ".#.", "#..", "#..", "###"],
 "'": [".#.", ".#.", "...", "...", "...", "...", "..."], '-': ["...", "...", "...", "###", "...", "...", "..."],
 '.': ["...", "...", "...", "...", "...", "...", ".#."], ' ': ["..."] * 7,
 '0': ["###", "#.#", "#.#", "#.#", "#.#", "#.#", "###"], '1': [".#.", "##.", ".#.", ".#.", ".#.", ".#.", "###"],
 '2': ["##.", "..#", "..#", ".#.", "#..", "#..", "###"], '3': ["##.", "..#", "..#", ".#.", "..#", "..#", "##."],
 '4': ["#.#", "#.#", "#.#", "###", "..#", "..#", "..#"], '5': ["###", "#..", "#..", "##.", "..#", "..#", "##."],
 '6': [".##", "#..", "#..", "##.", "#.#", "#.#", ".#."], '7': ["###", "..#", "..#", ".#.", ".#.", ".#.", ".#."],
 '8': [".#.", "#.#", "#.#", ".#.", "#.#", "#.#", ".#."], '9': [".#.", "#.#", "#.#", ".##", "..#", "..#", "##."],
 '!': [".#.", ".#.", ".#.", ".#.", ".#.", "...", ".#."], '?': ["##.", "..#", "..#", ".#.", ".#.", "...", ".#."],
 ':': ["...", ".#.", "...", "...", "...", ".#.", "..."], '/': ["..#", "..#", ".#.", ".#.", ".#.", "#..", "#.."],
}
RACE_SHORT = ["ANGEL", "S.TREE", "INIT.", "BRSRKR", "GUARD", "L.BRNG", "M.THND", "LEVIA.", "C.VRUS", "LIQUID",
               "GELFSH", "FISH", "C.LORD", "C.CLST", "DEMON", "L.DEAD", "GHOST", "P.WORM", "D.LORD", "CHIMRA",
               "B.JACK", "HEDRAN", "A.DRGN", "A.WYVN", "DRGNOD", "HUMAN", "ARMLOD", "R.BST", "M.EATR", "F.BIRD",
               "H.BST", "G.INSC", "B.FOLK", "C.BTLE", "B.MUSH", "T.FOLK", "GIANT", "R.PHAN", "GLADTR", "S.HACK",
               "E.EATR", "D.MASK", "D.PUPT", "D.GECK", "XENOPT", "M.TOTM", "S.FAER", "SURVVR", "M.SOL", "Z.DRGN",
               "V.DRGN", "E.DRGN"]   # index = race id - 1 (card DB byte 1; 0 = no race), order of 1EB6D4:000-051
DECK_STRINGS = {"トータル": "TOTAL", "インビンシブル・ソウル": "INVINCIBLE SOUL", "インビンシブル・チャージ": "INVINCIBLE CHARGE",
                "インビンシブル・レジェンド": "INVINCIBLE LEGEND", "インビンシブル・ブラッド": "INVINCIBLE BLOOD",
                "プロモーション・カード": "PROMO CARDS", "エクストラパック": "EXTRA PACK"}
B_SHORT = {"INVINCIBLE TECHNOLOGY": "INVINCIBLE TECH."}
# kana tiles kept for strings that existing saves hold (copied from the ROM at new game): カードファイル,
# サベッジ・ビート (default deck name)
SAVE_KANA = {0x47, 0xA0, 0x5D, 0x70, 0x43, 0x6A, 0x4C, 0xA4, 0x75, 0x98, 0xAC, 0xA2, 0x55}
# fixed-size strings printed with this font through the char map 0x6ADB4C (ASCII capitals -> 8x8 letters);
# their kana tiles are reused above, so they are translated here (capitals only: lowercase codes are kana)
FIXED = [(0x6AD908, 8, "  FILE  "),                                   # deck menu name box for the card file
         (0x6B2B00, 8, "SAVAGE"), (0x6B2B09, 8, "TERMNATE"), (0x6B2B12, 8, "DOMINATR"), (0x6B2B1B, 8, "HALO"),
         (0x6B2B24, 8, "SHADES"), (0x6B2B2D, 18, "NOBODY BEATS ME!!")] +         [(0x6AD9C2 + 8 * k, 8, n) for k, n in enumerate(
            ["SHOBU", "HAKUOH", "KOKUJO", "MIMI", "GYUJIRO", "JAMIRA", "TORU", "REKUTA", "GEORGE", "BUCKETMN", "NANA",
             "POKUNEN", "MEGAKCHI", "YUKI", "MIKUNI", "AIZEN", "ROOT", "SIGN", "GALD A", "GALD B", "M.SHOBU",
             "M.HAKUOH", "M.MIMI", "M.GEORGE"])]

def u16s(rom, a, n): return [struct.unpack_from("<H", rom, a + 2 * i)[0] for i in range(n)]

def layouts(s, cells, lead_ok=True):
    """all ways to place s in <= cells pair cells: optional leading space, 1 or 2 spaces between words"""
    ws = s.split(" "); out = []
    for lead in ((0, 1) if lead_ok else (0,)):
        for gaps in itertools.product((1, 2), repeat=len(ws) - 1):
            t = " " * lead + ws[0]
            for g, w in zip(gaps, ws[1:]): t += " " * g + w
            if len(t) % 2: t += " "
            if len(t) <= 2 * cells: out.append(tuple(t[i:i + 2] for i in range(0, len(t), 2)))
    return out

def choose(groups):
    """groups: list of candidate-layout lists (one layout is picked per group). Minimise the distinct pairs."""
    pick = [g[0] for g in groups]
    for _ in range(6):
        cnt = collections.Counter(p for l in pick for p in set(l))
        for k, g in enumerate(groups):
            for p in set(pick[k]): cnt[p] -= 1
            pick[k] = min(g, key=lambda l: (sum(1 for p in set(l) if cnt[p] <= 0 and p != "  "), len(l)))
            for p in set(pick[k]): cnt[p] += 1
    return pick

def pair_tile(p):
    d = bytearray(32)
    for k, ch in enumerate(p):
        for y, row in enumerate(G[ch]):
            for x, c in enumerate(row):
                if c == '#':
                    X, Y = 4 * k + x, 1 + y
                    d[Y * 4 + X // 2] |= 15 << (4 * (X & 1))
    return bytes(d)

def main():
    from cardrows import glyph_map, row_ids
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    font, clen = lz77(bytes(rom), FONT); font = bytearray(font)
    names, _ = load_names()
    rows = dict(enumerate(row_ids(open(os.path.join(B, "Duel Masters 3.gba"), "rb").read())))     # original row -> card id
    jpmap = glyph_map(bytes(rom))
    ra = [u16s(rom, A_ROWS + 2 * A_LEN * r, A_LEN) for r in range(NROWS)]
    rb = [u16s(rom, B_ROWS + 2 * B_LEN * r, B_LEN) for r in range(NROWS)]
    def txt(vs): return "".join(jpmap.get(v & 0x3FF, "_") for v in vs)
    bad = [r for r in range(NROWS) if txt(ra[r][4:14]) != txt(rb[r][5:15])]
    if bad: raise SystemExit("cardlist: row formats A/B differ in rows %s" % bad[:10])

    # deck menu strings: runs of name tiles in 0x606ABC..0x606CB0
    deck = []
    a = 0x606ABC
    while a < 0x606CB0:
        run = []
        while a < 0x606CB0 and ((struct.unpack_from("<H", rom, a)[0] & 0x3FF) in range(0x0B, 0xAD) or
                                struct.unpack_from("<H", rom, a)[0] & 0x3FF == 0xC8):
            run.append(a); a += 2
        s = "".join(jpmap[struct.unpack_from("<H", rom, x)[0] & 0x3FF] for x in run)
        if s in DECK_STRINGS:
            # room: the run plus the empty cells after it
            n = len(run); e = a
            while e < 0x606CB0 and struct.unpack_from("<H", rom, e)[0] == 0 and n < 15: n += 1; e += 2
            deck.append((run[0], len(run), n, DECK_STRINGS[s]))
        elif len(s) > 2: print("cardlist: deck menu run %r at 0x%X not translated" % (s, run[0]))
        a += 2
    if len(deck) != len(DECK_STRINGS): print("WARNING cardlist: deck menu strings found: %d" % len(deck))

    # layouts
    groups, owners = [], []
    for r in range(NROWS):
        en = names[rows[r]].upper(); groups.append(layouts(en, 11)); owners.append(("A", r))
        eb = B_SHORT.get(en, en); groups.append(layouts(eb, 10)); owners.append(("B", r))
    racelay = {}
    for i, s in enumerate(RACE_SHORT): groups.append(layouts(s, 3)); owners.append(("R", i))
    groups.append([(" S", "PE", "LL")]); owners.append(("S", 0))
    for k, (_, _, n, s) in enumerate(deck): groups.append(layouts(s, n, lead_ok=False)); owners.append(("D", k))
    for k, g in enumerate(groups):
        if not g: raise SystemExit("cardlist: %r does not fit" % (owners[k],))
    pick = choose(groups)
    pairs = sorted(set(p for l in pick for p in l) - {"  "})

    # free tile slots
    keep = set()
    for r in range(NROWS):
        for i, v in enumerate(ra[r]):
            if i not in A_NAME and i not in A_RACE and not (ra[r][15:19] == SPELL_JP and i in A_POW): keep.add(v & 0x3FF)
        for i, v in enumerate(rb[r]):
            if i not in B_NAME and i not in B_RACE and not (rb[r][18:22] == SPELL_JP and i in B_POW): keep.add(v & 0x3FF)
    for a in range(0x606ABC, 0x606CB0, 2): keep.add(struct.unpack_from("<H", rom, a)[0] & 0x3FF)
    for a in range(0x6ADB4C, 0x6ADB4C + 512, 2):           # char -> tile map (letters, digits, symbols)
        keep.add(struct.unpack_from("<H", rom, a)[0] & 0x3FF)
    racetiles = set(v & 0x3FF for r in range(NROWS) for v in ra[r][23:26] + rb[r][26:29])
    blank = [t for t in range(0x1B4, 0x200) if not any(font[t * 32:t * 32 + 32])]
    kana_order = (list(range(0x92, 0xAC)) + list(range(0x70, 0x79)) + list(range(0x79, 0x92)) + list(range(0x39, 0x42))
                  + list(range(0x42, 0x70)) + list(range(0x0B, 0x39)))
    pool = blank + sorted(t for t in racetiles if t not in keep and t != SPACE) + \
        [t for t in kana_order if t not in racetiles]
    # kana tiles are used by the char map (deck-name keyboard): only take them when needed
    pool = [t for i, t in enumerate(pool) if (t not in keep or t in range(0x0B, 0xAD)) and t not in SAVE_KANA]
    if len(pairs) > len(pool): raise SystemExit("cardlist: %d pairs, %d free tiles" % (len(pairs), len(pool)))
    tile = {"  ": SPACE}
    for p, t in zip(pairs, pool):
        tile[p] = t; font[t * 32:t * 32 + 32] = pair_tile(p)
    kana_used = sum(1 for t in pool[:len(pairs)] if t in range(0x0B, 0xAD))
    # rows
    def cells(l, n, pal): return [pal | tile[p] for p in l] + [pal | SPACE] * (n - len(l))
    for k, (kind, i) in enumerate(owners):
        l = pick[k]
        if kind == "A":
            a = A_ROWS + 2 * A_LEN * i; pal = ra[i][4] & 0xFC00
            for j, v in enumerate(cells(l, 11, pal)): struct.pack_into("<H", rom, a + 2 * (4 + j), v)
        elif kind == "B":
            a = B_ROWS + 2 * B_LEN * i; pal = rb[i][5] & 0xFC00
            for j, v in enumerate(cells(l, 10, pal)): struct.pack_into("<H", rom, a + 2 * (5 + j), v)
        elif kind == "R": racelay[i] = l
        elif kind == "S": spell = l
        elif kind == "D":
            a0, nrun, n, s = deck[i]; pal = struct.unpack_from("<H", rom, a0)[0] & 0xFC00
            vals = [pal | tile[p] for p in l] + [0] * (n - len(l))
            for j, v in enumerate(vals): struct.pack_into("<H", rom, a0 + 2 * j, v)
    nrace = 0
    for r in range(NROWS):
        race = rom[DB + rows[r] * 32 + 1] - 1      # race ids start at 1 (Craze Valkyrie: 3 = Initiate)
        for base, row, rc, pw in ((A_ROWS + 2 * A_LEN * r, ra[r], A_RACE, A_POW), (B_ROWS + 2 * B_LEN * r, rb[r], B_RACE, B_POW)):
            if row[pw.start:pw.stop] == SPELL_JP:
                pal = row[pw.start] & 0xFC00
                for j, v in enumerate([pal | SPACE] + [pal | tile[p] for p in spell]): struct.pack_into("<H", rom, base + 2 * (pw.start + j), v)
            if row[rc.start] & 0x3FF != SPACE:
                if not 0 <= race < len(RACE_SHORT): print("WARNING cardlist: row %d race %d" % (r, race + 1)); continue
                pal = row[rc.start] & 0xFC00
                for j, v in enumerate(cells(racelay[race], 3, pal)): struct.pack_into("<H", rom, base + 2 * (rc.start + j), v)
                nrace += 1
    for a, n, txt in FIXED:
        assert len(txt) <= n, txt
        rom[a:a + n] = txt.ljust(n).encode("ascii")
    # lowercase codes 0x61-0x7A are hiragana in this map (their tiles are reused above); names can now be typed
    # in lowercase (name-entry abc tab), so these 8x8 screens show them as capitals
    for i in range(26):
        rom[0x6ADB4C + 2 * (0x61 + i):0x6ADB4C + 2 * (0x62 + i)] = rom[0x6ADB4C + 2 * (0x41 + i):0x6ADB4C + 2 * (0x42 + i)]
    # the other kana codes whose tile is a letter pair now: romaji (the same rule as cardlist_gfx.py, which got it
    # after this version; without it a typed or saved deck name with e.g. シ showed "SP" in the deck menu)
    from cardlist_gfx import kana_romaji
    k_exact, k_fall, k_other = kana_romaji(rom, tile, set(pool[:len(pairs)]))
    if k_other: print("WARNING cardlist: codes %s point at reused tiles and are not kana" % " ".join("%02X" % c for c in k_other))
    c = compress(bytes(font))
    if len(c) <= clen: rom[FONT:FONT + len(c)] = c; where = "in place"
    else:
        p = find_free(rom, len(c)); rom[p:p + len(c)] = c; n = 0
        old = struct.pack("<I", 0x08000000 + FONT); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
        while i >= 0:
            if i % 4 == 0: rom[i:i + 4] = new; n += 1
            i = rom.find(old, i + 4)
        where = "moved to 0x%X (%d pointers)" % (p, n)
    print("card lists: %d rows x2, %d race cells, %d deck strings, %d pair tiles (%d kana slots used), font %s; kana codes as "
          "romaji: %d exact, %d by the first letter" % (NROWS, nrace, len(deck), len(pairs), kana_used, where, k_exact, len(k_fall)))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
