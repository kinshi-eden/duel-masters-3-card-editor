"""cardface_gfx.py ROM [OUT.gba] [--preview N]
English names on the big card pictures (card file, Shield Trigger display, ...). Each card picture is an
8bpp LZ image (16 KB, loaded at OBJ tile 0, 2D mapping) listed in the asset table at 0x6AAA88 as
(image, palette) pairs; pair j belongs to card j+1 (index into the set-C name banks). The Japanese name is
painted dark into the light bar at the top of the card. For each card: find the dark text pixels in the bar,
put the empty bar of the card's civilization and bar style over the old name (bar_templates(): rebuilt from the
original pictures, so the bar keeps its texture; a picture that fits none of them gets a plain refill, column by
column from the bar above/below), and paint the English short name (same names as the hand bar,
translation/cards) in the card's darkest bar color with the 12x16 English font.
build/cardface_layout.json: (OBJ tile unit, screen x, screen y) of every 8x8 cell of the card (from a dump).

Old cards without a picture (old_placeholder()): the 300 cards of sets 1-5 that are not in the Extra Pack have no
picture in this game; the ROM points all of them at the picture of card 481 (Siri), a complete card face with
Siri's name, cost 6, power 7000 and the light frame. Since "old cards - phase 2" these cards have cells in the card
file, which shows that picture full size, so every one of them looked like Siri there. They now point at the card
back instead (pair 695 of the same table, the game's own picture, drawn with the same layout as a card face): a
neutral "no picture" card in the card file, the detail panel and the duel. oldart_gfx.py / the patcher page
replace it by the real pictures when a Duel Masters 2 ROM is there."""
import sys, os, struct, json, re, glob
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free

TABLE = 0x6AAA88; NPAIRS = 696        # the table ends where the thumbnail table 0x6AC048 starts
BAR_X0, BAR_X1, BAR_Y0, BAR_Y1 = 14, 102, 6, 22     # card-relative pixels (card left = screen x 128)
TXT_X0, TXT_X1 = 17, 96                             # room for the English name (cost circle .. x 95: x 96-103 is the
                                                    # card's right-edge column, whose tiles repeat down the edge)
FONT = open(os.path.join(B, "build", "en_font.bin"), "rb").read()
WID = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths.json"))).items()}
LAY = json.load(open(os.path.join(T, "cardface_layout.json")))
# tiles drawn at more than one place on the card (the right-edge column reuses tiles 216 / 218 / 248 down the side):
# a write there would repeat along the edge, so Card.put leaves them alone
SHARED = {t for t in set(t for t, _, _ in LAY) if sum(1 for u, _, _ in LAY if u == t) > 1}

def load_names():
    names, ovr = {}, {}
    for f in sorted(glob.glob(os.path.join(B, "translation", "cards", "names_en_*.tsv"))):
        for line in open(f, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 5: names[p[1].strip()] = p[3].strip()
    of = os.path.join(B, "translation", "cards", "short_overrides.tsv")
    for line in open(of, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) == 2: ovr[p[0]] = p[1]
    HDR = re.compile(r"^#### ([0-9A-F]{6}):(\d{3}) .*\n((?:(?!#### ).*\n?)*)", re.M)
    jp = []
    for b in ("1D7BFC", "1D8980", "1D9408"):
        jp += [m.group(3).rstrip("\n").strip("　 ") for m in HDR.finditer(open(os.path.join(B, "script_jp", "bank_%s.txt" % b), encoding="utf-8").read())]
    out = []
    for n in jp:
        en = names.get(n)
        out.append(ovr.get(en, en) if en else None)
    return out, jp
OWNERS = {"アイリス"}   # (placeholder owner)
# names too long for the 80-px bar even in the thin font
FACE_SHORT = {"Screaming Sunburst": "Screaming Sunbrst", "Invincible Technology": "Invincible Tech",
              "Invincible Cataclysm": "Invinc. Cataclysm", "Rikabu's Screwdriver": "Rikabu's Driver",
              "Cutthroat Skyterror": "Cutthroat Skyterr.", "Cantankerous Giant": "Cantankerous Gnt",
              "Astronaut Skyterror": "Astronaut Skyterr.", "Freezing Icehammer": "Freezing Ice.",
              "Stratosphere Giant": "Stratosph. Giant", "Mirror Force Dragon": "Mirror Force Drgn"}   # the picture shared by the 301 cards without art is Siri's

class Card:
    def __init__(self, data):
        self.d = data; self.cell = {}
        self.ops = {}                # byte offset -> what was written there: ("ink",) the name's colour, ("col", c)
                                     # the palette entry nearest to the 15-bit colour c, ("raw",) a colour of the picture
        for t, x, y in LAY: self.cell[(x - 128) // 8, y // 8] = t
    def off(self, x, y):
        t = self.cell.get((x // 8, y // 8))
        return None if t is None else t * 32 + (y % 8) * 8 + x % 8
    def get(self, x, y):
        o = self.off(x, y); return None if o is None else self.d[o]
    def put(self, x, y, v, what=("raw",)):
        if self.cell.get((x // 8, y // 8)) in SHARED: return
        o = self.off(x, y)
        if o is not None: self.d[o] = v; self.ops[o] = what

def lum(pal, i):
    c = struct.unpack_from("<H", pal, 2 * i)[0]
    return (c & 31) * 3 + (c >> 5 & 31) * 6 + (c >> 10 & 31)

BAR_FIT = 0.8; STATS = {}; _TPL = []; _CIV = {}      # _CIV: civilization by template number
LAST = {}                            # of the last process() call: "ops" (Card.ops) and "ink" (the name's palette index)
_PALRGB = {}                         # palette -> the (r, g, b) of its entries 1-111
def nearest_index(pal, k):
    """palette entry 1-111 of a card picture (112 colours) nearest to the 15-bit colour k (ties: the lowest index). The
    patcher page has the same function (make_patcher_html.py nearestIndex)."""
    pal = bytes(pal[:224]); r, g, b = k & 31, k >> 5 & 31, k >> 10 & 31
    if pal not in _PALRGB: _PALRGB[pal] = [(c & 31, c >> 5 & 31, c >> 10 & 31) for c in struct.unpack("<112H", pal)[1:]]
    dist = [abs(x - r) + abs(y - g) + abs(z - b) for x, y, z in _PALRGB[pal]]
    return dist.index(min(dist)) + 1
TPL_AREA = [(x, y) for y in range(2, BAR_Y1) for x in range(12, 104)]
def bar_templates():
    """Clean name bars: [{(x, y): 15-bit colour}], the bar of a card picture without a name.
    The frame of a picture is the same for all cards of a civilization and bar style (two styles each: the plain
    bar and the one with the arched picture window); only the name differs. Built from the original ROM's
    pictures (cards 1-695 with a picture of their own):
      - per civilization (card DB) the pictures are grouped by style: the most common colour of every pixel gives
        the bar of the largest style, the pictures that match it (>= 62 % of the pixels; pictures of another style
        match ~25 %) form the group, and the same is repeated with the rest
      - per group and pixel, the name covers the pixel only in some pictures and is dark: the most common colour
        among the lighter two thirds of the pictures is the bar"""
    if _TPL: return _TPL
    import collections
    jp = open(os.path.join(B, "Duel Masters 3.gba"), "rb").read()
    users = collections.Counter(struct.unpack_from("<I", jp, TABLE + 8 * k)[0] for k in range(NPAIRS))
    civs = collections.defaultdict(list)
    for i in range(1, 696):
        a, p = struct.unpack_from("<II", jp, TABLE + 8 * (i - 1))
        if users[a] != 1: continue
        r = lz77(jp, a - 0x08000000)
        if not r or len(r[0]) != 16384: continue
        c = Card(r[0]); pal = jp[p - 0x08000000:p - 0x08000000 + 512]
        civs[jp[0x213EA0 + 32 * i]].append({q: struct.unpack_from("<H", pal, 2 * c.get(*q))[0] & 0x7FFF for q in TPL_AREA})
    def lum15(k): return (k & 31) * 3 + (k >> 5 & 31) * 6 + (k >> 10 & 31)
    def common(vals): n = collections.Counter(vals); return min(n, key=lambda k: (-n[k], k))
    for civ in sorted(civs):
        rest = civs[civ]
        while len(rest) >= 3:
            mem = rest; _CIV[len(_TPL)] = civ
            for _ in range(4):
                t = {q: common(c[q] for c in mem) for q in TPL_AREA}
                new = [c for c in rest if sum(1 for q in TPL_AREA if c[q] == t[q]) >= 0.62 * len(TPL_AREA)]
                if len(new) == len(mem) or not new: break
                mem = new
            if len(new) < 3: break
            _TPL.append({q: common(sorted((c[q] for c in new), key=lum15, reverse=True)[:max(3, len(new) * 2 // 3)]) for q in TPL_AREA})
            t = _TPL[-1]             # a black dot between light pixels: ink that most of these names have there
            for (x, y), k in t.items():
                if not k and all(lum15(t.get((x + a, y), 0)) > 150 for a in (-1, 1)): t[x, y] = t[x - 1, y]
            rest = [c for c in rest if not any(c is m for m in new)]
    return _TPL

def process(rom, j, name):
    img = struct.unpack_from("<I", rom, TABLE + 8 * j)[0] - 0x08000000
    palp = struct.unpack_from("<I", rom, TABLE + 8 * j + 4)[0] - 0x08000000
    r = lz77(bytes(rom), img)
    if not r or len(r[0]) != 16384: return None
    data, clen = bytearray(r[0]), r[1]
    pal = rom[palp:palp + 512]
    c = Card(data)
    # text = clearly dark pixels inside the bar (the bar itself is light)
    px = [(x, y, c.get(x, y)) for y in range(BAR_Y0, BAR_Y1) for x in range(BAR_X0, BAR_X1)]
    px = [p for p in px if p[2] is not None]
    if not px: return None
    lums = sorted(lum(pal, v) for _, _, v in px)
    light = lums[len(lums) * 3 // 4]
    dark = [(x, y, v) for x, y, v in px if lum(pal, v) < light * 0.55]
    if len(dark) < 8: return None
    ink = min((v for _, _, v in dark), key=lambda v: lum(pal, v))
    textset = set((x, y) for x, y, v in dark)
    # widen by one pixel to catch antialiasing
    grow = set()
    for (x, y) in textset:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (x + dx, y + dy)
                if BAR_X0 <= q[0] < BAR_X1 and BAR_Y0 <= q[1] < BAR_Y1 and c.get(*q) is not None and lum(pal, c.get(*q)) < light * 0.85:
                    grow.add(q)
    textset |= grow
    ys = [y for x, y in textset]; xs = [x for x, y in textset]
    ty0, ty1 = min(ys), max(ys)
    # repaint the whole rectangle around the old name (antialiased edges are only slightly darker than the bar):
    # each column blends from the bar just above to the bar just below
    rx0, rx1 = max(BAR_X0, min(xs) - 2), min(BAR_X1 - 1, max(xs) + 2)
    ry0, ry1 = max(1, ty0 - 1), ty1 + 1
    def near(cands, target):
        return min(cands, key=lambda v: abs(lum(pal, v) - target)) if cands else None
    barcolors = sorted(set(v for _, _, v in px if lum(pal, v) >= light * 0.85), key=lambda v: lum(pal, v))
    # the clean bar of the card's civilization (bar_templates): the one that fits the pixels around the old name
    col = lambda v: struct.unpack_from("<H", pal, 2 * v)[0] & 0x7FFF
    def dist(a, b): return sum(abs((a >> s & 31) - (b >> s & 31)) for s in (0, 5, 10))
    # (compared outside the rectangle of the old name)
    area = [(x, y, col(c.get(x, y))) for x, y in TPL_AREA if c.get(x, y) is not None and not (rx0 <= x <= rx1 and ry0 <= y <= ry1)]
    # (of the card's own civilization: art that reaches over the bar can look like another one's)
    own = [t for n, t in enumerate(bar_templates()) if _CIV[n] == rom[0x213EA0 + 32 * (j + 1)]] or bar_templates()
    best = min(own, key=lambda t: sum(dist(t[x, y], k) for x, y, k in area)) if area else None
    fit = sum(1 for x, y, k in area if dist(best[x, y], k) <= 3) / len(area) if area else 0
    if fit >= BAR_FIT:
        index = {}
        def slot(k):                       # palette entry of the card with the template's colour (else the nearest)
            if k not in index: index[k] = nearest_index(pal, k)
            return index[k]
        for y in range(ry0, ry1 + 1):
            for x in range(rx0, rx1 + 1):
                if (x, y) in best: c.put(x, y, slot(best[x, y]), ("col", best[x, y]))
    else:
        STATS["no template"] = STATS.get("no template", 0) + 1
        for x in range(rx0, rx1 + 1):
            a = c.get(x, ry0 - 1); b = c.get(x, ry1 + 1)
            if a is None or b is None: continue
            la, lb = lum(pal, a), lum(pal, b)
            for y in range(ry0, ry1 + 1):
                f = (y - ry0 + 1) / (ry1 - ry0 + 2)
                c.put(x, y, near(barcolors, la + (lb - la) * f) if barcolors else a)
    # English name: 12x16 font with 1-px gaps, else the thin 5x7 font (no 0-px gaps: letters merged); centred
    room = TXT_X1 - TXT_X0
    w = sum(WID.get(ord(ch), 12) - 1 for ch in name) + 1; gap = 1
    if w <= room:
        x = TXT_X0 + (room - w) // 2; top = (ty0 + ty1) // 2 - 7
        for ch in name:
            g = FONT[ord(ch) * 96:ord(ch) * 96 + 96]
            for yy in range(16):
                for xx in range(12):
                    bb = g[yy * 6 + xx // 2]; v = (bb >> 4) if xx & 1 else bb & 15
                    if v == 15 and TXT_X0 <= x + xx < TXT_X1: c.put(x + xx, top + yy, ink, ("ink",))
            x += WID.get(ord(ch), 12) - 2 + gap
    else:
        from build_font_vwf8 import F as THIN
        w = sum(max(len(r) for r in THIN[ch]) + 1 if ch != ' ' else 3 for ch in name) - 1
        if w > room: print("WARNING card face name %r does not fit (%d px thin)" % (name, w))
        x = TXT_X0 + max(0, (room - w) // 2); top = (ty0 + ty1) // 2 - 3
        for ch in name:
            if ch == ' ': x += 3; continue
            for yy, row in enumerate(THIN[ch]):
                for xx, cc in enumerate(row):
                    if cc == '#' and TXT_X0 <= x + xx < TXT_X1: c.put(x + xx, top + yy, ink, ("ink",))
            x += max(len(r) for r in THIN[ch]) + 1
    LAST.clear(); LAST.update(ops=c.ops, ink=ink)
    return img, clen, bytes(data), w

BACK, PLACEHOLDER_OWNER, NOART = 695, 481, 300      # pair 695 = the card back; card 481 = Siri; cards without a picture
# Sprites of a spell's card picture that differ from a creature's (from OAM dumps of both; the other 15 sprites are
# the same): (spell tile unit, creature tile unit, cells, creature sprite is flipped vertically). An 8x16 sprite is
# two 8x8 cells, the second 32 tile units after the first.
SPELL_SPRITES = [(220, 218, 2, 0), (222, 218, 2, 0), (448, 218, 2, 0), (450, 218, 2, 0), (452, 218, 2, 0),
                 (454, 218, 2, 0), (456, 216, 2, 1), (458, 222, 1, 0)]
def old_placeholder(rom):
    """see the docstring. Returns the number of cards that now show the card back."""
    pairs = [struct.unpack_from("<II", rom, TABLE + 8 * k) for k in range(NPAIRS)]
    own = pairs[PLACEHOLDER_OWNER - 1]
    ids = [k + 1 for k in range(NPAIRS) if pairs[k] == own and k + 1 != PLACEHOLDER_OWNER]
    r = lz77(bytes(rom), pairs[BACK][0] - 0x08000000)
    if len(ids) != NOART or max(ids) > 360 or not r or len(r[0]) != 16384 or pairs[BACK] in pairs[:BACK]:
        raise SystemExit("card faces: the placeholder picture / the card back are not where they are expected "
                         "(%d cards share card %d's picture)" % (len(ids), PLACEHOLDER_OWNER))
    # Spells are drawn with another sprite layout than creatures: the right edge and the top-left corner come from
    # other tiles of the picture (SPELL_SPRITES). The card back is laid out like a creature, so spells get a copy
    # of it with those tiles filled from the creature layout's tiles. (Tile 222 is the corner for a creature and a
    # piece of the edge for a spell, so everything is read from the unchanged card back.)
    back = r[0]; sp = bytearray(back)
    for dst, src, cells, vflip in SPELL_SPRITES:
        px = [back[(src + 32 * (y // 8)) * 32 + (y % 8) * 8:][:8] for y in range(8 * cells)]
        if vflip: px.reverse()
        for y, row in enumerate(px): sp[(dst + 32 * (y // 8)) * 32 + (y % 8) * 8:(dst + 32 * (y // 8)) * 32 + (y % 8) * 8 + 8] = row
    c = compress(bytes(sp)); p = find_free(rom, len(c)); rom[p:p + len(c)] = c
    spell = (0x08000000 + p, pairs[BACK][1])
    for i in ids: struct.pack_into("<II", rom, TABLE + 8 * (i - 1), *(spell if rom[0x213EA0 + 32 * i + 2] == 1 else pairs[BACK]))
    return len(ids)

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rom = bytearray(open(args[0], "rb").read()); outp = args[1] if len(args) > 1 else args[0]
    names, jpnames = load_names(); done = {}; n = moved = 0; wide = []
    users = {}
    for k in range(NPAIRS):
        a = struct.unpack_from("<I", rom, TABLE + 8 * k)[0] - 0x08000000; users[a] = users.get(a, 0) + 1
    preview = int(sys.argv[sys.argv.index("--preview") + 1]) if "--preview" in sys.argv else None
    for j in range(NPAIRS):
        if j + 1 >= len(names) or not names[j + 1]: continue
        img = struct.unpack_from("<I", rom, TABLE + 8 * j)[0] - 0x08000000
        if img in done or not (0x200000 < img < 0x1000000): continue      # 0x800000+: old-card pictures from oldart_gfx
        name = names[j + 1]
        if users[img] > 1:
            # a placeholder picture used by many cards: label it only with its own card (if that card is known)
            owner = [k for k in range(NPAIRS) if struct.unpack_from("<I", rom, TABLE + 8 * k)[0] - 0x08000000 == img
                     and k + 1 < len(jpnames) and jpnames[k + 1] in OWNERS]
            if not owner: done[img] = True; continue
            name = names[owner[0] + 1]
        r = process(rom, j, FACE_SHORT.get(name, name))
        if not r: continue
        img, clen, data, w = r
        if w > BAR_X1 - BAR_X0: wide.append((names[j + 1], w))
        if preview is not None:
            open(os.path.join(B, "emu", "cf_%03d.bin" % j), "wb").write(data); preview -= 1
            if preview == 0: break
            continue
        cdata = compress(data)
        if len(cdata) <= clen: rom[img:img + len(cdata)] = cdata
        else:
            p = find_free(rom, len(cdata)); rom[p:p + len(cdata)] = cdata; moved += 1
            done[p] = True; users[p] = users.get(img, 1)     # a later pair with the same picture now reads the new pointer
            old = struct.pack("<I", 0x08000000 + img); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
            while i >= 0:
                if i % 4 == 0: rom[i:i + 4] = new
                i = rom.find(old, i + 4)
        done[img] = True; n += 1
    # translation-only ROM (build.py, DM3_BASE=1): the old cards are not in it, their shared picture stays as it is
    nback = old_placeholder(rom) if preview is None and os.environ.get("DM3_BASE") != "1" else 0
    print("card faces: %d names redrawn, %d moved; %d old cards without a picture show the card back" % (n, moved, nback))
    if STATS.get("no template"): print("WARNING card faces: %d pictures fit no name bar template (plain refill)" % STATS["no template"])
    for nm, w in wide: print("WARNING card face name %r is %d px" % (nm, w))
    if preview is None: open(outp, "wb").write(rom)

if __name__ == "__main__":
    main()
