"""oldart_gfx.py ROM [--addon OUT.json]
Card pictures for the old cards (sets 1-5, card ids 1-360). DM3 holds data for all of them, but only the 60 Extra
Pack cards have their own picture; the other 300 share one placeholder (in the original ROM the picture of card
481; cardface_gfx.py old_placeholder() makes it the card back; either way the cards that need a picture are those
whose picture pointer is used by more than one card). Duel Masters 2 (Kirifuda Shoubu Ver.) has
pictures for all of them in the same format and the same card numbering: picture/palette pairs at 0x6E6290 in
DM2, pair k = card k + 1, like DM3's table at 0x6AAA88 (the 60 Extra Pack pictures are byte-identical in both).

This is the LAST build step, so the shareable patch (made before it) contains no DM2 data. For each of the 300
cards: DM2's picture is decompressed, the English name is drawn (cardface_gfx.process), the picture is compressed
(panel_gfx.compress) and stored with DM2's 512-byte palette in a fixed area from OLDART_BASE, in card order
(picture, padded to 4, then palette, then the small duel picture); the DM3 tables point at them.

List thumbnails (the 24x16 pictures next to every row of the deck editor, deck select, shop ... lists): a third
picture per card, 384 bytes 8bpp (3x2 tiles, shared palette 0x21D4F0), LZ, pointer table 0x6AC048 + 4 * (id - 1).
The 300 old cards without a picture all point to card 361's thumbnail, and Duel Masters 2 has no such pictures.
They are composed here (thumb_templates(), "old cards - phase 2" in NOTES.md): the frame and the cost digit come
from DM3's own thumbnails of the same class (creature / spell), civilization and cost; the art is piece 0 of the
card's small duel picture (ART_MAP: DM3's own thumbnails are made the same way). They are stored after the
pictures, in card order, and need the DM2 ROM like the pictures: the main build keeps the placeholder.

--addon writes what the patcher page (make_patcher_html.py) needs to redo this from the user's own DM2 ROM: per card the decompressed
bytes that differ from DM2's picture (the English name; only bytes that differ, each with its offset), the thumbnail
templates (frames from DM3, art pixels blank), the art position maps, plus the checksums of the inputs and of the
result. It contains no DM2 data: no pixel of a DM2 picture, only values this tool computed that differ from DM2's.

Optional: the DM2 ROM is read from the project folder as 'Duel Masters 2 - Kirifuda Shoubu Ver. (Japan).gba'.
Without it the step does nothing."""
import sys, os, struct, collections, zlib, json, base64
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
from panel_gfx import compress
import cardface_gfx as cf

DM2 = os.path.join(B, "Duel Masters 2 - Kirifuda Shoubu Ver. (Japan).gba")
T3, T2 = 0x6AAA88, 0x6E6290       # (picture, palette) pointer pairs, pair k = card k + 1
N3, N2 = 696, 633                # DM3: the table ends where the thumbnail table 0x6AC048 starts
OLD = range(1, 361)
DM2_SIZE, DM2_CRC = 8388608, 0x4D6A5E1D     # Duel Masters 2 - Kirifuda Shoubu Ver. (Japan)
OLDART_BASE, OLDART_END = 0xC00000, 0x1000000
# small pictures (hand / zones in the duel): DM3 has one LZ-compressed 960-byte picture per card id (u32 pointer at
# M3 + 4 * id); DM2 has the same pictures uncompressed (u32 pointer at M2 + 4 * (id - 1)). The 60 Extra Pack ones are
# byte-identical; the other 300 old cards share DM3's placeholder.
M3, M2, MINI = 0x256E24, 0x1D9478, 960
DB = 0x213EA0                      # card DB, 32 bytes per id: +0 civilization, +2 type (1 = spell), +3 cost, +5 rarity (5 = promo)

# list thumbnails (see the docstring)
TH3, TH_SIZE = 0x6AC048, 384
def th_off(x, y): return ((y // 8) * 3 + x // 8) * 64 + (y % 8) * 8 + x % 8      # pixel -> byte of the 3x2-tile picture
def art_map(spell):
    """[(thumbnail offset, offset in the small duel picture)]: the art window of a thumbnail. Creatures: x 8-22 of
    rows 3-6 and x 3-22 of rows 7-14; spells: a rounded window inside that. The source is piece 0 of the small
    picture (5 tiles: tiles 0-1 lie over x 8-23 / y -1..6, tiles 2-4 over x 0-23 / y 7-14)."""
    m = []
    for y in range(3, 15):
        for x in range(3, 23):
            if y < 7:
                if x < 8: continue
                src = ((x - 8) // 8) * 64 + (y + 1) * 8 + x % 8
            else: src = (2 + x // 8) * 64 + (y - 7) * 8 + x % 8
            if spell and (x > {3: 16, 4: 18, 5: 19, 6: 19}.get(y, 20) or (x, y) == (3, 7)): continue
            m.append((th_off(x, y), src))
    return m
ART_MAP = [art_map(0), art_map(1)]         # index: 0 creature (also evolution), 1 spell
# units digit of a two-digit cost (10-12: no card of DM3 has them; 13 exists): 3x5 pixels, F = white, i = inside colour
UNITS = {0: ["FFF", "FiF", "FiF", "FiF", "FFF"], 1: ["iFi", "FFi", "iFi", "iFi", "iFi"], 2: ["FFF", "iiF", "FFF", "Fii", "FFF"]}

_THUMBS = {}                               # thumbnails already unpacked (of one ROM)
def thumb(rom, a):
    if _THUMBS.get("rom") is not rom: _THUMBS.clear(); _THUMBS["rom"] = rom
    if a not in _THUMBS: _THUMBS[a] = lz77(rom, a)[0]
    return _THUMBS[a]

def thumb_templates(rom, need):
    """{(class, civilization, cost): 384-byte thumbnail without art} for the card ids in `need`, built from the
    thumbnails the ROM has (everything here is DM3 data):
      frame  per (class, civilization): the most common value of each pixel
      cost   the top-left tile (x, y < 8) per (class, civilization, cost): most common value of each pixel
             - no card of that class with the cost: the digit of the other class (same civilization and cost)
               set into our frame
             - cost 10-12: the "1" and box of the civilization's cost-13 spell with another units digit
    Promo cards are left out as models (their cost digits are gold)."""
    ptr = lambda i: struct.unpack_from("<I", rom, TH3 + 4 * (i - 1))[0]
    e = lambda i: rom[DB + 32 * i:DB + 32 * i + 32]
    cls = lambda i: 1 if e(i)[2] == 1 else 0
    models = collections.defaultdict(list); needset = set(need); rom = bytes(rom)
    for i in range(1, 696):
        if i in needset or e(i)[5] == 5: continue
        t = thumb(rom, ptr(i) - 0x08000000)
        if len(t) != TH_SIZE: raise SystemExit("old card art: thumbnail of card %d is not %d bytes" % (i, TH_SIZE))
        models[cls(i), e(i)[0]].append(t); models[cls(i), e(i)[0], e(i)[3]].append(t)
    def common(values, prefer=None):
        c = collections.Counter(values)
        return min(c, key=lambda v: (-c[v], v != prefer, v))
    mode = lambda ts, p, prefer=None: common([t[p] for t in ts], prefer)
    civs = {e(i)[0] for i in need}
    frame = {k: bytes(common(v) for v in zip(*ts)) for k, ts in models.items() if len(k) == 2 and k[1] in civs}
    tile0 = [th_off(x, y) for y in range(8) for x in range(8)]
    out = {}; how = collections.Counter()
    for i in need:
        g, civ, cost = key = (cls(i), e(i)[0], e(i)[3])
        if key in out: continue
        art = {d for d, _ in ART_MAP[g]}; fc = frame[g, civ]; t = bytearray(fc)
        def transplant(src, fo, x0):
            """cost box of another class: the digit (x0..5, y 1-5) as it is; its outline ring (x0-1..6, y 0-6) too,
            except where that class shows its usual frame (-> our usual frame; its frame colour -> ours)"""
            bg = {fo[0]: fc[0]}
            for y in range(7):
                for x in range(x0 - 1, 7):
                    p = th_off(x, y); v = src[p]
                    t[p] = v if x0 <= x <= 5 and 1 <= y <= 5 else fc[p] if v == fo[p] else bg.get(v, v)
        if models.get(key):
            for p in tile0:
                if p not in art: t[p] = mode(models[key], p, fc[p])
            how["same class"] += 1
        elif cost >= 10:
            m13 = models.get((1, civ, 13), [])
            if len(m13) != 1 or cost > 12: raise SystemExit("old card art: no model for a thumbnail with cost %d (card %d)" % (cost, i))
            transplant(m13[0], frame[1, civ], 1)
            for y, row in enumerate(UNITS[cost - 10]):
                for x, c in enumerate(row): t[th_off(3 + x, 1 + y)] = 0x11 if c == "F" else m13[0][th_off(3, 2)]
            how["two digits"] += 1
        else:
            o = models.get((1 - g, civ, cost))
            if not o: raise SystemExit("old card art: no model for the cost digit of card %d" % i)
            transplant(bytes(mode(o, p, frame[1 - g, civ][p]) for p in range(TH_SIZE)), frame[1 - g, civ], 2)
            how["digit of the other class"] += 1
        for p in art: t[p] = 0
        out[key] = bytes(t)
    return out, how

def main_thumbs(rom):
    """Main build (no Duel Masters 2 data): the 300 old cards without a picture share card 361's thumbnail in the
    original ROM, a light frame with cost 6 next to every one of them. They get the thumbnail template of their
    own class, civilization and cost instead (frame and cost digit from DM3, the art window empty); main() later
    replaces them by thumbnails with art."""
    from panel_gfx import find_free
    place = struct.unpack_from("<I", rom, TH3 + 4 * 360)[0]         # card 361's picture = the placeholder
    need = [i for i in OLD if struct.unpack_from("<I", rom, TH3 + 4 * (i - 1))[0] == place]
    if len(need) != 300: raise SystemExit("old card art: %d old cards share card 361's thumbnail, expected 300" % len(need))
    tpl, _ = thumb_templates(rom, need); at = {}
    for key in sorted(tpl):
        c = compress(tpl[key]); at[key] = find_free(rom, len(c)); rom[at[key]:at[key] + len(c)] = c
    for i in need:
        e = rom[DB + 32 * i:DB + 32 * i + 32]
        struct.pack_into("<I", rom, TH3 + 4 * (i - 1), 0x08000000 + at[1 if e[2] == 1 else 0, e[0], e[3]])
    print("old card art: %d old cards without a picture show an empty thumbnail of their own frame and cost (%d templates)" % (len(need), len(tpl)))

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rom = bytearray(open(args[0], "rb").read())
    if "--frames" in sys.argv:
        main_thumbs(rom); open(args[0], "wb").write(rom); return
    addon = sys.argv[sys.argv.index("--addon") + 1] if "--addon" in sys.argv else None
    if not os.path.exists(DM2):
        # --need-dm2 (build.py, after it chose the DM2 path): a ROM that vanished meanwhile is an error, not a skip
        if "--need-dm2" in sys.argv: raise SystemExit("old card art: the Duel Masters 2 ROM is gone")
        print("old card art: no Duel Masters 2 ROM in the project folder, skipped"); return
    d2 = open(DM2, "rb").read()
    if len(d2) != DM2_SIZE or zlib.crc32(d2) & 0xffffffff != DM2_CRC:
        raise SystemExit("old card art: %s is not the supported dump (%d bytes, CRC32 %08X): the patcher page would "
                         "then accept only this other file" % (os.path.basename(DM2), DM2_SIZE, DM2_CRC))
    main_crc = zlib.crc32(rom) & 0xffffffff
    p3 = [struct.unpack_from("<II", rom, T3 + 8 * k) for k in range(N3)]
    p2 = [struct.unpack_from("<II", d2, T2 + 8 * k) for k in range(N2)]
    c3 = collections.Counter(a for a, _ in p3); c2 = collections.Counter(a for a, _ in p2)
    def pic(r, a): return lz77(r, a - 0x08000000)[0]
    own = [i for i in OLD if c3[p3[i - 1][0]] == 1]
    jp = open(os.path.join(B, "Duel Masters 3.gba"), "rb").read()      # this step runs after the card names are drawn
    bad = [i for i in own if pic(jp, struct.unpack_from("<I", jp, T3 + 8 * (i - 1))[0]) != pic(d2, p2[i - 1][0])]
    if bad: raise SystemExit("old card art: DM2 pictures do not line up with DM3 (cards %s)" % bad[:5])
    if rom[OLDART_BASE:OLDART_END] != b"\xff" * (OLDART_END - OLDART_BASE):
        raise SystemExit("old card art: area 0x%X-0x%X is not free" % (OLDART_BASE, OLDART_END))
    names, _ = cf.load_names()
    cards = []; OPS = {}
    for i in OLD:
        if c3[p3[i - 1][0]] == 1 or c2[p2[i - 1][0]] != 1: continue     # has art already / DM2 has none either
        raw = pic(d2, p2[i - 1][0])
        if len(raw) != 16384: continue
        pal = bytes(d2[p2[i - 1][1] - 0x08000000:p2[i - 1][1] - 0x08000000 + 512])
        # draw the English name: process() reads the picture and palette through the table, so place DM2's
        # picture temporarily at the start of the area (it is overwritten by the final layout below)
        blob = compress(raw)
        rom[OLDART_BASE:OLDART_BASE + len(blob)] = blob
        rom[OLDART_BASE + 0x8000:OLDART_BASE + 0x8000 + 512] = pal
        struct.pack_into("<II", rom, T3 + 8 * (i - 1), 0x08000000 + OLDART_BASE, 0x08000000 + OLDART_BASE + 0x8000)
        name = names[i] if i < len(names) else ""
        r = cf.process(rom, i - 1, cf.FACE_SHORT.get(name, name)) if name else None
        data = r[2] if r else raw
        OPS[i] = dict(cf.LAST["ops"]) if r else {}
        cards.append((i, raw, data, pal))
    rom[OLDART_BASE:OLDART_END] = b"\xff" * (OLDART_END - OLDART_BASE)
    q = OLDART_BASE; out = []
    for i, raw, data, pal in cards:
        c = compress(data)
        if q + len(c) + 4 + 512 > OLDART_END: raise SystemExit("old card art: area full")
        rom[q:q + len(c)] = c
        qp = (q + len(c) + 3) & ~3; rom[qp:qp + 512] = pal
        struct.pack_into("<II", rom, T3 + 8 * (i - 1), 0x08000000 + q, 0x08000000 + qp)
        q = qp + 512
        mp = struct.unpack_from("<I", d2, M2 + 4 * (i - 1))[0] - 0x08000000     # then the small picture
        mc = compress(d2[mp:mp + MINI])
        if q + len(mc) > OLDART_END: raise SystemExit("old card art: area full")
        rom[q:q + len(mc)] = mc
        struct.pack_into("<I", rom, M3 + 4 * i, 0x08000000 + q)
        q += len(mc)
        edits = [(k, data[k]) for k in range(16384) if data[k] != raw[k]]
        out.append((i, edits))
    # list thumbnails of the same cards, after the pictures
    need = [i for i, _, _, _ in cards]
    tpl, how = thumb_templates(rom, need)
    keys = sorted(tpl); tcards = bytearray(); q0 = q
    for i in need:
        e = rom[DB + 32 * i:DB + 32 * i + 32]; key = (1 if e[2] == 1 else 0, e[0], e[3])
        mp = struct.unpack_from("<I", d2, M2 + 4 * (i - 1))[0] - 0x08000000
        t = bytearray(tpl[key])
        for dst, src in ART_MAP[key[0]]: t[dst] = d2[mp + src]
        c = compress(bytes(t))
        if q + len(c) > OLDART_END: raise SystemExit("old card art: area full")
        rom[q:q + len(c)] = c
        struct.pack_into("<I", rom, TH3 + 4 * (i - 1), 0x08000000 + q)
        q += len(c)
        tcards += struct.pack("<HBB", i, keys.index(key), key[0])
    print("old card art: %d list thumbnails (%d frame templates: %s), 0x%X-0x%X"
          % (len(need), len(keys), ", ".join("%d %s" % (n, k) for k, n in sorted(how.items())), q0, q))
    full_crc = zlib.crc32(rom) & 0xffffffff
    if cf.STATS.get("no template"): print("WARNING old card art: %d pictures fit no name bar template (plain refill)" % cf.STATS["no template"])
    print("old card art: %d pictures (big and small) from Duel Masters 2 with English names, 0x%X-0x%X (%.1f MB)"
          % (len(cards), OLDART_BASE, q, (q - OLDART_BASE) / 1e6))
    if addon:
        # The edits name no byte value of a Duel Masters 2 picture; each changed pixel is a 16-bit code that the
        # patcher page resolves against the player's own ROM:
        #   0x0000-0x7FFF   the palette entry of this picture nearest to that 15-bit colour (cardface_gfx
        #                   nearest_index; the colours are the name bars rebuilt from Duel Masters 3's pictures)
        #   0x8000 | S      the byte at offset S of this card's Duel Masters 2 picture (S < 16384): the name's
        #                   ink (the picture's own text colour) and, for a picture without a bar template, the
        #                   bar colours of the plain refill
        # Binary: per card u16 id, u16 number of runs; per run u16 offset, u8 length (1-255), length x u16 code.
        # (Until Dec 5 the edits held the resulting palette indexes themselves: values read from DM2's pictures.)
        b = bytearray(); kinds = collections.Counter()
        for i, edits in out:
            raw, data, pal = next((r, d, p) for c, r, d, p in cards if c == i); ops = OPS[i]; where = {}
            def code(k, v):
                what = ops.get(k, ("raw",))
                if what[0] == "col":
                    if cf.nearest_index(pal, what[1]) != v: raise SystemExit("old card art: card %d, offset %d: bar colour does not resolve" % (i, k))
                    kinds["colour"] += 1; return what[1]
                if v not in where:
                    s = raw.find(bytes([v]))
                    if s < 0: raise SystemExit("old card art: card %d: value %d is not in its Duel Masters 2 picture" % (i, v))
                    where[v] = s
                kinds["ink" if what[0] == "ink" else "picture colour"] += 1; return 0x8000 | where[v]
            runs = []
            for k, _ in edits:
                if runs and k == runs[-1][1] + 1 and k - runs[-1][0] < 255: runs[-1][1] = k
                else: runs.append([k, k])
            b += struct.pack("<HH", i, len(runs))
            for a, e in runs:
                b += struct.pack("<HB", a, e - a + 1) + b"".join(struct.pack("<H", code(k, data[k])) for k in range(a, e + 1))
        print("old card art: edits as references: %s" % ", ".join("%d %s" % (n, k) for k, n in sorted(kinds.items())))
        json.dump({"main_crc": "%08X" % main_crc, "full_crc": "%08X" % full_crc,
                   "dm2_crc": "%08X" % (zlib.crc32(d2) & 0xffffffff), "dm2_size": len(d2),
                   "base": OLDART_BASE, "table": T3, "dm2_table": T2,
                   "mini_table": M3, "dm2_mini_table": M2, "mini_size": MINI, "cards": len(out),
                   "edits": base64.b64encode(bytes(b)).decode(),
                   # thumbnails: templates (384 bytes each, from DM3), per card u16 id, u8 template, u8 map; maps as
                   # flat lists (thumbnail offset, offset in the small picture)
                   "thumb_table": TH3, "thumb_size": TH_SIZE, "thumbs": len(need),
                   "thumb_templates": base64.b64encode(b"".join(tpl[k] for k in keys)).decode(),
                   "thumb_cards": base64.b64encode(bytes(tcards)).decode(),
                   "thumb_maps": [[v for pair in m for v in pair] for m in ART_MAP]}, open(addon, "w"))
        print("old card art: add-on data %s (%d bytes of edits)" % (addon, len(b)))
    open(args[0], "wb").write(rom)

if __name__ == "__main__":
    main()
