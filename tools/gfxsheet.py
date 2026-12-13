"""gfxsheet.py - render LZ blocks (4bpp, gray) into labelled contact sheets for review"""
import sys, os, json
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from lzscan import lz77
from montage import write_rgb
from cardlist_gfx import G
ROM = open(os.path.join(os.path.dirname(T), "Duel Masters 3.gba"), "rb").read()
SHADE = [(0, 0, 60)] + [(int(255 * (i / 15)),) * 3 for i in range(1, 16)]

def block_img(a, cols=32, maxrows=24, scale=2):
    d = lz77(ROM, a)[0]; nt = len(d) // 32; rows = min(maxrows, (nt + cols - 1) // cols)
    W, H = cols * 8, rows * 8
    img = [[(40, 0, 40)] * W for _ in range(H)]
    for t in range(min(nt, cols * rows)):
        for y in range(8):
            for x in range(8):
                img[(t // cols) * 8 + y][(t % cols) * 8 + x] = SHADE[(d[t * 32 + y * 4 + x // 2] >> (4 * (x & 1))) & 15]
    img = [[p for p in r for _ in range(scale)] for r in img for _ in range(scale)]
    return img

def text(s, scale=2):
    img = [[(255, 255, 0)] * (len(s) * 4 * scale) for _ in range(8 * scale)]
    img = [[(0, 0, 0)] * (len(s) * 4) for _ in range(8)]
    for k, ch in enumerate(s.upper()):
        g = G.get(ch) or {"0": ["###", "#.#", "#.#", "#.#", "#.#", "#.#", "###"], "1": [".#.", "##.", ".#.", ".#.", ".#.", ".#.", "###"],
             "2": ["###", "..#", "..#", "###", "#..", "#..", "###"], "3": ["###", "..#", "..#", "###", "..#", "..#", "###"],
             "4": ["#.#", "#.#", "#.#", "###", "..#", "..#", "..#"], "5": ["###", "#..", "#..", "###", "..#", "..#", "###"],
             "6": ["###", "#..", "#..", "###", "#.#", "#.#", "###"], "7": ["###", "..#", "..#", "..#", "..#", "..#", "..#"],
             "8": ["###", "#.#", "#.#", "###", "#.#", "#.#", "###"], "9": ["###", "#.#", "#.#", "###", "..#", "..#", "###"]}.get(ch, G[' '])
        for y, r in enumerate(g):
            for x, c in enumerate(r):
                if c == '#': img[y][k * 4 + x] = (255, 255, 0)
    return [[p for p in r for _ in range(scale)] for r in img for _ in range(scale)]

def sheet(addrs, out, width=1040):
    rows = []; line = []; lw = 0
    blocks = []
    for a in addrs:
        lab = text("%X" % a); im = block_img(a)
        blocks.append(lab + im)
    canvas = []; x = 0; rowblocks = []
    def flush():
        h = max(len(b) for b in rowblocks)
        for y in range(h):
            r = []
            for b in rowblocks:
                w = len(b[-1]); r += (b[y] + [(40, 0, 40)] * (w - len(b[y]))) if y < len(b) else [(90, 90, 90)] * w
                r += [(255, 0, 255)] * 6
            canvas.append(r + [(255, 0, 255)] * (width - len(r)))
        canvas.extend([[(255, 0, 255)] * width] * 6)
    for b in blocks:
        w = max(len(r) for r in b)
        b = [r + [(40, 0, 40)] * (w - len(r)) for r in b]
        if x + w + 6 > width and rowblocks: flush(); rowblocks = []; x = 0
        rowblocks.append(b); x += w + 6
    if rowblocks: flush()
    write_rgb(out, width, len(canvas), canvas)

if __name__ == "__main__":
    addrs = [int(a, 16) for a in sys.argv[2:]]
    sheet(addrs, sys.argv[1])
