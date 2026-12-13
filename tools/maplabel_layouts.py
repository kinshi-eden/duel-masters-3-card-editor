"""maplabel_layouts.py DUMP.bin [...] -> prints JSON layouts of the town-map location labels found in emu_run
'ram' dumps: label sprites (tiles using only transparent, one outline color and white) -> list of
(block, block tile, screen x, y relative to the label's top-left) using OBJ 2D mapping (32 tiles per row)."""
import sys, os, struct, json
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from lzscan import lz77
SIZES = {(0, 0): (1, 1), (0, 1): (2, 2), (0, 2): (4, 4), (0, 3): (8, 8), (1, 0): (2, 1), (1, 1): (4, 1),
         (1, 2): (4, 2), (1, 3): (8, 4), (2, 0): (1, 2), (2, 1): (1, 4), (2, 2): (2, 4), (2, 3): (4, 8)}
rom = open(os.path.join(B, "Duel Masters 3.gba"), "rb").read()
idx = json.load(open(os.path.join(B, "build", "lz_index.json")))
blocks = {a: lz77(rom, a)[0] for a in idx if 0x110000 <= a < 0x140000}
def colors(b):
    s = set()
    for x in b: s.add(x & 15); s.add(x >> 4)
    return s
out = []
for f in sys.argv[1:]:
    d = open(f, "rb").read(); V = d[0x48000:0x60000]; oam = d[0x48000 + 0x18000 + 0x400 + 0x60:][:0x400]
    cells = []
    for i in range(128):
        a0, a1, a2 = struct.unpack_from("<HHH", oam, i * 8)
        if a0 & 0x300 == 0x200 or (a0 | a1 | a2) == 0: continue
        w, h = SIZES[(a0 >> 14, a1 >> 14)]; x, y, t0 = a1 & 511, a0 & 255, a2 & 1023
        tiles = [(t0 + ty * 32 + tx, tx, ty) for ty in range(h) for tx in range(w)]
        cs = set()
        for t, _, _ in tiles: cs |= colors(V[0x10000 + t * 32:0x10000 + t * 32 + 32])
        if 15 in cs and len(cs - {0, 15}) == 1:
            for t, tx, ty in tiles: cells.append((t, x + tx * 8, y + ty * 8))
    if not cells: continue
    x0 = min(c[1] for c in cells); y0 = min(c[2] for c in cells)
    # block tile = VRAM tile - base: find block and base from the most distinctive tiles (majority vote)
    votes = {}
    for t, x, y in cells:
        b = V[0x10000 + t * 32:0x10000 + t * 32 + 32]
        if len(set(b)) < 4: continue
        for a, dd in blocks.items():
            j = dd.find(b)
            while j >= 0:
                if j % 32 == 0: k = (a, t - j // 32); votes[k] = votes.get(k, 0) + 1
                j = dd.find(b, j + 1)
    (blk, base), _ = max(votes.items(), key=lambda kv: kv[1])
    lay = [[t - base, x - x0, y - y0] for t, x, y in cells]
    out.append({"dump": os.path.basename(f), "block": blk, "cells": lay})
print(json.dumps(out))
