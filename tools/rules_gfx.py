"""rules_gfx.py ROM [--preview OUT.png]
Rules check / keyword menu (tileset LZ 0x642A08, loaded at BG tile 0). The menu items are not text: each item
is a record of 12 tile numbers in the table 0x644180 (26 records: 6 rules topics, 20 keywords, in the order of
the help texts 1E73A8:195-220) and the Japanese items share tiles. Every item gets its own run of tiles (item
tiles 0x18-0x1F and 0x38-0xD5, blank tiles 0xD6-0xFF) with the English name drawn in the thin font, and the
record is rewritten. Header titles: キーワード (tiles 0x04-0x0A / 0x24-0x2A, map 0x643820) and ルールかくにん (0x0B-0x13 /
0x2B-0x33, map 0x643370)."""
import sys, os, struct
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from textgfx import Sheet, Strip, label, store, small_mask

SHEET, TABLE, NREC = 0x642A08, 0x644180, 26
ITEMS = ["THE BASICS", "READING CARDS", "UNTAP & DRAW", "MANA CHARGE", "MAIN STEP", "ATTACK & BLOCK",
         "ATTACK TRIGGER", "CREW BREAKER", "COMBO", "SURVIVOR", "SHIELD BREAK", "SUMMONING SICKNESS",
         "EVOLUTION CREATURE", "STEALTH", "SPEED ATTACKER", "SLAYER", "TURBO RUSH", "TAP ABILITY", "CHARGER",
         "DECK BALANCE", "POWER ATTACKER", "HUNTER", "BLOCKER", "SHIELD TRIGGER", "TRIPLE BREAKER",
         "DOUBLE BREAKER"]
POOL = list(range(0x18, 0x20)) + list(range(0x38, 0x100))
FONTS = ("thin", "tiny")

def main():
    rom = bytearray(open(sys.argv[1], "rb").read())
    s = Sheet(rom, SHEET)
    old = set()
    for r in range(NREC): old |= {t for t in struct.unpack_from("<12H", rom, TABLE + 24 * r) if t}
    assert old <= set(POOL), "rules_gfx: table already rewritten or unexpected tiles"
    for t in POOL: s.data[t * 32:t * 32 + 32] = bytes(32)
    runs = []                                 # consecutive runs of the pool
    for t in POOL:
        if runs and runs[-1][-1] == t - 1: runs[-1].append(t)
        else: runs.append([t])
    for r, text in enumerate(ITEMS):
        for f in FONTS:
            w = len(small_mask(text, f)[0])
            if w <= 96: break
        n = (w + 7) // 8
        run = next((x for x in runs if len(x) >= n), None)
        if run is None: raise SystemExit("rules_gfx: out of tiles at %r" % text)
        tiles = run[:n]; del run[:n]
        label(Strip(s, tiles[0], n), (0, 0, 8 * n, 8), text, ink=15, inkset=(15, 7), font=f, bg=0, align="left")
        struct.pack_into("<12H", rom, TABLE + 24 * r, *(tiles + [0] * (12 - n)))
    # header maps (raw 30x20): keyword map 0x643820 shows fill tile 3 above tile 0x26 (a gap in キーワード) and
    # the rules map 0x643370 shows tile 6 (end of ん) below its fill: give the keyword title tile 6 instead
    struct.pack_into("<H", rom, 0x643820 + 2 * 6, 0x006)
    struct.pack_into("<H", rom, 0x643370 + 60 + 2 * 12, 0x023)
    label(s, (32, 0, 88, 16), "KEYWORDS", inkset=(15, 7), font="thin")
    label(s, (88, 0, 160, 16), "RULES", inkset=(15, 7), font="thin")
    print("rules menu:", store(rom, s, "0x642A08"), "| free tiles left", sum(len(x) for x in runs))
    open(sys.argv[1], "wb").write(rom)

if __name__ == "__main__":
    main()
