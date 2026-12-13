"""cardlist_gfx.py ROM [OUT.gba]
English card rows for every list that uses the list font (LZ 0x5FAA9C, 512 4bpp tiles: card file bottom bar, deck
edit list, deck menu / deck select, shop, trade, in-duel pickers ...). A row is a precomposed run of u16 tiles:
  list A, 27 cells (card file bar):  civ, cost, name 4-14, power 15-18, icons 20-22, race 23-25, rarity
  list B, 30 cells (deck edit list): name 5-14, power 18-21, icons 22-25, race 26-28, rarity
  deck menu strings 0x606ABC.. (TOTAL, set names, "/395" ...)

Rows for all 695 cards ("old cards - phase 2", NOTES.md). The original ROM has rows for 395 cards only (ids 361-695
and the 60 Extra Pack cards) in six sections per list (A 0x60175E, B 0x5FBAB0), reached through 12 section pointers
at 0x6ACC7C; the 300 other old cards (sets 1-5) are listed without a row. This tool writes two new tables in card-id
order (row = id - 1, 768 rows each, rows 695-767 zero = blank) to the fixed free area P2_LISTB / P2_LISTA, points
the 12 section pointers at slices of 128 rows and gives every id 1-360 the list number id (table 0x6AD626). The code
side is in vwf.asm (oldcards_p2.asm): section = min(n, 695) >> 7, index = min(n, 695) & 0x7F. The old tables stay
in the ROM unused; the digit strip 0x601744 between them is still used.
  - the 395 existing rows are copied cell by cell (name, race and "spell" replaced by English tiles as before), so
    they look exactly as they did; the row -> card rule is: row r < 335 = id 361 + r, row 335 + k = the Extra Pack
    card with list number k + 1 in table 0x6AD626 (build/cardrows.json is written from it for emu/tas/cards.py)
  - the 300 new rows are composed from the card DB (0x213EA0, 32 bytes per id) by the rules the original rows follow
    (num_tile / power_cells / icon_cells / rarity_cell; check_rules() compares them with all 395 original rows)

The font has 8x8 kana and capitals only, so English names use a 3x7 font with two letters per tile. The pair tiles
go to free slots: blank tiles, the pre-drawn tiny race tiles (races are rewritten with pair tiles too) and kana tiles
(rarest first; plain hiragana/katakana last, they are also used by the deck-name keyboard). The font must stay 512
tiles (other tilesets follow it in VRAM), so the number of different pairs is limited to the pool (381 slots):
names of the existing rows, race codes and strings use their natural layout (as in every build so far, 366 pairs);
the new names may start half a cell later or get a double space where that avoids a new pair (choose_new()).

Kana in names the player types (deck name, player name: the name keyboard still has kana keys) reach this font
through the char map 0x6ADB4C (u16 tile per code). A kana code whose tile now holds a letter pair is pointed at the
pair that reads as the kana (romaji, one tile per kana: よ -> YO, シ -> SI, ん -> N), so such a name shows as
romaji instead of unrelated letter pairs; if the font has no such pair, at the consonant alone (kana_romaji())."""
import sys, os, struct, json, itertools, collections
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free
from cardface_gfx import load_names

FONT = 0x5FAA9C
A_ROWS, A_LEN, A_NAME, A_RACE, A_POW = 0x60175E, 27, range(4, 15), range(23, 26), range(15, 19)
B_ROWS, B_LEN, B_NAME, B_RACE, B_POW = 0x5FBAB0, 30, range(5, 15), range(26, 29), range(18, 22)
NROWS = 395                              # rows of the original tables
NIDS = 695                               # card ids 1-695
DB = 0x213EA0                            # card DB, 32 bytes per id
SPACE = 0xCE
SPELL_JP = [0x7F, 0x40, 0x2D, 0x38]      # じゅもん
IDTAB = 0x6AD626                         # u16[361]: card id 1-360 -> list number (original: 1-60 for the Extra Pack, else 0)
SECT, SLOT = 0x6ACC7C, 128               # 6 section pointers of list B, then 6 of list A; rows per section in the new tables
P2_LISTB, P2_LISTA, P2_ROWS = 0xB00000, 0xB0B400, 768     # new tables (fixed free area, see NOTES.md "Old cards - phase 2")
P2_END = P2_LISTA + 2 * A_LEN * P2_ROWS                   # 0xB15600
assert P2_LISTB + 2 * B_LEN * P2_ROWS == P2_LISTA and P2_ROWS == 6 * SLOT and NIDS < P2_ROWS
# the two lookup functions as assembled from oldcards_p2.asm (the tables only work with this code)
CODE_SECTION = (0x3DF74, bytes.fromhex("0004 000c 0249 8842 00d9 481c c009 7047".replace(" ", "")) + (NIDS - 1).to_bytes(4, "little"))
CODE_INDEX = (0x3DFD4, bytes.fromhex("0004 000c 0349 8842 00d9 481c 4006 400e 7047 0000".replace(" ", "")) + (NIDS - 1).to_bytes(4, "little"))
HEADERS = 0x606ACC                       # deck menu summary rows (15x2 cells each): "/395" etc. in cells 26-29
# the row that showed another card's name in earlier builds (cardrows.json had id 32 for row 327 = id 688): its name
# is laid out with the new names
RENAMED = {688}
LIST_SHORT = {}                          # NAME -> shorter NAME for the lists (none needed: every name fits 10 cells)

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
RACE_LAYOUT = {"GUARD": (" G", "UA", "RD")}     # as in every build so far (all other race codes: natural layout)
# kana tiles kept for strings that existing saves hold (copied from the ROM at new game): カードファイル,
# サベッジ・ビート (default deck name)
SAVE_KANA = {0x47, 0xA0, 0x5D, 0x70, 0x43, 0x6A, 0x4C, 0xA4, 0x75, 0x98, 0xAC, 0xA2, 0x55}
# fixed-size strings printed with this font through the char map 0x6ADB4C (ASCII capitals -> 8x8 letters);
# their kana tiles are reused above, so they are translated here (capitals only: lowercase codes are kana)
FIXED = [(0x6AD908, 8, "  FILE  "),                                   # deck menu name box for the card file
         (0x6B2B00, 8, "SAVAGE"), (0x6B2B09, 8, "TERMNATE"), (0x6B2B12, 8, "DOMINATR"), (0x6B2B1B, 8, "HALO"),
         (0x6B2B24, 8, "SHADES"), (0x6B2B2D, 18, "NOBODY BEATS ME!!")] +         [(0x6AD9C2 + 8 * k, 8, n) for k, n in enumerate(
            ["SHOBU", "HAKUOH", "KOKUJO", "MIMI", "GYUJIRO", "JAMILA", "TORU", "REKUTA", "GEORGE", "BUCKETMN", "NANA",
             "POKUNEN", "MEGAKCHI", "YUKI", "MIKUNI", "AIZEN", "ROOT", "SIGN", "GALD A", "GALD B", "M.SHOBU",
             "M.HAKUOH", "M.MIMI", "M.GEORGE"])]

CHARMAP = 0x6ADB4C                       # u16[256]: character code -> list font tile
_ROWS = [("", "あいうえお"), ("K", "かきくけこ"), ("S", "さしすせそ"), ("T", "たちつてと"), ("N", "なにぬねの"), ("H", "はひふへほ"),
         ("M", "まみむめも"), ("R", "らりるれろ"), ("G", "がぎぐげご"), ("Z", "ざじずぜぞ"), ("D", "だぢづでど"), ("B", "ばびぶべぼ"),
         ("P", "ぱぴぷぺぽ"), ("", "ぁぃぅぇぉ")]
ROMAJI = {k: c + v for c, ks in _ROWS for k, v in zip(ks, "AIUEO")}
ROMAJI.update({"ふ": "FU", "じ": "JI", "や": "YA", "ゆ": "YU", "よ": "YO", "ゃ": "YA", "ゅ": "YU", "ょ": "YO", "わ": "WA", "を": "WO",
               "ん": "N", "っ": "TU", "ゔ": "VU"})
ROMAJI.update({chr(ord(k) + 0x60): v for k, v in list(ROMAJI.items())})       # katakana

def kana_romaji(rom, tile, taken):
    """Char map: every kana code whose tile is in `taken` (now a letter pair) gets the tile of its romaji pair
    (tile: pair -> tile number); without that pair, the tile of its first letter + space. Codes 0x61-0x7A are the
    lowercase letters of the name keyboard (set by the caller). Returns (exact, romaji of the fallback codes, other codes)."""
    from table import T as TAB
    exact, fall, other = 0, [], []
    for c in range(256):
        if 0x61 <= c <= 0x7A: continue
        v = struct.unpack_from("<H", rom, CHARMAP + 2 * c)[0]
        if (v & 0x3FF) not in taken: continue
        r = ROMAJI.get(TAB.get(c))
        if r is None: other.append(c); continue
        p = r.ljust(2)
        if p in tile: exact += 1
        else:
            p = r[0] + " "; fall.append(r)
            if p not in tile: raise SystemExit("cardlist: no pair tile %r for the kana code 0x%02X" % (p, c))
        struct.pack_into("<H", rom, CHARMAP + 2 * c, (v & 0xFC00) | tile[p])
    return exact, fall, other

def u16s(rom, a, n): return [struct.unpack_from("<H", rom, a + 2 * i)[0] for i in range(n)]

def layouts(s, cells, lead_ok=True):
    """all ways to place s in <= cells pair cells: optional leading space, 1 or 2 spaces between words.
    The first one is the natural layout (no leading space, single spaces)."""
    ws = s.split(" "); out = []
    for lead in ((0, 1) if lead_ok else (0,)):
        for gaps in itertools.product((1, 2), repeat=len(ws) - 1):
            t = " " * lead + ws[0]
            for g, w in zip(gaps, ws[1:]): t += " " * g + w
            if len(t) % 2: t += " "
            if len(t) <= 2 * cells: out.append(tuple(t[i:i + 2] for i in range(0, len(t), 2)))
    return out

def ugly(l):
    """cosmetic cost of a layout: 2 = double space between words, 1 = starts half a cell (4 px) late"""
    s = "".join(l).rstrip()
    return (2 if "  " in s.strip() else 0) + (1 if s.startswith(" ") else 0)

def choose_new(groups, base, budget):
    """groups: candidate layouts per text. Picks one layout per group using at most `budget` pairs that are not in
    `base`: first the smallest set of new pairs that lets every text be drawn at all (greedy set cover), then,
    while budget is left, the pairs that give most texts a better-looking layout. Deterministic.
    Returns (picks, new pairs, the minimum number of new pairs)."""
    miss = [[frozenset(set(l) - base - {"  "}) for l in g] for g in groups]
    chosen = set()
    def best(k, extra=frozenset()):
        ok = [l for l, m in zip(groups[k], miss[k]) if m <= chosen | extra]
        return min(ok, key=lambda l: (ugly(l), len(l), l)) if ok else None
    while True:
        todo = [k for k in range(len(groups)) if best(k) is None]
        if not todo: break
        cand = sorted(set(p for k in todo for m in miss[k] for p in m - chosen))
        p = max(cand, key=lambda p: (sum(1 for k in todo if best(k, frozenset([p])) is not None),
                                     sum(1 for k in todo for m in miss[k] if p in m), p))
        chosen.add(p)
    for p in sorted(chosen):                      # drop pairs that turned out to be unnecessary
        chosen.discard(p)
        if any(best(k) is None for k in range(len(groups))): chosen.add(p)
    need = len(chosen)
    while len(chosen) < budget:
        cur = [ugly(best(k)) for k in range(len(groups))]
        cand = sorted(set(p for k in range(len(groups)) if cur[k] for m in miss[k] for p in m - chosen))
        gain = {p: sum(cur[k] - ugly(best(k, frozenset([p]))) for k in range(len(groups)) if cur[k]) for p in cand}
        if not cand or max(gain.values()) <= 0: break
        chosen.add(max(cand, key=lambda p: (gain[p], p)))
    return [best(k) for k in range(len(groups))], sorted(chosen), need

def pair_tile(p):
    d = bytearray(32)
    for k, ch in enumerate(p):
        for y, row in enumerate(G[ch]):
            for x, c in enumerate(row):
                if c == '#':
                    X, Y = 4 * k + x, 1 + y
                    d[Y * 4 + X // 2] |= 15 << (4 * (X & 1))
    return bytes(d)

# ---- row cells from the card DB (e = the 32-byte record) ----------------------------------------------------------
# list font tiles: 0x01-0x0A digits 0-9, 0xE4-0xE8 the numbers 10-14 in one tile, 0xD9 = 15, 0xCF-0xD3 civilization,
# 0xDA.. ability icons, 0xE9-0xED rarity, 0xF0 0xF1 "00+", 0xF2.. the Japanese race names (3 tiles each)
def num_tile(n):
    if n <= 9: return n + 1
    if n <= 14: return 0xE4 + n - 10
    if n == 15: return 0xD9                   # used by no original row (Billion-Degree Dragon, 15000, is an old card)
    raise SystemExit("cardlist: no tile for the number %d" % n)

def power_cells(e):
    """4 cells; None for a spell"""
    if e[2] == 1: return None
    p = e[6] | e[7] << 8; th, rest = divmod(p, 1000)
    if e[14] & 0x03: return [num_tile(th), rest // 100 + 1, 0xF0, 0xF1]          # "N500+" / "N000+"
    return [num_tile(th), rest // 100 + 1, rest // 10 % 10 + 1, rest % 10 + 1]

def icon_cells(e):
    """ability icons in the order of list A: breaker, evolution, E0/E1/E2, blocker, DE, slayer, EE"""
    f = lambda by, m: e[by] & m
    out = []
    if f(13, 0x04): out.append(0xDA)                                   # double breaker
    if f(13, 0x08): out.append(0xDB)                                   # triple breaker
    if f(13, 0x30) or f(24, 0x40) or f(25, 0x10): out.append(0xDC)     # other breaker
    if f(12, 0x08): out.append(0xE3)                                   # evolution
    if f(12, 0x80): out.append(0xE0)                                   # survivor
    if f(28, 0x01) or f(12, 0x10): out.append(0xE1)                    # shield trigger (spell / creature)
    if f(13, 0x03): out.append(0xE2)
    if f(16, 0x1E) or f(23, 0x80): out.append(0xDD)                    # blocker
    if f(12, 0x04): out.append(0xDE)
    if f(17, 0xC0): out.append(0xDF)                                   # slayer
    if f(24, 0x08): out.append(0xEE)
    return out

def rarity_cell(e): return SPACE if e[5] >= 5 else 0xE9 + e[5]         # 5 = promo: no symbol

def check_rules(jp, rows, ra, rb):
    """the rules above must give the original cells of all 395 rows (list A; list B has 5 rows with another icon
    order and stray zero cells, so only its power / race / rarity are compared)"""
    bad = []
    for r in range(NROWS):
        i = rows[r]; e = jp[DB + 32 * i:DB + 32 * i + 32]
        pw = power_cells(e) or SPELL_JP
        race = [SPACE] * 3 if e[1] == 0 else [0xF2 + 3 * (e[1] - 1) + k for k in range(3)]
        ic = icon_cells(e)
        if (ra[r][0], ra[r][2], ra[r][15:19], ra[r][20:23], ra[r][23:26], ra[r][26]) != \
           (0xCF + e[0], num_tile(e[3]), pw, (ic + [SPACE] * 3)[:3], race, rarity_cell(e)): bad.append(("A", r, i))
        if (rb[r][18:22], rb[r][26:29], rb[r][29]) != (pw, race, rarity_cell(e)): bad.append(("B", r, i))
    if bad: raise SystemExit("cardlist: the row rules do not reproduce the original rows: %s" % bad[:8])

def main():
    from cardrows import glyph_map, row_ids
    rom = bytearray(open(sys.argv[1], "rb").read()); outp = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    jp = open(os.path.join(B, "Duel Masters 3.gba"), "rb").read()
    # everything is derived from the original data, which this step must still find in the ROM
    for a, n, what in ((A_ROWS, 2 * A_LEN * NROWS, "list A"), (B_ROWS, 2 * B_LEN * NROWS, "list B"), (IDTAB, 722, "table 0x6AD626"),
                       (SECT, 48, "the section pointers"), (HEADERS, 420, "the deck menu rows")):
        if rom[a:a + n] != jp[a:a + n]: raise SystemExit("cardlist: %s was changed before this step (needs a fresh build)" % what)
    for a, code in (CODE_SECTION, CODE_INDEX):
        if bytes(rom[a:a + len(code)]) != code: raise SystemExit("cardlist: the row lookup at 0x%X is not the one of oldcards_p2.asm" % a)
    font, clen = lz77(bytes(rom), FONT); font = bytearray(font)
    assert len(font) == 512 * 32, "list font is not 512 tiles"
    names, _ = load_names()
    rows = row_ids(jp)                                          # original row -> card id
    json.dump([(r, rows[r]) for r in range(NROWS)], open(os.path.join(B, "build", "cardrows.json"), "w"))
    id_row = {i: r for r, i in enumerate(rows)}
    jpmap = glyph_map(jp)
    ra = [u16s(jp, A_ROWS + 2 * A_LEN * r, A_LEN) for r in range(NROWS)]
    rb = [u16s(jp, B_ROWS + 2 * B_LEN * r, B_LEN) for r in range(NROWS)]
    def txt(vs): return "".join(jpmap.get(v & 0x3FF, "_") for v in vs)
    bad = [r for r in range(NROWS) if txt(ra[r][4:14]) != txt(rb[r][5:15])]
    if bad: raise SystemExit("cardlist: row formats A/B differ in rows %s" % bad[:10])
    check_rules(jp, rows, ra, rb)
    miss = [i for i in range(1, NIDS + 1) if not names[i]]
    if miss: raise SystemExit("cardlist: no English name for card ids %s" % miss[:10])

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

    # free tile slots
    keep = set()
    for r in range(NROWS):
        for i, v in enumerate(ra[r]):
            if i not in A_NAME and i not in A_RACE and not (ra[r][15:19] == SPELL_JP and i in A_POW): keep.add(v & 0x3FF)
        for i, v in enumerate(rb[r]):
            if i not in B_NAME and i not in B_RACE and not (rb[r][18:22] == SPELL_JP and i in B_POW): keep.add(v & 0x3FF)
    for a in range(0x606ABC, 0x606CB0, 2): keep.add(struct.unpack_from("<H", rom, a)[0] & 0x3FF)
    for a in range(CHARMAP, CHARMAP + 512, 2):             # char -> tile map (letters, digits, symbols)
        keep.add(struct.unpack_from("<H", rom, a)[0] & 0x3FF)
    keep |= {num_tile(15)}
    racetiles = set(range(0xF2, 0xF2 + 3 * len(RACE_SHORT)))             # all 52 Japanese race names (races 4 and 35 are
    assert not racetiles & keep and 0xF2 + 3 * len(RACE_SHORT) == 0x18E  # used by old cards only: no original row has them)
    blank = [t for t in range(0x1B4, 0x200) if not any(font[t * 32:t * 32 + 32])]
    kana_order = (list(range(0x92, 0xAC)) + list(range(0x70, 0x79)) + list(range(0x79, 0x92)) + list(range(0x39, 0x42))
                  + list(range(0x42, 0x70)) + list(range(0x0B, 0x39)))
    pool = blank + sorted(racetiles) + [t for t in kana_order if t not in racetiles]
    # kana tiles are used by the char map (deck-name keyboard): only take them when needed
    pool = [t for i, t in enumerate(pool) if (t not in keep or t in range(0x0B, 0xAD)) and t not in SAVE_KANA]

    # layouts. Fixed (natural) ones: names of the cards that always had a row, race codes, SPELL, deck strings
    def name_ab(i):
        en = names[i].upper(); en = LIST_SHORT.get(en, en)
        return en, B_SHORT.get(en, en)
    def natural(s, cells, what, lead_ok=True):
        l = layouts(s, cells, lead_ok)
        if not l or ugly(l[0]): raise SystemExit("cardlist: %s %r does not fit %d cells" % (what, s, cells))
        return l[0]
    lay_a, lay_b = {}, {}
    old_ids = [i for i in range(1, NIDS + 1) if i in id_row and i not in RENAMED]
    new_ids = [i for i in range(1, NIDS + 1) if i not in id_row or i in RENAMED]
    for i in old_ids:
        ea, eb = name_ab(i); lay_a[i] = natural(ea, 11, "name"); lay_b[i] = natural(eb, 10, "name")
    racelay = {i: RACE_LAYOUT.get(s) or natural(s, 3, "race code") for i, s in enumerate(RACE_SHORT)}
    spell = (" S", "PE", "LL")
    decklay = [natural(s, n, "deck menu string", lead_ok=False) for _, _, n, s in deck]
    base = set(p for l in list(lay_a.values()) + list(lay_b.values()) + list(racelay.values()) + [spell] + decklay for p in l) - {"  "}
    groups = []
    for i in new_ids:
        ea, eb = name_ab(i); groups += [layouts(ea, 11), layouts(eb, 10)]
        if not groups[-2] or not groups[-1]:
            raise SystemExit("cardlist: the name %r of card %d does not fit; add a short form to LIST_SHORT" % (ea, i))
    if len(base) > len(pool): raise SystemExit("cardlist: %d pairs, %d free tiles" % (len(base), len(pool)))
    pick, extra, need = choose_new(groups, base, len(pool) - len(base))
    if len(base) + len(extra) > len(pool):
        cost = collections.Counter(p for g in groups for p in set(min(g, key=lambda l: len(set(l) - base))) - base - {"  "})
        raise SystemExit("cardlist: %d + %d pairs, %d free tiles; pairs only the new names need: %s"
                         % (len(base), len(extra), len(pool), " ".join("%s(%d)" % kv for kv in sorted(cost.items()))))
    for k, i in enumerate(new_ids): lay_a[i], lay_b[i] = pick[2 * k], pick[2 * k + 1]
    pairs = sorted(base | set(extra))
    tile = {"  ": SPACE}
    for p, t in zip(pairs, pool):
        tile[p] = t; font[t * 32:t * 32 + 32] = pair_tile(p)
    kana_used = sum(1 for t in pool[:len(pairs)] if t in range(0x0B, 0xAD))
    shifted = sum(1 for i in new_ids for l in (lay_a[i], lay_b[i]) if ugly(l) & 1)
    dgap = sum(1 for i in new_ids for l in (lay_a[i], lay_b[i]) if ugly(l) & 2)

    # rows, in card-id order
    def cells(l, n, pal=0): return [pal | tile[p] for p in l] + [pal | SPACE] * (n - len(l))
    spell_cells = [SPACE] + [tile[p] for p in spell]
    out_a = [[0] * A_LEN for _ in range(P2_ROWS)]; out_b = [[0] * B_LEN for _ in range(P2_ROWS)]
    nrace = 0
    for i in range(1, NIDS + 1):
        e = rom[DB + 32 * i:DB + 32 * i + 32]; race = e[1] - 1      # the build's DB (oldcards_p2.asm corrects id 212); race ids
                                                                    # start at 1 (Craze Valkyrie: 3 = Initiate)
        if e[1] and not 0 <= race < len(RACE_SHORT): raise SystemExit("cardlist: card %d has race %d" % (i, e[1]))
        rc = cells(racelay[race], 3) if e[1] else [SPACE] * 3
        if i in id_row:
            # an original row: every cell as it was, except name, race and "spell"
            a, b = list(ra[id_row[i]]), list(rb[id_row[i]])
            assert (a[23] & 0x3FF != SPACE) == bool(e[1]) == (b[26] & 0x3FF != SPACE), "race cells of card %d" % i
        else:
            ic = icon_cells(e); pw = power_cells(e) or SPELL_JP
            if len(ic) > 3: raise SystemExit("cardlist: card %d has %d ability icons" % (i, len(ic)))
            a = [0xCF + e[0], SPACE, num_tile(e[3]), SPACE] + [SPACE] * 11 + pw + [SPACE] + (ic + [SPACE] * 3)[:3] + [SPACE] * 3 + [rarity_cell(e)]
            b = [0, 0, 0, 0, SPACE] + [SPACE] * 10 + [0, 0, 0] + pw + (ic + [SPACE] * 4)[:4] + [SPACE] * 3 + [rarity_cell(e)]
        a[4:15] = cells(lay_a[i], 11, a[4] & 0xFC00); b[5:15] = cells(lay_b[i], 10, b[5] & 0xFC00)
        if a[15:19] == SPELL_JP: a[15:19] = spell_cells
        if b[18:22] == SPELL_JP: b[18:22] = spell_cells
        a[23:26] = rc; b[26:29] = rc; nrace += 2 * bool(e[1])
        assert len(a) == A_LEN and len(b) == B_LEN
        out_a[i - 1], out_b[i - 1] = a, b
    if len(rom) < 0x1000000: rom += b"\xFF" * (0x1000000 - len(rom))
    if rom[P2_LISTB:P2_END] != b"\xFF" * (P2_END - P2_LISTB):
        raise SystemExit("cardlist: area 0x%X-0x%X is not free" % (P2_LISTB, P2_END))
    rom[P2_LISTB:P2_LISTA] = struct.pack("<%dH" % (B_LEN * P2_ROWS), *[v for r in out_b for v in r])
    rom[P2_LISTA:P2_END] = struct.pack("<%dH" % (A_LEN * P2_ROWS), *[v for r in out_a for v in r])
    for k in range(6):
        struct.pack_into("<I", rom, SECT + 4 * k, 0x08000000 + P2_LISTB + 2 * B_LEN * SLOT * k)
        struct.pack_into("<I", rom, SECT + 24 + 4 * k, 0x08000000 + P2_LISTA + 2 * A_LEN * SLOT * k)
    for i in range(1, 361): struct.pack_into("<H", rom, IDTAB + 2 * i, i)       # list number = card id
    # deck menu: strings, and the totals the game already counts over ids 1-695 / 1-360 (0x0803E038)
    for (a0, nrun, n, s), l in zip(deck, decklay):
        pal = struct.unpack_from("<H", rom, a0)[0] & 0xFC00
        for j, v in enumerate([pal | tile[p] for p in l] + [0] * (n - len(l))): struct.pack_into("<H", rom, a0 + 2 * j, v)
    for k, old, new in ((0, "/395", "/695"), (6, "/60", "/360")):
        a = HEADERS + 60 * k + 52; enc = lambda s: [0x18E] + [int(c) + 1 for c in s[1:]]
        assert u16s(rom, a, 4) == (enc(old) + [0])[:4], "deck menu row %d" % k
        for j, v in enumerate(enc(new)): struct.pack_into("<H", rom, a + 2 * j, v)
    for a, n, txt in FIXED:
        assert len(txt) <= n, txt
        rom[a:a + n] = txt.ljust(n).encode("ascii")
    # lowercase codes 0x61-0x7A are hiragana in this map (their tiles are reused above); names can now be typed
    # in lowercase (name-entry abc tab), so these 8x8 screens show them as capitals
    for i in range(26):
        rom[CHARMAP + 2 * (0x61 + i):CHARMAP + 2 * (0x62 + i)] = rom[CHARMAP + 2 * (0x41 + i):CHARMAP + 2 * (0x42 + i)]
    # the other kana codes whose tile is a letter pair now: romaji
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
    print("card lists: %d rows x2 (%d kept, %d new) at 0x%X / 0x%X, %d race cells, %d deck strings, %d + %d pair tiles of %d "
          "(%d kana slots used; minimum for the new names %d; %d new layouts shifted 4 px, %d with a double space), font %s; "
          "typed kana: %d codes shown as romaji%s"
          % (NIDS, len(old_ids) + len(RENAMED & set(id_row)), NIDS - NROWS, P2_LISTB, P2_LISTA, nrace, len(deck), len(base), len(extra),
             len(pool), kana_used, need, shifted, dgap, where, k_exact + len(k_fall),
             ", %d of them as the consonant only, no pair tile (%s)" % (len(k_fall), " ".join(sorted(set(k_fall)))) if k_fall else ""))
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
