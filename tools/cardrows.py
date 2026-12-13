"""cardrows.py - which card each of the 395 original list rows (0x60175E, 395 x 27 u16) belongs to.
row_ids(rom): the rule the game itself uses (0x0803FA04 / 0x0803DF74 / 0x0803DFD4): rows 0-334 are card ids 361-695
in order, rows 335-394 the 60 Extra Pack cards in the order of their list numbers 1-60 (u16 table 0x6AD626[id]).
glyph_map(rom): list-font tile -> character (used by cardlist_gfx.py to find the deck menu strings).
match_rows(rom): the older way, matching the row's Japanese name to the name banks. It cannot tell reprints with
the same short name apart (rows 47, 71, 118) and got row 327 wrong (id 688, matched to id 32); kept as a check:
python cardrows.py lists the rows where both ways differ."""
import sys, os, struct, re, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from table import T as TAB
ROWS, NROWS, RLEN = 0x60175E, 395, 27
MANUAL = {371: "クリムゾン・W"}     # row printed with the full name クリムゾンワイバーン
FONT = 0x5FAA9C

IDTAB = 0x6AD626

def row_ids(rom):
    """rom = the ORIGINAL ROM (cardlist_gfx.py rewrites the table). List of 395 card ids, index = original row."""
    num = struct.unpack_from("<361H", rom, IDTAB)
    extra = sorted((i for i in range(1, 361) if num[i]), key=lambda i: num[i])
    assert [num[i] for i in extra] == list(range(1, 61)), "table 0x6AD626 is not the original one"
    return list(range(361, 696)) + extra

def glyph_map(rom):
    bar, _ = lz77(rom, FONT); f8 = rom[0x1A6AFC:0x1A6AFC + 2048]
    def bb(t): return [[1 if ((bar[t*32+y*4+x//2] >> (4 if x & 1 else 0)) & 15) == 15 else 0 for x in range(8)] for y in range(8)]
    F = [[[(f8[c*8+y] >> (7-x)) & 1 for x in range(8)] for y in range(8)] for c in range(256)]
    m = {}
    for t in range(0x1C0):
        b = bb(t)
        if sum(map(sum, b)) < 3: continue
        best = None
        for c in range(256):
            f = F[c]
            if sum(map(sum, f)) < 3: continue
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    s = sum(1 for y in range(8) for x in range(8) if 0 <= x+dx < 8 and 0 <= y+dy < 8 and b[y][x] != f[y+dy][x+dx])
                    if best is None or s < best[0]: best = (s, c)
        if best[0] <= 6: m[t] = TAB.get(best[1], "?")
    return m

def jp_names():
    HDR = re.compile(r"^#### ([0-9A-F]{6}):(\d{3}) .*\n((?:(?!#### ).*\n?)*)", re.M)
    out = []
    for b in ("1D7BFC", "1D8980", "1D9408"):
        out += [m.group(3).rstrip("\n").strip("　 ") for m in HDR.finditer(open(os.path.join(B, "script_jp", "bank_%s.txt" % b), encoding="utf-8").read())]
    return out

def match_rows(rom):
    gm = glyph_map(rom); names = jp_names()
    DB = 0x213EA0
    res = []
    for r in range(NROWS):
        a = ROWS + 2 * RLEN * r
        row = [struct.unpack_from("<H", rom, a + 2 * i)[0] for i in range(RLEN)]
        cost_t = row[2]
        s = "".join(gm.get(v, "?") if v != 0xCE else " " for v in row[4:15]).strip()
        best = None
        for i, n in enumerate(names):
            n2 = n.replace("　", "")
            if not n2 or len(n2) != len(s): continue
            score = sum(1 for a_, b_ in zip(s, n2) if a_ == b_)
            if score < len(s) - s.count("?") - 1: continue
            cost = rom[DB + i * 32 + 3]
            cost_ok = (cost_t == cost + 1) or cost_t > 0x0A
            key = (score, cost_ok)
            if best is None or key > best[0]: best = (key, i)
        if best is None and r in MANUAL:
            best = (None, names.index(MANUAL[r]))
        if best is None:
            # looser: ignore ・ and spaces, allow the row to be a prefix of the name (abbreviated names)
            def norm(x): return x.replace("・", "").replace(" ", "").replace("　", "")
            ks = norm(s).rstrip("?")
            cands = []
            for i, n in enumerate(names):
                nn = norm(n)
                if not nn: continue
                sc = sum(1 for a_, b_ in zip(ks, nn) if a_ == b_ and a_ != "?")
                if sc >= max(2, int(len(ks.replace("?", "")) * 0.75)) and len(nn) >= len(ks) - 2:
                    cost = rom[DB + i * 32 + 3]
                    cands.append((sc, (cost_t == cost + 1), -abs(len(nn) - len(ks)), i))
            if cands: best = (None, max(cands)[3])
        res.append((r, s, best[1] if best else None, row))
    return res

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rom = open(os.path.join(B, "Duel Masters 3.gba"), "rb").read()
    res = match_rows(rom); names = jp_names(); ids = row_ids(rom)
    for r, s, i, row in res:
        if i != ids[r]: print("row %d %s: by name id %s (%s), by rule id %d (%s)" % (r, s, i, names[i] if i is not None else None, ids[r], names[ids[r]]))
