"""build_font.py ROM OUTDIR
Builds the English variable-width font for codes 0x20-0x7F in the game's 12x16 4bpp glyph format
(96 bytes per glyph, 6 bytes per row, low nibble = left pixel). Pixels: 0 = transparent, 8 = outline, F = ink.
Uppercase, digits and most punctuation reuse the game's own ink strokes (cropped); lowercase and a few
symbols are drawn below. Outputs en_font.bin (128 * 96 bytes), en_widths.bin (128 bytes, advance in px)
and en_widths.json, plus a preview PNG."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from png import write_png

FONT_A = 0x176AFC
SPACE_W = 4
GAP = 2          # advance = ink width + GAP (1 px outline each side)

# rows 3..14 of the 16-row cell ('#' = ink). Baseline is row 12, x-height starts at row 6.
B = "....."
LOWER = {
 'a': [B,B,B,".###.","....#",".####","#...#","#...#","#..##",".##.#",B,B],
 'b': ["#....","#....","#....","####.","#...#","#...#","#...#","#...#","#...#","####.",B,B],
 'c': [B,B,B,".###.","#...#","#....","#....","#....","#...#",".###.",B,B],
 'd': ["....#","....#","....#",".####","#...#","#...#","#...#","#...#","#...#",".####",B,B],
 'e': [B,B,B,".###.","#...#","#...#","#####","#....","#...#",".###.",B,B],
 'f': ["..##",".#..",".#..","####",".#..",".#..",".#..",".#..",".#..",".#..","....","...."],
 'g': [B,B,B,".####","#...#","#...#","#...#","#...#",".####","....#","#...#",".###."],
 'h': ["#....","#....","#....","####.","#...#","#...#","#...#","#...#","#...#","#...#",B,B],
 'i': [".","#",".","#","#","#","#","#","#","#",".","."],
 'j': ["...","..#","...","..#","..#","..#","..#","..#","..#","..#","..#","##."],
 'k': ["#...","#...","#...","#..#","#.#.","##..","##..","#.#.","#..#","#..#","....","...."],
 'l': ["#.","#.","#.","#.","#.","#.","#.","#.","#.",".#","..",".."],
 'm': [".......",".......",".......","###.##.","#..#..#","#..#..#","#..#..#","#..#..#","#..#..#","#..#..#",".......","......."],
 'n': [B,B,B,"####.","#...#","#...#","#...#","#...#","#...#","#...#",B,B],
 'o': [B,B,B,".###.","#...#","#...#","#...#","#...#","#...#",".###.",B,B],
 'p': [B,B,B,"####.","#...#","#...#","#...#","#...#","####.","#....","#....","#...."],
 'q': [B,B,B,".####","#...#","#...#","#...#","#...#",".####","....#","....#","....#"],
 'r': ["....","....","....","#.##","##..","#...","#...","#...","#...","#...","....","...."],
 's': [B,B,B,".####","#....","#....",".###.","....#","....#","####.",B,B],
 't': ["....",".#..",".#..","####",".#..",".#..",".#..",".#..",".#..","..##","....","...."],
 'u': [B,B,B,"#...#","#...#","#...#","#...#","#...#","#...#",".####",B,B],
 'v': [B,B,B,"#...#","#...#","#...#","#...#",".#.#.",".#.#.","..#..",B,B],
 'w': [".......",".......",".......","#..#..#","#..#..#","#..#..#","#..#..#","#..#..#","#.#.#.#",".#...#.",".......","......."],
 'x': [B,B,B,"#...#",".#.#.",".#.#.","..#..",".#.#.",".#.#.","#...#",B,B],
 'y': [B,B,B,"#...#","#...#","#...#","#...#","#...#",".####","....#","#...#",".###."],
 'z': [B,B,B,"#####","....#","...#.","..#..",".#...","#....","#####",B,B],
 ',': ["..","..","..","..","..","..","..","..","##","##",".#","#."],
 '.': ["..","..","..","..","..","..","..","..","##","##","..",".."],
 '-': ["....","....","....","....","....","....","####","....","....","....","....","...."],
 "'": ["#","#","#",".",".",".",".",".",".",".",".","."],
 '"': ["#.#","#.#","#.#","...","...","...","...","...","...","...","...","..."],
 ':': [".",".",".",".","#",".",".",".",".","#",".","."],
 ';': ["..","..","..","..",".#","..","..","..",".#",".#","#.",".."],
}
# codes taken from the game's font (ink pixels only)
FROM_GAME = [0x21, 0x25, 0x26, 0x28, 0x29, 0x2A, 0x2B, 0x2F] + list(range(0x30, 0x3A)) + [0x3D, 0x3F] + list(range(0x41, 0x5B))

def game_ink(rom, code):
    g = rom[FONT_A + code * 96:FONT_A + code * 96 + 96]
    return [[1 if ((g[y * 6 + x // 2] >> (4 if x & 1 else 0)) & 15) == 15 else 0 for x in range(12)] for y in range(16)]

def from_rows(rows):
    w = max(len(r) for r in rows)
    ink = [[0] * 12 for _ in range(16)]
    for i, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch == '#': ink[3 + i][x] = 1
    return ink, w

def crop(ink):
    cols = [x for x in range(12) if any(ink[y][x] for y in range(16))]
    if not cols: return ink, 0
    a, b = cols[0], cols[-1]
    return [[ink[y][x] if a <= x <= b else 0 for x in range(a, a + 12)] for y in range(16)], b - a + 1

def cell(ink, w):
    """ink starts at column 1; outline (8) around it; returns 16x12 nibble grid"""
    px = [[0] * 12 for _ in range(16)]
    for y in range(16):
        for x in range(w):
            if ink[y][x]: px[y][x + 1] = 15
    for y in range(16):
        for x in range(12):
            if px[y][x] == 15: continue
            if any(0 <= y + dy < 16 and 0 <= x + dx < 12 and px[y + dy][x + dx] == 15
                   for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                px[y][x] = 8
    return px

def main():
    rom = open(sys.argv[1], 'rb').read(); out = sys.argv[2]
    font = bytearray(128 * 96); widths = [0] * 128; grids = {}
    for code in range(0x20, 0x80):   # 0x7F = U-umlaut (Uberdragon cards)
        ch = chr(code)
        if code == 0x20:
            widths[code] = SPACE_W; continue
        if ch in LOWER:
            ink, w = from_rows(LOWER[ch])
            ink, w = crop(ink)
        elif code in FROM_GAME:
            ink, w = crop(game_ink(rom, code))
        elif code == 0x7F:                       # U-umlaut: the game's U plus two dots on row 1
            ink, w = crop(game_ink(rom, 0x55))
            cols = [x for x in range(w) if any(ink[y][x] for y in range(16))]
            ink[1][cols[1]] = 1; ink[1][cols[-2]] = 1
        else:
            continue
        assert w + GAP <= 12, (ch, w)
        px = cell(ink, w); grids[code] = px
        widths[code] = w + GAP
        for y in range(16):
            for x in range(0, 12, 2):
                font[code * 96 + y * 6 + x // 2] = px[y][x] | (px[y][x + 1] << 4)
    open(os.path.join(out, "en_font.bin"), "wb").write(font)
    open(os.path.join(out, "en_widths.bin"), "wb").write(bytes(widths))
    json.dump({"%02X" % c: w for c, w in enumerate(widths) if w}, open(os.path.join(out, "en_widths.json"), "w"), indent=0)
    # preview: sample sentence on the striped box background
    text = "The quick brown fox jumps over the lazy dog. ABCDEFGHIJKLM NOPQRSTUVWXYZ 0123456789 \"Hi!\" (x+y=z) 50% & me, too? I'll go: yes-no"
    lines = ["The quick brown fox jumps over", "the lazy dog. Hey, what's up?", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "0123456789 \"Hi!\" (x+y=z) 50%&/?"]
    W, S = 240, 3
    H = 16 * len(lines)
    pal = {0: None, 2: (40, 70, 200), 13: (30, 50, 170), 8: (10, 10, 40), 15: (255, 255, 255)}
    img = bytearray(W * S * H * S)
    for li, line in enumerate(lines):
        x = 4
        canvas = [[None] * W for _ in range(16)]
        for c in line:
            code = ord(c)
            if code in grids:
                for y in range(16):
                    for xx in range(12):
                        v = grids[code][y][xx]
                        if v and x + xx < W: canvas[y][x + xx] = v
            x += widths[code]
        for y in range(16):
            for xx in range(W):
                v = canvas[y][xx]
                gray = 255 if v == 15 else 20 if v == 8 else (70 if y % 2 == 0 else 50)
                for sy in range(S):
                    row = (li * 16 + y) * S + sy
                    for sx in range(S): img[row * W * S + xx * S + sx] = gray
        print("line %d width %d px: %s" % (li, x - 4, line))
    write_png(os.path.join(out, "en_font_preview.png"), W * S, H * S, bytes(img))

if __name__ == "__main__":
    main()
