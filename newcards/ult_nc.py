"""ult_nc.py - the sixth decks of the ROM with the new cards (build_new.py, not with NC_HIDE).
Each of the 20 Free Duel rivals has his own four decks and a fifth ("ultimate") deck made of the 695 cards of the ROM
without new cards (translation/ultimate_decks.txt, tools/gen_ultdecks.py). In the ROM that has the 236 new cards he has
one more: the lists of newcards/ultimate_decks_nc.txt (same format: "== 1 Shobu | deck name", then "N #id  name"; ids up
to the last new card). The menu code for it is in tools/ultdeck_hooks.asm of every ROM and sleeps until ult_hdr points
to a second set of decks. patch6() writes the lists, the computer's play data of each deck (made as gen_ultdecks.py
makes them, from the game's own play data; a new card gets the profile of its type and cost) and the names behind the
last used byte of the ROM, fills in ult_hdr and lets the cursor go one entry further. The ROM for players who add only
the old cards is not touched: five decks.
    python ult_nc.py ROM_IN ROM_OUT [DECKFILE]      the same on a built ROM (for tests)"""
import sys, os, re, struct, json
D = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(D); sys.path.insert(0, os.path.join(P, "tools"))
DECKS = os.path.join(D, "ultimate_decks_nc.txt")
HDR = 0xB18000              # ult_hdr (ULT_AREA of ultdeck_hooks.asm)
CURSOR = 0x61EE4            # the cursor range of the deck list: sub r0, #0

MASTER = 0x3BB4             # the one literal with the address of the table of the text banks

def parse(path, top):
    """rival (1-20) -> (deck name, [(id, copies)])"""
    decks = {}; cur = None
    for n, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = raw.rstrip()
        m = re.match(r"==\s*(\d+)\s+[^|]*(?:\|\s*(.+))?$", line)
        if m:
            cur = int(m[1])
            if cur in decks or not 1 <= cur <= 20: raise SystemExit("%s line %d: rival %d twice or not 1-20" % (path, n, cur))
            decks[cur] = (m[2] or "", []); continue
        m = re.match(r"\s*(\d+)\s+#(\d+)", line)
        if m and cur: decks[cur][1].append((int(m[2]), int(m[1]))); continue
        if line.strip() and not line.lstrip().startswith("#"): raise SystemExit("%s line %d: not understood: %s" % (path, n, line))
    for r in range(1, 21):
        if r not in decks: raise SystemExit("%s: rival %d has no deck" % (path, r))
        ids = [i for i, _ in decks[r][1]]; tot = sum(c for _, c in decks[r][1])
        if tot != 40 or len(set(ids)) != len(ids) or not all(1 <= c <= 4 for _, c in decks[r][1]) or not all(1 <= i <= top for i in ids):
            raise SystemExit("%s: rival %d: %d cards (must be 40), 1-4 copies, each card once, ids 1-%d" % (path, r, tot, top))
    return decks

def tables(rom, six=False):
    """file offsets of the deck lists' and the play data's pointer tables (20 pointers each) of the fifth or sixth decks"""
    if rom[HDR:HDR + 4] == b"ULT6":
        dk, ai = struct.unpack_from("<II", rom, HDR + (16 if six else 8))
        if not dk: raise SystemExit("ultimate decks: this ROM has no sixth decks")
        return dk - 0x08000000, ai - 0x08000000
    if six: raise SystemExit("ultimate decks: this ROM is from before the sixth decks")
    # ROMs of earlier builds: through the text bank of the deck names. The 20 original lists follow the pointer table,
    # then the play data table (also in a ROM whose pointers were moved to other lists: the old lists stay there)
    names = struct.unpack_from("<I", rom, 0x20294C + 4 * 0x0E)[0] - 0x08000000; dk = p = names + 80; p += 80
    for _ in range(20):
        while struct.unpack_from("<HH", rom, p) != (0, 0): p += 4
        p += 4
    ai = (p + 3) & ~3; a = struct.unpack_from("<20I", rom, ai)
    if not all(0x08000000 < v < 0x0A000000 for v in a): raise SystemExit("ultimate decks: the tables of ultdeck_hooks.asm were not found in the ROM")
    return dk, ai

def patch6(rom, db, top, deckfile=DECKS):
    """rom: bytearray of the built ROM, db: file offset of its card table, top: its last card id. Returns (first, end) of the data."""
    import gen_ultdecks as G
    decks = parse(deckfile, top)
    wid = {int(k, 16): v for k, v in json.load(open(os.path.join(P, "build", "en_widths.json"))).items()}
    if rom[HDR:HDR + 4] != b"ULT6" or struct.unpack_from("<II", rom, HDR + 16) != (0, 0) or struct.unpack_from("<H", rom, CURSOR)[0] != 0x3800:
        raise SystemExit("ultimate decks: the base ROM has no free sixth entry (build tools/ultdeck_hooks.asm again)")
    for r in range(1, 21):
        if not decks[r][0]: raise SystemExit("%s: rival %d: the deck has no name (== %d Rival | name)" % (deckfile, r, r))
        w = sum(wid.get(ord(ch), 12) - 1 for ch in decks[r][0])
        if w > G.NAME_PX: raise SystemExit("%s: rival %d: deck name %r is %d px wide (max %d)" % (deckfile, r, decks[r][0], w, G.NAME_PX))
    prof, kind = G.ai_profiles(open(G.ROMFILE, "rb").read())
    fake = bytearray(G.DB + 32 * (top + 1)); fake[G.DB:] = rom[db:db + 32 * (top + 1)]      # (gen_ultdecks reads type and cost at the original table's place)
    end = len(rom)
    while rom[end - 1] == 0xFF: end -= 1
    first = (end + 0x10) & ~0xF; at = [first]
    def put(data):
        a = at[0]
        if rom[a:a + len(data)] != b"\xFF" * len(data): raise SystemExit("ultimate decks: no free space at 0x%X" % a)
        rom[a:a + len(data)] = data; at[0] = (a + len(data) + 3) & ~3; return 0x08000000 + a
    lst = [put(b"".join(struct.pack("<HH", i, c) for i, c in decks[r][1]) + b"\0\0\0\0") for r in range(1, 21)]
    pla = [put(G.ai_block(fake, decks[r][1], prof, kind)[0]) for r in range(1, 21)]
    nam = [put(G.encode(decks[r][0]) + b"\xFC") for r in range(1, 21)]
    old = struct.unpack_from("<I", rom, HDR + 4)[0]
    bank = struct.unpack_from("<I", rom, MASTER)[0] - 0x08000000 + 4 * 0x0E         # (build_new.py moves the table of the text banks)
    if struct.unpack_from("<I", rom, bank)[0] != old: raise SystemExit("ultimate decks: text bank 0x0E is not the table of the deck names")
    names = put(rom[old - 0x08000000:old - 0x08000000 + 80] + struct.pack("<20I", *nam))    # ids 0x0E00-0x0E13 fifth, 0x0E14-0x0E27 sixth decks
    struct.pack_into("<I", rom, bank, names)
    struct.pack_into("<II", rom, HDR + 16, put(struct.pack("<20I", *lst)), put(struct.pack("<20I", *pla)))
    struct.pack_into("<H", rom, CURSOR, 0x3001)                                               # add r0, #1
    return first, at[0]

if __name__ == "__main__":
    rom = bytearray(open(sys.argv[1], "rb").read()); J = json.load(open(os.path.join(P, "build", "nc", "DM3_NCF.gba.json")))
    print("sixth decks at 0x%X-0x%X" % patch6(rom, J["db"], max(c[0] for c in J["cards"]), *sys.argv[3:4])); open(sys.argv[2], "wb").write(rom)
