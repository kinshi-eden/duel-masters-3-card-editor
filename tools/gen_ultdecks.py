"""gen_ultdecks.py [DECKFILE] -> tools/ultdeck_data.asm
The fifth ("ultimate") deck of each of the 20 Free Duel rivals (ultdeck_hooks.asm).
DECKFILE (default translation/ultimate_decks.txt), '#' starts a comment:
    == 6 Jabira | Deck Name        rival number 1-20 (the order of the rival grid), the rival's name (not used,
                                    for the reader), the deck name shown in the list
    4 Bloody Squito                copies and the card's English name (as in translation/cards/names_en_*.tsv or the
    2 #212  Eldritch Poison        short name of the card lists), or # and the card id (text after it is a comment)
Checked here: all 20 rivals, 40 cards per deck, at most 4 copies of a card, known names, name width.
Output: ult_names (text bank: 20 pointers, strings in the script encoding, FC-terminated), ult_decks (20 pointers),
the deck lists in the game's format: (u16 card id, u16 copies) ..., 0, 0, and ult_ai (20 pointers) with the
computer's play data of each deck.

Play data (the game has one block per CPU deck, 868 bytes, pointer table 0x0826ED78 indexed by deck number, copied
into the computer's state at duel start by 0x08076BD0; without a record for a card the computer never plays it):
    17 x u32   [0] = 0, then per turn 1-16 the chance in percent that the computer puts a card into mana
               (the game's decks: 100 for the first turns, then e.g. 80, 40, then 5)
    40 x 20 bytes, one record per different card in deck-list order, the rest filled with 0xFFFF:
               u16 card id, 8 x u16 priority rank at 1, 2, ... 8 cards in mana, u16 0
               the highest rank is 15; in most decks a column is a ranking 16 - n .. 15 of the n cards (a few
               have a gap or ties, the four 40-card-singleton decks share ranks 0-15); a card
               peaks around its own cost (Faerie Life 15 15 8 3 4 4 4 4, a 7-cost dragon 5 5 5 5 12 14 15 15)
Made here from the game's own 96 blocks: a card's profile is the mean of its ranks in the decks that use it
(scaled to 0-1 by deck size); a card no CPU deck uses gets the mean profile of the cards of its type (creature /
spell) and cost. The cards of a deck are then ranked per column by profile (more than 16 different cards share
the ranks 0-15). The mana chances follow the game's
pattern: 100 until one turn before the deck's most expensive card (at most 8), then 80, 40, then 5."""
import sys, os, re, glob, json, struct, collections
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); sys.path.insert(0, T)
from codec import encode
import cardface_gfx as cf
NAME_PX = 78                        # the name window is 10 tiles wide

def card_ids():
    short, jp = cf.load_names(); ids = {}
    def add(n, i):
        if n: ids.setdefault(n.lower(), set()).add(i)
    full = {}
    for f in sorted(glob.glob(os.path.join(B, "translation", "cards", "names_en_*.tsv"))):
        for line in open(f, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 5: full[p[1].strip()] = (p[2].strip(), p[3].strip())
    for i in range(1, 696):
        add(short[i], i)
        for n in full.get(jp[i], ()): add(n, i)
    return ids, short

ROMFILE = os.path.join(B, "Duel Masters 3.gba")
AI_TABLE, DECK_TABLE, DB = 0x26ED78, 0x21D0FC, 0x213EA0

def ai_profiles(rom):
    """{card id: 8 floats 0-1} from the game's blocks, and the fallback {(is spell, cost): 8 floats}"""
    acc = collections.defaultdict(list)
    for d in range(6, 102):
        p = struct.unpack_from("<I", rom, AI_TABLE + 4 * d)[0] - 0x08000000
        recs = [struct.unpack_from("<10H", rom, p + 68 + 20 * k) for k in range(40)]
        recs = [r for r in recs if r[0] != 0xFFFF]; n = len(recs)
        if n < 2: continue
        lo = min(min(r[1:9]) for r in recs); hi = max(max(r[1:9]) for r in recs)
        if hi != 15 or lo >= hi: raise SystemExit("ultimate decks: play data of deck %d is not in the expected form" % d)
        for r in recs: acc[r[0]].append([(v - lo) / (hi - lo) for v in r[1:9]])      # (a few decks have a gap or ties)
    mean = lambda rows: [sum(c) / len(rows) for c in zip(*rows)]
    prof = {i: mean(rows) for i, rows in acc.items()}
    kind = collections.defaultdict(list)
    for i, p in prof.items(): kind[rom[DB + 32 * i + 2] == 1, rom[DB + 32 * i + 3]].append(p)
    return prof, {k: mean(v) for k, v in kind.items()}

def ai_block(rom, cards, prof, kind):
    """the 868 bytes of one deck; cards = [(id, copies)] in deck-list order (one record per different card)"""
    ids = list(dict.fromkeys(i for i, _ in cards)); n = len(ids)
    if n > 40: raise SystemExit("ultimate decks: a deck has %d different cards; the play data has 40 records" % n)
    def profile(i):
        if i in prof: return prof[i]
        spell, cost = rom[DB + 32 * i + 2] == 1, rom[DB + 32 * i + 3]
        ks = [k for k in kind if k[0] == spell] or list(kind)
        return kind[min(ks, key=lambda k: (abs(k[1] - cost), k[1]))]
    P = {i: profile(i) for i in ids}; rank = {i: [] for i in ids}
    for col in range(8):
        order = sorted(ids, key=lambda i: (P[i][col], -rom[DB + 32 * i + 3], i))       # lowest first
        # up to 16 cards: a ranking that ends at 15, like most of the game's decks; more cards share the ranks
        # 0-15 evenly, like the game's four decks of 40 different cards
        for pos, i in enumerate(order): rank[i].append(16 - n + pos if n <= 16 else pos * 16 // n)
    top = min(8, max(rom[DB + 32 * i + 3] for i in ids))       # the most expensive card, at most 8
    chance = [0] + [100] * (top - 1) + [80, 40]
    chance = (chance + [5] * 17)[:17]
    b = struct.pack("<17I", *chance)
    for i in ids: b += struct.pack("<10H", i, *rank[i], 0)
    b += (struct.pack("<9H", *[0xFFFF] * 9) + b"\0\0") * (40 - n)
    return b, known_count(ids, prof)

def known_count(ids, prof): return sum(1 for i in ids if i in prof)

def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(B, "translation", "ultimate_decks.txt")
    ids, short = card_ids(); wid = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths.json"))).items()}
    decks = {}; cur = None; bad = []; at = {}             # at: rival -> line of its heading
    for n, raw in enumerate(open(src, encoding="utf-8"), 1):
        m = re.match(r"\s*(\d+)\s+(#\d+)", raw)             # "4 #116  Bronze-Arm Tribe": the name is a comment
        line = "%s %s" % m.groups() if m else raw.split("#")[0].strip()
        if not line: continue
        m = re.match(r"==\s*(\d+)\s+([^|]*)\|\s*(.+)$", line)
        if m:
            cur = int(m.group(1))
            # a second heading for the same rival would silently replace the first deck: refused, and so is a
            # number outside 1-20 (its deck would never be used); the lines below such a heading are skipped
            if cur in at or not 1 <= cur <= 20:
                bad.append("line %d: rival %d %s" % (n, cur, "already has a deck (line %d)" % at[cur] if cur in at else "is not 1-20"))
                cur = -1; continue
            at[cur] = n; decks[cur] = (m.group(3).strip(), []); continue
        m = re.match(r"(\d+)\s+(.+)$", line)
        if not m or cur is None: bad.append("line %d: not understood: %s" % (n, line)); continue
        if cur == -1: continue
        cnt, name = int(m.group(1)), m.group(2).strip()
        if cnt < 1: bad.append("line %d: %d copies (the game's loader would still take one card of a 0-copy entry)" % (n, cnt)); continue
        if name.startswith("#"): i = {int(name[1:])}
        else: i = ids.get(name.lower(), set())
        if len(i) != 1: bad.append("line %d: card %r %s" % (n, name, "not found" if not i else "is ambiguous: ids %s" % sorted(i))); continue
        decks[cur][1].append((next(iter(i)), cnt))
    for r in range(1, 21):
        if r not in decks: bad.append("rival %d has no deck" % r); continue
        name, cards = decks[r]; tot = sum(c for _, c in cards)
        if tot != 40: bad.append("rival %d (%s): %d cards, must be 40" % (r, name, tot))
        seen = {}
        for i, c in cards: seen[i] = seen.get(i, 0) + c
        for i, c in seen.items():
            if c > 4 or not 1 <= i <= 695: bad.append("rival %d (%s): %d copies of card %d (%s)" % (r, name, c, i, short[i]))
        w = sum(wid.get(ord(ch), 12) - 1 for ch in name)
        if w > NAME_PX: bad.append("rival %d: deck name %r is %d px wide (max %d)" % (r, name, w, NAME_PX))
    if bad: raise SystemExit("ultimate decks:\n  " + "\n  ".join(bad))
    rom = open(ROMFILE, "rb").read(); prof, kind = ai_profiles(rom); ai = {}; known = total = 0
    for r in range(1, 21):
        ai[r], k = ai_block(rom, decks[r][1], prof, kind); known += k; total += len(dict.fromkeys(i for i, _ in decks[r][1]))
    out = ["; made by gen_ultdecks.py from %s - do not edit" % os.path.basename(src), ".align 4", "ult_names:"]
    out += ["    .word ult_n%d" % r for r in range(1, 21)] + ["ult_decks:"] + ["    .word ult_d%d" % r for r in range(1, 21)]
    for r in range(1, 21):
        name, cards = decks[r]
        out.append("ult_n%d:        ; %s" % (r, name))
        out.append("    .byte " + ", ".join("0x%02X" % b for b in encode(name) + b"\xFC"))
    out.append(".align 4")
    for r in range(1, 21):
        name, cards = decks[r]
        out.append("ult_d%d:        ; %s" % (r, name))
        for i, c in cards: out.append("    .halfword %d, %d        ; %s" % (i, c, short[i]))
        out.append("    .halfword 0, 0")
    out.append(".align 4")
    out += ["ult_ai:"] + ["    .word ult_a%d" % r for r in range(1, 21)]
    for r in range(1, 21):
        out.append("ult_a%d:        ; play data of %s" % (r, decks[r][0]))
        for k in range(0, len(ai[r]), 16): out.append("    .byte " + ", ".join("0x%02X" % v for v in ai[r][k:k + 16]))
    out.append(".align 4")
    fn = os.path.join(T, "ultdeck_data.asm"); text = "\n".join(out) + "\n"
    if not os.path.exists(fn) or open(fn, encoding="utf-8").read() != text:      # unchanged: leave the file (git may keep it with CRLF)
        open(fn, "w", encoding="utf-8", newline="\n").write(text)
    print("ultimate decks: 20 decks, %d different cards; play data: %d of %d card records from the game's own ratings, %d by type and cost"
          % (len({i for r in decks for i, _ in decks[r][1]}), known, total, total - known))

if __name__ == "__main__":
    main()
