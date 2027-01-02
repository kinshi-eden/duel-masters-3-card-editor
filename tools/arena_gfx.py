"""arena_gfx.py ROM [--preview OUT.png]
Battle Arena title-bar headers. 0x08062D14 draws one of seven 14x2 tile records at 0x652B98 (u16 tile ids of
the arena strip, LZ 0x650768 loaded at BG tile 0) into the title bar. The Japanese records share tiles (the
four "<season> チャレンジ" titles reuse one チャレンジ block at different offsets, some borrow single tiles from
neighbouring words), so the words cannot be rewritten in place. Each English title is drawn as a whole 112x16
image on the bar background (tiles 0x003 top / 0x023 bottom), cut into tiles, deduplicated and appended to the
sheet; the records are rewritten. The old tiles are left untouched. On the arena screen VRAM after the sheet's
401 tiles is unused up to 0x8000 (BG maps there use tiles <= 0xA7).
The round label left of the bracket (four 6x2 records at 0x652D20: 第 + number + 回戦, the number's tiles are
another pair per round) is redrawn the same way as "ROUND 1" .. "ROUND 4": written into the old tiles it was a
tiny "RND" in the 8 pixels of 第. Its SEMIFINAL / FINAL records (4, 5) stay as imgtext.py wrote them."""
import sys, os, struct
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from textgfx import Sheet, label, store

SHEET_REF = 0x63288            # asset table entry holding the strip's address (imgtext may have moved it)
RECORDS, NREC, W = 0x652B98, 7, 14
NAME_RECORDS = 0x652DB0        # opponents' names: 24 records of 9x2 tiles
TITLES = ["BATTLE ARENA", "MONTHLY CUP", "SPRING CHALLENGE", "SUMMER CHALLENGE", "AUTUMN CHALLENGE",
          "WINTER CHALLENGE", "LIMITED BATTLE"]
FILL_TOP, FILL_BOT = 0x003, 0x023
ROUND_RECORDS, ROUND_W = 0x652D20, 6
ROUNDS = ["ROUND 1", "ROUND 2", "ROUND 3", "ROUND 4"]
ROUND_TOP, ROUND_BOT = 0x020, 0x026      # the empty tiles of the label (as in its FINAL record)
ORIG_TILES = 401
STYLE = dict(inkset=(15, 5, 6, 7, 8), font=None, fonts=("thin", "tiny"))
MAX_TILES = 0x300              # VRAM 0x0000-0x5FFF (arena screen: empty up to 0x8000; BG0/1 use 0x8000+)

def tile_px(s, t):
    return [[s.get((t % 32) * 8 + x, (t // 32) * 8 + y) for x in range(8)] for y in range(8)]

class Img:
    def __init__(self, top, bot, w=W):
        self.w = w
        self.p = [[(top if y < 8 else bot)[y % 8][x % 8] for x in range(8 * w)] for y in range(16)]
    def get(self, x, y): return self.p[y][x] if 0 <= x < 8 * self.w and 0 <= y < 16 else None
    def put(self, x, y, v):
        if 0 <= x < 8 * self.w and 0 <= y < 16: self.p[y][x] = v

def main():
    rom = bytearray(open(sys.argv[1], "rb").read())
    addr = struct.unpack_from("<I", rom, SHEET_REF)[0] - 0x08000000
    s = Sheet(rom, addr)
    old = [struct.unpack_from("<%dH" % (2 * W), rom, RECORDS + 4 * W * r) for r in range(NREC)]
    # input must be the original strip (401 tiles) and records: a second run would append the titles again
    if s.nt != ORIG_TILES or any(t >= s.nt for rec in old for t in rec):
        raise SystemExit("arena_gfx: strip has %d tiles (expected %d): already patched?" % (s.nt, ORIG_TILES))
    # the name records of Mimi and Mecha Mimi show 美, a blank tile and 美 again: with MI in that tile (imgtext.py) the
    # second one is moved next to the first. Only once per ROM, so after the check above
    for r, c in ((3, 4), (22, 6)):
        for a in (NAME_RECORDS + 36 * r + 2 * c, NAME_RECORDS + 36 * r + 18 + 2 * c):
            rom[a:a + 4] = rom[a + 2:a + 4] + rom[a:a + 2]
    top, bot = tile_px(s, FILL_TOP), tile_px(s, FILL_BOT)
    known = {tuple(map(tuple, top)): FILL_TOP, tuple(map(tuple, bot)): FILL_BOT}
    new = []
    imgs = []
    for r, text in enumerate(TITLES):
        im = Img(top, bot)
        label(im, (0, 0, 8 * W, 16), text, **STYLE)
        imgs.append(im)
        rec = []
        for row in range(2):
            for c in range(W):
                cell = tuple(tuple(im.p[row * 8 + y][c * 8 + x] for x in range(8)) for y in range(8))
                if cell not in known:
                    known[cell] = s.nt + len(new); new.append(cell)
                rec.append(known[cell])
        struct.pack_into("<%dH" % (2 * W), rom, RECORDS + 4 * W * r, *rec)
    # the round label
    rtop, rbot = tile_px(s, ROUND_TOP), tile_px(s, ROUND_BOT)
    known[tuple(map(tuple, rtop))] = ROUND_TOP; known[tuple(map(tuple, rbot))] = ROUND_BOT
    rimgs = []
    for r, text in enumerate(ROUNDS):
        im = Img(rtop, rbot, ROUND_W)
        label(im, (0, 0, 8 * ROUND_W, 10), text, **STYLE)     # rows 10-15: the frame's lower edge and what lies below it
        rimgs.append(im)
        rec = []
        for row in range(2):
            for c in range(ROUND_W):
                cell = tuple(tuple(im.p[row * 8 + y][c * 8 + x] for x in range(8)) for y in range(8))
                if cell not in known:
                    known[cell] = s.nt + len(new); new.append(cell)
                rec.append(known[cell])
        struct.pack_into("<%dH" % (2 * ROUND_W), rom, ROUND_RECORDS + 4 * ROUND_W * r, *rec)
    if s.nt + len(new) > MAX_TILES: raise SystemExit("arena_gfx: %d tiles, over 0x%X" % (s.nt + len(new), MAX_TILES))
    rows = (s.nt + len(new) + 31) // 32
    nt_old = s.nt
    s.data += bytes(32 * (rows * 32 - s.nt))   # whole sheet rows (Sheet addresses 32-tile rows)
    s.nt = rows * 32
    for k, cell in enumerate(new):
        t = nt_old + k
        for y in range(8):
            for x in range(8): s.put((t % 32) * 8 + x, (t // 32) * 8 + y, cell[y][x])
    s.data = s.data[:32 * (nt_old + len(new))]; s.nt = nt_old + len(new)
    print("arena titles: %d new tiles (%d -> %d), %s" % (len(new), nt_old, nt_old + len(new), store(rom, s, "0x650768")))
    if "--preview" in sys.argv:
        from PIL import Image
        out = Image.new("L", (8 * W, 18 * (NREC + len(rimgs))))
        for r, im in enumerate(imgs + rimgs):
            for y in range(16):
                for x in range(8 * im.w): out.putpixel((x, r * 18 + y), im.p[y][x] * 16)
        out.resize((out.width * 4, out.height * 4)).save(sys.argv[sys.argv.index("--preview") + 1])
    open(sys.argv[1], "wb").write(rom)

if __name__ == "__main__":
    main()
