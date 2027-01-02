"""build_new.py - the build with new cards (ids 697+). With your own card pictures it is for your own use only.
Input: build/DM3_EN.gba (the full English build). Output: build/private/DM3_NEW.gba (32 MB).
Cards: cards_spec.json (see the CARDS docstring below). Art: wiki_art/<name>.img (fetched by wiki_fetch.py).
Findings behind every patch: analysis/newcards/PLAN.md."""
import sys, os, re, struct, json, subprocess, shutil, collections
D = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(D); T = os.path.join(P, "tools")
sys.path.insert(0, T); sys.path.insert(0, D)
from panel_gfx import compress
import insert
if not os.path.exists(os.path.join(T, "armips", "armips.exe")): raise SystemExit("tools/armips/armips.exe is missing: download armips v0.11 (README.md, Setting up)")
from face import raw, pix, rgb, LAY, LAY_SP, layout, plus_face
from PIL import Image
import numpy as np

# NC_SHARE=1: the shareable build (make_share.py). No wiki art (placeholder pictures, load_art) and no pixel of Duel
# Masters 2: every picture read (frames, digits, thumbnails) comes from build/DM3_EN_main.gba, the ROM with the extras
# but without DM2 pictures, and only from cards that have their own DM3 face there (DM3IDS; frames of old cards are
# replaced, share_frame). NC_SRC: the ROM the new cards are added to (default the full build).
SHARE = os.environ.get("NC_SHARE") == "1"
# NC_NODM2=1 (card_editor.pyw sets it when the project has no Duel Masters 2 ROM): a normal build with your own
# pictures, but on build/DM3_EN_main.gba, the ROM with the old cards and without their pictures. Without NC_SRC the
# script looks for the Duel Masters 2 ROM itself. Frames, digits and
# thumbnails then come only from cards with a face of their own (as in the share build), and FILL: the old cards
# without a picture get a filler face (frame, name, cost, power, placeholder picture).
NODM2 = SHARE or os.environ.get("NC_NODM2") == "1" or (not os.environ.get("NC_SRC") and not os.path.exists(
    os.path.join(P, "Duel Masters 2 - Kirifuda Shoubu Ver. (Japan).gba")))   # the same test as card_editor.pyw
FILL = (SHARE and os.environ.get("NC_FILL_OLD") == "1") or (NODM2 and not SHARE)
SRC = os.environ.get("NC_SRC") or os.path.join(P, "build", "DM3_EN_main.gba" if NODM2 and not SHARE else "DM3_EN.gba")
OUTD = os.path.join(P, "build", "nc" if SHARE else "private"); os.makedirs(OUTD, exist_ok=True)
OUT = os.environ.get("NC_OUT") or os.path.join(OUTD, "DM3_NC.gba" if SHARE else "DM3_NEW.gba")   # (NC_OUT / NC_SPEC: test builds)
if SHARE and os.path.normcase(os.path.abspath(OUT)).startswith(os.path.normcase(os.path.join(P, "build", "private"))):
    raise SystemExit("NC_SHARE: not into build/private")
EN = open(os.path.join(P, "build", "DM3_EN_main.gba") if NODM2 else SRC, "rb").read()   # card face frames, digits, thumbnails
_fp = [struct.unpack_from("<I", EN, 0x6AAA88 + 8 * (i - 1))[0] for i in range(1, 696)]
# ids whose face is their own (not a shared placeholder of the ROM without DM2 pictures); all ids in the normal build
DM3IDS = [i for i in range(1, 696) if not NODM2 or _fp.count(_fp[i - 1]) == 1]
CARDS = json.load(open(os.environ.get("NC_SPEC") or os.path.join(D, "cards_spec.json"), encoding="utf-8"))
"""cards_spec.json: [{"id": 697, "name": short name, "full": full name, "base": id of the DM3 card whose record /
rules text / scroll / battle flag are copied (its abilities must be flags only), "frame": id of the DM3 card whose
card face frame is used (same civilization and ability icons; default: base), "civ" / "race" / "cost" / "power" /
"rarity" (optional record overrides; rarity 0-4 = C U R VR SR), "or_bits": [[byte, bit], ...] (flag abilities
added to the base record), "trig": hex of an own triggered-effect
list entry (10 bytes after the id: message, prompt, kind, action, mandatory, count, -, filter), "ws" / "ws_on" (Wave Striker), "civs" + "frames" (multicolored: all civilizations, the first = "civ"; one face frame
card per civilization), "number": 7-char number string, "art": wiki_art
file, "small": crop of the small duel picture}]. Cost and power digits that differ from the frame card are copied
from another DM3 card face of the same civilization with that cost / power."""
def check_letters(cards):
    """a name / rules text with characters the game's fonts don't have: stop before the long part, and name the card"""
    from cardlist_gfx import G
    for c in cards:
        bad = sorted(set(c["name"].upper()) - set(G))
        if bad: raise SystemExit("card %d: the list name %r has characters the list font doesn't have: %s" % (c["id"], c["name"], " ".join(bad)))
        for s in [c["full"]] + c.get("rules", []):
            try: insert.encode(s)
            except ValueError as e: raise SystemExit("card %d %s: %s in %r" % (c["id"], c["name"], e, s))
check_letters(CARDS)
# NC_TEXT (a build in another language): a JSON file {English text: translated text} for the messages written in this
# script (the host entries' messages, the extra turn's last message, the gift message). A text it lacks stops the build.
_TEXT = json.load(open(os.environ["NC_TEXT"], encoding="utf-8")) if os.environ.get("NC_TEXT") else None
def tr(s):
    if _TEXT is None: return s
    if s not in _TEXT: raise SystemExit("NC_TEXT has no translation of %r" % s)
    return _TEXT[s]
# ------------------------------------------------------------------ races
# DM3 races 1-52 (script_en/bank_1EB6D4.txt 000-051); new races from 53: (name, Type-field text (12 glyph codes,
# capitals), list code (3 cells of 2 letters))
RACES = [l.strip() for l in open(os.path.join(P, "script_en", "bank_1EB6D4.txt"), encoding="utf-8")
         if l.strip() and not l.startswith("####")][:52]
NEW_RACES = [("Wild Veggies", "W. VEGGIES", "W.VEGG"), ("Merfolk", "MERFOLK", "MERFLK"), ("Pandora's Box", "PANDORA BOX", "P.BOX "),
             ("Cyber Moon", "CYBER MOON", "C.MOON"), ("Melt Warrior", "M. WARRIOR", "M.WARR"), ("Soltrooper", "SOLTROOPER", "SOLTRP"),
             ("Spirit Quartz", "S. QUARTZ", "S.QUAR"), ("Phoenix", "PHOENIX", "PHOENX"), ("Starnoid", "STARNOID", "STARND"),
             ("Naga", "NAGA", "NAGA  "), ("Pegasus", "PEGASUS", "PEGASS")]
ALL_RACES = RACES + [r[0] for r in NEW_RACES]
for c in CARDS:
    if isinstance(c.get("race"), str): c["race"] = ALL_RACES.index(c["race"]) + 1
NC_LAST = max(c["id"] for c in CARDS)
# Ids 697-1019 (stage 2, PLAN.md): loops that count ids in steps of 4 with an 8-bit constant end at 0xFF * 4 = 1020
NC_MAXID = 1019
NIDS = 1024                      # table entries (ids 0-1023)
assert min(c["id"] for c in CARDS) >= 697 and NC_LAST <= NC_MAXID

rom = bytearray(open(SRC, "rb").read())
assert len(rom) == 0x1000000
rom += b"\xFF" * (0x2000000 - len(rom))
u32 = lambda a: struct.unpack_from("<I", rom, a)[0]
if u32(0x3DF84) != 694: raise SystemExit("%s is the translation-only ROM (built without the Duel Masters 2 ROM): build the English ROM again (README.md, Setting up)" % SRC)

def lit(addr, old, new):
    """a literal-pool word at GBA address addr: old -> new (checked)"""
    a = addr - 0x08000000
    assert u32(a) == old, "literal %08X is %08X, expected %08X" % (addr, u32(a), old)
    struct.pack_into("<I", rom, a, new & 0xFFFFFFFF)

def half(addr, old, new):
    a = addr - 0x08000000
    assert struct.unpack_from("<H", rom, a)[0] == old, "halfword %08X" % addr
    struct.pack_into("<H", rom, a, new)

# ------------------------------------------------------------------ RAM: seen / count arrays and buffers
# EWRAM 0x02038000-0x0203BFFF: no code literal points there, zero in all 5558 RAM dumps of emu/ (0x02037850 is used)
SAVE = 0x020132D8
NSEEN, NCOUNT, NBUF, NSPARE, EXTTMP = 0x02038000, 0x02038400, 0x02038800, 0x02039000, 0x02039400
# seen / count u8[1024] each, owned-list buffer u16[1019], Card Changer spare u8[1024], save extension scratch
OFF = {0x1954: NSEEN - SAVE, 0x1955: NSEEN - SAVE + 1, 0x1ABD: NSEEN - SAVE + 0x169,
       0x1C03: NSEEN - SAVE + 0x2AF, 0x1C05: NSEEN - SAVE + 0x2B1, 0x1C07: NSEEN - SAVE + 0x2B3,
       0x1C09: NSEEN - SAVE + 0x2B5, 0x1C0B: NSEEN - SAVE + 0x2B7, 0x1C0C: NCOUNT - SAVE,
       0x02014C2C: NSEEN, 0x02014EE4: NCOUNT, 0xFFFFE3F4: SAVE - NCOUNT, 0xFFFFFD48: NSEEN - NCOUNT}
n = 0
for line in open(os.path.join(P, "analysis", "newcards", "save", "redirect_sites.txt")):
    if line.startswith("#") or not line.strip(): continue
    a, v = (int(x, 16) for x in line.split()[:2])
    lit(a, v, OFF[v]); n += 1
assert n == 55, n
BUF_SITES = [0x08040D9C, 0x08042E44, 0x080433FC, 0x08043F9C, 0x08044014, 0x080440D0, 0x080448FC, 0x08044A60,
             0x08044B74, 0x08044DEC, 0x080454EC, 0x08065A3C, 0x08065E64, 0x08066308, 0x080663AC, 0x08066558,
             0x080665F8, 0x08066C54, 0x08066D40, 0x0806BDF4, 0x0806C3DC, 0x0806CECC, 0x0806CF44, 0x0806D000,
             0x0806D87C, 0x0806D9DC, 0x0806DB04, 0x0806DD78, 0x0806E340, 0x0806E4FC]
for a in BUF_SITES: lit(a, 0x0201D0C8, NBUF)
lit(0x080666F4, 0x0201E790, NSPARE)                       # Card Changer spare copies (u8 per id)
# ------------------------------------------------------------------ id bounds
for a in (0x08040DA0, 0x08044018, 0x08066318, 0x08066568, 0x0806CF48): lit(a, 695, NC_MAXID)   # owned list n
for a in (0x08044010, 0x08066314, 0x08066564, 0x0806CF40): lit(a, 694, NC_MAXID - 1)          # its clear loops
lit(0x08066700, 694, NC_MAXID - 1)                                                           # Card Changer loop
for a in (0x0803DF84, 0x0803DFE8): lit(a, 694, NC_MAXID - 1)                                 # list row clamp
# filters 0x0803EA34 / 0x0803EAB8: u16 per id on the stack (0x800 bytes), memset, epilogue movs r3,#n; lsls r3,#s
for a in (0x0803EAAC, 0x0803EB28): lit(a, 0xFFFFFA90, 0xFFFFF800)
for a in (0x0803EAB0, 0x0803EB2C): lit(a, 0x56E, 2 * NC_MAXID)
for a in (0x0803EA9E, 0x0803EB1C):
    half(a, 0x23AE, 0x2380); half(a + 2, 0x00DB, 0x011B)                                    # 0xAE << 3 -> 0x80 << 4
half(0x0803E04C, 0x22AE, 0x22FF)                            # deck menu TOTAL: ids 1-1019 (0x0803E0A6, PROMO CARDS, stays at ids 661-695)
assert struct.unpack_from("<4H", rom, 0x606ACC + 52) == (0x18E, 7, 10, 6)                    # its "/695" (tile = digit + 1)
struct.pack_into("<4H", rom, 0x606ACC + 52, 0x18E, *(int(c) + 1 for c in "%03d" % min(999, 695 + len(CARDS))))

# ------------------------------------------------------------------ ROM tables (old copies stay in place)
HEAP = [0x1010000]
def alloc(size, align=4):
    p = (HEAP[0] + align - 1) & ~(align - 1); HEAP[0] = p + size
    assert HEAP[0] < 0x2000000
    return p
def move(old, esize, count, newcount, sites, base_index=0):
    new = alloc(esize * newcount)
    rom[new:new + esize * newcount] = b"\0" * (esize * newcount)
    rom[new:new + esize * count] = rom[old:old + esize * count]
    for a in sites:
        delta = u32(a - 0x08000000) - (0x08000000 + old)
        lit(a, 0x08000000 + old + delta, 0x08000000 + new + delta)
    return new

# card DB: every code literal of 0x08213EA0 (the game's 49 + trig_fix of the English build). (0x0803864C = 0x08213E8C and
# 0x08038798 = 0x08213E98 are not the DB: the random tables of Gett's Sling 693 and Cannabis 689 just before it; they stay)
db_sites = [0x08000000 + i for rng in ((0, 0x100000), (0x7B0000, 0x7C0000)) for i in range(*rng, 4)
            if u32(i) == 0x08213EA0]
assert len(db_sites) >= 50, len(db_sites)
DB = move(0x213EA0, 32, 700, NIDS, db_sites)
NUM = move(0x219620, 9, 697, NIDS, [0x080463B0])
SCR = move(0x21AEA4, 4, 697, NIDS, [0x08045DEC, 0x08045E6C, 0x080461A8, 0x08046564])
PAIRS = move(0x6AAA88, 8, 696, NIDS - 1, [0x0804574C, 0x080458E4, 0x080463C0, 0x08046550, 0x08049320, 0x08049D20,
                                     0x08049EBC, 0x08057820, 0x080578F4, 0x08057ED8,
                                     0x08029E10])   # (0x08029E10 = table - 8: the summon cut-in, indexed by id)
SMALL = move(0x256E24, 4, 697, NIDS, [0x08038AB0])
THUMB = move(0x6AC048, 4, 695, NIDS - 1, [0x0803E170])
FLAG = move(0x6B1DDC, 1, 697, NIDS, [0x08049010])

# Type field of the card detail: 12 glyph codes per race (race - 1), centred with 0 bytes; one reader, the literal
# 0x080463A8 (0x080462C0). Moved with room for the new races.
TYPES = move(0x6ADF9C, 12, 52, 64, [0x080463A8])
for k, (_, t, _) in enumerate(NEW_RACES):
    pad = (12 - len(t)) // 2
    rom[TYPES + 12 * (52 + k):TYPES + 12 * (53 + k)] = (b"\0" * pad + t.encode("ascii").replace(b" ", b" ")).ljust(12, b"\0")

# ------------------------------------------------------------------ card text (message ids = bank << 8 | index)
# Card text is base + id: full name 0x3000 (36 code sites), short name 0x3300 and rules 0x3600 (3 sites each), so
# ids 768+ would run into the next kind. Full names keep 0x3000 (bank 0x33 becomes the full names of ids 768-1023);
# short names move to 0x4400 (banks 0x44-0x47) and rules to 0x4800 (banks 0x48-0x4B) in a larger copy of the bank
# table 0x0820294C (one reader: the literal 0x08003BB4). Bank 0x4C holds our own messages (NEWCARDS).
OLD_MASTER = 0x20294C
MASTER = alloc(4 * 0x4D)
rom[MASTER:MASTER + 4 * 0x44] = rom[OLD_MASTER:OLD_MASTER + 4 * 0x44]
lit(0x08003BB4, 0x08000000 + OLD_MASTER, 0x08000000 + MASTER)
EMPTY = alloc(1, 1); rom[EMPTY] = 0xFC
def new_bank(n=256):
    t = alloc(4 * n)
    for k in range(n): struct.pack_into("<I", rom, t + 4 * k, 0x08000000 + EMPTY)
    return t
FULL = [0x1D4E84, 0x1D6070, 0x1D6EC4, new_bank()]
SHORT = [0x1D7BFC, 0x1D8980, 0x1D9408, new_bank()]
RULES = [0x1DD300, 0x1E1728, 0x1E5234, new_bank()]
OWN = new_bank(250)
# own trigger messages: spec "msg" (text, lines split by \n) -> message 0x4C01.. (bank 0x4C), put into the "trig"
# entry's first two bytes
def own_msg(c, text):
    """an own message as bytes; the duel's text box has insert.DUEL_BLOCKS tile blocks (24 px of a line), one more
    overwrites the first letters of the message"""
    n = sum(-(-w // 24) for w in insert.line_widths(text))
    if n > insert.DUEL_BLOCKS: print("warning: card %d %s: the message %r needs %d tile blocks, the duel box has %d" % (c["id"], c["full"], text, n, insert.DUEL_BLOCKS))
    return insert.encode(text) + b"\xF8"
_own = [(c, "msg", "trig") for c in CARDS if "msg" in c] + [(c, "msg2", "trig2") for c in CARDS if "msg2" in c]
for k_, (c, mk_, tk_) in enumerate(_own, 1):
    assert k_ < 250 and tk_ in c, c["name"]
    m_ = own_msg(c, c[mk_])
    q_ = alloc(len(m_), 1); rom[q_:q_ + len(m_)] = m_
    struct.pack_into("<I", rom, OWN + 4 * k_, 0x08000000 + q_)
    c[tk_] = "%02x %02x " % ((0x4C00 + k_) & 0xFF, 0x4C) + c[tk_][6:]
# spec "msg_for": {"086C": text}: while this card's effect runs, DM3 message 086C shows text instead (nc_lookmsg)
MSGSUB_L = []
_k = 1 + len(_own)
for c in CARDS:
    for old_, text_ in sorted(c.get("msg_for", {}).items()):
        assert _k < 250
        m_ = own_msg(c, text_)
        q_ = alloc(len(m_), 1); rom[q_:q_ + len(m_)] = m_
        struct.pack_into("<I", rom, OWN + 4 * _k, 0x08000000 + q_)
        MSGSUB_L.append((c["id"], int(old_, 16), 0x4C00 + _k)); _k += 1
# the duel's last message after Bombazar's extra turn (newcards.asm nc_lookmsg shows it instead of 0819, "Attack on
# X! Y wins!"; <CMD 0B> = the winner's name)
assert _k < 250
m_ = insert.encode(tr("The extra turn is over.\n<CMD 0B> wins!")) + b"\xF8"
q_ = alloc(len(m_), 1); rom[q_:q_ + len(m_)] = m_
struct.pack_into("<I", rom, OWN + 4 * _k, 0x08000000 + q_)
XTMSG = 0x4C00 + _k; _k += 1
# host entries: triggered-effect entries that no card owns (list id 0x4000 | k). A card of the player runs one when a
# card of the computer makes him choose (newcards.asm nc_dqpush with DQ_RUN = 0x4000 | k): (k, entry, own message
# or None = the entry's DM3 message, end code of nc_fxend2 or 0 = DM3's own action)
HOSTS = [(1, "00 00 00 00 01 02 01 01 00 00", "Static Warp: choose one of your\ncreatures. The rest is tapped.", 17),
         (2, "9a 08 00 00 01 30 01 01 00 00", None, 0),      # Slash and Burn: a card of his mana zone -> his graveyard
         (3, "c2 08 00 00 01 42 01 01 00 00", None, 0),      # Slash and Burn: one of his shields -> his graveyard
         (4, "b0 08 00 00 01 3a 01 01 00 00", None, 35),      # Miraculous Meltdown: one of his shields -> his hand
         (5, "00 00 00 00 01 35 01 02 00 00", "Choose 2 cards in your\nopponent's mana zone.", 20),
         (6, "00 00 00 00 01 02 01 01 00 00", "Miraculous Plague: choose your\ncreature that returns to your hand.", 21),
         (7, "00 00 00 00 01 17 01 01 00 00", "Plague: choose one of your most\nexpensive mana cards. It returns.", 22),
         (8, "d1 08 00 00 01 46 01 01 00 00", None, 0),      # Gigandura: a card of the opponent's mana zone -> his hand
         (9, "00 00 23 08 01 7f 00 02 00 00", "Zaltan: discard up to 2 cards\nfrom your hand.", 23),
         (10, "90 08 00 00 01 06 00 00 00 00", None, 0),     # Zaltan: a creature in the battle zone -> its owner's hand
         # the number / civilization of a spell: the player picks a card that shows it
         (11, "00 00 00 00 01 06 00 00 00 00", "Breath: choose a creature. All that\nhave its power are destroyed.", 26),
         (12, "00 00 23 08 01 46 01 01 00 00", "Roulette of Ruin: the cost of a card\nin your opponent's mana zone?", 25),
         (13, "00 00 23 08 01 32 01 01 00 00", "Roulette of Ruin: the cost of a card\nin your hand?", 25),
         (14, "00 00 23 08 01 46 01 01 00 00", "Truce: the civilization of a card\nin your opponent's mana zone?", 27),
         (15, "00 00 23 08 01 06 00 00 00 00", "Truce: the civilization of a\ncreature in the battle zone?", 27),
         (16, "00 00 00 00 01 02 01 01 00 00", "Choose the second creature to\nput under the evolution creature.", 28),
         # asked in an attack (newcards.asm nc_st64), run by the Dolzark / Bubble Scarab itself
         (17, "00 00 23 08 01 06 00 01 00 00", "Dolzark: put a creature (5000 or\nless) into your opponent's mana?", 29),
         (18, "00 00 23 08 01 32 01 01 00 00", "Bubble Scarab: discard a card for\n+3000 power for your creature?", 30),
         (19, "00 00 00 00 01 36 01 02 00 00", "Warped Lunatron: choose 2 of your\nuntapped mana cards to tap.", 31),
         (20, "00 00 23 08 01 46 00 01 00 00", "Gigandura: put a card from your\nopponent's hand into his mana?", 32),
         (21, "00 00 23 08 02 07 00 01 00 00", "Cosmic Darts: this shield is a\nspell. Cast it for no cost?", 0),
         (22, "00 00 00 00 02 07 01 01 00 00", "Cosmic Darts: this shield is not\na spell. It stays where it is.", 0),
         (23, "00 00 00 00 01 3f 01 01 00 00", "Cosmic Darts: choose one of your\nopponent's shields.", 34),
         # a number / civilization that no card shows: asked one by one (newcards.asm VAL_STEP: nc_lookmsg shows the
         # message of the step, the texts follow the entry's own one)
         (24, "00 00 23 08 02 07 00 01 00 00", "Roulette of Ruin: is the number 1?", 0,
          ["Roulette of Ruin: is the number %d?" % n_ for n_ in range(2, 11)]),
         (25, "00 00 23 08 02 07 00 01 00 00", "Miraculous Truce: choose Light?", 0,
          ["Miraculous Truce: choose %s?" % n_ for n_ in ("Water", "Darkness", "Fire", "Nature")]),
         # "may" abilities and choices that used to be made for the player (newcards.asm nc_hostfx: code 23)
         (26, "00 00 23 08 02 07 00 01 00 00", "Agira: draw a card?", 0),
         (27, "00 00 23 08 02 07 00 01 00 00", "Funky Wizard: draw a card?", 0),
         (28, "00 00 23 08 02 07 00 01 00 00", "Live and Breathe: put the same\ncreature from your deck into play?", 0),
         (29, "00 00 23 08 01 02 00 01 00 00", "Comet Eye: untap one of your\nWild Veggies or Rainbow Phantoms?", 36),
         (30, "00 00 00 00 01 06 00 00 00 00", "Bronks: choose the creature with\nthe lowest power to destroy.", 37),
         (31, "00 00 00 00 01 32 01 01 00 00", "Wily Carpenter: discard one more\ncard from your hand.", 1),
         (32, "00 00 00 00 01 46 01 01 00 00", "Deklowaz: look at your opponent's\nhand. Choose any card to go on.", 38),
         (33, "00 00 00 00 01 02 01 01 00 00", "Soderlight: choose one of your\ncreatures. It is destroyed.", 40),
         (34, "00 00 23 08 02 07 00 01 00 00", "Pinpoint Lunatron: return a mana\ncard instead of a creature?", 0),
         (35, "00 00 00 00 01 30 01 01 00 00", "Pinpoint Lunatron: choose a mana\ncard. It returns to its owner.", 41),
         (36, "00 00 00 00 01 02 01 01 00 00", "Miraculous Rebirth: choose the\ncreature it evolves from.", 42)]
HOST_T = []
for hk_, htrig_, htext_, hend_, *hmore_ in HOSTS:
    if htext_:
        assert _k < 250
        m_ = own_msg({"id": 0, "full": "host entry %d" % hk_}, tr(htext_))
        q_ = alloc(len(m_), 1); rom[q_:q_ + len(m_)] = m_
        struct.pack_into("<I", rom, OWN + 4 * _k, 0x08000000 + q_)
        htrig_ = "%02x %02x " % ((0x4C00 + _k) & 0xFF, 0x4C) + htrig_[6:]; _k += 1
        for t_ in (hmore_[0] if hmore_ else []):
            assert _k < 250
            m_ = own_msg({"id": 0, "full": "host entry %d" % hk_}, tr(t_))
            q_ = alloc(len(m_), 1); rom[q_:q_ + len(m_)] = m_
            struct.pack_into("<I", rom, OWN + 4 * _k, 0x08000000 + q_); _k += 1
    HOST_T.append((hk_, htrig_, hend_))
HOSTEND = alloc(64, 4); rom[HOSTEND:HOSTEND + 64] = bytes(64)
for hk_, htrig_, hend_ in HOST_T: rom[HOSTEND + hk_] = hend_
MSGSUB = alloc(6 * len(MSGSUB_L) + 6, 4)
rom[MSGSUB:MSGSUB + 6 * len(MSGSUB_L) + 6] = b"".join(struct.pack("<3H", *t) for t in MSGSUB_L) + b"\0" * 6
for b, t in ((0x33, FULL[3]), (0x44, SHORT[0]), (0x45, SHORT[1]), (0x46, SHORT[2]), (0x47, SHORT[3]),
             (0x48, RULES[0]), (0x49, RULES[1]), (0x4A, RULES[2]), (0x4B, RULES[3]), (0x4C, OWN)):
    struct.pack_into("<I", rom, MASTER + 4 * b, 0x08000000 + t)
def movlsl(a, old, new):
    """movs rd,#imm; (up to 2 other instructions); lsls rd,rd,#s with imm << s == old -> new"""
    h = struct.unpack_from("<H", rom, a - 0x08000000)[0]; rd = (h >> 8) & 7
    assert h >> 11 == 4 and (h & 0xFF) << 0 >= 0, "%08X" % a
    for k in range(1, 4):
        h2 = struct.unpack_from("<H", rom, a - 0x08000000 + 2 * k)[0]
        if h2 >> 11 == 0 and (h2 & 7) == rd and ((h2 >> 3) & 7) == rd:
            assert (h & 0xFF) << ((h2 >> 6) & 31) == old, "%08X" % a
            for sh in range(0, 32):
                if new % (1 << sh) == 0 and new >> sh < 256 and (new >> sh) << sh == new and sh > 0:
                    imm = new >> sh; break
            half(a, h, (h & 0xFF00) | imm); half(a + 2 * k, h2, (h2 & ~(31 << 6)) | (sh << 6))
            return
    raise SystemExit("movlsl %08X" % a)
for a in (0x08028B56, 0x08042C70, 0x080516AE): movlsl(a, 0x3300, 0x4400)
for a in (0x08046322, 0x08052D2C, 0x08056BF6): movlsl(a, 0x3600, 0x4800)
# 0x080280F0 (r0 = id -> short-name pointer; "Use <name>." etc.) reads a 3-entry table of the short-name tables
# (0x08212FB0, indexed by id >> 8): a 4-entry copy
SHORT4 = alloc(16)
for k in range(4): struct.pack_into("<I", rom, SHORT4 + 4 * k, 0x08000000 + SHORT[k])
lit(0x0802810C, 0x08212FB0, 0x08000000 + SHORT4)
def card_text(kind, i, ptr):
    struct.pack_into("<I", rom, kind[i >> 8] + 4 * (i & 0xFF), ptr)
def card_text_of(kind, i):
    return u32(kind[i >> 8] + 4 * (i & 0xFF))

# old_cards (vwf.asm) calls add_card through a literal: point it at nc_give (newcards.asm, 0x09000000)
oc = [i for i in range(0x7B0000, 0x7C0000, 4) if u32(i) == 0x0803F6FD]
assert len(oc) == 1, oc
struct.pack_into("<I", rom, oc[0], 0x09000001)

# ------------------------------------------------------------------ card faces
ART_BOX = (16, 25, 80, 67)           # card pixels x, y, w, h of the picture window of a creature
WIKI_BOX = (100, 141, 702, 642)      # the same window on the wiki's card scans (735 x 1037)
ART_BOX_SP, WIKI_BOX_SP = (12, 25, 80, 67), (70, 141, 672, 642)      # a spell's window: further left and with an arched
ARCH = (41, 36, 32, 30, 28, 26, 24, 23, 21, 20, 19, 18, 17, 16, 15, 15, 14, 14, 13, 13)      # top: the first column of its
# rows 25-44 (below them 12); the last column is 103 - the first
def art_window(c):
    """card c's picture window: (card pixels, scan pixels, inside(card pixel (x, y)))"""
    sp = rom[DB + 32 * c["id"] + 2] == 1
    x0, y0, w, h = box = ART_BOX_SP if sp else ART_BOX
    left = lambda y: ARCH[y - y0] if sp and y - y0 < len(ARCH) else x0
    return box, WIKI_BOX_SP if sp else WIKI_BOX, lambda k: y0 <= k[1] < y0 + h and left(k[1]) <= k[0] < x0 + w - (left(k[1]) - x0)

COST_BOX = (4, 8, 15, 17)            # x0, y0, x1, y1 (exclusive) of the pixels that depend on the cost
POWER_BOX = (5, 126, 46, 140)        # ... on the power (analysis: work/digits_probe.py)
EREC = lambda i: EN[0x213EA0 + 32 * i:0x213EA0 + 32 * i + 32]
EPOW = lambda i: struct.unpack_from("<H", EREC(i), 6)[0]
def drawn_number(d, used, pal_rgb, box, what, e, power, plus):
    from PIL import ImageDraw, ImageFont
    text = str(e[3]) if what == "cost" else str(power) + ("+" if plus else "")
    n = len(str(e[3])) if what == "cost" else len(str(power))
    val = (lambda i: EREC(i)[3]) if what == "cost" else EPOW
    cand = [i for i in DM3IDS if EREC(i)[5] != 5 and EREC(i)[2] != 1]
    donor = min(cand, key=lambda i: (len(str(val(i))) != n, EREC(i)[0] != e[0], i))
    dd, dp = raw(EN, donor - 1); DP = pix(dd)
    x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0
    src = np.array([[rgb(dp, DP[(x, y)]) for x in range(x0, x1)] for y in range(y0, y1)], float)
    lum = src @ np.array([0.3, 0.59, 0.11])
    mid = (lum > 70) & (lum < 215)                      # not a digit (white) and not its outline (dark)
    bgc = np.median(src[mid], axis=0) if mid.sum() > 8 else np.median(src.reshape(-1, 3), axis=0)
    out = src.copy()
    yy, xx = np.mgrid[0:h, 0:w]
    if what == "cost":                                  # the disc: everything that is digit or outline inside it
        inner = ((xx - (w - 1) / 2) ** 2 + (yy - (h - 1) / 2) ** 2) <= (min(w, h) / 2 - 1.5) ** 2
        out[inner & ~mid] = bgc
    else:                                               # the empty power bar of the card's civilization
        bg = power_bg(e[0]); out = np.array([[bg[x, y] for x in range(x0, x1)] for y in range(y0, y1)], float)
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)); dr = ImageDraw.Draw(im)
    size = 14
    while size > 6:
        font = ImageFont.truetype("arialbd.ttf", size); bb = dr.textbbox((0, 0), text, font=font, stroke_width=1)
        if bb[2] - bb[0] <= w - (0 if what == "cost" else 1) and bb[3] - bb[1] <= h: break
        size -= 1
    tx = (w - (bb[2] - bb[0])) // 2 - bb[0] if what == "cost" else 2 - bb[0]
    dr.text((tx, (h - (bb[3] - bb[1])) // 2 - bb[1]), text, font=font, fill=(255, 255, 255), stroke_width=1, stroke_fill=(20, 20, 20))
    res = np.array(im, float)
    for t, sx_, sy_ in layout(d):
        for y_ in range(8):
            for x_ in range(8):
                k = (sx_ - 128 + x_, sy_ + y_)
                if x0 <= k[0] < x1 and y0 <= k[1] < y1:
                    cc = res[k[1] - y0, k[0] - x0]
                    d[t * 32 + y_ * 8 + x_] = min(used, key=lambda v: sum((a_ - b_) ** 2 for a_, b_ in zip(pal_rgb[v], cc)))
    print("  %s %s drawn (background from card %d)" % (what, text, donor))

INK = {(v, v, v) for v in (0, 120, 192, 248)}      # the four colours of the power digits on every face
_POWBG = {}
def power_bg(civ):
    """the empty power bar of a civilization's creature faces, {(x, y): (r, g, b)}: the most common colour of a pixel that
    is not a digit's (a pixel that every face covers: as the one to the left / above)"""
    if civ not in _POWBG:
        import collections
        x0, y0, x1, y1 = POWER_BOX; seen = collections.defaultdict(collections.Counter)
        for i in [i for i in DM3IDS if EREC(i)[0] == civ and EREC(i)[2] != 1 and EREC(i)[5] != 5]:
            dd, dp = raw(EN, i - 1); DP = pix(dd)
            for y in range(y0, y1):
                for x in range(x0, x1):
                    c_ = rgb(dp, DP[x, y])
                    if c_ not in INK: seen[x, y][c_] += 1
        bg = {}
        for y in range(y0, y1):
            for x in range(x0, x1):
                n = seen[x, y]; bg[x, y] = min(n, key=lambda k: (-n[k], k)) if n else bg.get((x - 1, y)) or bg.get((x, y - 1)) or (0, 0, 0)
        _POWBG[civ] = bg
    return _POWBG[civ]

def patch_digits(d, pal, frame, e, plus=None):
    """copy the cost / power pixels of the new record e from DM3 faces of the same civilization (plus: the power
    shows a "+" (spec "plus", from the wiki's power) -> a donor face with / without one)"""
    fr = EREC(frame)
    used = sorted(set(pix(d).values()))
    pal_rgb = {v: rgb(pal, v) for v in used}
    power = struct.unpack_from("<H", e, 6)[0]
    for box, ok, what in ((COST_BOX, lambda i: EREC(i)[3] == e[3], "cost"),
                          (POWER_BOX, lambda i: EREC(i)[2] != 1 and EPOW(i) == power, "power")):
        pl_ok = lambda i: what != "power" or plus is None or plus_face(i) == plus
        if (ok(frame) and pl_ok(frame)) or (what == "power" and e[2] == 1): continue
        donors = sorted([i for i in DM3IDS if EREC(i)[0] == e[0] and EREC(i)[5] != 5 and ok(i)], key=lambda i: not pl_ok(i))
        cut = False
        if not donors and what == "power":
            # (e.g. 500: no DM3 card has it) the face with power * 10, its last digit painted over with background
            donors = [i for i in DM3IDS if EREC(i)[0] == e[0] and EREC(i)[5] != 5 and EREC(i)[2] != 1
                      and EPOW(i) == power * 10 and len(str(power * 10)) == 4]
            cut = True
        if donors and not pl_ok(donors[0]) and not cut:
            # no face of this civilization with the right "+": one of another civilization that has it, if any
            other = [i for i in DM3IDS if EREC(i)[5] != 5 and ok(i) and pl_ok(i)]
            if other: donors = other
        if not donors:
            # (e.g. nature 2500) a face of another civilization with that value (pixels go to the nearest colour)
            donors = sorted([i for i in DM3IDS if EREC(i)[5] != 5 and ok(i)], key=lambda i: not pl_ok(i)); cut = False
        cols = []
        if what == "power" and len(str(power)) == 4 and (not donors or EREC(donors[0])[0] != e[0]):
            # (e.g. 4500: no DM3 card has it; nature 2500: only cards of other civilizations, whose background would show)
            # digit by digit: each 8-pixel digit column (x 8 + 8 * j) from a 4-digit face with the same digit (same
            # civilization first, there or in another column)
            four = [i for i in DM3IDS if EREC(i)[5] != 5 and EREC(i)[2] != 1 and len(str(EPOW(i))) == 4]
            for j_, ch_ in enumerate(str(power)):
                dj = [(i, s) for i in four for s in range(4) if str(EPOW(i))[s] == ch_ and (s == j_ or EREC(i)[0] == e[0])]
                if dj: cols.append(min(dj, key=lambda v: (EREC(v[0])[0] != e[0], v[1] != j_, not pl_ok(v[0]))))
                elif not donors: raise SystemExit("no DM3 card face with power digit %s at %d" % (ch_, j_))
        if len(cols) == 4 and (not donors or (all(EREC(i)[0] == e[0] for i, s in cols) and pl_ok(cols[3][0]))):
            for j_, (i_, s_) in enumerate(cols):
                dd, dp = raw(EN, i_ - 1); DP = pix(dd)
                x0, y0, x1, y1 = box
                for t, sx_, sy_ in layout(d):
                    for yy in range(8):
                        for xx in range(8):
                            k = (sx_ - 128 + xx, sy_ + yy)
                            if x0 <= k[0] < x1 and y0 <= k[1] < y1 and (8 + 8 * j_ <= k[0] < 16 + 8 * j_ or (j_ == 3 and k[0] >= 40)
                                                                       or (j_ == 0 and k[0] < 8)):
                                cc = rgb(dp, DP[(k[0] + 8 * (s_ - j_), k[1])])
                                if EREC(i_)[0] != e[0] and cc not in INK: cc = power_bg(e[0])[k]      # (its digits only)
                                d[t * 32 + yy * 8 + xx] = min(used, key=lambda v: sum((a - b) ** 2 for a, b in zip(pal_rgb[v], cc)))
                print("  power digit %d from card %d" % (j_, i_))
            continue
        if not donors and FILL:
            # (filler faces only: 2-digit costs 10-12, powers 11500 / 15000 are on no face of the ROM without Duel
            # Masters 2 pictures) the number is drawn: a face of the same kind as background, its digits painted over
            drawn_number(d, used, pal_rgb, box, what, e, power, plus); continue
        if not donors: raise SystemExit("no DM3 card face of civilization %d with this %s" % (e[0], what))
        dd, dp = raw(EN, donors[0] - 1); DP = pix(dd)
        x0, y0, x1, y1 = box
        for t, sx_, sy_ in layout(d):
            for yy in range(8):
                for xx in range(8):
                    k = (sx_ - 128 + xx, sy_ + yy)
                    if x0 <= k[0] < x1 and y0 <= k[1] < y1:
                        # 4-digit powers: digits at x 8-39 (8 px each); the background right of them is at x 42
                        cc = rgb(dp, DP[(42, k[1])] if cut and 31 <= k[0] <= 41 else DP[k])
                        if what == "power" and EREC(donors[0])[0] != e[0] and cc not in INK: cc = power_bg(e[0])[k]      # (its digits only)
                        d[t * 32 + yy * 8 + xx] = min(used, key=lambda v: sum((a - b) ** 2 for a, b in zip(pal_rgb[v], cc)))
        print("  %s digits from card %d%s" % (what, donors[0], " (last digit removed)" if cut else ""))
        if what == "power" and plus and not plus_face(donors[0]) and len(str(power)) == 4:
            # (e.g. 1500+: no DM3 face has it) the "+" (right of the 4 digits, x 40+) from a 4-digit face with one
            src = [i for i in [frame] + DM3IDS if EREC(i)[5] != 5 and EREC(i)[2] != 1 and plus_face(i)
                   and len(str(EPOW(i))) == 4 and EREC(i)[0] == e[0]]
            if src:
                sd, sp = raw(EN, src[0] - 1); SP = pix(sd)
                for t, sx_, sy_ in layout(d):
                    for yy in range(8):
                        for xx in range(8):
                            k = (sx_ - 128 + xx, sy_ + yy)
                            if 40 <= k[0] < x1 and y0 <= k[1] < y1:
                                cc = rgb(sp, SP[k])
                                d[t * 32 + yy * 8 + xx] = min(used, key=lambda v: sum((a - b) ** 2 for a, b in zip(pal_rgb[v], cc)))
                print("  power '+' from card %d" % src[0])

CIVRGB = [(232, 206, 110), (60, 130, 215), (110, 80, 135), (215, 70, 45), (70, 160, 70)]   # light water dark fire nature
def placeholder(c):
    """the shareable build's picture: the civilization colour(s) from top left to bottom right, lighter at the top,
    with a large "?" (drawn at the wiki scan size, so the crops of the faces and small pictures stay the same)"""
    from PIL import ImageDraw, ImageFont
    civs = c.get("civs") or [c.get("civ", EREC(c["base"])[0])]
    x0, y0, x1, y1 = art_window(c)[1]; w, h = x1 - x0, y1 - y0
    yy, xx = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]
    u = (xx + 0.7 * yy) / 1.7 * (len(civs) - 1)
    cols = np.array([CIVRGB[v] for v in civs], float)
    i = np.minimum(u.astype(int), max(0, len(civs) - 2)); f = np.clip(u - i, 0, 1)
    base = cols[i] * (1 - f[..., None]) + cols[np.minimum(i + 1, len(civs) - 1)] * f[..., None]
    shade = (1.25 - 0.6 * yy)[..., None]
    art = np.clip(base * shade, 0, 255).astype(np.uint8)
    im = Image.new("RGB", (735, 1037), (0, 0, 0)); im.paste(Image.fromarray(art), (x0, y0))
    dr = ImageDraw.Draw(im); font = ImageFont.truetype("arialbd.ttf", 330)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 10
    dr.text((cx + 10, cy + 10), "?", font=font, fill=(25, 25, 30), anchor="mm")
    dr.text((cx, cy), "?", font=font, fill=(250, 248, 240), anchor="mm")
    return im
NOART = []
def load_art(c):
    if SHARE or c.get("art") == "?": return placeholder(c)
    if not c.get("art"):      # (old_edits.json without an own picture) the art window of the card's face in the full build
        d_, pal_ = raw(EN, c["id"] - 1); (x0, y0, w, h), wbox, _ = art_window(c)
        im = Image.new("RGB", (w, h))
        for (x, y), v in pix(d_).items():
            if x0 <= x < x0 + w and y0 <= y < y0 + h: im.putpixel((x - x0, y - y0), rgb(pal_, v))
        card = Image.new("RGB", (735, 1037))
        card.paste(im.resize((wbox[2] - wbox[0], wbox[3] - wbox[1]), Image.NEAREST), wbox[:2])
        return card
    fn = os.path.join(D, "wiki_art", c["art"])
    if not os.path.exists(fn):   # no picture file (a copy of the project without pictures): the placeholder, and a count
        NOART.append(c["id"]); return placeholder(c)
    im = Image.open(fn).convert("RGB"); box = art_window(c)[1]; o = WIKI_BOX if box == WIKI_BOX_SP else WIKI_BOX_SP
    b = im.getbbox() if im.size == (735, 1037) else None      # on an empty card in the other window (the card was a creature / a spell then)
    if b and o[0] <= b[0] and b[1] >= o[1] and b[2] <= o[2] and b[3] <= o[3] and not (b[0] >= box[0] and b[2] <= box[2]): im = im.crop(o)
    if abs(im.size[0] / im.size[1] - 735 / 1037) > 0.03:      # not a card scan: fitted to the picture window (as card_editor.pyw as_scan)
        bw, bh = box[2] - box[0], box[3] - box[1]; w, h = im.size
        if w * bh > h * bw: nw = h * bw // bh; im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else: nh = w * bh // bw; im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        card = Image.new("RGB", (735, 1037), (0, 0, 0)); card.paste(im.resize((bw, bh), Image.LANCZOS), box[:2]); im = card
    return im
ICON = [(16, 1), (13, 2), (13, 3), (12, 4), (28, 0), (12, 2), (17, 6), (8, 2)]   # abilities with a face icon (gen_spec.py)
# Creatures whose picture sticks out of its window (measured on the faces; 403: the survivor mark at the left edge). A new
# picture would leave pieces of theirs around it, so they are no frames. Evolution creatures are none either: their star
# (left edge) comes from STAR (one face per civilization) onto the frame of an evolution card (patch_marks).
POPOUT = {1, 2, 25, 26, 49, 50, 73, 74, 97, 98, 121, 133, 145, 157, 169, 181, 193, 205, 217, 229, 241, 256, 266, 281, 291, 301,
          313, 325, 337, 349, 361, 362, 385, 386, 403, 409, 410, 433, 434, 457, 458, 481, 493, 505, 517, 529, 541, 553, 565, 577,
          589, 601, 613, 625, 637, 649, 665, 666, 667, 671, 672, 674, 675}
STAR_BOX, STAR = (5, 88, 14, 104), {0: 365, 1: 138, 2: 413, 3: 438, 4: 461}
# the ability icons under the picture, in this order: the box of the first, each next one 16 further
ICON_BOX = (15, 99, 31, 113)
FACE_ICONS = [(12, 4), (28, 0), (16, 1), (12, 2), (13, 2), (13, 3), (17, 6), (13, 0)]
face_icons = lambda r: [v for v in FACE_ICONS if r[v[0]] >> v[1] & 1 and (v == (28, 0)) == (r[2] == 1)]
# faces with an icon that is not in the card's flags (blocker 321, 543 / slayer 330, 335, against some cards only)
HALF_ICON = {321, 330, 335, 543}
def frame_cards(spell, civ, own=None):
    """the cards whose face can be the frame of a new face; own: the card whose effect it has"""
    from face import odd_icon
    return [i for i in DM3IDS if EREC(i)[2] == (1 if spell else 0) and EREC(i)[0] == civ and EREC(i)[5] != 5
            and i not in POPOUT and (i not in HALF_ICON or i == own) and not odd_icon(i, "\U0001F441\u263A")]
def copy_pixels(d, pal, donor, box, inside, dx=0, mark=False):
    """the pixels box (x0, y0, x1, y1 exclusive) of card donor's face into the face d, dx further right; mark: only the icon
    in the box (its outline is dark). Colours the frame lacks take the place of colours that only its picture uses"""
    dd, dp = raw(EN, donor - 1); DP = pix(dd); x0, y0, x1, y1 = box
    dark = np.array([[sum(rgb(dp, DP[x, y])) < 200 for x in range(x0, x1)] for y in range(y0, y1)])
    acc = np.logical_or.accumulate
    icon = acc(dark, 0) & acc(dark[::-1], 0)[::-1] & acc(dark, 1) & acc(dark[:, ::-1], 1)[:, ::-1]
    pal_rgb = {v: rgb(pal, v) for v in {v for k, v in pix(d).items() if not inside(k)} - {0}}
    free = [v for v in range(1, 112) if v not in pal_rgb]
    for t, sx_, sy_ in layout(d):
        for yy in range(8):
            for xx in range(8):
                x, y = sx_ - 128 + xx - dx, sy_ + yy
                if x0 <= x < x1 and y0 <= y < y1 and (icon[y - y0, x - x0] or not mark):
                    v0 = DP[x, y]; cc = rgb(dp, v0)        # (0: outside the card)
                    dist = lambda v: sum((a - b) ** 2 for a, b in zip(pal_rgb[v], cc))
                    v = v0 and min(pal_rgb, key=dist)
                    if v and dist(v) > 800 and free:
                        v = free.pop(); pal_rgb[v] = cc; pal[2 * v:2 * v + 2] = dp[2 * v0:2 * v0 + 2]
                    d[t * 32 + yy * 8 + xx] = v
def patch_marks(d, pal, frame, e, inside):
    """the evolution star and the ability icons of the new record e, where the frame card has none or others"""
    from face import odd_icon
    if e[2] == 2 and EREC(frame)[2] != 2: copy_pixels(d, pal, STAR[e[0]], STAR_BOX, inside)
    have, want = face_icons(EREC(frame)), face_icons(e)
    if have == want: return
    def donor(icons, civs):         # a face that shows only these icons
        return min((i for i in DM3IDS if EREC(i)[2] == (1 if e[2] == 1 else 0) and EREC(i)[5] != 5 and EREC(i)[0] in civs
                    and face_icons(EREC(i)) == icons and not odd_icon(i, "\U0001F441")), key=lambda i: (i in POPOUT, EREC(i)[0] != e[0], i))
    for n in range(max(len(have), len(want))):
        copy_pixels(d, pal, donor([], [e[0]]), ICON_BOX, inside, 16 * n)
        if n < len(want): copy_pixels(d, pal, donor(want[n:n + 1], range(5)), ICON_BOX, inside, 16 * n, True)
def share_frame(f, e, plus):
    """a frame card with a picture that sticks out or a survivor mark, or one whose face is not its own in the ROM without DM2
    pictures -> the DM3 card of the same civilization and type with the closest face icons (as add_cards.py chooses frames)"""
    from face import odd_icon
    if f in DM3IDS and f not in POPOUT and not odd_icon(f, "\U0001F441\u263A"): return f
    ic = lambda r: tuple(r[o] >> b & 1 for o, b in ICON)
    near = frame_cards(EREC(f)[2] == 1, EREC(f)[0])
    pw = struct.unpack_from("<H", e, 6)[0]
    return min(near, key=lambda i: (sum(a != b for a, b in zip(ic(EREC(i)), ic(e))), odd_icon(i), plus_face(i) != bool(plus),
                                    EREC(i)[3] != e[3], (EPOW(i) != pw) * 2))

def nearest(px, cols):
    """for every pixel the index of the nearest colour (the first one if several are equally near)"""
    d = (px[:, :1] - cols[:, 0]) ** 2; d += (px[:, 1:2] - cols[:, 1]) ** 2; d += (px[:, 2:] - cols[:, 2]) ** 2
    return d.argmin(1)
def means(px, lab, cols):
    """k-means step: every colour cols[k] becomes the mean of the pixels with label k (labels < 0: none of these)"""
    px, lab = px[lab >= 0], lab[lab >= 0]; n = np.bincount(lab, minlength=len(cols)); u = n > 0
    for a in range(3): cols[u, a] = np.bincount(lab, px[:, a], len(cols))[u] / n[u]

def face_for(c):
    """compose the card face: the frame card's face + the wiki art in the window (+ cost / power digits);
    returns (image 16 KB, palette)"""
    frame = c.get("frame", c["base"])
    d, pal = raw(EN, frame - 1); pal = bytearray(pal); e = rom[DB + 32 * c["id"]:DB + 32 * c["id"] + 32]
    (x0, y0, w, h), wbox, inside = art_window(c)
    patch_digits(d, pal, frame, e, c.get("plus")); patch_marks(d, pal, frame, e, inside)
    P_ = pix(d)
    fixed = sorted(set(v for k, v in P_.items() if not inside(k)) | {0})
    col15 = lambda v: struct.unpack_from("<H", pal, 2 * v)[0] & 0x7FFF
    fixed_rgb = np.array([[(col15(v) & 31) * 8, (col15(v) >> 5 & 31) * 8, (col15(v) >> 10 & 31) * 8] for v in fixed], float)
    im = load_art(c)
    sx, sy = im.size[0] / 735, im.size[1] / 1037
    art = np.array(im.crop((wbox[0] * sx, wbox[1] * sy, wbox[2] * sx, wbox[3] * sy))
                   .resize((w, h), Image.LANCZOS), float).reshape(-1, 3)
    free = [v for v in range(1, 112) if v not in fixed]
    # k-means for the free entries; the frame colours stay and may be used by the art too
    rng = np.random.default_rng(1)
    newc = art[rng.choice(len(art), len(free), replace=False)].copy()
    for _ in range(25):
        allc = np.vstack([fixed_rgb[1:], newc])
        means(art, nearest(art, allc) - (len(fixed) - 1), newc)
    allc = np.vstack([fixed_rgb[1:], newc])
    lab = nearest(art, allc)
    idx = fixed[1:] + free
    newpal = bytearray(pal[:224])
    for v, cc in zip(free, newc):
        r, g, b = (int(round(x / 8)) for x in np.clip(cc, 0, 255)); r, g, b = min(r, 31), min(g, 31), min(b, 31)
        struct.pack_into("<H", newpal, 2 * v, r | g << 5 | b << 10)
    # pixels of the window
    for t, sx_, sy_ in layout(d):
        for yy in range(8):
            for xx in range(8):
                k = (sx_ - 128 + xx, sy_ + yy)
                if inside(k): d[t * 32 + yy * 8 + xx] = idx[lab[(k[1] - y0) * w + (k[0] - x0)]]
    return d, bytes(newpal)

MULTI_STYLE = os.environ.get("NC_MULTI_STYLE", "gradient")   # multicolored faces: "gradient" (default) or "bands"
def multi_face(c):
    """multicolored card: the face of each civilization's frame card (with its digits) in vertical bands, the wiki
    art in the window, all reduced to one 111-colour palette"""
    civs = c["civs"]; n = len(civs)
    e0 = bytes(rom[DB + 32 * c["id"]:DB + 32 * c["id"] + 32])
    (x0, y0, w, h), wbox, inside = art_window(c)
    layers = []
    for civ, frame in zip(civs, c["frames"]):
        d_, pal_ = raw(EN, frame - 1); pal_ = bytearray(pal_)
        e = bytearray(e0); e[0] = civ
        patch_digits(d_, pal_, frame, bytes(e), c.get("plus")); patch_marks(d_, pal_, frame, e, inside)
        layers.append((pix(d_), pal_))
    im = load_art(c)
    sx, sy = im.size[0] / 735, im.size[1] / 1037
    art = np.array(im.crop((wbox[0] * sx, wbox[1] * sy, wbox[2] * sx, wbox[3] * sy))
                   .resize((w, h), Image.LANCZOS), float)
    keys = sorted(layers[0][0]); rgbs = []; zero = []
    for k in keys:
        if inside(k): rgbs.append(art[k[1] - y0, k[0] - x0]); zero.append(False); continue
        if MULTI_STYLE == "bands":
            band = min(n - 1, k[0] * n // 104)
            P_, pal_ = layers[band]
            v = P_[k]; zero.append(v == 0); rgbs.append(np.array(rgb(pal_, v), float))
            continue
        # "gradient" (like the TCG cards): the frames blend along the diagonal, top left -> bottom right
        u = (k[0] / 104 + 0.7 * k[1] / 147) / 1.7 * (n - 1)
        i = min(int(u), n - 2); f = u - i
        f = min(1.0, max(0.0, (f - 0.25) / 0.5)); f = f * f * (3 - 2 * f)
        v0, v1 = layers[i][0][k], layers[i + 1][0][k]
        zero.append(v0 == 0 and v1 == 0)
        rgbs.append((1 - f) * np.array(rgb(layers[i][1], v0), float) + f * np.array(rgb(layers[i + 1][1], v1), float))
    X = np.array(rgbs); use = X[[not z for z in zero]]
    rng = np.random.default_rng(1)
    C = use[rng.choice(len(use), 111, replace=False)].copy()
    for _ in range(20):
        means(use, nearest(use, C), C)
    lab = nearest(X, C)
    d, pal = raw(EN, c["frames"][0] - 1)
    newpal = bytearray(pal[:224])
    for j in range(111):
        r, g, b = (min(31, int(round(x / 8))) for x in np.clip(C[j], 0, 255))
        struct.pack_into("<H", newpal, 2 * (j + 1), r | g << 5 | b << 10)
    val = {k: (0 if z else 1 + int(l)) for k, z, l in zip(keys, zero, lab)}
    for t, sx_, sy_ in layout(d):
        for yy in range(8):
            for xx in range(8):
                k = (sx_ - 128 + xx, sy_ + yy)
                if k in val: d[t * 32 + yy * 8 + xx] = val[k]
    return d, bytes(newpal)

import cardface_gfx as cf
def named_face(c, d, pal):
    """draw the English name with cardface_gfx.process on a scratch copy of the full build"""
    tmp = bytearray(EN) + b"\xFF" * 0x100000
    a = 0x1000000; cd = compress(bytes(d))
    tmp[a:a + 512] = bytes(pal) + struct.pack("<H", 0x7C1F) * 144
    tmp[a + 512:a + 512 + len(cd)] = cd
    frame = c.get("frame", c["base"])
    struct.pack_into("<II", tmp, cf.TABLE + 8 * (frame - 1), 0x08000000 + a + 512, 0x08000000 + a)
    r = cf.process(tmp, frame - 1, c["name"])
    assert r, "cardface process failed for %s" % c["name"]
    return r[2]

def text_ptr(s):
    b = insert.encode(s) + b"\xFC"
    p = alloc(len(b), 1); rom[p:p + len(b)] = b
    return 0x08000000 + p


# ------------------------------------------------------------------ small duel picture + list thumbnail
import oldart_gfx as oa
from lzscan import lz77 as _lz
# the colours of the duel screen's BG palette that the small pictures use: duel_colours.json {index: 15-bit colour}
# (taken from the whole palette of a save state, work/duel_bgpal.bin, which is used instead when it is there)
if os.path.exists(os.path.join(D, "work", "duel_bgpal.bin")): DUELPAL = open(os.path.join(D, "work", "duel_bgpal.bin"), "rb").read()
else:
    DUELPAL = bytearray(512)
    for _k, _v in json.load(open(os.path.join(D, "duel_colours.json"))).items(): struct.pack_into("<H", DUELPAL, 2 * int(_k), _v)
_used = set()
for k in range(361, 696):
    _used |= set(_lz(EN, struct.unpack_from("<I", EN, 0x256E24 + 4 * k)[0] - 0x08000000)[0])
SMALL_IDX = sorted(_used)
# bytes that are transparent (0) in all of DM3's own small pictures (361-695): the margins where the card's frame
# shows (piece 0: the top 4 rows, the right column, 3 columns left of the lower half; the turned pieces likewise)
_sm = [_lz(EN, struct.unpack_from("<I", EN, 0x256E24 + 4 * k)[0] - 0x08000000)[0] for k in range(361, 696)]
SMALL_CLEAR = [j for j in range(960) if all(d_[j] == 0 for d_ in _sm)]
SMALL_RGB = np.array([[(c & 31) * 8, (c >> 5 & 31) * 8, (c >> 10 & 31) * 8]
                      for c in (struct.unpack_from("<H", DUELPAL, 2 * v)[0] for v in SMALL_IDX)], float)
def small_for(c):
    """960 bytes: piece 0 = the 24 x 16 hand picture (tiles 0-1 top right, 2-4 bottom; the top-left 8 x 8 is the
    cost box); pieces 1 / 2 = the same picture turned 90 degrees clockwise / anticlockwise (tapped cards), placed one
    row lower (analysis: 70 of 70 DM3 cards follow this exactly). The source is 26 x 16 (one extra column each side)."""
    im = load_art(c); wbox = art_window(c)[1]
    sx, sy = im.size[0] / 735, im.size[1] / 1037
    x0, y0, x1, y1 = (wbox[0] * sx, wbox[1] * sy, wbox[2] * sx, wbox[3] * sy)
    # "small": [left, top, width] as fractions of the art window (the game's own small pictures are close-ups of
    # the creature); the height follows from the 26:16 shape. Default: the middle three quarters.
    # (the placeholder picture always takes the default: a close-up would cut its "?")
    fl, ft, fw = [0.12, 0.17, 0.76] if SHARE or c.get("art") == "?" else c.get("small", [0.12, 0.17, 0.76])
    w_ = (x1 - x0) * fw; h_ = w_ * 16 / 26; l_ = x0 + (x1 - x0) * fl; t_ = y0 + (y1 - y0) * ft
    from PIL import ImageOps, ImageEnhance
    sm = im.crop((l_, t_, l_ + w_, t_ + h_)).resize((26, 16), Image.LANCZOS)
    sm = ImageEnhance.Color(ImageOps.autocontrast(sm, cutoff=2)).enhance(1.4)   # tiny sprites need more contrast
    src = np.array(sm, float)
    A = np.array(SMALL_IDX)[((src.reshape(-1, 1, 3) - SMALL_RGB[None]) ** 2).sum(2).argmin(1)].reshape(16, 26)
    a = A[:, 1:25]
    out = bytearray()
    for y, x in ((0, 8), (0, 16), (8, 0), (8, 8), (8, 16)): out += bytes(a[y:y + 8, x:x + 8].astype(np.uint8).ravel())
    for rot, pos in ((-1, ((1, 0), (9, 0), (9, 8), (17, 0), (17, 8))), (1, ((1, 0), (1, 8), (9, 0), (9, 8), (17, 8)))):
        J = np.rot90(A, rot)                       # 26 x 16; row r + 1 = row r of the 24-column picture turned
        for y, x in pos: out += bytes(J[y + 1:y + 9, x:x + 8].astype(np.uint8).ravel())
    assert len(out) == 960
    for j in SMALL_CLEAR: out[j] = 0          # keep DM3's transparent margins (the frame shows there)
    return bytes(out)
def thumb_for(c, small):
    """List thumbnail. A multicolored card: the left half (with the cost box) in its first civilization's frame, the
    right half (x >= 12) in the second's."""
    t = bytearray(thumb_civ(c, small, None))
    civs = c.get("civs", [])
    if len(civs) > 1:
        first = rom[DB + 32 * c["id"]]
        t2 = thumb_civ(c, small, [v for v in civs if v != first][0])
        for y in range(16):
            for x in range(12, 24): t[oa.th_off(x, y)] = t2[oa.th_off(x, y)]
    return bytes(t)
def thumb_civ(c, small, civ):
    e = bytearray(rom[DB + 32 * c["id"]:DB + 32 * c["id"] + 32])
    if civ is not None: e[0] = civ
    key = (1 if e[2] == 1 else 0, e[0], e[3])
    tpl = None
    for model in [i for i in DM3IDS if (1 if EREC(i)[2] == 1 else 0, EREC(i)[0], EREC(i)[3]) == key]:
        try: tpl, _ = oa.thumb_templates(EN, [model]); break     # (a card that is the only model of its cost fails)
        except SystemExit: continue
    if tpl is None:      # no DM3 card of that type / civilization / cost: the nearest cost (its cost digit shows)
        near = sorted((i for i in DM3IDS if (1 if EREC(i)[2] == 1 else 0, EREC(i)[0]) == key[:2]),
                      key=lambda i: abs(EREC(i)[3] - key[2]))
        for model in near:
            try: tpl, _ = oa.thumb_templates(EN, [model]); key = (key[0], key[1], EREC(model)[3]); break
            except SystemExit: continue
        print("  thumbnail: no %s model, cost %d used" % (key[:2], key[2]))
    t = bytearray(tpl[key])
    want = e[3]
    if key[2] != want:       # the cost digit (x 2-5, y 1-5 of the top-left tile) from a card of that cost, any civilization
        for m2 in sorted((i for i in DM3IDS if EREC(i)[3] == want), key=lambda i: (1 if EREC(i)[2] == 1 else 0) != key[0]):
            try: tpl2, _ = oa.thumb_templates(EN, [m2])
            except SystemExit: continue
            src = tpl2[(1 if EREC(m2)[2] == 1 else 0, EREC(m2)[0], want)]
            for y in range(1, 6):
                for x in range(2, 6): t[oa.th_off(x, y)] = src[oa.th_off(x, y)]
            print("  thumbnail: cost digit %d from card %d" % (want, m2)); break
    for dst, src_ in oa.ART_MAP[key[0]]: t[dst] = small[src_]
    return bytes(t)

ART = [0x1100000]
WIDTHS = {int(k, 16): v for k, v in json.load(open(os.path.join(P, "build", "en_widths.json"))).items()}
def check_rules(c):
    """a rules line is 12 pixels + its letters; from 217 on (DM3's widest has 216) it can run under the scroll arrow, except
    the first line"""
    for ln in c["rules"][1:]:
        w = 12 + sum(WIDTHS.get(ord(ch), 12) for ch in (ln[3:] if ln[:1] == "#" else ln.lstrip("*")))
        if w > 216: print("warning: card %d %s: the rules line \"%s\" is %d pixels too wide" % (c["id"], c["full"], ln, w - 216))
for c in CARDS:
    i, b = c["id"], c["base"]
    # record
    rec = bytearray(rom[DB + 32 * b:DB + 32 * b + 32])
    for k, off in (("civ", 0), ("race", 1), ("cost", 3), ("rarity", 5)):
        if k in c: rec[off] = c[k]
    if "power" in c: struct.pack_into("<H", rec, 6, c["power"])
    for o, bit in c.get("or_bits", []): rec[o] |= 1 << bit          # abilities that are record flags (compose.py)
    for o, bit in c.get("clear_bits", []): rec[o] &= ~(1 << bit) & 0xFF   # flags of the base card it lacks
    rom[DB + 32 * i:DB + 32 * i + 32] = rec
    # names and rules text (the base card's rules text)
    card_text(SHORT, i, text_ptr(c["name"])); card_text(FULL, i, text_ptr(c["full"]))
    card_text(RULES, i, card_text_of(RULES, b))
    rom[SCR + 4 * i:SCR + 4 * i + 4] = rom[SCR + 4 * b:SCR + 4 * b + 4]
    if rec[2] != 1: rom[SCR + 4 * i + 2] = 1 if c.get("plus") else 0        # the "+" after the power (card detail)
    if "rules" in c:        # own rules text: lines, scroll = 16 per line past 3
        check_rules(c); t = b""
        for k, ln in enumerate(c["rules"]):     # "*" opens a new bullet paragraph, "#7f" an icon line (f2 7f)
            if ln[:1] == "#":
                t += (b"" if k == 0 else b"\xfa") + b"\xf2" + bytes.fromhex(ln[1:3]) + insert.encode(ln[3:])
            else:
                t += (b"\xa5" if k == 0 else b"\xfa\xa5" if ln[:1] == "*" else b"\xfa\x00") + insert.encode(ln.lstrip("*"))
        p = alloc(len(t) + 1, 1); rom[p:p + len(t) + 1] = t + b"\xfc"
        card_text(RULES, i, 0x08000000 + p)
        rom[SCR + 4 * i] = 16 * max(0, len(c["rules"]) - 3)
    rom[NUM + 9 * i:NUM + 9 * i + 9] = c["number"].encode("ascii")[:7].ljust(7) + b"\xFF\x00"
    rom[FLAG + i] = rom[FLAG + b]
    small = small_for(c)
    for data_, table_ in ((small, SMALL + 4 * i), (thumb_for(c, small), THUMB + 4 * (i - 1))):
        cd_ = compress(data_); q = alloc(len(cd_)); rom[q:q + len(cd_)] = cd_
        struct.pack_into("<I", rom, table_, 0x08000000 + q)
    if os.environ.get("NC_SMALL_DEBUG"):
        # test pattern: tile k of the 15 gets its own colour, the diagonal and the top-left pixel are black
        import random
        cols = [0x10, 0x14, 0x18, 0x1C, 0x20, 0x24, 0x28, 0x2C, 0x30, 0x34, 0x38, 0x3C, 0x40, 0x44, 0x48]
        sd = bytearray(960)
        for k in range(15):
            for y in range(8):
                for x in range(8):
                    sd[k * 64 + y * 8 + x] = 0x01 if (x == y or (x < 2 and y < 2)) else cols[k]
        csd = compress(bytes(sd)); q = alloc(len(csd)); rom[q:q + len(csd)] = csd
        struct.pack_into("<I", rom, SMALL + 4 * i, 0x08000000 + q)
    # card face
    if c.get("frame") == "auto" or c.get("frames") == "auto":      # card_editor.pyw: the frame card(s) by civilization
        e_ = bytes(rom[DB + 32 * i:DB + 32 * i + 32])
        from face import odd_icon as _odd
        def auto_frame(civ_):
            ic = lambda r: tuple(r[o] >> b_ & 1 for o, b_ in ICON)
            near = frame_cards(e_[2] == 1, civ_, c.get("effect", b))
            pw = struct.unpack_from("<H", e_, 6)[0]
            return min(near, key=lambda k: (sum(x != y for x, y in zip(ic(EREC(k)), ic(e_))), _odd(k),
                                            plus_face(k) != bool(c.get("plus")), EREC(k)[3] != e_[3], (EPOW(k) != pw) * 2))
        c = dict(c, frame=auto_frame(e_[0]))
        if len(c.get("civs", [])) > 1: c["frames"] = [auto_frame(v) for v in c["civs"]]
    e_ = bytes(rom[DB + 32 * i:DB + 32 * i + 32])
    c = dict(c, frame=share_frame(c.get("frame", b), e_, c.get("plus")))
    if "frames" in c: c["frames"] = [share_frame(f_, e_, c.get("plus")) for f_ in c["frames"]]
    d, pal = multi_face(c) if len(c.get("civs", [])) > 1 else face_for(c)
    data = named_face(c, d, pal)
    cd = compress(bytes(data))
    p = ART[0]; rom[p:p + 224] = pal; img = p + 224; rom[img:img + len(cd)] = cd
    ART[0] = (img + len(cd) + 3) & ~3
    struct.pack_into("<II", rom, PAIRS + 8 * (i - 1), 0x08000000 + img, 0x08000000 + p)
    print("card %d %s: face %d bytes" % (i, c["name"], len(cd)))

# ------------------------------------------------------------------ edited DM3 cards (old_edits.json, card_editor.pyw)
# [{"id": 1-695, "name", "full" (always), optional "civ" / "race" / "cost" / "power" / "rarity" / "or_bits" /
# "clear_bits" / "rules" / "plus" / "art" / "small" as in cards_spec.json}]: the card's own record with the overrides,
# its texts, a new face (frame = itself, or "auto" after a civilization / ability change; the picture = "art" or its
# own), list thumbnail, small duel picture (only with "art") and list row (with the new cards' rows below). What the
# card does is not changed (the engine goes by the card id). Not in the share build.
OLDF = os.environ.get("NC_OLD") or os.path.join(D, "old_edits.json")
OLD = json.load(open(OLDF, encoding="utf-8")) if os.path.exists(OLDF) and not SHARE and not os.environ.get("NC_NO_OLD") else []
# NC_FILL_OLD=1 (share build on the ROM without Duel Masters 2 pictures): the cards of sets 1-5 that have no picture of
# their own there (they share the card back) get a face like the new cards' - a frame of their civilization, name,
# cost, power and the placeholder picture - with small duel picture and list thumbnail. Texts and records stay.
if FILL:
    import io as _io, contextlib as _cl
    sys.path.insert(0, os.path.join(P, "analysis", "abilities"))
    with _cl.redirect_stdout(_io.StringIO()):
        from cardtab import NAME as _NAME
    for c in OLD:                     # an edited old card without a picture of its own: the placeholder, a frame of its kind
        if c["id"] not in DM3IDS:
            c["frame"] = "auto"
            if not c.get("art"): c["art"] = "?"
    _have = {c["id"] for c in OLD}
    OLD = OLD + [{"id": i, "name": _NAME[i], "full": _NAME[i], "art": "?", "frame": "auto", "fill": True} for i in range(1, 696)
                 if i not in DM3IDS and i not in _have]
    if os.environ.get("NC_FILL_ONLY"): OLD = [c for c in OLD if not c.get("fill") or str(c["id"]) in os.environ["NC_FILL_ONLY"].split(",")]
    print("filler faces for %d cards without a picture of their own" % sum(1 for c in OLD if c.get("fill")))
check_letters([c for c in OLD if not c.get("fill")])
for c in OLD:
    i = c["id"]; assert 1 <= i <= 695 and "civs" not in c, c
    c["base"] = i
    if isinstance(c.get("race"), str): c["race"] = ALL_RACES.index(c["race"]) + 1
    rec = bytearray(rom[DB + 32 * i:DB + 32 * i + 32]); rec0 = bytes(rec)
    for k, off in (("civ", 0), ("race", 1), ("cost", 3), ("rarity", 5)):
        if k in c: rec[off] = c[k]
    if "power" in c: struct.pack_into("<H", rec, 6, c["power"])
    for o, bit in c.get("or_bits", []): rec[o] |= 1 << bit
    for o, bit in c.get("clear_bits", []): rec[o] &= ~(1 << bit) & 0xFF
    rom[DB + 32 * i:DB + 32 * i + 32] = rec
    if not c.get("fill"): card_text(SHORT, i, text_ptr(c["name"])); card_text(FULL, i, text_ptr(c["full"]))
    if "plus" in c and rec[2] != 1: rom[SCR + 4 * i + 2] = 1 if c["plus"] else 0
    if "rules" in c:
        check_rules(c); t = b""
        for k, ln in enumerate(c["rules"]):
            if ln[:1] == "#":
                t += (b"" if k == 0 else b"\xfa") + b"\xf2" + bytes.fromhex(ln[1:3]) + insert.encode(ln[3:])
            else:
                t += (b"\xa5" if k == 0 else b"\xfa\xa5" if ln[:1] == "*" else b"\xfa\x00") + insert.encode(ln.lstrip("*"))
        p = alloc(len(t) + 1, 1); rom[p:p + len(t) + 1] = t + b"\xfc"
        card_text(RULES, i, 0x08000000 + p)
        rom[SCR + 4 * i] = 16 * max(0, len(c["rules"]) - 3)
    if c.get("art"):
        small = small_for(c)
        cd_ = compress(small); q = alloc(len(cd_)); rom[q:q + len(cd_)] = cd_
        struct.pack_into("<I", rom, SMALL + 4 * i, 0x08000000 + q)
    else:
        small = _lz(bytes(rom), u32(SMALL + 4 * i) - 0x08000000)[0]
    cd_ = compress(thumb_for(c, small)); q = alloc(len(cd_)); rom[q:q + len(cd_)] = cd_
    struct.pack_into("<I", rom, THUMB + 4 * (i - 1), 0x08000000 + q)
    if rec[0] != rec0[0] or any(rec[o] != rec0[o] for o, _ in ICON) or (c.get("art") and i in POPOUT): c["frame"] = "auto"
    if c.get("frame") == "auto":
        e_ = bytes(rec)
        from face import odd_icon as _odd
        ic = lambda r: tuple(r[o] >> b_ & 1 for o, b_ in ICON)
        near = frame_cards(e_[2] == 1, e_[0], i)
        c["frame"] = min(near, key=lambda k: (sum(x != y for x, y in zip(ic(EREC(k)), ic(e_))), _odd(k),
                                              plus_face(k) != bool(c.get("plus", plus_face(i))), EREC(k)[3] != e_[3],
                                              (EPOW(k) != struct.unpack_from("<H", e_, 6)[0]) * 2))
    c.setdefault("plus", plus_face(i))
    d, pal = face_for(c)
    data = named_face(c, d, pal)
    cd = compress(bytes(data))
    p = ART[0]; rom[p:p + 224] = pal; img = p + 224; rom[img:img + len(cd)] = cd
    ART[0] = (img + len(cd) + 3) & ~3
    struct.pack_into("<II", rom, PAIRS + 8 * (i - 1), 0x08000000 + img, 0x08000000 + p)
    print("old card %d %s: face %d bytes (frame %d)" % (i, c["name"], len(cd), c.get("frame", i)))

# ------------------------------------------------------------------ effect ids
# A new card that copies a DM3 card's abilities runs that card's effect code: the engine's effect-id routine
# (0x0802F7C8) and three direct loads that feed card-id dispatchers map its id to "effect" (default: base).
ALIAS = alloc(2 * (NC_MAXID - 696), 4)
rom[ALIAS:ALIAS + 2 * (NC_MAXID - 696)] = b"\0" * (2 * (NC_MAXID - 696))
for c in CARDS:
    struct.pack_into("<H", rom, ALIAS + 2 * (c["id"] - 697), c.get("effect", c["base"]))
# Wave Striker: per id 0 / 0xFF (Wave Striker) / slot + 1 of an upgraded record (spec "ws": true, "ws_on":
# {"or_bits": [...], "power_add": n}); newcards.asm nc_dbrec returns it while the owner has 3+ Wave Strikers out
WS = alloc(NC_MAXID - 696, 4); rom[WS:WS + NC_MAXID - 696] = b"\0" * (NC_MAXID - 696)
won = [c for c in CARDS if c.get("ws") and "ws_on" in c]
WSREC = alloc(32 * max(1, len(won)))
for c in CARDS:
    if c.get("ws"): rom[WS + c["id"] - 697] = 0xFF
for k, c in enumerate(won):
    r = bytearray(rom[DB + 32 * c["id"]:DB + 32 * c["id"] + 32])
    for o, b in c["ws_on"].get("or_bits", []): r[o] |= 1 << b
    struct.pack_into("<H", r, 6, struct.unpack_from("<H", r, 6)[0] + c["ws_on"].get("power_add", 0))
    rom[WSREC + 32 * k:WSREC + 32 * k + 32] = r; rom[WS + c["id"] - 697] = k + 1
# Silent Skill: per id 1 (newcards.asm nc_ss_untap / nc_ss_idle; the effect is the card's own "trig" entry)
SS = alloc(NC_MAXID - 696, 4); rom[SS:SS + NC_MAXID - 696] = b"\0" * (NC_MAXID - 696)
for c in CARDS:
    if c.get("ss"):                 # true or n: the skill can be used up to n times in a row
        assert "trig" in c, c["name"]
        rom[SS + c["id"] - 697] = int(c["ss"])
# "to shields": per id 1 = while its Silent Skill runs, "top card of the deck into the mana zone" goes to the
# shields instead (newcards.asm nc_tozone; spec "to_shields": true, "ss", a kind 2 action 8 "trig" entry)
TOSH = alloc(NC_MAXID - 696, 4); rom[TOSH:TOSH + NC_MAXID - 696] = b"\0" * (NC_MAXID - 696)
for c in CARDS:
    rom[TOSH + c["id"] - 697] = (1 if c.get("to_shields") else 0) | (2 if c.get("to_shields2") else 0) | (4 if c.get("to_shields1") else 0) | (8 if c.get("to_shields_any") else 0)
# "can't be chosen by the opponent" (Petrova's ability, id 601 in DM3's code): per id 1 (newcards.asm nc_ysw_on;
# spec "untgt": true)
UNTGT = alloc(NC_MAXID - 696, 4); rom[UNTGT:UNTGT + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("untgt"): rom[UNTGT + c["id"] - 697] = 1
# power bonuses: per id 8 bytes (newcards.asm nc_powbonus; spec "powb": [zone, side, tapped, flags, civilization
# mask, amount in 1000s]) and power-dependent breakers: per id u16 = the DM3 card whose breaker rule it takes (spec
# "brk_as": 630 double breaker at 6000+, 637 also triple at 15000+)
POWB = alloc(8 * (NC_MAXID - 696), 4); rom[POWB:POWB + 8 * (NC_MAXID - 696)] = bytes(8 * (NC_MAXID - 696))
BRK = alloc(2 * (NC_MAXID - 696), 4); rom[BRK:BRK + 2 * (NC_MAXID - 696)] = bytes(2 * (NC_MAXID - 696))
for c in CARDS:
    if c.get("powb"):
        assert len(c["powb"]) <= 8, "card %d: powb has more than 8 bytes" % c["id"]
        rom[POWB + 8 * (c["id"] - 697):POWB + 8 * (c["id"] - 697) + len(c["powb"])] = bytes(c["powb"])
    if c.get("brk_as"): struct.pack_into("<H", rom, BRK + 2 * (c["id"] - 697), c["brk_as"])
# "blocks if able": per id 1 (newcards.asm nc_blkcheck; spec "blkf": true)
BLKF = alloc(NC_MAXID - 696, 4); rom[BLKF:BLKF + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("blkf"): rom[BLKF + c["id"] - 697] = 1
# two-step summon effects: per id u16 = the effect alias of the second step (spec "effect2"; its entry "trig2")
ALIAS2 = alloc(2 * (NC_MAXID - 696), 4); rom[ALIAS2:ALIAS2 + 2 * (NC_MAXID - 696)] = bytes(2 * (NC_MAXID - 696))
for c in CARDS:
    if c.get("effect2"):
        assert "trig2" in c and "trig" in c, c["name"]
        struct.pack_into("<H", rom, ALIAS2 + 2 * (c["id"] - 697), c["effect2"])
# trigger conditions: per id bits (newcards.asm nc_cond; spec "need_blocker": 1 the first / 2 the second step needs
# a creature with blocker in the opponent's battle zone)
COND = alloc(NC_MAXID - 696, 4); rom[COND:COND + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("need_blocker"): rom[COND + c["id"] - 697] = int(c["need_blocker"])
# static ability grants: per id 4 bytes (newcards.asm nc_grant_update; spec "grant": [abilities 1 blocker / 2 slayer /
# 4 speed attacker, civilization mask, special 1 = Silent Skill creatures]) and power auras: per id 4 bytes (nc_auraof;
# spec "aura": [civilization mask (0 all), amount in 1000s, flags 1 not itself / 2 while attacking / 4 Wave Striker])
GRANT = alloc(4 * (NC_MAXID - 696), 4); rom[GRANT:GRANT + 4 * (NC_MAXID - 696)] = bytes(4 * (NC_MAXID - 696))
AURA = alloc(4 * (NC_MAXID - 696), 4); rom[AURA:AURA + 4 * (NC_MAXID - 696)] = bytes(4 * (NC_MAXID - 696))
for c in CARDS:
    if c.get("grant"):
        assert len(c["grant"]) <= 4, "card %d: grant has more than 4 bytes" % c["id"]
        rom[GRANT + 4 * (c["id"] - 697):GRANT + 4 * (c["id"] - 697) + len(c["grant"])] = bytes(c["grant"])
    if c.get("aura"):
        assert len(c["aura"]) <= 4, "card %d: aura has more than 4 bytes" % c["id"]
        rom[AURA + 4 * (c["id"] - 697):AURA + 4 * (c["id"] - 697) + len(c["aura"])] = bytes(c["aura"])
# "at the end of each of your turns, if this creature broke any shields that turn, return it to your hand": 1 byte
# per id (newcards.asm nc_brkmark / nc_grant_update; spec "brk_ret", with "effect": 452)
BRKRET = alloc(NC_MAXID - 696, 4); rom[BRKRET:BRKRET + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("brk_ret"): rom[BRKRET + c["id"] - 697] = 1
# shield-count conditions of summon effects: 1 byte per id (newcards.asm nc_trigcond; spec "shields_cond": ["me" /
# "opp", ">=" / "<=", n])
SHCOND = alloc(NC_MAXID - 696, 4); rom[SHCOND:SHCOND + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("shields_cond"):
        w_, op_, n_ = c["shields_cond"]
        rom[SHCOND + c["id"] - 697] = (0x80 if w_ == "opp" else 0) | (0x40 if op_ == "<=" else 0) | n_
# own power limit for DM3's "power 4000 or less" target filter: 1 byte per id, in 1000s (newcards.asm nc_powlim; spec
# "plim")
PLIM = alloc(NC_MAXID - 696, 4); rom[PLIM:PLIM + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("plim"): rom[PLIM + c["id"] - 697] = c["plim"]
# Silent Skill grants for this turn: 2 bytes per id (newcards.asm nc_st405 / TG_LIST; spec "ss_grant": [abilities
# 1 blocker / 2 slayer / 4 speed attacker / 16 double breaker / 32 can't be blocked, civilization mask])
SSGR = alloc(2 * (NC_MAXID - 696), 4); rom[SSGR:SSGR + 2 * (NC_MAXID - 696)] = bytes(2 * (NC_MAXID - 696))
for c in CARDS:
    if c.get("ss_grant"):
        assert len(c["ss_grant"]) == 2, "card %d: ss_grant needs 2 bytes" % c["id"]
        rom[SSGR + 2 * (c["id"] - 697):SSGR + 2 * (c["id"] - 697) + 2] = bytes(c["ss_grant"])
# spell numbers: 1 byte per id each (newcards.asm nc_spstep / nc_spfilt; spec "sp_step": counter steps for card 524's
# "+2000 until the end of the turn", "sp_filter": the search filter for card 120's deck search)
SPV = alloc(NC_MAXID - 696, 4); rom[SPV:SPV + NC_MAXID - 696] = bytes(NC_MAXID - 696)
SPF = alloc(NC_MAXID - 696, 4); rom[SPF:SPF + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("sp_step"): rom[SPV + c["id"] - 697] = c["sp_step"]
    if c.get("sp_filter"): rom[SPF + c["id"] - 697] = c["sp_filter"]
# extra target conditions: 2 bytes per id (newcards.asm nc_tfilt; spec "tcond": [flags 1 cost <= n / 2 non-evolution /
# 4 power <= n * 1000 / 8 the opponent's / 16 own, n])
TCOND = alloc(2 * (NC_MAXID - 696), 4); rom[TCOND:TCOND + 2 * (NC_MAXID - 696)] = bytes(2 * (NC_MAXID - 696))
for c in CARDS:
    if c.get("tcond"):
        assert len(c["tcond"]) <= 2, "card %d: tcond has more than 2 bytes" % c["id"]
        rom[TCOND + 2 * (c["id"] - 697):TCOND + 2 * (c["id"] - 697) + 2] = bytes(c["tcond"]) + bytes(2 - len(c["tcond"]))
# static abilities: 1 byte per id (newcards.asm; spec "stat": flags 1 Taunting Skyterror ...)
STAT = alloc(NC_MAXID - 696, 4); rom[STAT:STAT + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("stat"): rom[STAT + c["id"] - 697] = c["stat"]
STAT2 = alloc(NC_MAXID - 696, 4); rom[STAT2:STAT2 + NC_MAXID - 696] = bytes(NC_MAXID - 696)    # spec "stat2"
for c in CARDS:
    if c.get("stat2"): rom[STAT2 + c["id"] - 697] = c["stat2"]
STAT3 = alloc(NC_MAXID - 696, 4); rom[STAT3:STAT3 + NC_MAXID - 696] = bytes(NC_MAXID - 696)    # spec "stat3"
for c in CARDS:
    if c.get("stat3"): rom[STAT3 + c["id"] - 697] = c["stat3"]
STAT4 = alloc(NC_MAXID - 696, 4); rom[STAT4:STAT4 + NC_MAXID - 696] = bytes(NC_MAXID - 696)    # spec "stat4"
for c in CARDS:
    if c.get("stat4"): rom[STAT4 + c["id"] - 697] = c["stat4"]
# "has Dragon in its race": 1 byte per card id 0..NC_MAXID (newcards.asm nc_isdragon: Dolzark, Rollicking Totem)
_isdrg = lambda r_: bool(r_) and 0 < r_ <= len(ALL_RACES) and re.search(r"\bDragon\b", ALL_RACES[r_ - 1]) is not None
DRG = alloc(NC_MAXID + 1, 4); rom[DRG:DRG + NC_MAXID + 1] = bytes(NC_MAXID + 1)
for i_ in range(697):
    if _isdrg(rom[0x213EA0 + 32 * i_ + 1]): rom[DRG + i_] = 1
for c in CARDS:
    rom[DRG + c["id"]] = 1 if (_isdrg(c["race"] if isinstance(c["race"], int) else 0) or any(
        isinstance(c.get(k_), str) and re.search(r"\bDragon\b", c[k_]) for k_ in ("evo1", "evo2", "race2"))) else 0
RACE_CV = ALL_RACES.index("Cyber Virus") + 1
# second evolution race: 1 byte per id (newcards.asm nc_evocheck / nc_racematch; spec "evo2": race name or byte)
EVO2 = alloc(NC_MAXID - 696, 4); rom[EVO2:EVO2 + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("evo2"): rom[EVO2 + c["id"] - 697] = ALL_RACES.index(c["evo2"]) + 1 if isinstance(c["evo2"], str) else c["evo2"]
# the set of a new card for the card screen's label: 1 byte per id, 9..12 = DM-09..DM-12, 0 = the game's own label
# (newcards.asm nc_setlbl; card_sets.json {full card name: "DM-09"})
SETNO = alloc(NC_MAXID - 696, 4); rom[SETNO:SETNO + NC_MAXID - 696] = bytes(NC_MAXID - 696)
_sets = json.load(open(os.path.join(D, "card_sets.json"), encoding="utf-8")) if os.path.exists(os.path.join(D, "card_sets.json")) else {}
for c in CARDS:
    m_ = re.match(r"DM-(\d\d)$", _sets.get(c["full"], ""))
    if m_ and 9 <= int(m_.group(1)) <= 12: rom[SETNO + c["id"] - 697] = int(m_.group(1))
# a creature's second race: 1 byte per id (newcards.asm nc_race2of; spec "race2": race name or byte)
RACE2 = alloc(NC_MAXID - 696, 4); rom[RACE2:RACE2 + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("race2"): rom[RACE2 + c["id"] - 697] = ALL_RACES.index(c["race2"]) + 1 if isinstance(c["race2"], str) else c["race2"]
EVO1 = alloc(NC_MAXID - 696, 4); rom[EVO1:EVO1 + NC_MAXID - 696] = bytes(NC_MAXID - 696)      # spec "evo1"
for c in CARDS:
    if c.get("evo1"): rom[EVO1 + c["id"] - 697] = ALL_RACES.index(c["evo1"]) + 1 if isinstance(c["evo1"], str) else c["evo1"]
# the CPU's per-card tables (emu/wf_gameplay/REPORT.md: 4 x 696 rows of 16 bytes, indexed by the raw card id; the
# target list builder 0x0803CD74 and the play logic read them): moved to 1024 rows, a new card gets the rows of its
# "effect" card (else its base) - before, ids 697+ read past the end of each table
for t_, lits_ in ((0x731EA0, [0x81CBC]), (0x734A20, [0x769E0]), (0x7375A0, [0x76B00, 0x76B5C]), (0x73A120, [0x76AA0])):
    for l_ in lits_: assert struct.unpack_from("<I", rom, l_)[0] == 0x08000000 + t_, "AI table literal %X" % l_
    new_ = alloc(16 * 1024, 4); rom[new_:new_ + 16 * 696] = rom[t_:t_ + 16 * 696]
    rom[new_ + 16 * 696:new_ + 16 * 1024] = bytes(16 * (1024 - 696))
    for c in CARDS:          # table 1 (0x731EA0, also the hand-play decision): a creature's base card
        src_ = c["base"] if t_ == 0x731EA0 and EREC(c["base"])[2] != 1 else c.get("effect", c["base"])
        if 0 < src_ < 696: rom[new_ + 16 * c["id"]:new_ + 16 * c["id"] + 16] = rom[t_ + 16 * src_:t_ + 16 * src_ + 16]
    for l_ in lits_: struct.pack_into("<I", rom, l_, 0x08000000 + new_)
# own effect code: 4 bytes per id (newcards.asm nc_fx; spec "fx": [code, a, b, c]), run at state 405 / 300
FX = alloc(4 * (NC_MAXID - 696), 4); rom[FX:FX + 4 * (NC_MAXID - 696)] = bytes(4 * (NC_MAXID - 696))
for c in CARDS:
    if c.get("fx"):
        assert len(c["fx"]) <= 4, "card %d: fx has more than 4 bytes" % c["id"]
        rom[FX + 4 * (c["id"] - 697):FX + 4 * (c["id"] - 697) + 4] = bytes(c["fx"]) + bytes(4 - len(c["fx"]))
# Silent Skill shield breaks: 1 byte per id = how many (newcards.asm nc_st405; spec "ss_break")
SSBRK = alloc(NC_MAXID - 696, 4); rom[SSBRK:SSBRK + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("ss_break"): rom[SSBRK + c["id"] - 697] = c["ss_break"]
# targeted actions with their own "up to" limit: 1 byte per id (newcards.asm nc_actset; spec "maxn")
MAXN = alloc(NC_MAXID - 696, 4); rom[MAXN:MAXN + NC_MAXID - 696] = bytes(NC_MAXID - 696)
for c in CARDS:
    if c.get("maxn"): rom[MAXN + c["id"] - 697] = c["maxn"]
# repeated summon effects: per id n = its triggered (summon) effect runs up to n times in a row (newcards.asm
# nc_trigchk / nc_ss_done / nc_ss_tick; spec "rpt": n, for DM3 actions that handle one card of an "up to n")
RPT = alloc(NC_MAXID - 696, 4); rom[RPT:RPT + NC_MAXID - 696] = b"\0" * (NC_MAXID - 696)
for c in CARDS:
    if c.get("rpt"):
        assert "trig" in c and not c.get("ss"), c["name"]
        rom[RPT + c["id"] - 697] = int(c["rpt"])
# multicolored cards: civilization mask per id (newcards.asm nc_civmask; 0 = the card DB civilization)
MULTI = alloc(NC_MAXID - 696, 4)
rom[MULTI:MULTI + NC_MAXID - 696] = b"\0" * (NC_MAXID - 696)
for c in CARDS:
    if len(c.get("civs", [])) > 1: rom[MULTI + c["id"] - 697] = sum(1 << v for v in set(c["civs"]))

# Card-detail panel of a multicolored card (the screen with the card text; tools/panel_gfx.py, panel_lib.py): DM3 has
# one panel set per civilization and class (256 tiles at BG tile 0x100 with palette bank 0, a 30 x 21 map, piece
# tables). A merged set per (first civilization, second, class): map columns < NC_PANEL_SPLIT (default 15) from the
# first civilization's panel, the rest and the pieces (digits, rarity, set, Survivor: all drawn at columns >= 15)
# from the second's, whose tiles use palette bank 11 (free on that screen). PANELSETS: 8 words per set (tiles LZ,
# palette, map, digits, rarity, set, survivor, second palette); PANELID: set + 1 per id (0 = none). newcards.asm
# nc_panel puts the set into a RAM copy of the two pointer tables that the screen reads.
import panel_lib
PSPLIT = int(os.environ.get("NC_PANEL_SPLIT", "15")); assert 1 <= PSPLIT <= 15
PANELID = alloc(NC_MAXID - 696, 4); rom[PANELID:PANELID + NC_MAXID - 696] = b"\0" * (NC_MAXID - 696)
psets = {}
for c in CARDS:
    civs = c.get("civs", [])
    if len(civs) < 2: continue
    rec_ = rom[DB + 32 * c["id"]:DB + 32 * c["id"] + 32]
    k_ = (rec_[0], [v for v in civs if v != rec_[0]][0], 1 if rec_[2] == 1 else 0)
    psets.setdefault(k_, []).append(c["id"])
PANELSETS = alloc(32 * max(1, len(psets)), 4)
for n_, ((ca, cb, cl), ids_) in enumerate(sorted(psets.items())):
    sa, sb = panel_lib.load(rom, ca * 2 + cl), panel_lib.load(rom, cb * 2 + cl)
    newt = {}; tiles = bytearray()
    def conv(e, src, bank):
        t = e & 0x3FF; assert t >= 0x100 and e >> 12 == 0
        d = bytes(src["tiles"][(t - 0x100) * 32:(t - 0x100) * 32 + 32])
        if (bank, d) not in newt: newt[bank, d] = 0x100 + len(newt); tiles.extend(d)
        return newt[bank, d] | (e & 0xC00) | bank << 12
    words = []
    for k in range(630):
        words.append(conv(sa["map"][k], sa, 0) if k % 30 < PSPLIT else conv(sb["map"][k], sb, 11))
    pieces = [[conv(e, sb, 11) for e in sb[name]] for name, _ in panel_lib.PIECES[1:]]
    assert len(newt) <= 256, ("panel tiles", ca, cb, cl, len(newt))
    tiles.extend(b"\0" * (8192 - len(tiles)))
    # the background texture's object palettes (group 4, graphic civilization + 6: table 0x0816FB8C[4], 12 bytes
    # per graphic, +4 palette): 25 / 50 / 75 / 100 % of the way to the second civilization's (nc_panel, nc_oam)
    gb_ = struct.unpack_from("<I", rom, 0x16FB8C + 16)[0] - 0x08000000
    op_ = [struct.unpack_from("<16H", rom, struct.unpack_from("<I", rom, gb_ + 12 * (v + 6) + 4)[0] - 0x08000000) for v in (ca, cb)]
    mix = lambda x, y, f: sum(int(round((x >> s & 31) * (1 - f) + (y >> s & 31) * f)) << s for s in (0, 5, 10))
    objp = b"".join(struct.pack("<16H", *[mix(x, y, f) for x, y in zip(*op_)]) for f in (0.25, 0.5, 0.75, 1))
    ptrs = []
    for blob in [compress(bytes(tiles)), sa["pal"]] + [struct.pack("<%dH" % len(w), *w) for w in [words] + pieces] + [sb["pal"] + objp]:
        q = alloc(len(blob), 4); rom[q:q + len(blob)] = blob; ptrs.append(0x08000000 + q)
    struct.pack_into("<8I", rom, PANELSETS + 32 * n_, *ptrs)
    for i_ in ids_: rom[PANELID + i_ - 697] = n_ + 1
    print("  panel set %d: civilizations %d + %d class %d, %d tiles, %d cards" % (n_, ca, cb, cl, len(newt), len(ids_)))

# id-keyed ROM lists searched with the record's own id (not the effect id): copies of the effect card's entries
# with the new id are appended (lists move to the heap; the old copies stay)
def extend_list(addr, stride, refs, what):
    ents = []; a = addr
    while struct.unpack_from("<H", rom, a)[0] != 0:
        ents.append(bytes(rom[a:a + stride])); a += stride
    add = []
    for c in CARDS:
        eff = c.get("effect", c["base"])
        if "trig2" in c and stride == 12:    # the second step of a two-step summon effect: id 0x8000 | id
            add.append(struct.pack("<H", 0x8000 | c["id"]) + bytes.fromhex(c["trig2"]))
        if "trig" in c and stride == 12:     # own entry: 10 bytes after the id (see PLAN.md "Stage 3 effects")
            add.append(struct.pack("<H", c["id"]) + bytes.fromhex(c["trig"])); continue
        for e in ents:
            if struct.unpack_from("<H", e)[0] == eff: add.append(struct.pack("<H", c["id"]) + e[2:])
    if stride == 12: add += [struct.pack("<H", 0x4000 | hk_) + bytes.fromhex(htrig_) for hk_, htrig_, hend_ in HOST_T]
    if not add: return
    data = b"".join(ents + add) + b"\0" * stride
    q = alloc(len(data)); rom[q:q + len(data)] = data
    for r in refs: lit(0x08000000 + r, 0x08000000 + addr, 0x08000000 + q)
    print("%s: %d entries + %d for new cards, moved to %X" % (what, len(ents), len(add), q))
# cards with triggered creature effects (12-byte entries: id, text, kind...; read at 0x0802061E and 6 more places)
extend_list(0x213418, 12, (0x1C5D8, 0x2065C, 0x207D0, 0x20834, 0x209B0, 0x20EC0, 0x217BC), "triggered-effect list")

# ------------------------------------------------------------------ list rows (cardlist_gfx.py rules, existing pair tiles)
import cardlist_gfx as cl
from lzscan import lz77
# The rows are in card-id order (row = id - 1); 0x0803DF74 / 0x0803DFD4 (oldcards_p2.asm) split row n into section
# n >> 7 and index n & 0x7F through the 6 + 6 section pointers at 0x086ACC7C (list B, list A): 768 rows. The index is
# a byte everywhere after that, so sections of 256 rows (n >> 8, n & 0xFF) give 1024 rows with 4 + 4 pointers.
LISTB = move(cl.P2_LISTB - 0x08000000 if cl.P2_LISTB >= 0x08000000 else cl.P2_LISTB, 2 * cl.B_LEN, 768, NIDS, [])
LISTA = move(cl.P2_LISTA - 0x08000000 if cl.P2_LISTA >= 0x08000000 else cl.P2_LISTA, 2 * cl.A_LEN, 768, NIDS, [])
for k in range(6):
    struct.pack_into("<I", rom, 0x6ACC7C + 4 * k, 0x08000000 + LISTB + 256 * 2 * cl.B_LEN * min(k, 3))
    struct.pack_into("<I", rom, 0x6ACC7C + 4 * (6 + k), 0x08000000 + LISTA + 256 * 2 * cl.A_LEN * min(k, 3))
half(0x0803DF80, 0x09C0, 0x0A00)                         # lsrs r0, r0, #7 -> #8
half(0x0803DFE0, 0x0640, 0x0600); half(0x0803DFE2, 0x0E40, 0x0E00)   # lsls / lsrs #25 -> #24
font = lz77(bytes(rom), cl.FONT)[0]
tile_pair = {}
chars = sorted(cl.G)
for a_ in chars:
    for b_ in chars:
        tile_pair.setdefault(cl.pair_tile(a_ + b_), a_ + b_)
pair_tile = {}
for t in range(512):
    p_ = tile_pair.get(bytes(font[t * 32:t * 32 + 32]))
    if p_ and p_ != "  ": pair_tile.setdefault(p_, t)
pair_tile["  "] = cl.SPACE
# Free list-font tiles: a pair tile that only a few DM3 rows use is freed when each of those names has another
# layout made of other existing pairs (at worst starting half a cell late, cl.ugly 1); the rows are rewritten.
NC_FREE_TILES = 16
_fixed = set(struct.unpack_from("<H", rom, a_)[0] & 0x3FF for a_ in range(0x606ABC, 0x606CB0, 2))
_fixed |= set(struct.unpack_from("<H", rom, a_)[0] & 0x3FF for a_ in range(cl.CHARMAP, cl.CHARMAP + 512, 2))
_tp = lambda t: "  " if t == cl.SPACE else tile_pair.get(bytes(font[t * 32:t * 32 + 32]))
_R = []
for tab_, n_, lo_, cells_ in ((LISTA, cl.A_LEN, 4, 11), (LISTB, cl.B_LEN, 5, 10)):
    for i_ in range(1, 696):
        a0_ = tab_ + 2 * n_ * (i_ - 1) + 2 * lo_
        v_ = list(struct.unpack_from("<%dH" % cells_, rom, a0_))
        ps_ = [_tp(x & 0x3FF) for x in v_]
        if None not in ps_: _R.append([a0_, cells_, v_, ps_])
freed_pairs = []
cmap = set(struct.unpack_from("<H", rom, a_)[0] & 0x3FF for a_ in range(cl.CHARMAP, cl.CHARMAP + 512, 2))
def spare_tiles():
    """blank font tiles no row, char map or list frame uses: room for pair tiles the new names need
    (first: tiles nothing uses; then kana tiles only the deck-name keyboard's char map uses, as cardlist_gfx does)"""
    refd = set()
    for tab_, n_ in ((LISTA, cl.A_LEN), (LISTB, cl.B_LEN)):
        refd |= set(v & 0x3FF for v in struct.unpack_from("<%dH" % (n_ * NIDS), rom, tab_))
    for a_ in range(0x606ABC, 0x606CB0, 2): refd.add(struct.unpack_from("<H", rom, a_)[0] & 0x3FF)
    ok_t = lambda t: t not in refd and t != cl.SPACE and t not in cl.SAVE_KANA and t >= 0x0B
    return ([t for t in range(0x0B, 0x200) if ok_t(t) and t not in cmap] +
            [t for t in range(0x0B, 0xAD) if ok_t(t) and t in cmap])
def missing_pairs():
    """how many pair tiles have to be drawn for this build's names and race codes (the same choices as the list rows below)"""
    have = set(pair_tile); lay = lambda L: min(L, key=lambda l: (len(set(l) - have), cl.ugly(l), len(l)))
    for c in CARDS + [c_ for c_ in OLD if not c_.get("fill")]:
        for n_ in (11, 10): have |= set(lay(cl.layouts(c["name"].upper(), n_)))
        r_ = rom[DB + 32 * c["id"] + 1]
        if r_ > 52: have |= set(lay(cl.layouts(NEW_RACES[r_ - 53][2].upper(), 3) or [[NEW_RACES[r_ - 53][2][k:k + 2] for k in (0, 2, 4)]]))
    return len(have) - len(pair_tile)
while len(freed_pairs) < NC_FREE_TILES or missing_pairs() > len(spare_tiles()):      # (own names can need more than the 16)
    uses_ = collections.defaultdict(set)
    for k_, (a0_, cells_, v_, ps_) in enumerate(_R):
        for x in v_:
            if x & 0x3FF != cl.SPACE: uses_[x & 0x3FF].add(k_)
    done_ = False
    for t in sorted(uses_, key=lambda t: (len(uses_[t]), t)):
        p_ = _tp(t)
        if not p_ or not p_.strip() or pair_tile.get(p_) != t or t in _fixed or t in cl.SAVE_KANA: continue
        av_ = set(pair_tile) - {p_}
        plan_ = []
        for k_ in uses_[t]:
            a0_, cells_, v_, ps_ = _R[k_]
            L_ = [l for l in cl.layouts("".join(ps_).strip(), cells_)
                  if all(q in av_ for q in l) and cl.ugly(l) <= max(cl.ugly(ps_), 1)]
            if not L_: plan_ = None; break
            plan_.append((k_, min(L_, key=lambda l: (cl.ugly(l), len(l), l))))
        if plan_ is None: continue
        for k_, l in plan_:
            a0_, cells_, v_, ps_ = _R[k_]
            l = list(l) + ["  "] * (cells_ - len(l))
            v_ = [(v_[j] & 0xFC00) | pair_tile[q] for j, q in enumerate(l)]
            struct.pack_into("<%dH" % cells_, rom, a0_, *v_); _R[k_] = [a0_, cells_, v_, l]
        del pair_tile[p_]; freed_pairs.append(p_); done_ = True
        break
    if not done_: break
print("list font: freed pair tiles %s (their DM3 names laid out without them)" % " ".join(freed_pairs))
def row_cells(i, plus):
    e = rom[DB + 32 * i:DB + 32 * i + 32]
    e[14] = e[14] & ~3 | (2 if plus else 0)              # (the "+" after the power; only for the row's picture)
    rows_b = lambda k: [struct.unpack_from("<H", rom, LISTB + 2 * (cl.B_LEN * k + j))[0] for j in range(cl.B_LEN)]
    # race cells: from any existing row of a card with the same race; new races: their code in pair tiles
    if e[1] <= 52:
        donor = next(k for k in range(1, 696) if rom[DB + 32 * k + 1] == e[1])
        rc = rows_b(donor - 1)[26:29]
    else:
        rc = pair_cells(NEW_RACES[e[1] - 53][2], 3)
    ic = cl.icon_cells(e); pw = cl.power_cells(e) or None
    spell = None
    if pw is None:
        sp = next(k for k in range(1, 696) if rom[DB + 32 * k + 2] == 1)
        pw = rows_b(sp - 1)[18:22]
    a = [0xCF + e[0], cl.SPACE, cl.num_tile(e[3]), cl.SPACE] + [cl.SPACE] * 11 + pw + [cl.SPACE] + (ic + [cl.SPACE] * 3)[:3] + rc + [cl.rarity_cell(e)]
    b = [0, 0, 0, 0, cl.SPACE] + [cl.SPACE] * 10 + [0, 0, 0] + pw + (ic + [cl.SPACE] * 4)[:4] + rc + [cl.rarity_cell(e)]
    return a, b
spare = spare_tiles()
print("list font: %d spare tiles (%d unused, the rest kana of the char map)" % (len(spare), sum(1 for t in spare if t not in cmap)))
font = bytearray(font); font_changed = []
def pair_cells(text, n):
    """tiles of text in n cells of the list font (missing pairs drawn into spare tiles)"""
    L = cl.layouts(text.upper(), n) or [[text.upper()[k:k + 2].ljust(2) for k in range(0, 2 * n, 2)]]
    l = min(L, key=lambda l: (len(set(l) - set(pair_tile)), cl.ugly(l), len(l)))
    for p_ in sorted(set(l) - set(pair_tile)):
        if not spare: raise SystemExit("the card list's font has no free tile left for the letter pair %r of %r: choose shorter names "
                                       "for some custom cards (list names, common letter pairs)" % (p_, text))
        t = spare.pop(0); font[t * 32:t * 32 + 32] = cl.pair_tile(p_); pair_tile[p_] = t; font_changed.append(p_)
    return [pair_tile[p_] for p_ in l] + [cl.SPACE] * (n - len(l))
for c in CARDS + [c_ for c_ in OLD if not c_.get("fill")]:      # (filler faces: the list rows stay)
    i = c["id"]; nm = c["name"].upper()
    out = []
    for cells_n in (11, 10):
        ok = [l for l in cl.layouts(nm, cells_n) if all(p_ in pair_tile for p_ in l)]
        if not ok:
            # draw the missing pairs of the layout that needs the fewest into spare tiles
            l = min(cl.layouts(nm, cells_n), key=lambda l: (len(set(l) - set(pair_tile)), cl.ugly(l), len(l)))
            for p_ in sorted(set(l) - set(pair_tile)):
                if not spare: raise SystemExit("card %d %s: the card list's font has no free tile left for the letter pair %r of its "
                                               "list name %r. Choose another list name for this card (shorter, fewer digits and punctuation marks)"
                                               % (i, c["full"], p_, c["name"]))
                t = spare.pop(0); font[t * 32:t * 32 + 32] = cl.pair_tile(p_); pair_tile[p_] = t; font_changed.append(p_)
            ok = [l]
        out.append(min(ok, key=lambda l: (cl.ugly(l), len(l), l)))
    a, b = row_cells(i, c.get("plus"))
    a[4:15] = [pair_tile[p_] for p_ in out[0]] + [cl.SPACE] * (11 - len(out[0]))
    b[5:15] = [pair_tile[p_] for p_ in out[1]] + [cl.SPACE] * (10 - len(out[1]))
    struct.pack_into("<%dH" % cl.A_LEN, rom, LISTA + 2 * cl.A_LEN * (i - 1), *a)
    struct.pack_into("<%dH" % cl.B_LEN, rom, LISTB + 2 * cl.B_LEN * (i - 1), *b)
    print("list row %d: %s / %s" % (i, "|".join(out[0]), "|".join(out[1])))

if font_changed:
    fc = compress(bytes(font)); q = alloc(len(fc)); rom[q:q + len(fc)] = fc
    fsites = [i_ for i_ in range(0, 0x1000000, 4) if u32(i_) == 0x08000000 + cl.FONT]
    assert fsites, "no pointer to the list font"
    for i_ in fsites: struct.pack_into("<I", rom, i_, 0x08000000 + q)
    print("list font: new pair tiles %s (%d spare left), moved to %X (%d pointers)" % (" ".join(font_changed), len(spare), q, len(fsites)))

# ------------------------------------------------------------------ card file: pages 10-14 for the new cards
# The translation's card file has 10 pages (0-4 DM3's sets, 5-9 the old cards, one page per civilization each). The new
# cards get pages 10-14 (civilization 0-4): creatures in columns 0-6, spells in columns 8-9, grouped by set with
# DM-09 .. labels (18 rows per page). newcards.asm moves the game's RAM struct to 15 pages and points the
# game at the tables written here (NC_CFGRID etc.); nc_cf_page_hook replaces the translation's cf_page_hook.
CF_GRID, CF_CELLS, CF_LABELS, CF_ANIM, CF_SETMAPS = 0xB16000, 0xB16E10, 0xB16E40, 0xB16EC8, 0xB16EE8
CFG = alloc(15 * 360, 4)
rom[CFG:CFG + 3600] = rom[CF_GRID:CF_GRID + 3600]; rom[CFG + 3600:CFG + 5400] = bytes(1800)
# grouped by set (the wiki set file a card comes from, in set order), one block of rows per set (at least 2: the label
# "DM" over the number), an empty row between blocks; the label (top of the block) in the map, tiles NC_CFTILES
import glob as _glob
SETOF = {}
if os.path.exists(os.path.join(D, "card_sets.json")):     # {full card name: "DM-09"}, made from the set lists below
    SETOF = json.load(open(os.path.join(D, "card_sets.json"), encoding="utf-8"))
else:
    for f in sorted(_glob.glob(os.path.join(D, "wiki_art", "SET *.json"))):
        code = os.path.basename(f)[4:9]                       # "DM-09"
        for t in json.load(open(f, encoding="utf-8")): SETOF.setdefault(t, code)
LGLYPH = {"D": ["###.", "#..#", "#..#", "#..#", "#..#", "###."], "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#"],
          "0": [".##.", "#..#", "#..#", "#..#", "#..#", ".##."], "1": ["..#.", ".##.", "..#.", "..#.", "..#.", ".###"],
          "2": [".##.", "#..#", "...#", "..#.", ".#..", "####"], "9": [".##.", "#..#", "#..#", ".###", "...#", ".##."]}
def label_tiles(num):
    """'DM' over the two digits (as the translation's cardfile_gfx.py, 2-row label) -> 4 tiles (rows of 2)"""
    bits = [[0] * 16 for _ in range(16)]
    def put(text, x, y):
        for ch in text:
            g = LGLYPH[ch]
            for yy in range(6):
                for k, ch2 in enumerate(g[yy]):
                    if ch2 == "#": bits[y + yy][x + k] = 1
            x += len(g[0]) + 1
    put("DM", 3, 1); put(num, 4, 9)
    out = []
    for r in range(2):
        for cc in range(2):
            d = bytearray(32)
            for y in range(8):
                for x in range(8):
                    if bits[r * 8 + y][cc * 8 + x]: d[y * 4 + x // 2] |= 15 << (4 * (x & 1))
            out.append(bytes(d))
    return out
CF_TILE_NEW = 0x71                    # BG tiles 0x71-0x7F: blank and unused in the card file sheet
ltiles = {}
def ltile(data):
    if data not in ltiles:
        if len(ltiles) == 15: raise SystemExit("card file: the new set labels need more than 15 tiles")
        ltiles[data] = CF_TILE_NEW + len(ltiles)
    return ltiles[data]
maps = {}
for civ in range(5):
    cs = sorted((c for c in CARDS if rom[DB + 32 * c["id"]] == civ), key=lambda c: (SETOF.get(c["full"], "DM-99"), c["id"]))
    if not cs: raise SystemExit("no new %s card: each civilization needs at least one (its page of the card file must not be empty)"
                                % ("light", "water", "darkness", "fire", "nature")[civ])
    m = [0] * 60; row = 0; order = []
    for code in sorted(set(SETOF.get(c["full"], "DM-99") for c in cs)):
        grp = [c for c in cs if SETOF.get(c["full"], "DM-99") == code]
        cre = [c for c in grp if rom[DB + 32 * c["id"] + 2] != 1]; spl = [c for c in grp if rom[DB + 32 * c["id"] + 2] == 1]
        nr = max(2, -(-len(cre) // 7), -(-len(spl) // 2))
        if row + nr > 18: raise SystemExit("too many new %s cards: their page of the card file is full (18 rows: 7 creatures and 2 spells "
                                           "each, an empty row between two sets). %s need %d rows, %d are left. Remove some cards or give "
                                           "them another civilization." % (("light", "water", "darkness", "fire", "nature")[civ],
                                           "Your own cards" if code == "DM-99" else "The cards of " + code, nr, max(0, 18 - row)))
        for n, c in enumerate(cre): struct.pack_into("<H", rom, CFG + 2 * (((10 + civ) * 18 + row + n // 7) * 10 + n % 7), c["id"])
        for n, c in enumerate(spl): struct.pack_into("<H", rom, CFG + 2 * (((10 + civ) * 18 + row + n // 2) * 10 + 8 + n % 2), c["id"])
        if code != "DM-99":
            t = label_tiles(code[3:])
            for r in range(2):
                for cc in range(2):
                    if any(t[r * 2 + cc]): m[(row + 1 + r) * 3 + 1 + cc] = ltile(t[r * 2 + cc])
        order.append("%s %d+%d" % (code, len(cre), len(spl))); row += nr + 1
    maps[civ] = m
    print("card file page %d: %s" % (10 + civ, ", ".join(order)))
CFT = alloc(32 * 15, 4); rom[CFT:CFT + 32 * 15] = b"".join(sorted(ltiles, key=ltiles.get)).ljust(32 * 15, b"\0")
# cell records (u16): page * 2 = not seen, + 1 = seen; 30 = empty (was 20); pages 10-14 look like 0-4
cells = list(struct.unpack_from("<21H", rom, CF_CELLS))
CFC = alloc(31 * 2, 4); struct.pack_into("<31H", rom, CFC, *(cells[:20] + cells[:10] + [cells[20]]))
# civilization labels (3 x 2 cells = 12 bytes): 15 = blank (was 10)
CFL = alloc(16 * 12, 4)
rom[CFL:CFL + 120] = rom[CF_LABELS:CF_LABELS + 120]; rom[CFL + 120:CFL + 180] = rom[CF_LABELS:CF_LABELS + 60]
rom[CFL + 180:CFL + 192] = rom[CF_LABELS + 120:CF_LABELS + 132]
# icon animation (direction - 1) * 16 + page: pages 10-14 like 0-4 (the table has room up to 15)
for dr in (0, 16): rom[CF_ANIM + dr + 10:CF_ANIM + dr + 15] = rom[CF_ANIM + dr:CF_ANIM + dr + 5]
# set-label maps (3 x 20 cells): pages 10-14 their own (maps above)
CFS = alloc(15 * 4, 4)
rom[CFS:CFS + 40] = rom[CF_SETMAPS:CF_SETMAPS + 40]
for k in range(10, 15):
    q_ = alloc(120, 4); rom[q_:q_ + 120] = struct.pack("<60H", *maps[k - 10]); struct.pack_into("<I", rom, CFS + 4 * k, 0x08000000 + q_)

# NEWCARDS message: message 0x4C00 (our bank)
msg = insert.encode(tr("<CMD 0A> got the\nnew cards!!")) + b"\xF8"
q = alloc(len(msg), 1); rom[q:q + len(msg)] = msg
struct.pack_into("<I", rom, OWN, 0x08000000 + q)

if NOART: print("no picture file for %d cards (placeholder used): put pictures into wiki_art/ under the names in cards_spec.json" % len(set(NOART)))
tmp = OUT + ".tmp"; new_ = OUT + ".new"
if os.path.exists(new_): os.remove(new_)
open(tmp, "wb").write(rom)
r = subprocess.run([os.path.join(T, "armips", "armips.exe"), os.path.join(D, "newcards.asm"), "-strequ", "IN", tmp,
                    "-strequ", "OUT", new_, "-equ", "NC_HIDE", "1" if os.environ.get("NC_HIDE") == "1" else "0", "-equ", "NC_LAST", str(NC_LAST), "-equ", "NC_MSG", "0x4C00",
                    "-equ", "NC_SEEN", str(NSEEN), "-equ", "NC_COUNT", str(NCOUNT), "-equ", "NC_EXTTMP", str(EXTTMP),
                    "-equ", "NC_MASTER", str(0x08000000 + MASTER),
                    "-equ", "NC_MULTI", str(0x08000000 + MULTI),
                    "-equ", "NC_PANELID", str(0x08000000 + PANELID), "-equ", "NC_PSPLIT", str(PSPLIT), "-equ", "NC_PANELSETS", str(0x08000000 + PANELSETS),
                    "-equ", "NC_WS", str(0x08000000 + WS), "-equ", "NC_WSREC", str(0x08000000 + WSREC), "-equ", "NC_DB", str(0x08000000 + DB),
                    "-equ", "NC_HOSTEND", str(0x08000000 + HOSTEND), "-equ", "NC_ALIAS", str(0x08000000 + ALIAS), "-equ", "NC_SS", str(0x08000000 + SS), "-equ", "NC_TOSH", str(0x08000000 + TOSH), "-equ", "NC_RPT", str(0x08000000 + RPT), "-equ", "NC_UNTGT", str(0x08000000 + UNTGT), "-equ", "NC_SPV", str(0x08000000 + SPV), "-equ", "NC_SPF", str(0x08000000 + SPF), "-equ", "NC_SSGR", str(0x08000000 + SSGR), "-equ", "NC_PLIM", str(0x08000000 + PLIM), "-equ", "NC_SHCOND", str(0x08000000 + SHCOND), "-equ", "NC_BRKRET", str(0x08000000 + BRKRET), "-equ", "NC_SSBRK", str(0x08000000 + SSBRK), "-equ", "NC_FX", str(0x08000000 + FX), "-equ", "NC_EVO2", str(0x08000000 + EVO2), "-equ", "NC_EVO1", str(0x08000000 + EVO1), "-equ", "NC_RACE2", str(0x08000000 + RACE2), "-equ", "NC_SETNO", str(0x08000000 + SETNO), "-equ", "NC_STAT", str(0x08000000 + STAT), "-equ", "NC_STAT2", str(0x08000000 + STAT2), "-equ", "NC_STAT3", str(0x08000000 + STAT3), "-equ", "NC_STAT4", str(0x08000000 + STAT4), "-equ", "NC_DRG", str(0x08000000 + DRG), "-equ", "RACE_CV", str(RACE_CV), "-equ", "NC_TCOND", str(0x08000000 + TCOND), "-equ", "NC_MAXN", str(0x08000000 + MAXN), "-equ", "NC_GRANT", str(0x08000000 + GRANT), "-equ", "NC_AURA", str(0x08000000 + AURA), "-equ", "NC_COND", str(0x08000000 + COND), "-equ", "NC_ALIAS2", str(0x08000000 + ALIAS2), "-equ", "NC_BLKF", str(0x08000000 + BLKF), "-equ", "NC_POWB", str(0x08000000 + POWB), "-equ", "NC_BRK", str(0x08000000 + BRK), "-equ", "NC_CFGRID", str(0x08000000 + CFG), "-equ", "NC_CFCELLS", str(0x08000000 + CFC), "-equ", "NC_CFLABELS", str(0x08000000 + CFL), "-equ", "NC_CFSETMAPS", str(0x08000000 + CFS), "-equ", "NC_CFTILES", str(0x08000000 + CFT), "-equ", "NC_SPLITCOL", os.environ.get("NC_SPLIT_COL", "1"), "-equ", "NC_MSGSUB", str(0x08000000 + MSGSUB), "-equ", "NC_XTMSG", str(XTMSG), "-equ", "NC_MAXID", str(NC_MAXID)], cwd=D, capture_output=True, text=True, errors="replace")
os.remove(tmp)
said = (r.stdout + r.stderr).strip()
# (armips 0.11 also exits with 0 after a fatal error, for example when it can't write the ROM)
if r.returncode or not os.path.exists(new_) or os.path.getsize(new_) != len(rom):
    if os.path.exists(new_): os.remove(new_)
    raise SystemExit("armips failed: %s was NOT written\n%s" % (OUT, said[-800:]))
if said: print(said)
try: os.replace(new_, OUT)
except OSError:
    try: shutil.copyfile(new_, OUT)                           # (open in an emulator that allows writing: over the old file)
    except OSError as e:
        os.remove(new_)
        raise SystemExit("%s was NOT written (%s): it is open in another program. Close the emulator and build again." % (OUT, e.strerror))
    os.remove(new_)
_np = None
if os.path.exists(os.path.join(D, "packs_nc.py")):     # booster packs of the new cards (in both ROMs; not reachable in the one without the new cards)
    import packs_nc
    _b = bytearray(open(OUT, "rb").read()); _np = packs_nc.apply(_b, {c["id"]: SETOF[c["full"]] for c in CARDS}, 697, NSEEN, os.environ.get("NC_HIDE") == "1"); open(OUT, "wb").write(_b)
if os.environ.get("NC_HIDE") != "1":     # the rivals' sixth decks, with the new cards (ult_nc.py); five decks in the other ROM
    import ult_nc
    if os.path.exists(ult_nc.DECKS):
        _b = bytearray(open(OUT, "rb").read()); _u = ult_nc.patch6(_b, DB, NC_LAST); open(OUT, "wb").write(_b)
        print("sixth decks at 0x%X-0x%X" % _u)
    else: print("no %s: this ROM has no sixth decks" % os.path.basename(ult_nc.DECKS))
print("DB %X NUM %X SCR %X PAIRS %X SMALL %X THUMB %X FLAG %X heap %X art %X" % (DB, NUM, SCR, PAIRS, SMALL, THUMB, FLAG, HEAP[0], ART[0]))
print("written", OUT)
if SHARE:   # what the patcher page needs to put the player's own pictures on the faces (make_share.py)
    json.dump({"packs": _np, "db": DB, "pairs": PAIRS, "small": SMALL, "thumb": THUMB, "heap": HEAP[0], "art_end": ART[0],
               "lay": [v for e_ in LAY for v in e_], "lay_sp": [v for e_ in LAY_SP for v in e_], "art_box": list(ART_BOX), "wiki_box": list(WIKI_BOX),
               "art_box_sp": list(ART_BOX_SP), "wiki_box_sp": list(WIKI_BOX_SP), "arch": list(ARCH),
               "small_idx": [int(v) for v in SMALL_IDX], "small_rgb": [int(v) for r_ in SMALL_RGB for v in r_],
               "small_clear": [int(v) for v in SMALL_CLEAR], "art_map": [[v for pr in m for v in pr] for m in oa.ART_MAP],
               "cards": [[c["id"], c["full"], c["name"], int(len(c.get("civs", [])) > 1)] + list(c.get("small", [0.12, 0.17, 0.76]))
                         for c in CARDS]}, open(OUT + ".json", "w"))
