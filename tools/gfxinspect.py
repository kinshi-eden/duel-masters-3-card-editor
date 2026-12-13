"""gfxinspect.py ADDR OUT.png [COLS] [SCALE] [ROW0 ROW1] - render a 4bpp LZ block with a distinct color per
palette index, a tile grid and pixel coordinates every 16 px (for picking text rectangles)."""
import sys, os
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from lzscan import lz77
from montage import write_rgb
ROM = open(os.path.join(os.path.dirname(T), "Duel Masters 3.gba"), "rb").read()
PAL = [(0, 0, 0), (40, 40, 40), (90, 90, 90), (150, 150, 150), (220, 0, 0), (0, 180, 0), (0, 0, 230), (220, 220, 0),
       (220, 0, 220), (0, 200, 200), (255, 140, 0), (140, 70, 0), (120, 0, 200), (255, 180, 180), (180, 255, 180), (255, 255, 255)]
GRAYPAL = [(0, 0, 70)] + [(int(255 * i / 15),) * 3 for i in range(1, 16)]
DIG = {"0": ["###", "#.#", "#.#", "#.#", "###"], "1": [".#.", "##.", ".#.", ".#.", "###"], "2": ["###", "..#", "###", "#..", "###"],
       "3": ["###", "..#", "###", "..#", "###"], "4": ["#.#", "#.#", "###", "..#", "..#"], "5": ["###", "#..", "###", "..#", "###"],
       "6": ["###", "#..", "###", "#.#", "###"], "7": ["###", "..#", "..#", "..#", "..#"], "8": ["###", "#.#", "###", "#.#", "###"],
       "9": ["###", "#.#", "###", "..#", "###"]}

def pixels(a, cols=32):
    d = lz77(ROM, a)[0]; nt = len(d) // 32; rows = (nt + cols - 1) // cols
    img = [[0] * (cols * 8) for _ in range(rows * 8)]
    for t in range(nt):
        for y in range(8):
            for x in range(8):
                img[(t // cols) * 8 + y][(t % cols) * 8 + x] = (d[t * 32 + y * 4 + x // 2] >> (4 * (x & 1))) & 15
    return img

def main():
    a = int(sys.argv[1], 16); out = sys.argv[2]
    cols = int(sys.argv[3]) if len(sys.argv) > 3 else 32; s = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    img = pixels(a, cols)
    r0, r1 = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (0, len(img))
    img = img[r0:r1]
    W = len(img[0]); M = 14
    canvas = [[(255, 255, 255)] * (W * s + M) for _ in range(len(img) * s + M)]
    def num(n, x, y):
        for k, ch in enumerate(str(n)):
            for yy, r in enumerate(DIG[ch]):
                for xx, c in enumerate(r):
                    if c == '#' and 0 <= y + yy < len(canvas) and x + k * 4 + xx < len(canvas[0]): canvas[y + yy][x + k * 4 + xx] = (200, 0, 0)
    for y, row in enumerate(img):
        for x, v in enumerate(row):
            for yy in range(s):
                for xx in range(s):
                    c = GRAYPAL[v] if os.environ.get("GRAY") else PAL[v]
                    if (xx == 0 and x % 8 == 0) or (yy == 0 and y % 8 == 0): c = (255, 0, 255)
                    canvas[M + y * s + yy][M + x * s + xx] = c
    for x in range(0, W, 16): num(x, M + x * s, 1)
    for y in range(0, len(img), 16): num(y + r0, 0, M + y * s)
    write_rgb(out, len(canvas[0]), len(canvas), canvas)

if __name__ == "__main__":
    main()
