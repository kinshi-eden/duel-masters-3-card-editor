"""Card face helpers: decode a big picture pair to an RGB image (104 x 147 card pixels, layout cardface_layout.json)."""
import sys, os, struct, json
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(P, "tools"))
from lzscan import lz77
# (tile 0, always empty, lies over the real tile 222 at the left edge: without it here, or that cell reads as empty)
LAY = [c for c in json.load(open(os.path.join(P, "tools", "cardface_layout.json"))) if c[0] != 0]
# the game draws the faces of spells with other tiles at the right edge (and at (0, 19)): (x, y) on the card -> tile
SPELL_TILES = {(0, 19): 458, (96, 35): 220, (96, 43): 252, (96, 51): 222, (96, 59): 254, (96, 67): 448, (96, 75): 480, (96, 83): 450, (96, 91): 482,
               (96, 99): 452, (96, 107): 484, (96, 115): 454, (96, 123): 486, (96, 131): 456, (96, 139): 488}
LAY_SP = [[SPELL_TILES.get((x - 128, y), t), x, y] for t, x, y in LAY]
def layout(d):
    """the tiles of the face d: only the faces of spells have something in tile 458"""
    return LAY_SP if any(d[458 * 32:458 * 32 + 64]) else LAY
W, H = 104, 147
_RAW = {}                            # pictures already unpacked: (id of the ROM, j) -> (the ROM, picture, palette)
def raw(rom, j):
    r = _RAW.get((id(rom), j))
    if r is None or r[0] is not rom:
        a, p = struct.unpack_from("<II", rom, 0x6AAA88 + 8 * j)
        r = rom, lz77(rom, a - 0x08000000)[0], rom[p - 0x08000000:p - 0x08000000 + 224]
        if isinstance(rom, bytes): _RAW[id(rom), j] = r     # (a bytearray can change)
    return bytearray(r[1]), r[2]
def pix(d):
    """{(x, y): palette index} of the card"""
    out = {}
    for t, x, y in layout(d):
        for yy in range(8):
            for xx in range(8): out[x - 128 + xx, y + yy] = d[t * 32 + yy * 8 + xx]
    return out
def rgb(pal, v):
    c = struct.unpack_from("<H", pal, 2 * v)[0] if v < 112 else 0x7C1F
    return ((c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8)

_PLUS = None
def plus_face(i):
    """does DM3 card i show a "+" after its power (variable power or power attacker)? Such a face is a poor frame
    for a card without one: the "+" lies outside the power digits that get replaced."""
    global _PLUS
    if _PLUS is None:
        sys.path.insert(0, os.path.join(P, "analysis", "abilities"))
        import io, contextlib, re
        with contextlib.redirect_stdout(io.StringIO()):
            from cardtab import TEXT
        # "this creature gets +N" / power attacker; a card that boosts only others shows no "+" (174 Beast Folk ...);
        # 506 and 651 show one, 218, 283, 292, 543, 551 and 643 show none (checked on their faces)
        _PLUS = ({k for k, t in TEXT.items() if re.search(r"[Pp]ower attacker|[Tt]his creature gets \+\d+ power|While attacking.*gets \+", t)} | {506, 651}) - {218, 283, 292, 543, 551, 643}
    return i in _PLUS

def odd_icon(i, marks="👁☺↺ヽ☹"):
    """does DM3 card i's face carry one of the special icons (text marks 👁 ☺ ↺ ヽ ☹: survivor-like
    abilities)? They are not in the icon set the frame choice compares, so such a face is avoided as a frame."""
    plus_face(0)
    sys.path.insert(0, os.path.join(P, "analysis", "abilities"))
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        from cardtab import TEXT
    return any(ch in TEXT.get(i, "") for ch in marks)
