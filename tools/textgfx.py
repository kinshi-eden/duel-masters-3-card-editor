"""textgfx.py - replace Japanese text drawn in 4bpp LZ tile sheets with English in the same style.

A sheet is viewed as an image COLS tiles wide (32 by default, as in gfxinspect.py). Each edit names a
rectangle holding one Japanese word and the English text. The style is measured from the original pixels:
background (the most common color on the rectangle's border, or per row for gradient bars), outline (non-
background pixels touching the background) and ink (the most common inner color of each pixel row, so
gradients are kept). The English text is drawn from the 12x16 English font (or the 8 px bold / thin / tiny
fonts for small labels), scaled to the height of the old text and squeezed to its width if needed.
Blocks are recompressed in place or moved (all aligned pointers updated)."""
import sys, os, struct, json, collections, atexit
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress, find_free

EN_FONT = open(os.path.join(B, "build", "en_font.bin"), "rb").read()
EN_WID = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths.json"))).items()}

def en_mask(text, gap=1):
    """12x16 font, ink only (value 15), as rows of 0/1; proportional; cropped to the used rows"""
    w = sum(EN_WID.get(ord(c), 12) - 2 + gap for c in text) + 2
    m = [[0] * w for _ in range(16)]; x = 0
    for c in text:
        g = EN_FONT[ord(c) * 96:ord(c) * 96 + 96]
        for y in range(16):
            for xx in range(12):
                b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                if v == 15 and x + xx < w: m[y][x + xx] = 1
        x += EN_WID.get(ord(c), 12) - 2 + gap
    return crop(m)

def small_mask(text, font):
    from build_font_vwf8 import F as THIN
    from cardlist_gfx import G as TINY
    MICRO = {}
    if font == "micro":            # 3x5 capitals made from the 3x7 ones
        five = {'A': [".#.", "#.#", "###", "#.#", "#.#"], 'B': ["##.", "#.#", "##.", "#.#", "##."], 'C': [".##", "#..", "#..", "#..", ".##"],
                'D': ["##.", "#.#", "#.#", "#.#", "##."], 'E': ["###", "#..", "##.", "#..", "###"], 'F': ["###", "#..", "##.", "#..", "#.."],
                'G': [".##", "#..", "#.#", "#.#", ".##"], 'H': ["#.#", "#.#", "###", "#.#", "#.#"], 'I': ["###", ".#.", ".#.", ".#.", "###"],
                'J': ["..#", "..#", "..#", "#.#", ".#."], 'K': ["#.#", "##.", "#..", "##.", "#.#"], 'L': ["#..", "#..", "#..", "#..", "###"],
                'M': ["#.#", "###", "###", "#.#", "#.#"], 'N': ["##.", "#.#", "#.#", "#.#", "#.#"], 'O': [".#.", "#.#", "#.#", "#.#", ".#."],
                'P': ["##.", "#.#", "##.", "#..", "#.."], 'Q': [".#.", "#.#", "#.#", "##.", ".##"], 'R': ["##.", "#.#", "##.", "#.#", "#.#"],
                'S': [".##", "#..", ".#.", "..#", "##."], 'T': ["###", ".#.", ".#.", ".#.", ".#."], 'U': ["#.#", "#.#", "#.#", "#.#", "###"],
                'V': ["#.#", "#.#", "#.#", ".#.", ".#."], 'W': ["#.#", "#.#", "###", "###", "#.#"], 'X': ["#.#", "#.#", ".#.", "#.#", "#.#"],
                'Y': ["#.#", "#.#", ".#.", ".#.", ".#."], 'Z': ["###", "..#", ".#.", "#..", "###"], '-': ["...", "...", "###", "...", "..."],
                '.': ["...", "...", "...", "...", ".#."], "'": [".#.", ".#.", "...", "...", "..."], '!': [".#.", ".#.", ".#.", "...", ".#."],
                '?': ["##.", "..#", ".#.", "...", ".#."], '/': ["..#", "..#", ".#.", "#..", "#.."], ':': ["...", ".#.", "...", ".#.", "..."]}
        for i in range(10):
            five[str(i)] = [["###", "#.#", "#.#", "#.#", "###"], [".#.", "##.", ".#.", ".#.", "###"], ["##.", "..#", ".#.", "#..", "###"],
                            ["##.", "..#", ".#.", "..#", "##."], ["#.#", "#.#", "###", "..#", "..#"], ["###", "#..", "##.", "..#", "##."],
                            [".##", "#..", "###", "#.#", "###"], ["###", "..#", ".#.", ".#.", ".#."], ["###", "#.#", "###", "#.#", "###"],
                            ["###", "#.#", "###", "..#", "##."]][i]
        MICRO.update(five)
    if font in ("bold", "boldn") and not BOLD: load_bold()
    # boldn: the bold font with a 6-px T (crossbar trimmed by 1 px each side) for words 1-4 px too wide
    BOLDN = dict(BOLD, T=[r[1:-1] for r in BOLD["T"]]) if BOLD else {}
    fonts = {"thin": (THIN, 1, 3), "tiny": (TINY, 1, 3), "bold": (BOLD, 1, 3), "boldn": (BOLDN, 1, 3), "micro": (MICRO, 1, 2)}
    f, gap, sp = fonts[font]
    if font == "bold" and not BOLD: load_bold()
    x = 0; pts = []
    for c in text:
        if c == ' ': x += sp; continue
        g = f.get(c) or f.get(c.upper())
        if g is None: raise SystemExit("textgfx: no %r in %s font" % (c, font))
        for y, r in enumerate(g):
            for xx, cc in enumerate(r):
                if cc == '#': pts.append((x + xx, y))
        x += max(len(r) for r in g) + gap
    w = max(p[0] for p in pts) + 1; h = max(p[1] for p in pts) + 1
    m = [[0] * w for _ in range(h)]
    for px, py in pts: m[py][px] = 1
    return crop(m)

BOLD = {}
def load_bold():
    rom = open(os.path.join(B, "Duel Masters 3.gba"), "rb").read()
    f, _ = lz77(rom, 0x5FAA9C)
    for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        t = 0xAD + i
        rows = [[1 if ((f[t * 32 + y * 4 + x // 2] >> (4 * (x & 1))) & 15) == 15 else 0 for x in range(8)] for y in range(1, 8)]
        cols = [x for x in range(8) if any(r[x] for r in rows)]
        BOLD[ch] = ["".join("#" if r[x] else "." for x in range(cols[0], cols[-1] + 1)) for r in rows]
    for i, ch in enumerate("0123456789"):
        t = 0x01 + i
        rows = [[1 if ((f[t * 32 + y * 4 + x // 2] >> (4 * (x & 1))) & 15) == 15 else 0 for x in range(8)] for y in range(1, 8)]
        cols = [x for x in range(8) if any(r[x] for r in rows)]
        if cols: BOLD[ch] = ["".join("#" if r[x] else "." for x in range(cols[0], cols[-1] + 1)) for r in rows]
    BOLD["."] = ["..", "..", "..", "..", "..", "##", "##"]; BOLD["!"] = ["##"] * 4 + [".."] + ["##"] * 2
    BOLD[":"] = ["..", "##", "##", "..", "##", "##", ".."]; BOLD["-"] = ["...", "...", "...", "###", "...", "...", "..."]
    BOLD["?"] = [".###.", "##.##", "...##", "..##.", ".##..", ".....", ".##.."]; BOLD["'"] = ["##", "##", ".#", "..", "..", "..", ".."]
    BOLD["/"] = ["....#", "...##", "..##.", ".##..", "##...", "#....", "....."]

def crop(m):
    rows = [y for y, r in enumerate(m) if any(r)]
    if not rows: return [[0]]
    cols = [x for x in range(len(m[0])) if any(r[x] for r in m)]
    return [r[cols[0]:cols[-1] + 1] for r in m[rows[0]:rows[-1] + 1]]

def resample(m, w, h):
    """scale a 0/1 mask; when shrinking a pixel is set if any source pixel it covers is set (keeps thin
    strokes), with the covered range trimmed a little so strokes do not merge"""
    H, W = len(m), len(m[0])
    def rng(i, n, N):
        a = i * N / n; b = (i + 1) * N / n
        lo = int(a + 0.25); hi = max(lo + 1, int(b - 0.25 + 0.999))
        return range(min(lo, N - 1), min(hi, N))
    out = []
    for y in range(h):
        ys = rng(y, h, H) if h < H else [min(H - 1, y * H // h)]
        row = []
        for x in range(w):
            xs = rng(x, w, W) if w < W else [min(W - 1, x * W // w)]
            row.append(1 if any(m[yy][xx] for yy in ys for xx in xs) else 0)
        out.append(row)
    return out

class Sheet:
    def __init__(self, rom, addr, cols=32, bpp=4):
        self.addr = addr; self.cols = cols
        self.data, self.clen = lz77(bytes(rom), addr); self.data = bytearray(self.data)
        self.bpp = bpp
        self.tile_bytes = 8 * bpp
        self.nt = len(self.data) // self.tile_bytes
    def idx(self, x, y):
        t = (y // 8) * self.cols + x // 8
        if t >= self.nt: return None
        return t * self.tile_bytes + (y % 8) * self.bpp + (x % 8) // (8 // self.bpp)
    def get(self, x, y):
        i = self.idx(x, y)
        if i is None: return None
        if self.bpp == 8: return self.data[i]
        return (self.data[i] >> (4 * (x & 1))) & 15
    def put(self, x, y, v):
        i = self.idx(x, y)
        if i is None: return
        if self.bpp == 8:
            self.data[i] = v
        else:
            self.data[i] = (self.data[i] & (0x0F if x & 1 else 0xF0)) | (v << (4 * (x & 1)))

def mode(vals, default=0):
    c = collections.Counter(v for v in vals if v is not None)
    return c.most_common(1)[0][0] if c else default

def analyze(s, rect, bg=None):
    x0, y0, x1, y1 = rect
    border = [s.get(x, y0) for x in range(x0, x1)] + [s.get(x, y1 - 1) for x in range(x0, x1)] + \
             [s.get(x0, y) for y in range(y0, y1)] + [s.get(x1 - 1, y) for y in range(y0, y1)]
    if bg is None: bg = mode(border)
    fg = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if s.get(x, y) not in (bg, None)}
    if not fg: return dict(bg=bg, outline=None, ink={}, bbox=rect)
    def nb(x, y): return any((x + dx, y + dy) not in fg for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    outl = {p for p in fg if nb(*p)}
    inner = fg - outl
    ink = {}
    for y in range(y0, y1):
        row = [s.get(x, yy) for (x, yy) in inner if yy == y]
        if row: ink[y] = mode(row)
    xs = [p[0] for p in fg]; ys = [p[1] for p in fg]
    return dict(bg=bg, outline=mode([s.get(*p) for p in outl]) if inner else None, ink=ink,
                bbox=(min(xs), min(ys), max(xs) + 1, max(ys) + 1))

def depth_map(pts):
    """Chebyshev distance of every point of the set to the nearest point outside it (1 = edge)"""
    d = {}; cur = {p for p in pts if any((p[0] + dx, p[1] + dy) not in pts for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
    k = 1; left = set(pts)
    while cur:
        for p in cur: d[p] = k
        left -= cur; k += 1
        cur = {p for p in left if any((p[0] + dx, p[1] + dy) in d for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
    return d

def depth_style(s, rect, bg):
    x0, y0, x1, y1 = rect
    fg = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if s.get(x, y) not in (bg, None)}
    d = depth_map(fg); prof = collections.defaultdict(list)
    for p, k in d.items(): prof[k].append(s.get(*p))
    return [None] + [mode(prof[k]) for k in range(1, max(prof) + 1)]

def draw_depth(s, rect, text, layers, bg=0, align="center", xpad=0, shear=0.0, height=None, erase=True, gap=1,
               bold=False, font="en", pad=None, prof=None, valign=None):
    """text with concentric outline layers: colors by depth measured on the original (layers = how many
    depth levels lie outside the letter strokes); pad = (left, right) room kept for the outline instead of
    layers + xpad on both sides (for a word split over two sprite pieces); prof = explicit colours (outermost ring
    first, stroke last) instead of the ones measured on the original; valign="rect" centres in rect instead of on
    the original glyphs (words that must share a baseline across pieces)"""
    x0, y0, x1, y1 = rect
    prof = prof or depth_style(s, rect, bg)
    st = analyze(s, rect, bg); bb = st["bbox"]
    if erase:
        for y in range(y0, y1):
            for x in range(x0, x1): s.put(x, y, bg)
    if font == "banner":
        th = height or (bb[3] - bb[1] - 2 * layers)
        room0 = (x1 - x0) - (sum(pad) if pad else 2 * layers + 2 * xpad)
        while True:
            m = banner_mask(text, th, shear or 0.2)
            if len(m[0]) <= room0 or th <= 6: break
            th -= 1
        shear = 0
        if valign == "rect" and height and len(m) != height:     # same cap height for every piece of a split word
            m = resample(m, len(m[0]), height)
    elif font == "en":
        m = en_mask(text, gap)
        th = height or (bb[3] - bb[1] - 2 * layers)
        tw = max(1, round(len(m[0]) * th / len(m)))
        m = resample(m, tw, th)
    else:
        m = small_mask(text, font)
        if height and height != len(m): m = resample(m, len(m[0]), height)
    if bold: m = [[1 if r[x] or (x > 0 and r[x - 1]) else 0 for x in range(len(r))] + [r[-1]] for r in m]
    if shear:
        h = len(m); extra = int(round((h - 1) * shear))
        m = [[0] * int(round((h - 1 - y) * shear)) + r + [0] * (extra - int(round((h - 1 - y) * shear))) for y, r in enumerate(m)]
    room = (x1 - x0) - (sum(pad) if pad else 2 * layers + 2 * xpad)
    if len(m[0]) > room: m = resample(m, room, len(m))
    w, h = len(m[0]), len(m)
    tx = x0 + (pad[0] if pad else layers + xpad) + ((room - w) // 2 if align == "center" else 0 if align == "left" else room - w)
    ty = y0 + (y1 - y0 - h) // 2 if valign == "rect" else (bb[1] + bb[3]) // 2 - h // 2
    pts = {(tx + x, ty + y) for y in range(h) for x in range(w) if m[y][x]}
    # color by distance from the strokes: on the stroke the deepest color, then outwards the outer layers
    dist = {p: 0 for p in pts}; ring = set(pts)
    for k in range(1, layers + 1):
        ring = {(px + dx, py + dy) for (px, py) in ring for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - set(dist)
        for p in ring: dist[p] = k
    core = prof[min(layers + 1, len(prof) - 1)]
    for p, k in dist.items():
        if x0 <= p[0] < x1 and y0 <= p[1] < y1: s.put(p[0], p[1], core if k == 0 else prof[layers + 1 - k])
    return w

def draw(s, rect, text, font="en", bg=None, erase="fill", outline=True, align="center", ink=None, out=None,
         height=None, shear=0.0, valign="center", bold=False, xpad=0):
    """replace the text in rect. erase: 'fill' (background color), 'rows' (each row the color found at the
    rectangle's left/right edge), 'none'."""
    st = analyze(s, rect, bg)
    x0, y0, x1, y1 = rect
    bb = st["bbox"]
    olc = st["outline"] if out is None else out
    if outline is False: olc = None
    inks = st["ink"]
    def inkc(y):
        if ink is not None: return ink
        if not inks: return 15
        k = min(inks, key=lambda yy: abs(yy - y)); return inks[k]
    # erase
    if erase == "fill":
        for y in range(y0, y1):
            for x in range(x0, x1): s.put(x, y, st["bg"])
    elif erase == "rows":
        for y in range(y0, y1):
            a, b = s.get(x0, y), s.get(x1 - 1, y)
            for x in range(x0 + 1, x1 - 1): s.put(x, y, a if a == b else mode([a, b, s.get(x0 + 1, y), s.get(x1 - 2, y)]))
    o = 1 if olc is not None else 0
    # text mask
    if font == "en":
        m = en_mask(text)
        th = height or (bb[3] - bb[1] - 2 * o)
        th = max(7, th)
        tw = max(1, round(len(m[0]) * th / len(m)))
        m = resample(m, tw, th)
    else:
        m = small_mask(text, font)
    if bold: m = [[1 if r[x] or (x > 0 and r[x - 1]) else 0 for x in range(len(r))] + [r[-1]] for r in m]
    if shear:
        h = len(m); extra = int(round((h - 1) * shear))
        m = [[0] * int(round((h - 1 - y) * shear)) + r + [0] * (extra - int(round((h - 1 - y) * shear))) for y, r in enumerate(m)]
    room = (x1 - x0) - 2 * o - 2 * xpad
    if len(m[0]) > room: m = resample(m, room, len(m))
    w, h = len(m[0]), len(m)
    if align == "center": tx = x0 + o + xpad + (room - w) // 2
    elif align == "left": tx = x0 + o + xpad
    else: tx = x1 - o - xpad - w
    if valign == "center":
        cy = (bb[1] + bb[3]) // 2; ty = cy - h // 2
    elif valign == "top": ty = bb[1] + o
    else: ty = y1 - o - h
    ty = max(y0 + o, min(ty, y1 - o - h))
    pts = {(tx + x, ty + y) for y in range(h) for x in range(w) if m[y][x]}
    if olc is not None:
        for (px, py) in pts:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (px + dx, py + dy)
                    if q not in pts and x0 <= q[0] < x1 and y0 <= q[1] < y1: s.put(q[0], q[1], olc)
    for (px, py) in pts: s.put(px, py, inkc(py))
    return w

# MOVED: sheet address -> where store() moved it in this run. A later edit of the same sheet that still names the
# original address (imgtext.py apply(), after packs() has moved the shop sheet 0x606DF4) must read and write the
# moved copy, else its edit lands in a copy nothing points to (until Dec 6 the shop's BADGE label stayed Japanese in
# the ROM with the extras). current(addr) follows the moves.
MOVED = {}
def current(addr):
    while addr in MOVED: addr = MOVED[addr]
    return addr

def store(rom, s, label=""):
    c = compress(bytes(s.data))
    if len(c) <= s.clen: rom[s.addr:s.addr + len(c)] = c; return "%s in place" % label
    p = find_free(rom, len(c)); rom[p:p + len(c)] = c; n = 0; MOVED[s.addr] = p
    old = struct.pack("<I", 0x08000000 + s.addr); new = struct.pack("<I", 0x08000000 + p); i = rom.find(old)
    while i >= 0:
        if i % 4 == 0: rom[i:i + 4] = new; n += 1
        i = rom.find(old, i + 4)
    if n == 0: print("WARNING textgfx: block 0x%X moved but no pointer found" % s.addr)
    return "%s moved to 0x%X (%d pointers)" % (label, p, n)

def preview(s, out, scale=3, rows=None):
    from gfxinspect import GRAYPAL as PAL
    from montage import write_rgb
    H = (s.nt + s.cols - 1) // s.cols * 8
    r0, r1 = rows or (0, H)
    img = [[PAL[s.get(x, y) or 0] for x in range(s.cols * 8) for _ in range(scale)] for y in range(r0, r1) for _ in range(scale)]
    write_rgb(out, len(img[0]), len(img), img)

def preview_pal(s, out, pal_rgb, scale=3, rows=None, bgcol=(60, 20, 20)):
    """preview with real colors: pal_rgb = 16 (r,g,b); index 0 drawn as bgcol"""
    H = (s.nt + s.cols - 1) // s.cols * 8
    r0, r1 = rows or (0, H)
    from montage import write_rgb
    img = [[(bgcol if (s.get(x, y) or 0) == 0 else pal_rgb[s.get(x, y)]) for x in range(s.cols * 8) for _ in range(scale)]
           for y in range(r0, r1) for _ in range(scale)]
    write_rgb(out, len(img[0]), len(img), img)

def pal_from_dump(path, bank, obj=True):
    import struct as st
    from vramview import VOFF
    d = open(path, "rb").read(); P = d[VOFF + 0x18000:VOFF + 0x18400]
    base = (0x200 if obj else 0) + 32 * bank
    out = []
    for i in range(16):
        c = st.unpack_from("<H", P, base + 2 * i)[0]
        out.append(((c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8))
    return out

class FrameView:
    """a composed animation frame (list of OBJ pieces over a 2D sheet) viewed as one image; pixels map back
    to the sheet. Screen coordinates: piece x + 128, y + 80."""
    def __init__(self, sheet, ents):
        self.s = sheet; self.map = {}           # screen pixel -> sheet pixels of all pieces there (top first)
        for e in ents:
            tx, ty = e["tile"] % 32, e["tile"] // 32
            for yy in range(e["h"]):
                for xx in range(e["w"]):
                    sx = xx if not e["hf"] else e["w"] - 1 - xx; sy = yy if not e["vf"] else e["h"] - 1 - yy
                    self.map.setdefault((e["x"] + 128 + xx, e["y"] + 80 + yy), []).append((tx * 8 + sx, ty * 8 + sy))
    def get(self, x, y):
        for p in self.map.get((x, y), ()):
            v = self.s.get(*p)
            if v: return v
        return 0
    def put(self, x, y, v):
        ps = self.map.get((x, y), ())
        for k, p in enumerate(ps): self.s.put(p[0], p[1], v if k == 0 else 0)

def frame_entries(rom, framelist, f):
    from animview import entries
    fa = struct.unpack_from("<I", rom, framelist + 4 * f)[0] - 0x08000000
    return entries(rom, fa)

def draw_metal(v, rect, text, layers=2, bg=0, gap=2, height=None, shear=0.0, bold=False, xpad=0):
    """outline layers by distance (measured profile) and a per-row ink gradient for the strokes"""
    x0, y0, x1, y1 = rect
    prof = depth_style(v, rect, bg)
    fg = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if v.get(x, y) not in (bg, None)}
    d = depth_map(fg)
    rows = collections.defaultdict(list)
    for (x, y), k in d.items():
        if k > layers: rows[y].append(v.get(x, y))
    ink = {y: mode(c) for y, c in rows.items()}
    ys = [p[1] for p in fg]; bb = (0, min(ys), 0, max(ys) + 1)
    for y in range(y0, y1):
        for x in range(x0, x1): v.put(x, y, bg)
    m = en_mask(text, gap)
    th = height or (bb[3] - bb[1] - 2 * layers)
    m = resample(m, max(1, round(len(m[0]) * th / len(m))), th)
    if bold: m = [[1 if r[x] or (x > 0 and r[x - 1]) else 0 for x in range(len(r))] + [r[-1]] for r in m]
    if shear:
        h = len(m); extra = int(round((h - 1) * shear))
        m = [[0] * int(round((h - 1 - y) * shear)) + r + [0] * (extra - int(round((h - 1 - y) * shear))) for y, r in enumerate(m)]
    room = (x1 - x0) - (sum(pad) if pad else 2 * layers + 2 * xpad)
    if len(m[0]) > room: m = resample(m, room, len(m))
    w, h = len(m[0]), len(m)
    tx = x0 + layers + xpad + (room - w) // 2; ty = (bb[1] + bb[3]) // 2 - h // 2
    pts = {(tx + x, ty + y) for y in range(h) for x in range(w) if m[y][x]}
    dist = {p: 0 for p in pts}; ring = set(pts)
    for k in range(1, layers + 1):
        ring = {(px + dx, py + dy) for (px, py) in ring for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - set(dist)
        for p in ring: dist[p] = k
    def inkc(y):
        if not ink: return prof[-1]
        return ink[min(ink, key=lambda yy: abs(yy - y))]
    for p, k in dist.items():
        if x0 <= p[0] < x1 and y0 <= p[1] < y1: v.put(p[0], p[1], inkc(p[1]) if k == 0 else prof[layers + 1 - k])
    return w

ANIM_TABLE = (0xA3D60, 0xA3E8C)
def anim_frames(rom, sheet_addr):
    """frame list of a duel effect animation: in the table at 0xA3D60 each sheet is preceded by a triple
    (?, frame list, ?) whose last pointer lies just below the sheet; returns the frame addresses"""
    ptrs = [struct.unpack_from("<I", rom, a)[0] - 0x08000000 for a in range(*ANIM_TABLE, 4)]
    best = None
    for i in range(len(ptrs) - 2):
        c = ptrs[i + 2]
        if c <= sheet_addr and sheet_addr - c < 0x200 and (best is None or c > ptrs[best + 2]): best = i
    if best is None: return []
    fl, end = ptrs[best + 1], ptrs[best + 2]
    out = []
    for a in range(fl, end, 4):
        v = struct.unpack_from("<I", rom, a)[0]
        if not 0x08000000 <= v < 0x08800000: break
        out.append(v - 0x08000000)
    return out

def best_frame(rom, sheet, sheet_addr):
    from animview import entries
    fr = anim_frames(rom, sheet_addr)
    return max((entries(rom, fa) for fa in fr), key=lambda e: len(FrameView(sheet, e).map))

def erase_along(v, rect, text_vals, step=(2, -1), maxk=40, bgvals=None, both=False):
    """erase pixels whose value is in text_vals by copying the first background pixel found along step
    (follows diagonal stripes / gradients); bgvals limits what counts as background"""
    x0, y0, x1, y1 = rect
    if hasattr(v, "unshare"): v.unshare(rect)
    old = {}
    def val(q):
        if q not in old: old[q] = v.get(*q)
        return old[q]
    pts = [(x, y) for y in range(y0, y1) for x in range(x0, x1)]
    for p in pts: val(p)
    for (x, y) in pts:
        if old[(x, y)] not in text_vals: continue
        for k in range(1, maxk):
            hit = None
            for sgn in ((1, -1) if both else (1,)):
                q = (x + sgn * step[0] * k, y + sgn * step[1] * k)
                w = val(q)
                if w is not None and w not in text_vals and w != 0 and (bgvals is None or w in bgvals): hit = w; break
            if hit is not None: v.put(x, y, hit); break

def draw_rings(v, rect, text, rings, font="en", height=None, gap=1, bold=False, shear=0.0, align="center", ty=None):
    """text whose strokes get rings[0] and the k-th pixel ring around them rings[k]"""
    x0, y0, x1, y1 = rect; L = len(rings) - 1
    if font == "banner":
        th = height or (y1 - y0 - 2 * L)
        while True:
            m = banner_mask(text, th, shear or 0.2)
            if len(m[0]) <= x1 - x0 - 2 * L or th <= 6: break
            th -= 1
        shear = 0; bold = False
    elif font == "en":
        m = en_mask(text, gap); th = height or (y1 - y0 - 2 * L)
        m = resample(m, max(1, round(len(m[0]) * th / len(m))), th)
    else:
        m = small_mask(text, font)
        if height and height != len(m): m = resample(m, len(m[0]), height)
    if bold: m = [[1 if r[x] or (x > 0 and r[x - 1]) else 0 for x in range(len(r))] + [r[-1]] for r in m]
    if shear:
        h = len(m); extra = int(round((h - 1) * shear))
        m = [[0] * int(round((h - 1 - y) * shear)) + r + [0] * (extra - int(round((h - 1 - y) * shear))) for y, r in enumerate(m)]
    room = x1 - x0 - 2 * L
    if len(m[0]) > room: m = resample(m, room, len(m))
    w, h = len(m[0]), len(m)
    tx = x0 + L + ((room - w) // 2 if align == "center" else 0 if align == "left" else room - w)
    if ty is None: ty = y0 + (y1 - y0 - h) // 2
    pts = {(tx + x, ty + y) for y in range(h) for x in range(w) if m[y][x]}
    dist = {p: 0 for p in pts}; ring = set(pts)
    for k in range(1, L + 1):
        ring = {(px + dx, py + dy) for (px, py) in ring for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - set(dist)
        for p in ring: dist[p] = k
    for p, k in dist.items():
        if x0 <= p[0] < x1 and y0 <= p[1] < y1 and rings[k] is not None: v.put(p[0], p[1], rings[k])
    return w

class MapView:
    """a BG layer composed from a raw tilemap in the ROM (w x h entries) over a tile sheet loaded at VRAM
    tile 'off'; pixels map back to the sheet. Cells whose tile does not belong to the sheet are read-only.
    Tiles used at several places in the map are shared: writes go to all of them (see shared())."""
    def __init__(self, sheet, rom, mapaddr, w=30, h=20, off=0, maps=(), lazy=False, maxtile=1024):
        """lazy: unshare() does nothing; a shared tile is copied only when a write changes one of its pixels
        (for screens with few spare tile slots; maxtile = first VRAM tile the copies must stay below)"""
        self.s = sheet; self.rom = rom; self.mapaddr = mapaddr; self.w = w; self.h = h; self.off = off
        self.lazy = lazy; self.maxtile = maxtile
        self.ent = [struct.unpack_from("<H", rom, mapaddr + 2 * i)[0] for i in range(w * h)]
        self.uses = collections.Counter()
        for m, mw, mh in [(mapaddr, w, h)] + list(maps):
            for i in range(mw * mh): self.uses[struct.unpack_from("<H", rom, m + 2 * i)[0] & 0x3FF] += 1
    def loc(self, x, y):
        if not (0 <= x < 8 * self.w and 0 <= y < 8 * self.h): return None
        e = self.ent[(y // 8) * self.w + x // 8]; t = (e & 0x3FF) - self.off
        if not 0 <= t < self.s.nt: return None
        xx, yy = x % 8, y % 8
        if e & 0x400: xx = 7 - xx
        if e & 0x800: yy = 7 - yy
        return ((t % self.s.cols) * 8 + xx, (t // self.s.cols) * 8 + yy)
    def get(self, x, y):
        p = self.loc(x, y); return None if p is None else self.s.get(*p)
    def put(self, x, y, v):
        p = self.loc(x, y)
        if p is None: return
        if self.lazy and self.s.get(*p) != v:
            if self._unshare((x, y, x + 1, y + 1)): p = self.loc(x, y)
        self.s.put(p[0], p[1], v)
    def unshare(self, rect):
        if not self.lazy: return self._unshare(rect)
    def _unshare(self, rect):
        """give every cell in rect whose tile is also used elsewhere its own copy (appended to the sheet;
        the map entry in the ROM is updated)"""
        x0, y0, x1, y1 = rect; n = 0
        for cy in range(max(0, y0 // 8), min(self.h, (y1 + 7) // 8)):
            for cx in range(max(0, x0 // 8), min(self.w, (x1 + 7) // 8)):
                i = cy * self.w + cx; e = self.ent[i]; t = (e & 0x3FF) - self.off
                if not 0 <= t < self.s.nt or self.uses[e & 0x3FF] <= 1: continue
                new = self.s.nt
                if new + self.off >= self.maxtile: raise SystemExit("MapView 0x%X: out of tile slots" % self.mapaddr)
                start = t * self.s.tile_bytes
                self.s.data += self.s.data[start:start + self.s.tile_bytes]; self.s.nt += 1
                self.uses[e & 0x3FF] -= 1; ne = (e & 0xFC00) | (new + self.off); self.uses[ne & 0x3FF] = 1
                self.ent[i] = ne; struct.pack_into("<H", self.rom, self.mapaddr + 2 * i, ne); n += 1
        return n
    def shared(self, rect):
        x0, y0, x1, y1 = rect; out = set()
        for cy in range(y0 // 8, (y1 + 7) // 8):
            for cx in range(x0 // 8, (x1 + 7) // 8):
                t = self.ent[cy * self.w + cx] & 0x3FF
                if self.uses[t] > 1 and 0 <= t - self.off < self.s.nt: out.add(t)
        return out

def compose_map(v, scale=3, pal=None):
    from montage import write_rgb
    pal = pal or [(0, 0, 70)] + [(int(255 * i / 15),) * 3 for i in range(1, 16)]
    return [[(pal[v.get(x, y)] if v.get(x, y) is not None else (90, 0, 90)) for x in range(8 * v.w) for _ in range(scale)]
            for y in range(8 * v.h) for _ in range(scale)]

def label(v, rect, text, ink=15, inkset=(15, 7), font=None, align="center", height=None, shadow=None, gap=1,
          fonts=("bold", "thin", "tiny"), valign="center", erase=True, keep=(), bg=None, ring=None):
    """white (ink) text on a striped / gradient box: every row of rect is refilled with its most common
    non-ink color (keep: colors never overwritten, e.g. box borders), then the text is drawn in the largest
    font that fits (12x16 English font scaled to 'height' if the box is tall enough)."""
    x0, y0, x1, y1 = rect
    if hasattr(v, "unshare"): v.unshare(rect)
    if erase:
        for y in range(y0, y1):
            row = [v.get(x, y) for x in range(x0, x1)]
            bgc = bg if bg is not None else mode([c for c in row if c not in inkset and c is not None], None)
            if bgc is None: continue
            for x in range(x0, x1):
                if v.get(x, y) not in keep: v.put(x, y, bgc)
    W, H = x1 - x0, y1 - y0
    if not text: return None
    m = None
    order = [font] if font else ((["en"] if H >= 12 and "bold" in fonts else []) + list(fonts))
    for f in order:
        if f == "en":
            mm = en_mask(text, gap); th = height or min(H - 2, 12)
            mm = resample(mm, max(1, round(len(mm[0]) * th / len(mm))), th)
            if len(mm[0]) > W - 2:
                if font == "en" or f == order[-1]: mm = resample(mm, W - 2, th)
                else: continue
        else:
            try: mm = small_mask(text, f)
            except SystemExit: continue
            if height and f != "tiny" and height != len(mm): mm = resample(mm, len(mm[0]), height)
            if len(mm[0]) > W or len(mm) > H:
                if f == order[-1]: mm = resample(mm, min(len(mm[0]), W), min(len(mm), H))
                else: continue
        m = mm; break
    if m is None:                      # characters missing from the small fonts: squeezed 12x16 font
        mm = en_mask(text, gap); th = min(H, 8)
        m = resample(mm, min(W, max(1, round(len(mm[0]) * th / len(mm)))), th); f = "en"
    w, h = len(m[0]), len(m)
    tx = x0 + ((W - w + 1) // 2 if align == "center" else 0 if align == "left" else W - w)
    ty = y0 + ((H - h + 1) // 2 if valign == "center" else 0 if valign == "top" else H - h)
    for y in range(h):
        for x in range(w):
            if m[y][x]:
                if shadow is not None and not (y + 1 < h and x + 1 < w and m[y + 1][x + 1]): v.put(tx + x + 1, ty + y + 1, shadow)
    if ring is not None:
        pts = {(tx + x, ty + y) for y in range(h) for x in range(w) if m[y][x]}
        for (px, py) in pts:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (px + dx, py + dy)
                    if q not in pts and x0 <= q[0] < x1 and y0 <= q[1] < y1: v.put(q[0], q[1], ring)
    for y in range(h):
        for x in range(w):
            if m[y][x]: v.put(tx + x, ty + y, ink)
    return f

class Strip:
    """consecutive tiles start..start+n-1 of a sheet seen as one n*8 x 8 image (labels that wrap rows)"""
    def __init__(self, sheet, start, n):
        self.s = sheet; self.start = start; self.n = n
    def loc(self, x, y):
        if not (0 <= x < 8 * self.n and 0 <= y < 8): return None
        t = self.start + x // 8
        return ((t % self.s.cols) * 8 + x % 8, (t // self.s.cols) * 8 + y)
    def get(self, x, y):
        p = self.loc(x, y); return None if p is None else self.s.get(*p)
    def put(self, x, y, v):
        p = self.loc(x, y)
        if p is not None: self.s.put(p[0], p[1], v)

class JoinView:
    """several sheet rectangles (same height) seen side by side as one image"""
    def __init__(self, sheet, rects):
        self.s = sheet; self.parts = []; x = 0
        for (x0, y0, x1, y1) in rects:
            self.parts.append((x, x + x1 - x0, x0, y0)); x += x1 - x0
        self.w = x; self.h = rects[0][3] - rects[0][1]
    def loc(self, x, y):
        for a, b, x0, y0 in self.parts:
            if a <= x < b and 0 <= y < self.h: return (x0 + x - a, y0 + y)
        return None
    def get(self, x, y):
        p = self.loc(x, y); return None if p is None else self.s.get(*p)
    def put(self, x, y, v):
        p = self.loc(x, y)
        if p is not None: self.s.put(p[0], p[1], v)

class TileGrid:
    """tiles of a sheet seen as one image: rows of tile numbers (None = no tile of ours there: reads give None,
    writes are dropped). For words whose map rows take their tiles from different places of the sheet."""
    def __init__(self, sheet, rows):
        self.s = sheet; self.rows = rows; self.w = 8 * len(rows[0]); self.h = 8 * len(rows)
    def loc(self, x, y):
        if not (0 <= x < self.w and 0 <= y < self.h): return None
        t = self.rows[y // 8][x // 8]
        return None if t is None else ((t % self.s.cols) * 8 + x % 8, (t // self.s.cols) * 8 + y % 8)
    def get(self, x, y):
        p = self.loc(x, y); return None if p is None else self.s.get(*p)
    def put(self, x, y, v):
        p = self.loc(x, y)
        if p is not None: self.s.put(p[0], p[1], v)

# ---- banner letters: a bold typeface rendered at size, shaded like the original glyphs ----
BANNER_FONT = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "ariblk.ttf")

# Rendered masks are an INPUT of the build: tools/banner_masks.json. The build steps run under "python -I" (no
# site packages, so no Pillow) and on any machine (no Arial Black needed), and they take every mask from that
# file. A mask that is not in it yet (new text / new size) is taken from the old cache build/banner_masks.json
# if it is there (the file's place until Dec 5: a clean build folder could not build), else rendered with Pillow;
# either way it is added to tools/banner_masks.json. Without Pillow the build stops and says what to do.
_BCACHE_PATH = os.path.join(T, "banner_masks.json")
_BCACHE_OLD = os.path.join(B, "build", "banner_masks.json")
_BCACHE = _BOLD = None
_BNEW = []
def banner_mask(text, height, shear=0.22, spacing=0, font=BANNER_FONT, xscale=1.0):
    """cached wrapper of _banner_mask (see above)"""
    global _BCACHE, _BOLD
    if _BCACHE is None:
        _BCACHE = json.load(open(_BCACHE_PATH)) if os.path.exists(_BCACHE_PATH) else {}
    key = "%s|%d|%.3f|%d|%s" % (text, height, shear, spacing, os.path.basename(font))
    if xscale != 1.0: key += "|x%.2f" % xscale
    if key in _BCACHE: return [[int(c) for c in r] for r in _BCACHE[key]]
    if _BOLD is None:
        _BOLD = json.load(open(_BCACHE_OLD)) if os.path.exists(_BCACHE_OLD) else {}
    if key in _BOLD: rows = _BOLD[key]
    else:
        try: rows = ["".join(str(c) for c in r) for r in _banner_mask(text, height, shear, spacing, font, xscale)]
        except ImportError:
            raise SystemExit("banner letters: the mask '%s' is not in tools/banner_masks.json and Pillow is not available "
                             "here (the build runs python -I). Render it once with Pillow and the font %s installed "
                             "(after build_font.py has run, without -I):  python tools/textgfx.py --mask \"%s\" %d %r %d %s %r"
                             % (key, os.path.basename(font), text, height, shear, spacing, os.path.basename(font), xscale))
    if not _BNEW: atexit.register(_banner_save)
    _BCACHE[key] = rows; _BNEW.append(key)
    return [[int(c) for c in r] for r in rows]

def _banner_save():
    """write tools/banner_masks.json once, when the step ends (sorted, one mask per line: a stable file)"""
    with open(_BCACHE_PATH, "w", newline="\n") as f:
        f.write("{\n" + ",\n".join("%s:%s" % (json.dumps(k), json.dumps(_BCACHE[k], separators=(",", ":"))) for k in sorted(_BCACHE)) + "\n}\n")
    print("banner letters: %d mask(s) added to tools/banner_masks.json" % len(_BNEW))

def _banner_mask(text, height, shear=0.22, spacing=0, font=BANNER_FONT, xscale=1.0):
    """0/1 mask of text whose capitals are 'height' px tall (rendered 4x larger, then reduced)"""
    from PIL import Image, ImageDraw, ImageFont
    S = 4
    f = ImageFont.truetype(font, size=10)
    cap = f.getbbox("H")[3] - f.getbbox("H")[1]
    size = max(4, int(round(10 * height * S / cap)))
    f = ImageFont.truetype(font, size=size)
    x = 0; boxes = []
    for ch in text:
        b = f.getbbox(ch); w = f.getlength(ch)
        boxes.append((ch, x)); x += w + spacing * S
    W = int(x + size); H = int(size * 1.6)
    im = Image.new("L", (W, H), 0); dr = ImageDraw.Draw(im)
    for ch, xx in boxes: dr.text((xx + size * 0.2, size * 0.1), ch, font=f, fill=255)
    if shear:
        im = im.transform((W + int(H * shear), H), Image.AFFINE, (1, shear, -H * shear, 0, 1, 0), Image.BILINEAR)
    bb = im.getbbox(); im = im.crop(bb)
    w2, h2 = max(1, round(im.width * xscale / S)), max(1, round(im.height / S))
    im = im.resize((w2, h2), Image.BOX)
    return [[1 if im.getpixel((x, y)) >= 110 else 0 for x in range(w2)] for y in range(h2)]

def style_model(v, rect, bg=0, NY=10):
    """outline colour (glyph edge) and the fill colour by relative height, from the original glyphs"""
    x0, y0, x1, y1 = rect
    fg = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if v.get(x, y) not in (bg, None)}
    d = depth_map(fg)
    ys = [p[1] for p in fg]; top, bot = min(ys), max(ys)
    edge = [v.get(*p) for p, k in d.items() if k == 1]
    fill = collections.defaultdict(list); inner = collections.defaultdict(list)
    for (x, y), k in d.items():
        ny = min(NY - 1, int(NY * (y - top) / max(1, bot - top + 1)))
        if k >= 3: fill[ny].append(v.get(x, y))
        if k == 2: inner[ny].append(v.get(x, y))
    if len(fill) < NY // 2: fill = inner              # thin glyphs: use the first inner ring
    return dict(edge=mode(edge), fill={k: mode(x) for k, x in fill.items()}, top=top, bot=bot, NY=NY)

def usable_span(v, rect, top, bot):
    """longest run of columns in rect whose pixels from top to bot all exist in the view"""
    x0, y0, x1, y1 = rect; best = (x0, x0); a = None
    for x in range(x0, x1 + 1):
        cov = sum(1 for y in range(top, bot + 1) if v.get(x, y) is not None and (not hasattr(v, "map") or (x, y) in v.map))
        ok = x < x1 and cov >= 0.8 * (bot - top + 1)
        if ok and a is None: a = x
        if not ok and a is not None:
            if x - a > best[1] - best[0]: best = (a, x)
            a = None
    return best

def draw_banner(v, rect, text, height=None, shear=0.22, spacing=0, bg=0, NY=10, model=None, erase=True, minh=8,
                font=None, pad=1, span=None):
    """replace the glyphs in rect with text in the original banner style: dark outline, vertical colour
    gradient inside (both measured from the original glyphs); the text shrinks instead of being squeezed"""
    x0, y0, x1, y1 = rect
    st = model or style_model(v, rect, bg, NY)
    top, bot = st["top"], st["bot"]
    sx0, sx1 = span or usable_span(v, rect, top, bot)
    h = height or (bot - top + 1 - 2); xs = 1.0
    while True:                        # smaller down to minh, then condensed (never wider than the span)
        m = banner_mask(text, h, shear, spacing, font or BANNER_FONT, xs)
        if len(m[0]) <= sx1 - sx0 - 2 * pad: break
        if h > minh: h -= 1
        elif xs > 0.6: xs = round(xs - 0.05, 2)
        else: break
    if erase:
        for y in range(y0, y1):
            for x in range(x0, x1): v.put(x, y, bg)
    w, hh = len(m[0]), len(m)
    tx = sx0 + (sx1 - sx0 - w) // 2; ty = (top + bot + 1) // 2 - hh // 2
    pts = {(tx + x, ty + y) for y in range(hh) for x in range(w) if m[y][x]}
    ring = {(px + dx, py + dy) for (px, py) in pts for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - pts
    fills = st["fill"]; keys = sorted(fills)
    for (px, py) in ring:
        if x0 <= px < x1 and y0 <= py < y1: v.put(px, py, st["edge"])
    for (px, py) in pts:
        ny = min(NY - 1, max(0, int(NY * (py - ty) / max(1, hh))))
        k = ny if ny in fills else min(keys, key=lambda q: abs(q - ny))
        v.put(px, py, fills[k])
    return h

def draw_chrome(v, rect, text, out, inn, fill, shadow=None, shear=0.3, tol=0.04, spacing=0, ring_core=True, align="center", span=None, rows=None, xscales=(1.0, 0.9, 0.8, 0.72, 0.65, 0.6),
                maxh=40, minh=10, erase=True, valign="center", font=None):
    """big banner letters in the layered style of the duel effect banners: Arial Black (sheared, condensed
    to fit), rings outside the glyph (out: outermost first), rings inside it (inn: edge first), a smooth
    vertical gradient (fill: colour stops top to bottom, equal bands) and an optional drop shadow one pixel
    down-right of the outline. The text is sized as large as the drawable area allows: every pixel it needs
    must be on a sprite piece (FrameView) inside rect / span / rows; of the outline and shadow pixels a
    fraction tol may fall on gaps between pieces. shear is the final slant (applied before condensing)."""
    x0, y0, x1, y1 = rect
    sx0, sx1 = span or (x0, x1); ry0, ry1 = rows or (y0, y1)
    allowed = {(x, y) for y in range(ry0, ry1) for x in range(sx0, sx1)
               if v.get(x, y) is not None and (not hasattr(v, "map") or (x, y) in v.map)}
    R = len(out); sh = 1 if shadow is not None else 0
    def layout(m):
        g = {(x + R, y + R) for y, r in enumerate(m) for x, c in enumerate(r) if c}
        rings = []; cur = set(g)
        for _ in range(R):
            nxt = {(x + dx, y + dy) for (x, y) in cur for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
            rings.append(nxt - cur); cur = nxt
        shp = ({(x + 1, y + 1) for (x, y) in cur} - cur) if sh else set()
        return g, rings[::-1], shp, cur | shp
    def rowmasks(pts):
        rm = collections.defaultdict(int)
        for (x, y) in pts: rm[y] |= 1 << x
        return rm
    arows = rowmasks(allowed)
    best = None
    for h in range(maxh, minh - 1, -1):
        for xs in xscales:
            m = banner_mask(text, h, round(shear / xs, 3), spacing, font or BANNER_FONT, xs)
            W, H = len(m[0]) + 2 * R + sh, len(m) + 2 * R + sh
            if W > sx1 - sx0 or H > ry1 - ry0: continue
            g, rings, shp, allp = layout(m)
            core = set(g)
            if ring_core: core |= rings[-1]                    # the ring touching the glyph must be drawn too
            need = rowmasks(core); loose = rowmasks(allp - core)
            nl = len(allp - core) * tol
            fits = []
            for oy in range(ry0, ry1 - H + 1):
                for ox in range(sx0, sx1 - W + 1):
                    if all((bits << ox) & ~arows.get(y + oy, 0) == 0 for y, bits in need.items()):
                        miss = sum(bin((bits << ox) & ~arows.get(y + oy, 0)).count("1") for y, bits in loose.items())
                        if miss <= nl: fits.append((ox, oy))
            if fits:
                cx = sum(f[0] for f in fits) / len(fits); cy = sum(f[1] for f in fits) / len(fits)
                if align == "left": cx = min(f[0] for f in fits)
                ox, oy = min(fits, key=lambda f: (f[0] - cx) ** 2 + (f[1] - cy) ** 2)
                best = (h, xs, g, rings, shp, ox, oy); break
        if best: break
    if not best: raise SystemExit("draw_chrome: %r does not fit in %r" % (text, rect))
    h, xs, g, rings, shp, ox, oy = best
    if erase:
        for y in range(y0, y1):
            for x in range(x0, x1): v.put(x, y, 0)
    def put(p, c):
        q = (p[0] + ox, p[1] + oy)
        if q in allowed: v.put(q[0], q[1], c)
    for p in shp: put(p, shadow)
    for c, ring in zip(out, rings):
        for p in ring: put(p, c)
    d = depth_map(g); gy = [p[1] for p in g]; top, bot = min(gy), max(gy)
    for p, k in d.items():
        if k <= len(inn): c = inn[k - 1]
        else: c = fill[min(len(fill) - 1, int(len(fill) * (p[1] - top) / (bot - top + 1)))]
        put(p, c)
    return h, xs

def inpaint(v, rect, text_vals, maxr=8):
    """replace pixels whose value is in text_vals by the most common non-text colour of the nearest ring of
    neighbours around them (filled from the outside in), for text drawn over pictures"""
    x0, y0, x1, y1 = rect
    if hasattr(v, "unshare"): v.unshare(rect)
    todo = {(x, y) for y in range(y0, y1) for x in range(x0, x1) if v.get(x, y) in text_vals}
    while todo:
        done = {}
        for (x, y) in todo:
            for r in range(1, maxr + 1):
                vals = [v.get(x + dx, y + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                        if max(abs(dx), abs(dy)) == r and (x + dx, y + dy) not in todo]
                vals = [c for c in vals if c is not None and c not in text_vals]
                if vals: done[(x, y)] = (r, mode(vals)); break
        if not done: break
        rmin = min(r for r, c in done.values())
        for p, (r, c) in done.items():
            if r == rmin: v.put(p[0], p[1], c)
        todo -= {p for p, (r, c) in done.items() if r == rmin}

if __name__ == "__main__":
    # python textgfx.py --mask TEXT HEIGHT SHEAR SPACING FONTFILE XSCALE
    # renders one banner mask into tools/banner_masks.json (needs Pillow and the font; run without -I)
    if len(sys.argv) == 8 and sys.argv[1] == "--mask":
        t, h, sh, sp, f, xs = sys.argv[2:]
        m = banner_mask(t, int(h), float(sh), int(sp), os.path.join(os.path.dirname(BANNER_FONT), f), float(xs))
        print("\n".join("".join(".#"[c] for c in r) for r in m))
    else: print(__doc__)
