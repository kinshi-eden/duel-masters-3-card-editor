"""panel_gfx.py ROM [OUT.gba] [--png DIR]
English graphics for the card-detail panel (10 variants, one per civilization / color).
Each variant = LZ77 tileset (256 tiles, loaded at BG tile 0x100) + raw 30x21 tilemap + 4 piece tables:
  digits (12 u16), rarity (5 x 6 u16: icon + text), set (7 x 5 u16), "survivor" (5 u16).
Asset pointers: tileset/palette pairs at 0x6ACB24 + 8k, tilemap and tables at 0x6ACB74 + 20k (5 pointers).
Changes:
  labels  パワー / コスト / タイプ  -> Power / Cost / Type (pixels redrawn on the panel art)
  type    じゅもん                  -> Spell  (thin font, same 4 tiles)
  rarity  ● コモン ... ◇ S・レア    -> ● C, ◆ U, ★ R, ✪ VR, ◇ SR (as printed on real cards)
  set     闘魂1弾..4弾             -> DM-06..DM-09 (the OCG sets the card numbers come from), プロモ -> PROMO
  サバイバー                        -> Survivor (thin font)
New letters go into tiles freed from the Japanese glyphs. The tileset is recompressed; if it does not fit in
its old place it goes into free space (0xFF run) after the text and the asset pointer is moved."""
import sys, os, struct
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from lzscan import lz77
from build_font_vwf8 import F as THIN

ASSETS_TS = 0x6ACB24; ASSETS_MAP = 0x6ACB74; NVAR = 10
MW, MH = 30, 21

BIG = {  # 8x8, 2-px strokes, same style as the game's E X G B A
 'C': ["00ffff00", "0ff00ff0", "0ff00000", "0ff00000", "0ff00000", "0ff00ff0", "00ffff00"],
 'U': ["0ff00ff0", "0ff00ff0", "0ff00ff0", "0ff00ff0", "0ff00ff0", "0ff00ff0", "00ffff00"],
 'R': ["0fffff00", "0ff00ff0", "0ff00ff0", "0fffff00", "0ff0ff00", "0ff00ff0", "0ff00ff0"],
 'D': ["0ffff000", "0ff0ff00", "0ff00ff0", "0ff00ff0", "0ff00ff0", "0ff0ff00", "0ffff000"],
 'M': ["ff000ff0", "fff0fff0", "fffffff0", "ff0f0ff0", "ff000ff0", "ff000ff0", "ff000ff0"],
 'P': ["0fffff00", "0ff00ff0", "0ff00ff0", "0fffff00", "0ff00000", "0ff00000", "0ff00000"],
 'O': ["00ffff00", "0ff00ff0", "0ff00ff0", "0ff00ff0", "0ff00ff0", "0ff00ff0", "00ffff00"],
 'L': ["0ff00000", "0ff00000", "0ff00000", "0ff00000", "0ff00000", "0ff00000", "0ffffff0"],
 '-': ["00000000", "00000000", "00000000", "0ffffff0", "00000000", "00000000", "00000000"],
}
LABELS = [  # (search box x0, y0, x1, y1 in screen pixels, English)
    # boxes end before the value boxes: on creature panels the race is printed from tile column 15 (x 120)
    # over the tilemap, and the light panels have white frame art right of the labels
    (84, 40, 116, 57, "Power"), (172, 40, 203, 57, "Cost"), (84, 58, 116, 75, "Type")]

def compress(data):
    """GBA LZ77 (type 0x10), greedy, displacement >= 2 so it is safe for VRAM decompression"""
    out = bytearray([0x10, len(data) & 255, len(data) >> 8 & 255, len(data) >> 16 & 255])
    i = 0; n = len(data); pos = {}
    def add(j):
        if j + 3 <= n: pos.setdefault(data[j:j + 3], []).append(j)
    nxt = 0
    while i < n:
        flagpos = len(out); out.append(0); flags = 0
        for k in range(8):
            if i >= n: break
            while nxt < i: add(nxt); nxt += 1
            best_len, best_d = 0, 0
            for j in reversed(pos.get(data[i:i + 3], [])):
                d = i - j
                if d > 4096: break
                if d < 2: continue
                l = 0
                while l < 18 and i + l < n and data[i + l - d] == data[i + l]: l += 1
                if l > best_len: best_len, best_d = l, d
                if l == 18: break
            if best_len >= 3:
                flags |= 0x80 >> k
                v = (best_len - 3) << 12 | (best_d - 1)
                out += bytes([v >> 8, v & 255]); i += best_len
            else:
                out.append(data[i]); i += 1
        out[flagpos] = flags
    while len(out) % 4: out.append(0)
    return bytes(out)

def getpx(ts, t, x, y):
    b = ts[t * 32 + y * 4 + x // 2]; return (b >> 4) if x & 1 else b & 15
def setpx(ts, t, x, y, v):
    i = t * 32 + y * 4 + x // 2
    ts[i] = (ts[i] & 0x0F) | (v << 4) if x & 1 else (ts[i] & 0xF0) | v

def draw_big(ts, t, ch, color):
    for y in range(8):
        for x in range(8): setpx(ts, t, x, y, 0)
    for y, row in enumerate(BIG[ch]):
        for x, c in enumerate(row):
            if c == 'f': setpx(ts, t, x, y + 1, color)

def thin_strip(text, tiles, ts, color, align="left"):
    """draw text in the thin 5x7 font across consecutive tiles (rows 1-7)"""
    w = sum(max(len(r) for r in THIN[c]) + 1 if c != ' ' else 3 for c in text) - 1
    W = len(tiles) * 8
    x0 = 0 if align == "left" else max(0, (W - w) // 2)
    canvas = [[0] * W for _ in range(8)]
    x = x0
    for c in text:
        if c == ' ': x += 3; continue
        g = THIN[c]
        for y, row in enumerate(g):
            for xx, cc in enumerate(row):
                if cc == '#' and x + xx < W: canvas[y + 1][x + xx] = color
        x += max(len(r) for r in g) + 1
    for k, t in enumerate(tiles):
        for y in range(8):
            for xx in range(8): setpx(ts, t, xx, y, canvas[y][k * 8 + xx])

def text_width_thin(text):
    return sum(max(len(r) for r in THIN[c]) + 1 if c != ' ' else 3 for c in text) - 1

def process(rom, k, log):
    P = lambda a: struct.unpack_from("<I", rom, a)[0] - 0x08000000
    ts_ptr = P(ASSETS_TS + 8 * k)
    tm, dg, ra, se, sv = [P(ASSETS_MAP + 20 * k + 4 * j) for j in range(5)]
    ts, clen = lz77(rom, ts_ptr); ts = bytearray(ts)
    H = lambda a, n: [struct.unpack_from("<H", rom, a + 2 * i)[0] for i in range(n)]
    tmap = H(tm, MW * MH); dig = H(dg, 12)
    rar = [H(ra + 12 * r, 6) for r in range(5)]; sets = [H(se + 10 * r, 5) for r in range(7)]; surv = H(sv, 5)
    tid = lambda e: (e & 0x3FF) - 0x100
    has_surv = surv[0] != 0x100
    white = 15
    # --- free tiles: the Japanese glyphs no longer used
    free = []
    for e in (rar[0][2], rar[0][3], rar[0][4], rar[1][1], rar[2][2], rar[3][3],
              sets[0][1], sets[0][2], sets[0][4], sets[5][1], sets[5][2]):
        if e != 0x100 and tid(e) not in free: free.append(tid(e))
    used = set(tid(e) for e in tmap if e & 0x3FF >= 0x100)
    for tbl in [dig] + rar + sets + [surv]:
        used |= set(tid(e) for e in tbl if e & 0x3FF >= 0x100)
    for t in range(255, 0, -1):            # blank, unreferenced tiles at the end of the set
        if t not in used and t not in free and not any(ts[t * 32:t * 32 + 32]): free.append(t)
    # the glyphs だ and 第 follow V in every set and are not used by any table or the tilemap
    for t in (tid(rar[3][2]) + 1, tid(rar[3][2]) + 2):
        if 0 < t < 256 and t not in used and t not in free: free.append(t)
    def alloc():
        return free.pop(0)
    # --- letters
    S = tid(rar[4][2]); V = tid(rar[3][2]); E = tid(sets[4][2]); X = tid(sets[4][3])
    dash = tid(surv[4]) if has_surv else None
    new = {}
    for ch in "CURDMPO": new[ch] = alloc(); draw_big(ts, new[ch], ch, white)
    if dash is None: dash = alloc(); draw_big(ts, dash, '-', white)
    e = lambda t: 0x100 + t
    B = 0x100
    # rarity: icon, blank, letters
    for r, word in enumerate(["C", "U", "R", "VR", "SR"]):
        ids = {"C": new['C'], "U": new['U'], "R": new['R'], "V": V, "S": S}
        rar[r] = [rar[r][0], B] + [e(ids[c]) for c in word] + [B] * (4 - len(word))
    # sets: DM-06 .. DM-09, EX, PROMO, GBA
    for s in range(4):
        sets[s] = [e(new['D']), e(new['M']), e(dash), dig[0], dig[6 + s]]
    sets[5] = [e(new['P']), e(new['R']), e(new['O']), e(new['M']), e(new['O'])]
    # survivor
    if has_surv:
        st = [tid(surv[0]), tid(surv[1]), tid(surv[2]), alloc(), alloc()]
        thin_strip("Survivor", st, ts, white, "center")
        surv = [e(t) for t in st]
    # type field: じゅもん (4 tiles in tilemap row 8, cols 16-19) -> Spell
    jm = [tid(tmap[8 * MW + c]) for c in range(16, 20)]
    if len(set(jm)) == 4 and all(0 <= t < 256 for t in jm):
        # spell panels: bold capitals like the race names of creature panels, centered in the same
        # 12-cell field (cols 15-26); the old じ tile becomes L
        L = jm[0]; draw_big(ts, L, 'L', white)
        pal = tmap[8 * MW + 16] & 0xF000
        for c in range(15, 27): tmap[8 * MW + c] = pal | B
        for c, t in zip(range(18, 23), (S, new['P'], E, L, L)): tmap[8 * MW + c] = pal | e(t)
    elif k % 2: log.append("variant %d: type field not found %s" % (k, jm))
    # --- labels
    def compose():
        img = [[0] * (MW * 8) for _ in range(MH * 8)]
        for cy in range(MH):
            for cx in range(MW):
                en = tmap[cy * MW + cx]; t = tid(en)
                if not (0 <= t < 256): continue
                hf, vf = en >> 10 & 1, en >> 11 & 1
                for y in range(8):
                    for x in range(8):
                        img[cy * 8 + y][cx * 8 + x] = getpx(ts, t, 7 - x if hf else x, 7 - y if vf else y)
        return img
    img = compose(); orig = [row[:] for row in img]
    for (x0, y0, x1, y1, word) in LABELS:
        fs = [(x, y) for y in range(y0, y1) for x in range(x0, x1) if img[y][x] == 15]
        if not fs: log.append("variant %d: label %s not found" % (k, word)); continue
        bx0 = min(x for x, y in fs) - 1; bx1 = max(x for x, y in fs) + 1
        by0 = min(y for x, y in fs) - 1; by1 = max(y for x, y in fs) + 1
        # erase the old text and its outline: f (ink), d (shade), b (outline) inside the box
        # The glyphs also use shading colors (9, 10, and 7 on some palettes) above the white strokes, so the whole
        # rectangle around the old text is refilled, each row with its own background color (the most common
        # non-text color of that row inside the rectangle).
        TEXTC = (15, 13, 11, 10, 9)
        ex0, ex1, ey0, ey1 = bx0 - 1, bx1, by0 - 2, by1 + 1
        for y in range(ey0, ey1 + 1):
            row = [orig[y][x] for x in range(ex0, ex1 + 1) if orig[y][x] not in TEXTC + (0,)]
            bgc = max(set(row), key=row.count) if row else 5
            for x in range(ex0, ex1 + 1):
                if orig[y][x] != 0: img[y][x] = bgc
        # draw the English word, right-aligned to the old text, vertically centered, white with outline
        w = text_width_thin(word); h = 7
        tx = bx1 - 1 - w + 1; ty = (by0 + by1) // 2 - h // 2
        ink = set(); x = tx
        for c in word:
            g = THIN[c]
            for yy, row in enumerate(g):
                for xx, cc in enumerate(row):
                    if cc == '#': ink.add((x + xx, ty + yy))
            x += max(len(r) for r in g) + 1
        for (px, py) in ink:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (px + dx, py + dy)
                    if q not in ink: img[q[1]][q[0]] = 11
        for (px, py) in ink: img[py][px] = 15
    # write changed cells back (clone shared tiles)
    count = {}
    for en in tmap: count[tid(en)] = count.get(tid(en), 0) + 1
    for cy in range(MH):
        for cx in range(MW):
            if all(img[cy * 8 + y][cx * 8 + x] == orig[cy * 8 + y][cx * 8 + x] for y in range(8) for x in range(8)): continue
            en = tmap[cy * MW + cx]; t = tid(en)
            if not (0 <= t < 256) or count.get(t, 0) > 1 or t == 0:
                t = alloc(); tmap[cy * MW + cx] = (en & 0xF000) | e(t); hf = vf = 0
            else: hf, vf = en >> 10 & 1, en >> 11 & 1
            for y in range(8):
                for x in range(8):
                    setpx(ts, t, 7 - x if hf else x, 7 - y if vf else y, img[cy * 8 + y][cx * 8 + x])
    return ts_ptr, clen, bytes(ts), (tm, tmap), (ra, rar), (se, sets), (sv, surv), len(free)

FREE_END = 0xB00000        # above it: list tables 0xB00000, card file tables 0xB16000, ultimate decks 0xB18000, old-card art 0xC00000
def find_free(d, n, start=0x7BC000, end=FREE_END, quiet=False):
    """first run of n free (0xFF) bytes in [start, end), 4-aligned, with 16 bytes of margin. The fixed areas above
    FREE_END belong to other build steps and are never handed out. No room: SystemExit (None with quiet=True)."""
    run = 0; i = start
    while i < min(len(d), end):
        if d[i] == 0xFF:
            run += 1
            if run >= n + 32:
                p = (i - run + 1 + 16 + 3) & ~3
                if p + n <= i + 1: return p
        else: run = 0
        i += 1
    if quiet: return None
    raise SystemExit("no free space for %d bytes between 0x%X and 0x%X" % (n, start, end))

# Race shown in the panel's Type field: a fixed table of 12-byte raw glyph-code strings (8x8 font, one tile
# per character, centered with code 00). Names longer than 12 letters are shortened like the Japanese
# (A・ドラゴン = Armored Dragon).
RACE_TABLE = 0x6ADF9C   # read as 0x086ADF9C + race * 12 (code at 0x462C0)
RACES = ["Angel Cmd.", "S. Tree", "Initiate", "Berserker", "Guardian", "L. Bringer", "M. Thunder",
         "Leviathan", "Cyber Virus", "L. People", "Gel Fish", "Fish", "Cyber Lord", "C. Cluster", "Demon Cmd.",
         "Living Dead", "Ghost", "P. Worm", "Dark Lord", "Chimera", "Brain Jacker", "Hedrian", "A. Dragon",
         "A. Wyvern", "Dragonoid", "Human", "Armorloid", "Rock Beast", "M. Eater", "Fire Bird", "Horned Beast",
         "Giant Insect", "Beast Folk", "C. Beetle", "B. Mushroom", "Tree Folk", "Giant", "R. Phantom",
         "Gladiator", "Sea Hacker", "Earth Eater", "Devil Mask", "Death Puppet", "Dune Gecko", "Xenoparts",
         "M. Totem", "Snow Faerie", "Survivor", "M. Del Sol", "Z. Dragon", "V. Dragon", "Earth Dragon"]

def races(rom):
    for i, r in enumerate(RACES):
        assert len(r) <= 12, r
        left = (12 - len(r)) // 2
        # the panel loads the Japanese 8x8 font here: only capitals, digits and punctuation exist
        b = bytes(left) + r.upper().encode("ascii") + bytes(12 - left - len(r))
        rom[RACE_TABLE + 12 * i:RACE_TABLE + 12 * i + 12] = b

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rom = bytearray(open(args[0], "rb").read()); outp = args[1] if len(args) > 1 else args[0]
    log = []
    if "--no-races" not in sys.argv: races(rom)
    for k in ([] if "--no-tiles" in sys.argv else range(NVAR)):
        ts_ptr, clen, ts, (tm, tmap), (ra, rar), (se, sets), (sv, surv), nfree = process(bytes(rom), k, log)
        for a, vals in [(tm, tmap)] + [(ra + 12 * r, rar[r]) for r in range(5)] + [(se + 10 * r, sets[r]) for r in range(7)] + [(sv, surv)]:
            for i, v in enumerate(vals): struct.pack_into("<H", rom, a + 2 * i, v)
        c = compress(ts)
        assert lz77(bytes(c) + b"\0" * 8, 0)[0] == ts
        if len(c) <= clen:
            rom[ts_ptr:ts_ptr + len(c)] = c; where = "in place"
        else:
            p = find_free(rom, len(c), quiet=True)
            if p is None:
                rom += b"\xFF" * (0x1000000 - len(rom)) if len(rom) < 0x1000000 else b""
                p = find_free(rom, len(c), 0x800000)
            rom[p:p + len(c)] = c; struct.pack_into("<I", rom, ASSETS_TS + 8 * k, 0x08000000 + p); where = "moved to 0x%X" % p
        print("panel variant %d: tileset %d -> %d bytes, %s, %d free tiles left" % (k, clen, len(c), where, nfree))
    for l in log: print("WARNING", l)
    open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
