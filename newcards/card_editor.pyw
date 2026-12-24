"""card_editor.pyw - desktop editor for the new-cards build (double-click to start; needs Python + Pillow).
Edits newcards/cards_spec.json (the cards 697+ that build_new.py adds), adds custom cards as copies of any
card, takes own pictures (custom_art/<id>.png) and runs build_new.py -> build/private/DM3_NEW.gba.
The cards get placeholder pictures unless you add your own (see README.md).

What it changes per card: names, civilization(s), cost, power, race, rarity, number, rules text, the simple ability
flags, the picture and the crop of the small duel picture. What a card DOES stays that of the card it was copied
from ("base" / "effect" and the other effect fields of its entry): the rules text is free text and is not checked
against it. A changed civilization sets "frame" / "frames" to "auto" (build_new.py then picks the frame cards).
Every save that changes something keeps the previous file as work/cards_spec_editor_prev.json."""
import os, sys, json, re, ast, copy, shutil, struct, subprocess, threading, io, contextlib, hashlib
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
try: from PIL import Image, ImageTk
except ImportError as e_:                                 # (double-clicked: a traceback would be seen by nobody)
    r_ = tk.Tk(); r_.withdraw()
    messagebox.showerror("Card editor", "Pillow is missing (%s). Install it for the Python that runs this file:\n\n\"%s\" -m pip install pillow numpy" % (e_, sys.executable.replace("pythonw.exe", "python.exe")))
    sys.exit(1)

D = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(D)
SPEC = os.path.join(D, "cards_spec.json"); OLDSPEC = os.path.join(D, "old_edits.json"); ROMOUT = os.path.join(P, "build", "private", "DM3_NEW.gba")
PENDING = os.path.join(D, "save_pending.json")           # exists only while a save replaces the two files (recover())
CUSTOM = os.path.join(D, "custom_art"); STATE = os.path.join(D, "work", "card_editor_state.json"); STATE_ON = True       # (tests set STATE_ON = False)
MAXID = 1019
# the look: dark table, gold accent, the five civilization colours
BG, PANEL, FIELD, FG, DIM, ACC, SEL, BORDER = "#151821", "#1b1f2a", "#272c3a", "#e6e8ee", "#8f96a8", "#f2b632", "#33405c", "#343a4a"
CIVCOL = ("#f2d24b", "#4da3ff", "#a48fd6", "#ff6a55", "#5fcf80")
CIVS = ["Light", "Water", "Darkness", "Fire", "Nature"]; RAR = ["C", "U", "R", "VR", "SR"]
WIKI_BOX, WIKI_BOX_SP = (100, 141, 702, 642), (70, 141, 672, 642); PAIRS = 0x101B400         # as in build_new.py (_SP: spells)
BASIC = ("id", "name", "full", "civ", "civs", "frame", "frames", "race", "cost", "power", "rarity", "number", "art", "small",
         "plus", "custom", "rules", "built")        # the keys of a card entry that are not about what it does
# ---- effect catalog: every card is sorted by the words of its rules text
WHEN = [("Enters the battle zone", r"put this creature into the battle zone"),
        ("Attacks", r"this creature attacks|while attacking|power attacker"),
        ("Blocks / battles", r"blocks|battles|\bblocked\b"),
        ("Leaves / is destroyed", r"would be destroyed|is destroyed|leaves the battle zone|when this creature is"),
        ("Start / end of turn", r"end of (your|the|each)|start of|at the beginning"),
        ("Tap / Silent Skill / Wave Striker", r"silent skill|wave striker|instead of having it attack|tap ability|you may tap this creature"),
        ("Always on (static)", r"^.?(each of|while |this creature (gets|can|has)|your |whenever (another|you|your|a player|an opponent))|can't|costs? \d+ less")]
WHAT = [("Draw cards", r"\bdraws?\b"), ("Destroy", r"destroy"), ("Return to hand", r"return[^.]*hand|to (its|his|your|their) (owner's )?hand"),
        ("Tap / untap", r"\b(un)?taps?\b(?! ability)"), ("Discard", r"discard"), ("Mana", r"mana zone"), ("Shields", r"shield(?! trigger)"),
        ("Power", r"power attacker|gets \+\d+|\+\d+ power"), ("Search / look at deck", r"search your deck|top \w* ?cards? of|look at"),
        ("Graveyard", r"graveyard"), ("Gives abilities to others", r"each of your|your other|each (creature|\w+ creature)[^.]* (has|gets)"),
        ("Evolution", r"evolution"), ("Cost changes", r"costs? (up to )?\d+ (less|more)")]
def categories(text, spell):
    t = text.lower(); w = {n for n, rx in WHEN if re.search(rx, t, re.M)}; a = {n for n, rx in WHAT if re.search(rx, t, re.M)}
    if spell: w = {"Spell"}
    if not re.sub(r"\{k\w+\}|[・*]|blocker|double breaker|triple breaker|shield trigger|slayer|speed attacker|charger", "", t).strip():
        a.add("Keywords only / none")
    if not w and not a: a.add("Keywords only / none")
    return w, a

# ---- effect families with settings (Build effect...): each gives the spec fields and the rules text
CIVW = ["light", "water", "darkness", "fire", "nature"]
def civ_text(mask, noun="creatures"):
    cs = [CIVW[k] for k in range(5) if mask >> k & 1]
    if not cs or len(cs) == 5: return "your " + noun
    return "your " + " and ".join("%s %s" % (x, noun) for x in cs)
def nn(n, one, many): return one if n == 1 else many % n
FILTERS = [("any card", 0, "39 08", "a card"), ("a creature", 1, "ab 08", "a creature"), ("a spell", 2, "8b 08", "a spell"),
           ("a water card", 0x82, "c9 08", "a water card"), ("a nature creature", 0x50, "bd 08", "a nature creature")]     # 0x80 / 0x40 + civilization mask: nc_filt
ZONES = ["battle zone", "mana zone", "shields"]; SIDES = ["your", "your opponent's", "both players'"]; TAPS = ["any", "tapped", "untapped"]
ABILS = [("blocker", 1), ("slayer", 2), ("speed attacker", 4)]
WHO = {"your opponent": (1, "Your opponent discards ", "your opponent discards ", "his"), "each player": (2, "Each player discards ", "each player discards ", "his"),
       "you": (0, "You discard ", "discard ", "your")}                 # fx b, message, rules text, whose hand
# name -> (settings [(key, label, kind, options/range, default)], tested?, function(settings) -> (fields, text))
def _enter(n): return "When you put this creature into the battle zone, " + n
FAMILIES = {
 "Draw cards when it enters the battle zone": ([("n", "Cards", "int", (1, 5), 1)], True,
    lambda o: ({"base": 42, "trig": "8e 08 23 08 02 07 00 %02x 00 00" % o["n"]}, _enter(nn(o["n"], "you may draw a card.", "you may draw up to %d cards.")))),
 "Draw cards when it attacks": ([("n", "Cards", "int", (1, 5), 1)], False,
    lambda o: ({"base": 137, "trig": "8e 08 23 08 02 07 00 %02x 00 00" % o["n"]}, "Whenever this creature attacks, " + nn(o["n"], "you may draw a card.", "you may draw up to %d cards."))),
 "Search your deck when it enters": ([("f", "Take", "choice", [x[0] for x in FILTERS], "any card")], True,
    lambda o: (lambda f: ({"base": 172, "trig": "%s 00 00 00 00 00 01 00 %02x" % (f[2], f[1])},
               _enter("search your deck. You may take %s from your deck, show it to your opponent and put it into your hand. Then shuffle your deck." % f[3])))(next(x for x in FILTERS if x[0] == o["f"]))),
 "Return creatures from your graveyard when it enters": ([("n", "Up to", "int", (1, 4), 1)], False,
    lambda o: ({"base": 52, "trig": "92 08 23 08 00 01 00 %02x 00 01" % o["n"]}, _enter(nn(o["n"], "you may return a creature from your graveyard to your hand.", "return up to %d creatures from your graveyard to your hand.")))),
 "Return creatures to hand when it enters": ([("n", "Up to", "int", (1, 4), 2)], False,
    lambda o: ({"base": 25, "trig": "38 08 23 08 01 04 00 %02x 00 00" % o["n"], "maxn": o["n"]}, _enter("choose up to %d creature%s in the battle zone and return %s to %s hand%s." % (
               o["n"], "" if o["n"] == 1 else "s", "it" if o["n"] == 1 else "them", "its owner's" if o["n"] == 1 else "their owners'", "" if o["n"] == 1 else "s")))),
 "Tap opposing creatures when it enters": ([("n", "Up to", "int", (1, 4), 2)], False,
    lambda o: ({"base": 19, "trig": "35 08 23 08 01 01 00 %02x 00 00" % o["n"], "maxn": o["n"]}, _enter("choose up to %d of your opponent's creatures in the battle zone and tap %s." % (o["n"], "it" if o["n"] == 1 else "them")))),
 "Destroy all creatures up to a power when it enters": ([("p", "Power (thousands)", "int", (1, 3), 2)], True,
    lambda o: ({"base": 51, "trig": "00 00 00 00 03 00 01 %02x 00 00" % o["p"], "msg": "Destroy all creatures with\npower %d000 or less." % o["p"],
                "msg_for": {"086C": "Destroyed creatures in the battle\nzone with power %d000 or less." % o["p"]}},
               _enter("destroy all creatures that have power %d000 or less." % o["p"]))),
 "Destroy one opposing creature up to a power when it enters": ([("p", "Power (thousands)", "int", (1, 9), 4)], False,
    lambda o: ({"base": 187, "effect": 438, "or_bits": [[19, 5]], "trig": "00 00 23 08 01 0c 00 00 00 00", "plim": o["p"], "msg": "Choose 1 opposing creature with\npower %d000 or less." % o["p"]},
               _enter("you may destroy one of your opponent's creatures that has power %d000 or less." % o["p"]))),
 "Top cards of your deck into mana when it enters": ([("n", "Cards", "int", (1, 3), 1)], True,
    lambda o: ({"base": 116, "trig": "00 00 00 00 02 02 01 %02x 00 00" % o["n"], "msg": nn(o["n"], "Put the top card of the deck\ninto the mana zone.", "Put the top %d cards of the deck\ninto the mana zone.")},
               _enter(nn(o["n"], "put the top card of your deck into your mana zone.", "put the top %d cards of your deck into your mana zone.")))),
 "Power attacker (more power while it attacks)": ([("p", "Bonus", "choice", ['+2000', '+3000', '+4000'], "+2000")], False,
    lambda o: ({"base": {'+2000': 83, '+4000': 86, '+3000': 238}[o["p"]], "plus": True}, "Power attacker %s (While attacking, this creature gets %s power.)" % (o["p"], o["p"]))),
 "Power bonus for your creatures (aura)": ([("m", "Which creatures", "civs", None, 0), ("p", "Bonus (thousands)", "int", (1, 9), 1),
                                            ("att", "Only while attacking", "bool", None, False), ("self", "Also this creature", "bool", None, True)], True,
    lambda o: ({"base": 187, "aura": [o["m"] % 31, o["p"], (0 if o["self"] else 1) | (2 if o["att"] else 0)]},
               ("Each of %s%s in the battle zone %s." % (civ_text(o["m"] % 31).replace("your ", "your other " if not o["self"] else "your ", 1), "",
                'has "power attacker +%d000"' % o["p"] if o["att"] else "gets +%d000 power" % o["p"])))),
 "Ability for your creatures (grant)": ([("a", "Ability", "choice", [x[0] for x in ABILS], "blocker"), ("m", "Which creatures", "civs", None, 31)], True,
    lambda o: ({"base": 187, "grant": [dict(ABILS)[o["a"]], o["m"] or 31, 0]}, 'Each of %s in the battle zone has "%s."' % (civ_text(o["m"] or 31), o["a"]))),
 "Power bonus for each card in a zone": ([("p", "Bonus (thousands)", "int", (1, 9), 1), ("z", "Zone", "choice", ZONES, "mana zone"), ("s", "Whose", "choice", SIDES, "your"),
                                          ("t", "Cards counted", "choice", TAPS, "any"), ("att", "Only while attacking", "bool", None, False)], True,
    lambda o: ({"base": 187, "plus": True, "powb": [ZONES.index(o["z"]) + 1, SIDES.index(o["s"]), TAPS.index(o["t"]),
                                                     (1 if o["z"] == "battle zone" else 0) | (2 if o["att"] else 0), 0, o["p"]]},
               "%shis creature gets +%d000 power for each %s%s in %s %s." % ("While attacking, t" if o["att"] else "T", o["p"],
               "" if o["t"] == "any" else o["t"] + " ", ("other creature" if o["z"] == "battle zone" else "shield" if o["z"] == "shields" else "card"),
               o["s"], "battle zone" if o["z"] == "battle zone" else "mana zone" if o["z"] == "mana zone" else "shield zone"))),
 "Your opponent or each player draws when it enters": ([("w", "Who draws", "choice", ["your opponent", "each player"], "your opponent"), ("n", "Cards", "int", (1, 3), 1)], True,
    lambda o: (lambda each: ({"base": 187, "effect": 42, "or_bits": [[19, 2]], "fx": [1, o["n"], 2 if each else 1],
                              "trig": "00 00 23 08 02 07 00 01 00 00" if each else "00 00 00 00 02 07 01 01 00 00",
                              "msg": ("Each player draws " if each else "Your opponent draws ") + nn(o["n"], "a card.", "%d cards.")},
               _enter(("you may have each player draw " if each else "your opponent draws ") + nn(o["n"], "a card.", "%d cards."))))(o["w"] == "each player")),
 "Discard at random when it enters": ([("w", "Who discards", "choice", list(WHO), "your opponent"), ("n", "Cards", "int", (1, 3), 1)], True,
    lambda o: ({"base": 187, "effect": 42, "or_bits": [[19, 2]], "fx": [7, o["n"], WHO[o["w"]][0]], "trig": "00 00 00 00 02 07 01 01 00 00",
                "msg": WHO[o["w"]][1] + nn(o["n"], "a card", "%d cards") + "\nat random."},
               _enter(WHO[o["w"]][2] + nn(o["n"], "a card", "%d cards") + " at random from " + WHO[o["w"]][3] + " hand."))),
 "Top cards of the deck into mana for your opponent or each player": ([("w", "Whose deck", "choice", ["each player", "your opponent"], "each player"), ("n", "Cards", "int", (1, 3), 1)], True,
    lambda o: (lambda who: ({"base": 187, "effect": 42, "or_bits": [[19, 2]], "fx": [2, o["n"], 2 if who == "Each player" else 1], "trig": "00 00 00 00 02 07 01 01 00 00",
                             "msg": who + " puts the top " + nn(o["n"], "card", "%d cards") + "\nof his deck into his mana zone."},
               _enter(who[0].lower() + who[1:] + " puts the top " + nn(o["n"], "card", "%d cards") + " of his deck into his mana zone.")))(
               "Each player" if o["w"] == "each player" else "Your opponent")),
 "Destroy all other creatures with an exact power when it enters": ([("p", "Power (thousands)", "int", (1, 9), 6)], True,
    lambda o: ({"base": 187, "effect": 325, "or_bits": [[19, 6]], "fx": [65, o["p"]], "trig": "00 00 00 00 03 00 01 00 00 00",
                "msg": "Destroy all other creatures that\nhave %d000 power." % o["p"]},
               _enter("destroy all other creatures that have %d000 power." % o["p"]))),
}
# ---- when it happens: a family that works "when you put this creature into the battle zone" can be a Silent Skill or a Wave Striker ability
ENTER = _enter(""); WHENS = ["it enters the battle zone", "Silent Skill", "Wave Striker (when it enters)"]
SS_NOTE = "*Silent Skill: at the start of your turn, if this creature is tapped, you may keep it tapped and use this ability."
WS_NOTE = "*Wave Striker: works while you have 3 or more Wave Striker creatures in the battle zone."
# (family, when) played in a duel: the fields of a new card that was (758 Milporo, 769 Vorg's Engine, 756 Erengi), or a test card of its own
WHEN_OK = {("Draw cards when it enters the battle zone", WHENS[1]), ("Destroy all creatures up to a power when it enters", WHENS[1]),
           ("Search your deck when it enters", WHENS[1]), ("Discard at random when it enters", WHENS[1])}
def when_variant(fields, text, when):
    """the fields / text of an "enters the battle zone" effect as a Silent Skill (the plain record 187, the effect card as "effect", no
    trigger flag, the "Use?" prompt in the list entry, "ss") or as a Wave Striker ability ("ws")"""
    if when == WHENS[0] or not text.startswith(ENTER) or "trig" not in fields: return fields, text
    f = dict(fields)
    if when == WHENS[1]:
        f["effect"] = f.get("effect", f["base"]); f["base"] = 187; f["or_bits"] = [x for x in f.get("or_bits", []) if x[0] != 19]
        b = f["trig"].split(); b[2:4] = ["23", "08"]; f["trig"] = " ".join(b); f["ss"] = True
        body = text[len(ENTER):]; body = body[8:] if body.startswith("you may ") else body
        return f, "Silent Skill: " + body[0].upper() + body[1:] + "\n" + SS_NOTE
    f["ws"] = True
    return f, "Wave Striker: " + text + "\n" + WS_NOTE
for _n, (_s, _t, _f) in list(FAMILIES.items()):
    _d = _f({k[0]: k[4] for k in _s})
    if _d[1].startswith(ENTER) and "trig" in _d[0]:
        FAMILIES[_n] = (_s + [("when", "When", "choice", WHENS, WHENS[0])], _t, (lambda f: lambda o: when_variant(*f(o), o.get("when", WHENS[0])))(_f))
def fam_tested(fam, o):
    """was this family tried in a duel in this form (its own flag; a Silent Skill / Wave Striker form only if a card like it was)"""
    return bool(FAMILIES[fam][1]) and (o.get("when", WHENS[0]) == WHENS[0] or (fam, o["when"]) in WHEN_OK)
ICONSRC = {0: 3, 1: 1, 2: 313, 3: 251, 4: 55, 5: 343}      # FLAGS index -> a DM3 card whose face shows only that ability's icon
ICONBOX = (16, 98, 30, 112)                                  # the first icon's place on a card face
MORE = ["Any ability", "Power attacker / +power", "Can't be blocked", "Can't attack", "Can't attack players", "Attacks each turn if able",
        "Can attack untapped creatures", "No ability icons"]
def fpos(k, r):
    """byte and bit of ability FLAGS[k] in record r (shield trigger: creatures 12.4, spells 28.0)"""
    return (28, 0) if k == 3 and r[2] == 1 else FLAGS[k][1]
def has_flag(r, k):
    o, b = fpos(k, r)
    return bool(r[o] >> b & 1)
DAVA = 371; DAVAMSG = "08DE"         # Dava Torey's effect works on new cards (newcards.asm nc_stub_dv); its message names the card ("msg_for")
def dava_msg(c):
    """a card with Dava Torey's effect gets the game's "came into the battle zone" message with its own name"""
    if c.get("effect", c.get("base")) == DAVA:
        s = "The discarded " + c["name"]; c.setdefault("msg_for", {})[DAVAMSG] = (s if px(s) <= 228 else c["name"]) + "\ncame into the battle zone."      # (228: a line of the duel box)
    elif DAVAMSG in c.get("msg_for", {}):
        del c["msg_for"][DAVAMSG]
        if not c["msg_for"]: del c["msg_for"]
def own_name(c, old):
    """a message of c that starts with the name of card old, from which c has it ("Soderlight's ability ..."), names c instead"""
    for k, t in c.get("msg_for", {}).items():
        t = t.replace("\n", " ")
        for n in (old["name"], old["full"].split(",")[0], "This card"):
            if t.startswith(n + "'s "):
                s = wrap(c["name"] + t[len(n):], 216)      # (the duel box has two lines: without a name that is too wide)
                c["msg_for"][k] = "\n".join(s if len(s) < 3 else wrap("This card" + t[len(n):], 216)); break
# effects that don't work on a copy: game code compares the physical card number (a verified subset, not complete)
IDBOUND = {31: "Tropico's \"can't be blocked\" condition", 187: "Sparkle Flower's blocker with all-light mana", 189: "Aless going to the shields instead of the graveyard",
           235: "Pouch Shell removing only the top evolution card", 249: "Mist Rias's draw (it counts cards with its own number)",
           511: "Scalpel Spider's slayer when attacked", 544: "Thrumiss's tap effect (it counts cards with its own number)",
           553: "Emperor Quazla's draw (it counts cards with its own number)", 601: "Petrova's protection from being chosen",
           602: "Glena Vuele's effect (it counts cards with its own number)", 603: "Mihail's protection for your other creatures"}
OWNWORDS = {"trig": "its own trigger", "trig2": "a second step", "effect2": "a second step", "msg": "its own prompt", "msg2": "its own prompt", "msg_for": "its own message",
            "fx": "its own effect code", "ss": "Silent Skill", "ws": "Wave Striker", "ws_on": "Wave Striker", "aura": "a power aura", "grant": "an ability aura",
            "powb": "a power bonus", "plim": "a power limit", "maxn": "its own limit", "tcond": "a target condition", "evo1": "its own evolution", "evo2": "its own evolution",
            "stat": "a static ability", "stat2": "a static ability", "stat3": "a static ability"}
KEYWORDS = ["blocker", "double breaker", "triple breaker", "shield trigger", "slayer", "speed attacker"]     # = FLAGS[:6]
def norm(text):
    """rules text -> (comparable words, keyword lines): lower case, no bullets / punctuation / reminder text in ( )"""
    t = re.sub(r"(?m)\{k\w+\}|[\u30fb*\u263a]|^#[0-9a-f]{2}", "\n", text.lower()); t = re.sub(r"\([^)]*\)", " ", t)
    out, keys = [], []
    for sent in re.split(r"[\n.]", t):
        w = " ".join(re.sub(r"[^a-z0-9+' ]", " ", sent).split())
        if w in KEYWORDS: keys.append(w)
        elif w: out.append(w)
    return " ".join(out), keys
def family_options():
    """every family with every setting: [{"kind": "fam", "fam", "o", "text", "default"}] (about 2000)"""
    import itertools
    out = []
    for fam, (sets, tested, fn) in FAMILIES.items():
        doms = []
        for key, label, kind, opt, default in sets:
            doms.append(list(range(opt[0], opt[1] + 1)) if kind == "int" else opt if kind == "choice" else [False, True] if kind == "bool" else list(range(32)))
        for vals in itertools.product(*doms):
            o = {st[0]: v for st, v in zip(sets, vals)}
            out.append({"kind": "fam", "fam": fam, "o": o, "text": fn(o)[1], "tested": fam_tested(fam, o),
                        "default": sum(o[st[0]] == st[4] for st in sets) == len(sets), "near": sum(o[st[0]] == st[4] for st in sets)})
    return out
FLAGS = [("Blocker", (16, 1)), ("Double breaker", (13, 2)), ("Triple breaker", (13, 3)), ("Shield trigger", (12, 4)),
         ("Slayer", (17, 6)), ("Speed attacker", (12, 2)), ("Can't be blocked", (16, 5)), ("Can't attack", (14, 6)),
         ("Can't attack players", (14, 5)), ("Attacks each turn if able", (14, 4)), ("Can attack untapped creatures", (15, 1))]

def load_races():
    r = [l.strip() for l in open(os.path.join(P, "script_en", "bank_1EB6D4.txt"), encoding="utf-8")
         if l.strip() and not l.startswith("####")][:52]
    src = open(os.path.join(D, "build_new.py"), encoding="utf-8").read()
    m = re.search(r"^NEW_RACES = (\[.*?\])\n(?=\S)", src, re.S | re.M)
    return r + [x[0] for x in ast.literal_eval(m.group(1))]

# no Duel Masters 2 ROM in the project folder: the English build has no pictures of the old cards. The editor then
# works on build/DM3_EN_main.gba and the build gives those cards filler faces (build_new.py NC_NODM2).
NODM2 = not os.path.exists(os.path.join(P, "Duel Masters 2 - Kirifuda Shoubu Ver. (Japan).gba"))
ENROM = os.path.join(P, "build", "DM3_EN_main.gba" if NODM2 else "DM3_EN.gba")

def load_dm3():
    """{id: (name, rules text)} of DM3's own cards, the card records of the full English ROM"""
    sys.path.insert(0, os.path.join(P, "analysis", "abilities"))
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            import cardtab
        full = {}
        for b, base in (("1D4E84", 0), ("1D6070", 256), ("1D6EC4", 512)):
            txt = open(os.path.join(P, "script_en", "bank_%s.txt" % b), encoding="utf-8").read()
            for m in re.finditer(r"^#### %s:(\d{3}) [^\n]*\n((?:(?!#### ).*\n?)*)" % b, txt, re.M):
                full[base + int(m.group(1))] = m.group(2).strip()
        names = {i: (cardtab.NAME.get(i, "card %d" % i), cardtab.TEXT.get(i, ""), full.get(i) or cardtab.NAME.get(i, "card %d" % i)) for i in range(1, 696)}
    except Exception:
        names = {i: ("card %d" % i, "", "card %d" % i) for i in range(1, 696)}
    en = open(ENROM, "rb").read()
    return names, lambda i: en[0x213EA0 + 32 * i:0x213EA0 + 32 * i + 32]

# ---- rules text and names: the characters and widths of the game's text font, pictures that are no card scan
TYPED = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u00d7": "x",
                       "\u00a0": " ", "\t": " ", "\u2022": "*",      # pasted characters -> the ones the game font has
                       "\u200b": None, "\u200e": None, "\u00ad": None, "\ufeff": None})      # (invisible ones: dropped)
def px(s):
    """width of s in the game's text font (build/en_widths.json, written by tools/build.py); other glyphs and {Kxxx} icons 12 px"""
    s, n = re.subn(r"\{K[0-9A-Fa-f]{3}\}", "", s)
    return 12 * n + sum(glyph_widths().get(ord(ch), 12) if ord(ch) < 127 else 12 for ch in s)
def glyph_widths():
    if not hasattr(px, "w"):
        try: px.w = {int(k, 16): w for k, w in json.load(open(os.path.join(P, "build", "en_widths.json"), encoding="utf-8")).items()}
        except Exception: px.w = {k: 7 for k in range(32, 127)}
    return px.w
def no_glyph(lines):
    """the characters of the rules lines that the game's text font doesn't have"""
    if os.path.join(P, "tools") not in sys.path: sys.path.insert(0, os.path.join(P, "tools"))
    from codec import encode, CANON
    bad = []
    for ch in re.sub(r"\{K[0-9A-Fa-f]{3}\}", "", "".join(re.sub(r"^#[0-9A-Fa-f]{2}", "", l) for l in lines)):
        try: ok = len(encode(ch)) > 0 and (ord(ch) > 126 or ch in CANON or ord(ch) in glyph_widths())      # (else a kana / Greek letter shows)
        except ValueError: ok = False
        ch = ch if ch.isprintable() else "U+%04X" % ord(ch)
        if not ok and ch not in bad: bad.append(ch)
    return bad
def wrap(text, room=204):
    """text as the game's lines: at most room px each (216 px of tools/gen_cardtext.py less the 12 px bullet / indent)"""
    out, cur = [], ""
    for word in text.split():
        while px(word) > room:
            n = next(k for k in range(len(word), 0, -1) if px(word[:k]) <= room or k == 1)
            if cur: out.append(cur); cur = ""
            out.append(word[:n]); word = word[n:]
        t = (cur + " " + word).strip(" ")
        if cur and px(t) > room: out.append(cur); cur = word
        else: cur = t
    return out + [cur] if cur or not out else out
def as_scan(im, box):
    """picture im as a card scan: one that is none is centre-cropped to the picture window's shape and placed in the window of an empty card
    (one placed in the other window, because the card was a creature / a spell then, is moved to box)"""
    bw, bh = box[2] - box[0], box[3] - box[1]
    if abs(im.size[0] / im.size[1] - 735 / 1037) <= 0.03:
        b = im.getbbox() if im.size == (735, 1037) else None; o = WIKI_BOX if box == WIKI_BOX_SP else WIKI_BOX_SP
        if not b or not (o[0] <= b[0] and b[1] >= o[1] and b[2] <= o[2] and b[3] <= o[3]) or (b[0] >= box[0] and b[2] <= box[2]): return im
        im = im.crop(o)
    w, h = im.size
    if w * bh > h * bw: nw = h * bw // bh; im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else: nh = w * bh // bw; im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    card = Image.new("RGB", (735, 1037), (0, 0, 0)); card.paste(im.resize((bw, bh), Image.LANCZOS), box[:2])
    return card

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Duel Masters 3 - card editor"); self.geometry("%dx%d" % (min(1400, self.winfo_screenwidth() - 60), min(860, self.winfo_screenheight() - 90))); self.minsize(1180, 720)
        self.cards = json.load(open(SPEC, encoding="utf-8")); self.races = load_races()
        self.dm3, self.erec = load_dm3(); self.cur = None; self.dirty = False; self.imgs = {}
        self.old = {c["id"]: c for c in (json.load(open(OLDSPEC, encoding="utf-8")) if os.path.exists(OLDSPEC) else [])}
        self.build_ui(); self.fill_list()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        try:                                         # window place and the last card of the previous run
            st = json.load(open(STATE, encoding="utf-8"))
            if STATE_ON:
                w, h, x, y = map(int, re.fullmatch(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", st["geometry"]).groups())
                vx, vy = self.winfo_vrootx(), self.winfo_vrooty()          # (a second screen may be gone since)
                x = max(vx, min(x, vx + self.winfo_vrootwidth() - 300)); y = max(vy, min(y, vy + self.winfo_vrootheight() - 200))
                self.geometry("%dx%d+%d+%d" % (w, h, x, y)); self.after(50, lambda: self.select_id(st["card"]))
        except Exception: pass

    def report_callback_exception(self, *a):
        """an error in a button / key / list action: shown (started by double-click there is no console), one at a time"""
        import traceback
        if getattr(self, "_errbox", False): return
        self._errbox = True
        try: messagebox.showerror("Card editor", "Unexpected error:\n\n" + "".join(traceback.format_exception(*a))[-1500:])
        finally: self._errbox = False

    # ---------------------------------------------------------------- data helpers
    def rec(self, c):
        """the 32-byte record the build will write (base record + overrides)"""
        r = bytearray(self.erec(c.get("base", c["id"])))
        for k, off in (("civ", 0), ("race", 1), ("cost", 3), ("rarity", 5)):
            if k in c: r[off] = self.races.index(c[k]) + 1 if isinstance(c[k], str) else c[k]
        if "power" in c: struct.pack_into("<H", r, 6, c["power"])
        for o, b in c.get("or_bits", []): r[o] |= 1 << b
        for o, b in c.get("clear_bits", []): r[o] &= ~(1 << b) & 0xFF
        return r
    def art_box(self, c): return WIKI_BOX_SP if self.rec(c)[2] == 1 else WIKI_BOX        # the picture window on a card scan
    def art_path(self, c): return os.path.join(D, "wiki_art", c.get("art") or "?")
    def is_old(self, c): return c["id"] < 696
    def old_entry(self, i):
        """the entry of an original card: its saved edits, or a fresh one (names only)"""
        return self.old.get(i) or {"id": i, "name": self.dm3[i][0], "full": self.dm3[i][2]}
    @staticmethod
    def paras(lines):
        """rules lines -> paragraphs for the text box (the wrapped lines of a bullet joined)"""
        out = []
        for l in lines:
            if out and not l.startswith(("*", "#", "{K", "\u21ba", "\u263a", "\u30fd", "\U0001f441")) and not out[-1].startswith("#"): out[-1] += " " + l
            else: out.append(l)
        return out
    def plus_auto(self, c, lines):
        """does the card face get a "+" after the power: its rules text (lines; None / empty = the text of the card
        it works like) gives the card itself more power (abilities in quotes are given to other cards)"""
        text = " ".join(lines) if lines else self.dm3.get(c["id"] if self.is_old(c) else c.get("effect", c.get("base")), ("", ""))[1]
        t = re.sub(r'"[^"]*"', "", text)
        if not lines and (c.get("powb") or c.get("ws_on", {}).get("power_add")): return True      # own bonus data, no own text
        return bool(re.search(r"power attacker|(this creature|each of your(?! other)[^.]*) gets \+\d+ power", t, re.I))
    def rules_of(self, c):
        return "\n".join(self.paras(c.get("rules", [])))

    # ---------------------------------------------------------------- window
    def build_ui(self):
        st = ttk.Style(self); st.theme_use("clam"); self.configure(bg=BG)
        F = ("Segoe UI", 10)
        st.configure(".", background=BG, foreground=FG, fieldbackground=FIELD, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                     troughcolor=PANEL, focuscolor=ACC, selectbackground=SEL, selectforeground="#ffffff", insertcolor=FG, font=F)
        st.configure("TLabelframe", background=BG, bordercolor=BORDER, relief="solid", borderwidth=1)
        st.configure("TLabelframe.Label", background=BG, foreground=ACC, font=("Segoe UI Semibold", 10))
        st.configure("TButton", background=FIELD, foreground=FG, padding=(10, 5), relief="flat", borderwidth=0)
        st.map("TButton", background=[("disabled", PANEL), ("active", "#3a4258")], foreground=[("disabled", "#5b6172")])
        st.configure("Accent.TButton", background=ACC, foreground="#15130c", font=("Segoe UI Semibold", 10))
        st.map("Accent.TButton", background=[("disabled", "#5c4d24"), ("active", "#ffcf5c")], foreground=[("disabled", "#2a2416")])
        for wn in ("TEntry", "TSpinbox", "TCombobox"):
            st.configure(wn, fieldbackground=FIELD, foreground=FG, arrowcolor=FG, padding=3, borderwidth=1)
            st.map(wn, fieldbackground=[("disabled", PANEL), ("readonly", FIELD)], foreground=[("disabled", "#5b6172")],
                   selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", FG)], bordercolor=[("focus", ACC)])
        st.configure("TCheckbutton", background=BG, foreground=FG, indicatorcolor=FIELD, indicatorbackground=FIELD)
        st.configure("TCheckbutton", font=("Segoe UI", 9), indicatorforeground="#15130c", upperbordercolor=BORDER, lowerbordercolor=BORDER)
        st.map("TCheckbutton", indicatorcolor=[("selected", ACC)], indicatorbackground=[("selected", ACC)], background=[("active", BG)], foreground=[("disabled", "#5b6172")])
        st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=36, borderwidth=0, font=F)
        st.map("Treeview", background=[("selected", SEL)], foreground=[("selected", "#ffffff")])
        st.configure("Treeview.Heading", background=BG, foreground=DIM, relief="flat", font=("Segoe UI Semibold", 9), padding=4)
        st.map("Treeview.Heading", background=[("active", PANEL)])
        st.configure("TNotebook", background=BG, borderwidth=0); st.configure("TNotebook.Tab", background=PANEL, foreground=DIM, padding=(12, 5))
        st.map("TNotebook.Tab", background=[("selected", FIELD)], foreground=[("selected", FG)])
        st.configure("TScrollbar", background=FIELD, troughcolor=BG, arrowcolor=DIM, borderwidth=0); st.map("TScrollbar", background=[("active", "#3a4258")])
        st.configure("TScale", background=ACC, troughcolor=FIELD, bordercolor=FIELD, lightcolor=ACC, darkcolor=ACC); st.configure("TProgressbar", background=ACC, troughcolor=FIELD)
        st.configure("TSeparator", background=BORDER)
        st.configure("Head.TLabel", font=("Segoe UI Semibold", 17)); st.configure("Hint.TLabel", foreground=DIM, font=("Segoe UI", 9))
        st.configure("Brand.TLabel", foreground=ACC, font=("Segoe UI Black", 11))
        for key, val in (("*TCombobox*Listbox.background", FIELD), ("*TCombobox*Listbox.foreground", FG), ("*TCombobox*Listbox.selectBackground", SEL),
                         ("*Text.background", FIELD), ("*Text.foreground", FG), ("*Text.insertBackground", FG), ("*Text.relief", "flat"),
                         ("*Text.selectBackground", SEL), ("*Text.highlightThickness", 0), ("*Text.padX", 6), ("*Text.padY", 4),
                         ("*Listbox.background", PANEL), ("*Listbox.foreground", FG), ("*Listbox.selectBackground", SEL), ("*Listbox.relief", "flat"),
                         ("*Listbox.highlightThickness", 0), ("*Toplevel.background", BG), ("*Menu.background", FIELD), ("*Menu.foreground", FG),
                         ("*Menu.activeBackground", SEL), ("*Menu.activeForeground", "#ffffff")):
            self.option_add(key, val)
        # ---- toolbar
        bar = ttk.Frame(self, padding=(8, 6)); bar.pack(side="top", fill="x")
        ttk.Label(bar, text="DUEL MASTERS 3  \u00b7  CARD EDITOR", style="Brand.TLabel").pack(side="left", padx=(2, 18))
        ttk.Button(bar, text="\uff0b New card", command=self.new_card).pack(side="left")
        self.dupb = ttk.Button(bar, text="Duplicate", command=lambda: self.new_card(src=True)); self.dupb.pack(side="left", padx=(4, 0))
        self.delb = ttk.Button(bar, text="Delete", command=self.delete_card); self.delb.pack(side="left", padx=(4, 16))
        ttk.Button(bar, text="Save  (Ctrl+S)", command=self.save).pack(side="left")
        self.buildb = ttk.Button(bar, text="Save + Build ROM  (Ctrl+B)", style="Accent.TButton", command=self.build); self.buildb.pack(side="left", padx=4)
        self.prog = ttk.Progressbar(bar, mode="indeterminate", length=120)
        self.status = ttk.Label(bar, text="", style="Hint.TLabel"); self.status.pack(side="left", padx=10)
        self.bind("<Control-s>", lambda e: self.save()); self.bind("<Control-b>", lambda e: self.build())
        self.bind("<Control-f>", lambda e: (self.qe.focus_set(), self.qe.select_range(0, "end")))
        ttk.Separator(self).pack(side="top", fill="x")
        # ---- left: search, filters, list
        left = ttk.Frame(self, padding=8); left.pack(side="left", fill="y")
        self.q = tk.StringVar(); self.q.trace_add("write", lambda *a: self.fill_list())
        self.qe = ttk.Entry(left, textvariable=self.q); self.qe.pack(fill="x")
        ttk.Label(left, text="Search by name or number  (Ctrl+F)", style="Hint.TLabel").pack(anchor="w")
        fr = ttk.Frame(left); fr.pack(fill="x", pady=4)
        self.fkind = tk.StringVar(value="All cards"); self.fciv = tk.StringVar(value="All civilizations"); self.ftype = tk.StringVar(value="All types")
        chips = tk.Frame(left, bg=BG); chips.pack(fill="x", pady=(6, 0)); self.chips = {}
        def chip(val, text, col):
            ci = CIVS.index(val) if val in CIVS else None
            b = tk.Label(chips, text=text if ci is None else "", font=("Segoe UI Semibold", 9), padx=9 if ci is None else 12, pady=3, cursor="hand2")
            if ci is not None: b.config(image=self.civ_icon(ci, 22), compound="center")
            b.pack(side="left", padx=(0, 4))
            b.bind("<Button-1>", lambda e: (self.fciv.set(val), self.fill_list())); self.chips[val] = (b, col)
        chip("All civilizations", "All", FG)
        for k, name in enumerate(CIVS): chip(name, name, CIVCOL[k])
        chip("Multicolored", "Multi", ACC)
        ab = tk.Frame(left, bg=BG); ab.pack(fill="x", pady=(6, 0)); self.fabil = set(); self.abchips = {}; self.fmore = tk.StringVar(value=MORE[0])
        def toggle(k):
            self.fabil ^= {k}; self.fill_list()
        for k, short in enumerate(("Blocker", "Double", "Triple", "Trigger", "Slayer", "Speed")):
            b = tk.Label(ab, text=" " + short, image=self.icon(k, 18), compound="left", font=("Segoe UI", 9), padx=5, pady=2, cursor="hand2")
            b.grid(row=k // 3, column=k % 3, sticky="ew", padx=(0, 4), pady=(0, 4)); b.bind("<Button-1>", lambda e, k=k: toggle(k)); self.abchips[k] = b
        for k in range(3): ab.columnconfigure(k, weight=1)
        cbm = ttk.Combobox(ab, textvariable=self.fmore, values=MORE, state="readonly", width=24); cbm.grid(row=0, column=3, rowspan=2, sticky="e", padx=(4, 0))
        cbm.bind("<<ComboboxSelected>>", lambda e: self.fill_list())
        for var, vals, w in ((self.fkind, ["All cards", "Original", "New", "Custom", "Edited"], 12), (self.ftype, ["All types", "Creature", "Spell"], 11)):
            cb = ttk.Combobox(fr, textvariable=var, values=vals, width=w, state="readonly"); cb.pack(side="left", padx=(0, 4))
            cb.bind("<<ComboboxSelected>>", lambda e: self.fill_list())
        tf = ttk.Frame(left); tf.pack(fill="both", expand=True)
        self.lb = ttk.Treeview(tf, columns=("id", "name", "civ", "cost", "pow"), show="tree headings", selectmode="browse", height=14)
        self.lb.column("#0", width=128, stretch=False, anchor="w"); self.lb.heading("#0", text="")
        for col, text, w, anchor in (("id", "No.", 36, "e"), ("name", "Name", 180, "w"), ("civ", "Civ.", 60, "w"), ("cost", "Cost", 38, "e"), ("pow", "Power", 50, "e")):
            self.lb.heading(col, text=text, command=lambda c=col: self.sort_by(c)); self.lb.column(col, width=w, anchor=anchor, stretch=col == "name")
        sb = ttk.Scrollbar(tf, command=self.lb.yview); self.lb.configure(yscrollcommand=sb.set)
        self.lb.pack(side="left", fill="both", expand=True); sb.pack(side="left", fill="y")
        for k, col in enumerate(CIVCOL): self.lb.tag_configure("c%d" % k, foreground=col)
        self.lb.tag_configure("mod", font=("Segoe UI", 9, "bold")); self.lb.tag_configure("odd", background="#1d212c")
        self.heads = {"id": "No.", "name": "Name", "civ": "Civ.", "cost": "Cost", "pow": "Power"}
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Duplicate as a new card", command=lambda: self.new_card(src=True))
        menu.add_command(label="Delete / undo edits", command=self.delete_card)
        def popup(e):
            row = self.lb.identify_row(e.y)
            if row: self.lb.selection_set(row); self.update_idletasks(); menu.tk_popup(e.x_root, e.y_root)
        self.lb.bind("<Button-3>", popup)
        self.qe.bind("<Return>", lambda e: self.shown and self.select_id(self.shown[0]["id"]))
        self.lb.bind("<<TreeviewSelect>>", self.on_select)
        self.qe.bind("<Down>", lambda e: (self.lb.focus_set(), self.shown and self.select_id(self.shown[0]["id"]), self.lb.focus(str(self.shown[0]["id"])) if self.shown else None))
        self.qe.bind("<Escape>", lambda e: self.q.set(""))
        self.count = ttk.Label(left, text="", style="Hint.TLabel"); self.count.pack(anchor="w")
        self.sortcol = "id"; self.sortrev = False
        # ---- right: picture + face
        right = ttk.Frame(self, padding=8); right.pack(side="right", fill="y")
        pf = ttk.LabelFrame(right, text="Picture", padding=6); pf.pack(fill="x")
        self.artl = ttk.Label(pf, anchor="center"); self.artl.pack()
        ttk.Button(pf, text="Choose picture...", command=self.pick_art).pack(pady=4)
        ttk.Label(pf, text="Yellow box = the small picture in duels.\nDrag it with the mouse; wheel or slider = size.", style="Hint.TLabel", justify="left").pack(anchor="w")
        self.crop = [tk.DoubleVar(value=x) for x in (0.12, 0.17, 0.76)]; self.boxfrac = (0.76, 0.5)
        rw = ttk.Frame(pf); rw.pack(fill="x")
        ttk.Label(rw, text="Size", width=5).pack(side="left")
        ttk.Scale(rw, from_=0.2, to=1.0, variable=self.crop[2], command=lambda e: size()).pack(side="left", fill="x", expand=True)
        def size():                                  # the box stays inside the picture
            fw = self.crop[2].get(); fh = fw * 16 / 26 * (WIKI_BOX[2] - WIKI_BOX[0]) / (WIKI_BOX[3] - WIKI_BOX[1])
            self.crop[0].set(max(0.0, min(1 - fw, self.crop[0].get()))); self.crop[1].set(max(0.0, min(1 - fh, self.crop[1].get()))); self.show_art()
        def drag(e):
            if self.cur is None or not self.cur.get("art"): return
            bw, bh = self.boxfrac
            self.crop[0].set(max(0.0, min(1 - bw, e.x / 240 - bw / 2))); self.crop[1].set(max(0.0, min(max(0.0, 1 - bh), e.y / 200 - bh / 2))); self.show_art()
        def wheel(e):
            self.crop[2].set(max(0.2, min(1.0, self.crop[2].get() + (0.04 if e.delta > 0 else -0.04)))); size()
        self.artl.bind("<Button-1>", drag); self.artl.bind("<B1-Motion>", drag); self.artl.bind("<MouseWheel>", wheel); self.artl.config(cursor="fleur")
        ff = ttk.LabelFrame(right, text="Card face in the last built ROM", padding=6); ff.pack(fill="x", pady=8)
        self.facel = ttk.Label(ff, anchor="center"); self.facel.pack()
        # ---- middle: the form
        mid = ttk.Frame(self, padding=8); mid.pack(side="left", fill="both", expand=True)
        self.head = ttk.Label(mid, text="Choose a card on the left", style="Head.TLabel"); self.head.pack(anchor="w")
        self.info = ttk.Label(mid, text="", style="Hint.TLabel", wraplength=520, justify="left"); self.info.pack(anchor="w")
        cb_ = tk.Frame(mid, bg=BG); cb_.pack(fill="x", pady=(3, 8))
        self.civbar = cb_; self.civsel = [0]; self.civ_lock = False
        f = ttk.LabelFrame(mid, text="Card", padding=6); f.pack(fill="x"); self.v = {}; self.w = {}
        def field(r, label, key, width=30, values=None, col=0, span=1):
            ttk.Label(f, text=label).grid(row=r, column=col, sticky="w", padx=2, pady=2)
            var = tk.StringVar(); self.v[key] = var
            w = (ttk.Combobox(f, textvariable=var, values=values, width=width, state="readonly") if values is not None
                 else ttk.Entry(f, textvariable=var, width=width))
            w.grid(row=r, column=col + 1, columnspan=span, sticky="w", padx=2, pady=2); self.w[key] = w
        field(0, "Full name", "full", 52, span=3)
        self.fullhint = ttk.Label(f, text="", style="Hint.TLabel"); self.fullhint.grid(row=0, column=4, sticky="w"); field(1, "List name", "name", 22)
        self.namelen = ttk.Label(f, text="", style="Hint.TLabel"); self.namelen.grid(row=1, column=2, columnspan=2, sticky="w")
        self.v["name"].trace_add("write", lambda *a: self.namelen.config(text="%d / 17 letters" % len(self.v["name"].get()),
                                 foreground="#ff6b6b" if len(self.v["name"].get()) > 17 and self.cur and self.v["name"].get() != self.cur["name"] else DIM))
        ttk.Label(f, text="Civilization").grid(row=2, column=0, sticky="w", padx=2, pady=2); self.v["civ"] = tk.StringVar()
        self.civf = tk.Frame(f, bg=BG); self.civf.grid(row=2, column=1, columnspan=4, sticky="w", padx=2, pady=2)
        field(3, "Cost", "cost", 6); field(3, "Power", "power", 8, col=2)
        for key, new in (("cost", ttk.Spinbox(f, from_=0, to=13, textvariable=self.v["cost"], width=5)),
                         ("power", ttk.Combobox(f, textvariable=self.v["power"], values=[str(x) for x in range(500, 15001, 500)], width=8))):
            info = self.w[key].grid_info(); self.w[key].destroy(); self.w[key] = new
            new.grid(row=info["row"], column=info["column"], sticky="w", padx=2, pady=2)
        field(4, "Race", "race", 22, ["(none)"] + self.races); field(4, "Rarity", "rarity", 5, RAR, col=2)
        field(5, "Number", "number", 10)
        self.v["plus"] = tk.StringVar(value="auto")     # no box: the "+" after the power follows the rules text (plus_auto);
                                                        # a stored value that differs is kept until the text changes
        ef = ttk.LabelFrame(mid, text="What the card does", padding=6); ef.pack(fill="x", pady=6)
        self.effl = ttk.Label(ef, text="", wraplength=500, justify="left"); self.effl.pack(anchor="w")
        er = ttk.Frame(ef); er.pack(anchor="w", pady=(4, 2))
        self.effb = ttk.Button(er, text="Choose effect...  (Ctrl+E)", style="Accent.TButton", command=self.choose_effect); self.effb.pack(side="left")
        self.textb = ttk.Button(er, text="Reset rules text", command=self.copy_text); self.textb.pack(side="left", padx=4)
        self.bind("<Control-e>", lambda e: self.choose_effect())
        self.setf = ttk.Frame(ef); self.setf.pack(anchor="w", fill="x")          # the settings of a built effect (show)
        fl = tk.Frame(ef, bg=BG); fl.pack(anchor="w", fill="x", pady=(4, 0))
        self.fv = []
        def flagchip(k, name):                        # an ability: a chip with the game's icon, lit when the card has it
            var = tk.IntVar(); self.fv.append(var)
            b = tk.Label(fl, text=" " + name, font=("Segoe UI", 9), padx=6, pady=3, cursor="hand2", anchor="w")
            ic = self.icon(k, 18) if k in ICONSRC else None
            if ic: b.config(image=ic, compound="left")
            b.grid(row=k // 3, column=k % 3, sticky="ew", padx=(0, 4), pady=(0, 4))
            def paint(*a): b.config(bg=SEL if var.get() else FIELD, fg="#ffffff" if var.get() else "#98a1b6")
            var.trace_add("write", paint); paint()
            b.bind("<Button-1>", lambda e: (var.set(0 if var.get() else 1), self.mark(), self.after(10, self.check_text)))
        for k, (name, bit) in enumerate(FLAGS): flagchip(k, name)
        for k in range(3): fl.columnconfigure(k, weight=1, uniform="fl")
        low = ttk.Frame(mid); low.pack(fill="both", expand=True)       # the rules text (left) beside the reference text / build log (right)
        low.columnconfigure(0, weight=1, uniform="low"); low.columnconfigure(1, weight=1, uniform="low"); low.rowconfigure(0, weight=1)
        rf = ttk.LabelFrame(low, text="Rules text", padding=6); rf.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        mr = ttk.Frame(rf); mr.pack(side="bottom", anchor="w", fill="x")
        self.matchl = ttk.Label(mr, text="", wraplength=250, justify="left"); self.matchl.pack(anchor="w")
        self.matchb = ttk.Button(mr, text="", command=lambda: None)
        self.rulehint = ttk.Label(rf, text="", style="Hint.TLabel", wraplength=250, justify="left"); self.rulehint.pack(side="bottom", anchor="w")
        self.rules = tk.Text(rf, height=5, width=30, wrap="word", font=("Segoe UI", 10), undo=True); self.rules.pack(fill="both", expand=True)
        self.rules.bind("<KeyRelease>", lambda e: self.rule_hint())
        self.tabs = ttk.Notebook(low); self.tabs.grid(row=0, column=1, sticky="nsew", pady=(6, 0))
        self.reft = tk.Text(self.tabs, height=3, width=30, state="disabled", foreground=FG, wrap="word", font=("Segoe UI", 9), borderwidth=0)
        self.log = tk.Text(self.tabs, height=3, width=30, state="disabled", foreground=FG, wrap="word", font=("Consolas", 9), borderwidth=0)
        self.tabs.add(self.reft, text="Reference text", padding=4); self.tabs.add(self.log, text="Build log", padding=4)

    def set_ref(self, text):
        """the title of the reference tab; "Build log" = show the log tab"""
        if text == "Build log": self.tabs.select(1)
        else: self.tabs.tab(0, text=text); self.tabs.select(0)

    def civ_icon(self, k, size=26, dim=False):
        """civilization k's emblem, drawn here: sun rings, water tube, horned mask, gear, weave"""
        self._cv = getattr(self, "_cv", {})
        if (k, size, dim) not in self._cv:
            from PIL import ImageDraw
            import math
            N = 240; im = Image.new("RGBA", (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = N / 2
            col = {0: "#ffd91a", 1: "#19c3ff", 2: "#c9c9d6", 3: "#ff2a1a", 4: "#2fc23a"}[k]
            if k == 0:
                for r, n, w in ((104, 30, 10), (72, 24, 8), (42, 18, 6)):
                    for a in range(n):
                        x, y = c + r * math.cos(6.2832 * a / n), c + r * math.sin(6.2832 * a / n); d.ellipse((x - w, y - w, x + w, y + w), fill=col)
            elif k == 1:
                d.rounded_rectangle((14, 62, 226, 178), radius=30, fill=col); d.ellipse((176, 62, 226, 178), outline="white", width=9)
                pts = [(30, 150), (70, 120), (100, 150), (130, 100), (165, 125)]
                d.line(pts, fill="white", width=9, joint="curve")
                for x, y in pts[1:4]: d.ellipse((x - 11, y - 11, x + 11, y + 11), fill="white")
            elif k == 2:
                d.polygon([(4, 70), (60, 104), (c, 96), (180, 104), (236, 70), (200, 140), (168, 150), (c, 222), (72, 150), (40, 140)], fill=col)
                d.polygon([(4, 70), (60, 112), (84, 122), (50, 128)], fill="#151821"); d.polygon([(236, 70), (180, 112), (156, 122), (190, 128)], fill="#151821")
                d.polygon([(c, 60), (172, 104), (160, 160), (c, 222), (80, 160), (68, 104)], fill=col)
                d.polygon([(c, 60), (172, 104), (160, 160), (c, 222)], fill="#8a8a99")
                d.polygon([(88, 122), (112, 130), (92, 138)], fill="#151821"); d.polygon([(152, 122), (128, 130), (148, 138)], fill="#151821")
            elif k == 3:
                for a in range(8):
                    t = 6.2832 * a / 8; q = [(c + r * math.cos(t + da), c + r * math.sin(t + da)) for r, da in ((70, -0.24), (114, -0.17), (114, 0.17), (70, 0.24))]
                    d.polygon(q, fill=col)
                d.ellipse((c - 86, c - 86, c + 86, c + 86), fill=col); d.ellipse((c - 40, c - 40, c + 40, c + 40), fill=(0, 0, 0, 0))
            else:
                for x0 in (10, 118):
                    for n in range(4):
                        y = 78 + 28 * n; o = 14 if n % 2 else 0
                        d.line([(x0 + o, y + 14), (x0 + 56 + o, y - 14)], fill=col, width=13); d.line([(x0 + 42 - o, y - 14), (x0 + 98 - o, y + 14)], fill=col, width=13)
            if dim: im.putalpha(im.getchannel("A").point(lambda a: a * 2 // 5))
            self._cv[(k, size, dim)] = ImageTk.PhotoImage(im.resize((size, size), Image.LANCZOS))
        return self._cv[(k, size, dim)]

    def draw_civs(self):
        """the five civilization emblems, each with a tick-box (ticking order = order on the card; an original card has one),
        and the colour bar under the name"""
        for w in self.civf.winfo_children() + self.civbar.winfo_children(): w.destroy()
        self.v["civ"].set(CIVS[self.civsel[0]])
        def toggle(k):
            if self.civ_lock: self.civsel = [k]
            elif k not in self.civsel: self.civsel.append(k)
            elif len(self.civsel) > 1: self.civsel.remove(k)
            else: return
            self.draw_civs(); self.mark()
        for k in range(5):
            on = k in self.civsel
            b = tk.Label(self.civf, text=" \u2611" if on else " \u2610", image=self.civ_icon(k, 26, not on), compound="left", bg=SEL if on else FIELD,
                         fg=CIVCOL[k] if on else DIM, font=("Segoe UI Symbol", 12), padx=6, pady=1, cursor="hand2")
            b.pack(side="left", padx=(0, 4)); b.bind("<Button-1>", lambda e, k=k: toggle(k))
        ttk.Label(self.civf, text=" " + " + ".join(CIVS[k] for k in self.civsel), style="Hint.TLabel").pack(side="left")
        for k in self.civsel: tk.Frame(self.civbar, height=5, bg=CIVCOL[k]).pack(side="left", fill="x", expand=True)

    def mark(self, dirty=True):
        self.dirty = dirty; self.status.config(text="unsaved changes" if dirty else "saved")
        self.title(("* " if dirty else "") + "Duel Masters 3 - card editor")

    def rule_hint(self):
        lines = self.rules_lines(); n = len(lines)
        if self.cur is not None and lines != self.cur.get("rules", []): self.v["plus"].set("auto")
        old = self.cur is not None and self.is_old(self.cur)
        self.rulehint.config(text=("%d lines in the game. " % n if n else
                                   "Empty = it keeps its original text. " if old else "Empty = the card shows no text. " if self.cur is not None and self.no_text(self.cur) else
                                   "Empty = the text of the card it was copied from. ")
                             + "Start a line with * for a new bullet.")
        if getattr(self, "_chk", None): self.after_cancel(self._chk)
        self._chk = self.after(350, self.check_text)

    # ---------------------------------------------------------------- effects: options, search, text check
    def options(self):
        """everything a card can do: the family settings (FAMILIES) and every card's own effect"""
        if not hasattr(self, "_fopt"):
            self._fopt = family_options()
            for o in self._fopt: o["norm"] = norm(o["text"])[0]; o["when"], o["what"] = categories(o["text"], False); o["title"] = "\u2605 " + o["text"].split("\n")[0]
        cards = []
        for kind, i, name, text, when, what in self.catalog():
            cards.append({"kind": kind, "id": i, "text": text, "norm": norm(text)[0], "when": when, "what": what, "title": "%d  %s" % (i, name), "tested": True})
        return self._fopt + cards

    def no_text(self, c):
        """an empty rules box means "no text" for this card (not "the text of the card it works like"): it says so already,
        or it is a plain record 187 with a text of its own"""
        return not self.is_old(c) and (c.get("rules") == [] or ("rules" in c and not c.get("built") and c.get("effect", c["base"]) == 187 and self.cur_text(c) == ""))

    def cur_text(self, c):
        """the text of what card c does now (None: own effect data the editor can't read back)"""
        if c.get("built") and c["built"][0] in FAMILIES: return FAMILIES[c["built"][0]][2](c["built"][1])[1]
        if any(k not in BASIC and k not in ("base", "effect", "or_bits", "clear_bits") for k in c): return None
        if c.get("effect", c["base"]) == 187 and "rules" in c: return ""      # 187 as a plain record: the card does nothing
        return self.dm3.get(c.get("effect", c["base"]), ("", ""))[1]

    def check_text(self):
        """under the rules box: does the text say what the card does? offers the matching / the closest effects"""
        self._chk = None; c = self.cur
        self.matchb.pack_forget()
        if c is None or self.is_old(c): self.matchl.config(text=""); return
        typed, keys = norm(self.rules.get("1.0", "end")); now = self.cur_text(c)
        if not typed and not keys:
            self.matchl.config(text="" if now is None or c.get("built") or "rules" in c else "The card shows the text of the card it works like (on the right).", foreground=DIM); return
        if now is None: self.matchl.config(text="This card has effect data of its own; its text can't be checked.", foreground=DIM); return
        ticked = {KEYWORDS[k] for k in range(6) if self.fv[k].get()}
        if set(keys) != ticked and (keys or typed):
            miss = sorted(set(keys) - ticked); extra = sorted(ticked - set(keys))
            self.matchl.config(text="\u2716 " + " ".join(x for x in ("The text says %s, but that ability is not ticked." % ", ".join(miss) if miss else "",
                               "Ticked but not in the text: %s." % ", ".join(extra) if extra else "") if x), foreground="#ff6b6b"); return
        if typed == norm(now)[0]: self.matchl.config(text="\u2714 The text says what the card does.", foreground="#6fd08c"); return
        exact = [o for o in self.options() if o["norm"] == typed and typed and o.get("id") != c["id"]]
        if exact:
            o = sorted(exact, key=lambda o: (o["kind"] != "fam", o["kind"] != "dm3"))[0]
            self.matchl.config(text="\u2716 The card does something else. This text is: %s" % o["title"][:60], foreground="#ff6b6b")
            self.matchb.config(text="Use that effect", command=lambda: self.use_option(o, keep_text=True))
        else:
            self.matchl.config(text="\u2716 No card does exactly this; the card does something else.", foreground="#ff6b6b")
            self.matchb.config(text="Show the closest effects...", command=lambda: self.choose_effect(like=typed))
        self.matchb.pack(anchor="w", pady=(3, 0))

    def idbound(self, i):
        """card i's effect is tied to its card number and can't be copied (a message says so). A new card counts by the card it works
        like, unless it has effect data of its own, or uses 187 as its plain record with a rules text of its own (an empty one counts)"""
        src = next((x for x in self.cards if x["id"] == i), None)
        e = i if src is None else src.get("effect", src["base"])
        if e not in IDBOUND or (src is not None and ((e == 187 and "rules" in src) or any(k not in BASIC + ("base", "effect", "or_bits", "clear_bits", "custom") for k in src))): return False
        messagebox.showinfo("Card editor", "This effect can't be copied to another card: the game ties %s to the original card's number, so a copy would show the text without doing it." % IDBOUND[e])
        return True

    def use_option(self, o, keep_text=False):
        """the selected card gets option o (options()); its rules text becomes the effect's text unless keep_text"""
        c = self.cur
        if c is None or self.is_old(c) or not self.apply(quiet=True): return
        if o["kind"] != "fam" and self.idbound(o["id"]): return
        typed = self.rules_lines()
        own = c.get("msg_for", {}).get(DAVAMSG) if c.get("effect", c.get("base")) == DAVA else None    # its own 08DE text stays
        if o["kind"] == "fam": self.apply_family(c, o["fam"], dict(o["o"]))
        else:
            src = copy.deepcopy(next((x for x in self.cards if x["id"] == o["id"]), {})) if o["kind"] == "new" else {}
            self.effect_from(c, o["kind"], o["id"])
            if src: own_name(c, src)
            if "rules" in src: c["rules"] = list(src["rules"])     # (an empty text of its own counts: no text)
            else: c.pop("rules", None)                # no own text: the game shows the effect card's text (with its icons)
        if keep_text and typed: c["rules"] = typed
        for k, key in enumerate(KEYWORDS):            # keyword lines of the text tick their abilities
            if key in norm("\n".join(c.get("rules", [])))[1]:
                o_, b_ = fpos(k, self.rec(c))
                cb = [x for x in c.get("clear_bits", []) if list(x) != [o_, b_]]
                if cb: c["clear_bits"] = cb
                else: c.pop("clear_bits", None)
                if not self.rec(c)[o_] >> b_ & 1: c.setdefault("or_bits", []).append([o_, b_])
        dava_msg(c)
        if own and c.get("effect", c.get("base")) == DAVA: c["msg_for"][DAVAMSG] = own
        self.mark(); self.fill_list(); self.show()

    def choose_effect(self, like=None):
        """one dialog for every effect: type words ("draw 2", "silent skill tap", "blocker fire"), pick on the left, set its numbers on the right"""
        c = self.cur
        if c is None or self.is_old(c) or not self.apply(quiet=True): return
        import difflib
        from PIL import ImageDraw
        win = tk.Toplevel(self); win.title("What should %s do?" % c["name"]); win.geometry("1060x700"); win.minsize(900, 560); win.transient(self); win.grab_set()
        top = ttk.Frame(win, padding=(10, 8, 10, 2)); top.pack(fill="x")
        ttk.Label(top, text="What should %s do?" % c["name"], style="Head.TLabel").pack(anchor="w")
        ttk.Label(top, text="Type a few words:   draw 2   \u00b7   destroy 3000   \u00b7   silent skill tap   \u00b7   discard   \u00b7   blocker fire", style="Hint.TLabel").pack(anchor="w")
        q = tk.StringVar(); e = ttk.Entry(top, textvariable=q, font=("Segoe UI", 12)); e.pack(fill="x", pady=(6, 6)); e.focus_set()
        when = tk.StringVar(value="Any time"); what = tk.StringVar(value="Any effect"); kind = tk.StringVar(value="all")
        short = {"Any effect": "All", "Draw cards": "Draw", "Return to hand": "To hand", "Tap / untap": "Tap", "Search / look at deck": "Search",
                 "Gives abilities to others": "Gives abilities", "Cost changes": "Cost", "Keywords only / none": "Keywords only"}
        chipf = tk.Frame(top, bg=BG); chipf.pack(fill="x"); chips = []
        def chip(parent, var, val, text):
            b = tk.Label(parent, text=text, font=("Segoe UI", 9), padx=8, pady=2, cursor="hand2"); b.pack(side="left", padx=(0, 4), pady=(0, 4))
            b.bind("<Button-1>", lambda ev: (var.set(val), paint(), fill())); chips.append((b, var, val))
        def paint():
            for b, var, val in chips: b.config(bg=ACC if var.get() == val else FIELD, fg="#15130c" if var.get() == val else FG)
        vals = ["Any effect"] + [x[0] for x in WHAT] + ["Keywords only / none"]
        r1 = tk.Frame(chipf, bg=BG); r1.pack(fill="x"); r2 = tk.Frame(chipf, bg=BG); r2.pack(fill="x")
        for n_, val in enumerate(vals): chip(r1 if n_ < 9 else r2, what, val, short.get(val, val))
        tk.Label(r2, text="   Show", bg=BG, fg=DIM, font=("Segoe UI", 9)).pack(side="left", padx=(8, 4), pady=(0, 4))
        for val, text in (("all", "Everything"), ("fam", "\u2605 Adjustable"), ("card", "Existing cards")): chip(r2, kind, val, text)
        tk.Label(r2, text="   When", bg=BG, fg=DIM, font=("Segoe UI", 9)).pack(side="left", padx=(8, 4), pady=(0, 4))
        cw = ttk.Combobox(r2, textvariable=when, values=["Any time", "Spell"] + [x[0] for x in WHEN], width=28, state="readonly"); cw.pack(side="left", pady=(0, 4))
        body = ttk.Frame(win, padding=(10, 2, 10, 10)); body.pack(fill="both", expand=True)
        # ---- right: the chosen effect, its settings, the button
        det = tk.Frame(body, bg=BG, width=370, highlightthickness=1, highlightbackground=BORDER); det.pack(side="right", fill="y", padx=(10, 0)); det.pack_propagate(False)
        dhead = tk.Frame(det, bg=BG); dhead.pack(fill="x", padx=10, pady=(10, 4))
        dimg = tk.Label(dhead, bg=BG); dimg.pack(side="left", anchor="n")
        dtit = tk.Label(dhead, bg=BG, fg=FG, font=("Segoe UI Semibold", 11), wraplength=220, justify="left", anchor="nw"); dtit.pack(anchor="w", padx=(8, 0))
        dmeta = tk.Label(dhead, bg=BG, fg=DIM, font=("Segoe UI", 9), wraplength=220, justify="left", anchor="nw"); dmeta.pack(anchor="w", padx=(8, 0))
        dbadge = tk.Label(dhead, bg=BG, font=("Segoe UI", 9), wraplength=220, justify="left", anchor="nw"); dbadge.pack(anchor="w", padx=(8, 0), pady=(4, 0))
        useb = ttk.Button(det, text="Use this effect  (Enter)", style="Accent.TButton"); useb.pack(side="bottom", fill="x", padx=10, pady=10)
        dset = tk.Frame(det, bg=BG); dset.pack(side="bottom", fill="x", padx=10)
        dsetl = tk.Label(det, bg=BG, fg=ACC, font=("Segoe UI Semibold", 9), anchor="w"); dsetl.pack(side="bottom", fill="x", padx=10, pady=(6, 2))
        dtxt = tk.Text(det, wrap="word", state="disabled", font=("Segoe UI", 10), height=6, bg=FIELD); dtxt.pack(fill="both", expand=True, padx=10, pady=4)
        # ---- left: the results
        lf = tk.Frame(body, bg=PANEL, highlightthickness=1, highlightbackground=BORDER); lf.pack(side="left", fill="both", expand=True)
        cnt = tk.Label(lf, bg=PANEL, fg=DIM, font=("Segoe UI", 9), anchor="w"); cnt.pack(side="bottom", fill="x", padx=8, pady=2)
        sbar = ttk.Scrollbar(lf); sbar.pack(side="right", fill="y")
        lst = tk.Text(lf, wrap="word", cursor="arrow", state="disabled", font=("Segoe UI", 10), bg=PANEL, takefocus=0, spacing1=1, spacing3=1,
                      selectbackground=PANEL, inactiveselectbackground=PANEL, yscrollcommand=sbar.set); lst.pack(side="left", fill="both", expand=True)
        sbar.config(command=lst.yview)
        lst.tag_configure("title", font=("Segoe UI Semibold", 10)); lst.tag_configure("fam", foreground="#8fbcff")
        for k, col in enumerate(CIVCOL): lst.tag_configure("c%d" % k, foreground=col)
        lst.tag_configure("meta", foreground=DIM, font=("Segoe UI", 9)); lst.tag_configure("body", foreground="#aeb5c8", lmargin1=62, lmargin2=62, font=("Segoe UI", 9))
        lst.tag_configure("hl", foreground=ACC, font=("Segoe UI Semibold", 9)); lst.tag_configure("gap", font=("Segoe UI", 3))
        lst.tag_configure("selrow", background=SEL); lst.tag_lower("selrow")
        star = Image.new("RGB", (48, 32), (34, 44, 70)); dr = ImageDraw.Draw(star)
        dr.polygon([(24 + 13 * __import__("math").sin(a * 0.6283) * (1 if a % 2 == 0 else 0.42), 16 - 13 * __import__("math").cos(a * 0.6283) * (1 if a % 2 == 0 else 0.42)) for a in range(10)], fill=(242, 182, 50))
        keepi = {"star": ImageTk.PhotoImage(star), "big": ImageTk.PhotoImage(star.resize((96, 64), Image.LANCZOS))}
        opts = [o for o in self.options() if o.get("id") != c["id"]]; shown = []; spans = []; state = {"i": None, "vals": None}
        for o in opts:
            if "words" not in o:                      # (not the reminder paragraph of a Silent Skill / Wave Striker form)
                o["words"] = set(re.findall(r"[a-z']+|\d+", ((o["text"].split("\n*")[0] if o["kind"] == "fam" else o["text"]) + " " + o["title"] + " " + o.get("fam", "")).lower()))
        def hit(tok, words):
            if tok.isdigit(): return 1 if tok in words else 0.9 if tok + "000" in words or (tok == "1" and ("a" in words or "one" in words)) else 0
            return 1 if any(w.startswith(tok) for w in words) else 0
        def early(o, toks):                           # where the first searched word comes in the text
            t = o["text"].lower(); return min([t.find(x) for x in toks if not x.isdigit() and x in t] or [999])
        def row(o, toks):
            """one result: picture, title line, the text with the searched words marked"""
            n_ = len(shown); start = lst.index("end-1c"); shown.append(o)
            if o["kind"] == "fam":
                lst.image_create("end", image=keepi["star"], padx=4, pady=2); lst.insert("end", "  " + o["fam"], ("title", "fam"))
                lst.insert("end", "    adjustable" + ("" if o["tested"] else "  \u00b7  not tried in a duel"), "meta")
            else:
                im = self.thumb(o["id"]); r = self.erec(o["id"]) if o["kind"] == "dm3" else self.rec(next(x for x in self.cards if x["id"] == o["id"]))
                if im: lst.image_create("end", image=im, padx=4, pady=2)
                else: lst.insert("end", "            ")
                lst.insert("end", "  " + o["title"], ("title", "c%d" % (r[0] if r[0] < 5 else 0)))
                lst.insert("end", "    %s  \u00b7  cost %d%s" % ("spell" if r[2] == 1 else "creature", r[3], "" if r[2] == 1 else "  \u00b7  %d" % struct.unpack_from("<H", r, 6)[0]), "meta")
            text = " ".join((o["text"].split("\n*")[0] if o["kind"] == "fam" else o["text"]).split())[:210] or "(no effect: keywords only)"
            lst.insert("end", "\n")
            words = [t for t in toks if not t.isdigit() or len(t) > 0]
            parts = re.split("(%s)" % "|".join(r"\b%s\w*" % re.escape(t) for t in words), text, flags=re.I) if words else [text]
            for k_, part in enumerate(parts):
                if part: lst.insert("end", part, ("body", "hl") if k_ % 2 else "body")
            lst.insert("end", "\n"); lst.insert("end", "\n", "gap")
            spans.append((start, lst.index("end-1c"))); lst.tag_add("r%d" % n_, start, "end-1c")
        def fill(*a):
            shown.clear(); spans.clear(); lst.config(state="normal"); lst.delete("1.0", "end")
            for t in lst.tag_names():
                if re.match(r"r\d+$", t): lst.tag_delete(t)
            toks = [t for t in re.findall(r"[a-z']+|\d+", q.get().lower()) if len(t) > 1 or t.isdigit()]
            pool = [o for o in opts if (when.get() == "Any time" or when.get() in o["when"]) and (what.get() == "Any effect" or what.get() in o["what"])
                    and (kind.get() == "all" or (kind.get() == "fam") == (o["kind"] == "fam"))]
            if toks:
                sc = [(sum(hit(t, o["words"]) for t in toks) / len(toks), o) for o in pool]
                full = lambda o: all(hit(t, o["words"]) for t in toks)
                best = [x for x in sc if full(x[1])] or [x for x in sc if x[0] >= 0.5]
                order = {f: k for k, f in enumerate(FAMILIES)}   # families: the plain form first, then the fewest changed settings, then their order
                far = lambda o: len(FAMILIES[o["fam"]][0]) - o["near"] if o["kind"] == "fam" else 0
                best.sort(key=lambda x: (-x[0], x[1]["kind"] != "fam", x[1].get("o", {}).get("when", WHENS[0]) != WHENS[0], far(x[1]), order.get(x[1].get("fam"), 0),
                                         early(x[1], toks) // 12, len(x[1]["text"])))
                res = [o for _, o in best]
            elif like:
                lt = set(like.split()); pre = sorted(pool, key=lambda o: -len(lt & set(o["norm"].split())) / (len(lt | set(o["norm"].split())) or 1))[:60]
                res = sorted(pre, key=lambda o: -difflib.SequenceMatcher(None, like, o["norm"]).ratio())[:25]
            else:
                order = {f: k for k, f in enumerate(FAMILIES)}   # a family: its form in this filter that is closest to the plain one
                res = sorted((o for o in pool if o["kind"] == "fam"), key=lambda o: (order[o["fam"]], len(FAMILIES[o["fam"]][0]) - o["near"])) \
                      + [o for o in pool if o["kind"] != "fam"]
            seen = set(); n_all = 0
            for o in res:                             # a family once, with the settings that fit the search best (the rest: on the right)
                if o["kind"] == "fam":
                    if o["fam"] in seen: continue
                    seen.add(o["fam"])
                n_all += 1
                if len(shown) < 80: row(o, toks)
            lst.config(state="disabled")
            cnt.config(text=("%d effects" % n_all) + (", the first 80 shown" if n_all > 80 else "") + ("  (closest to your text first)" if like and not toks else ""))
            state["i"] = None
            if shown: sel(0)
            else: detail(None)
        def detail(o):
            for w_ in dset.winfo_children(): w_.destroy()
            state["vals"] = None; dsetl.config(text="")
            if o is None:
                dimg.config(image=""); dtit.config(text="Nothing found"); dmeta.config(text="Try other words, or fewer."); dbadge.config(text=""); settext(""); return
            if o["kind"] == "fam":
                dimg.config(image=keepi["big"]); dtit.config(text=o["fam"]); dmeta.config(text="An effect with settings: change them below, now or later in the main window.")
                dsetl.config(text="SETTINGS")
                def changed():
                    v = state["vals"](); text = FAMILIES[o["fam"]][2](v)[1]; settext(text.replace("\n*", "\n\n\u2022 ")); badge(fam_tested(o["fam"], v))
                state["vals"] = self.family_form(dset, o["fam"], o["o"], changed, bg=BG); changed()
            else:
                f = self.face_img(o["id"], en=True) if o["kind"] == "dm3" else self.face_img(o["id"])
                if f is not None: keepi["face"] = ImageTk.PhotoImage(f); dimg.config(image=keepi["face"])
                else: dimg.config(image=self.thumb(o["id"]) or "")
                dtit.config(text=o["title"]); dmeta.config(text="The card gets this card's effect. Its own name, cost, power and picture stay.")
                settext(re.sub(r"\n\*", "\n\u2022 ", o["text"]) or "(no effect: keywords only)")
                dbadge.config(text="\u2714 Effect of an existing card", fg="#6fd08c")
        def badge(ok_):
            dbadge.config(text="\u2714 Tried in a duel" if ok_ else "\u26a0 Not tried in a duel in this form yet: test it before relying on it.", fg="#6fd08c" if ok_ else "#f2b632")
        def settext(text):
            dtxt.config(state="normal"); dtxt.delete("1.0", "end"); dtxt.insert("1.0", text); dtxt.config(state="disabled")
        def sel(i, see=True):
            if not shown: return
            i = max(0, min(len(shown) - 1, i))
            lst.tag_remove("selrow", "1.0", "end"); lst.tag_add("selrow", *spans[i])
            if see: lst.see(spans[i][1]); lst.see(spans[i][0])
            if state["i"] != i: state["i"] = i; detail(shown[i])
        def at(ev):
            for t in lst.tag_names("@%d,%d" % (ev.x, ev.y)):
                if re.match(r"r\d+$", t): return int(t[1:])
            return None
        def click(ev):
            i = at(ev)
            if i is not None: sel(i, see=False)
            return "break"
        def ok(*a):
            if state["i"] is None or not shown: return
            o = shown[state["i"]]
            if o["kind"] == "fam": o = dict(o, o=state["vals"]())
            win.destroy(); self.use_option(o)
        win.pick = lambda i: sel(i); win.ok = ok; win.state_ = state; win.shown = shown; win.q = q; win.kind = kind; win.what = what      # (tests)
        useb.config(command=ok)
        lst.bind("<Button-1>", click); lst.bind("<B1-Motion>", lambda ev: "break"); lst.bind("<Double-Button-1>", lambda ev: (click(ev), ok(), "break")[2])
        q.trace_add("write", fill); cw.bind("<<ComboboxSelected>>", fill); paint(); fill()
        win.bind("<Return>", lambda ev: None if isinstance(ev.widget, (ttk.Spinbox, ttk.Combobox)) and ev.widget is not e else ok()); win.bind("<Escape>", lambda ev: win.destroy())
        def move(d):
            sel((state["i"] or 0) + d); return "break"
        e.bind("<Down>", lambda ev: move(1)); e.bind("<Up>", lambda ev: move(-1)); e.bind("<Next>", lambda ev: move(6)); e.bind("<Prior>", lambda ev: move(-6))

    def family_form(self, box, fam, start, on_change, bg=None):
        """the settings of family fam as widgets in box; returns a function giving their values"""
        lab = (lambda **k: tk.Label(box, bg=bg, fg=FG, font=("Segoe UI", 10), **k)) if bg else (lambda **k: ttk.Label(box, **k))
        vars_ = {}
        def values():
            o = {}
            for key, label, kind, opt, default in FAMILIES[fam][0]:
                v = vars_[key]
                if kind == "civs": o[key] = sum(1 << k for k, x in enumerate(v) if x.get())
                elif kind == "int":
                    try: o[key] = max(opt[0], min(opt[1], int(v.get())))
                    except ValueError: o[key] = default
                elif kind == "bool": o[key] = bool(v.get())
                else: o[key] = v.get()
            return o
        ch = lambda *a: on_change()
        for r, (key, label, kind, opt, default) in enumerate(FAMILIES[fam][0]):
            val = (start or {}).get(key, default)
            lab(text=label).grid(row=r, column=0, sticky="w", padx=2, pady=2)
            if kind == "int":
                v = tk.StringVar(value=str(val)); w = ttk.Spinbox(box, from_=opt[0], to=opt[1], textvariable=v, width=5, command=ch); v.trace_add("write", ch)
                def tidy(ev, v=v, key=key):           # a typed number out of range / no number: the field shows what is used
                    if v.get() != str(values()[key]): v.set(str(values()[key]))
                w.bind("<FocusOut>", tidy); w.bind("<Return>", tidy)
            elif kind == "choice":
                v = tk.StringVar(value=val); w = ttk.Combobox(box, textvariable=v, values=opt, state="readonly", width=22); w.bind("<<ComboboxSelected>>", ch)
            elif kind == "bool":
                v = tk.IntVar(value=int(val)); w = ttk.Checkbutton(box, variable=v, command=ch)
            else:
                w = ttk.Frame(box); v = []
                for k, name in enumerate(CIVS):
                    x = tk.IntVar(value=val >> k & 1); v.append(x); ttk.Checkbutton(w, text=name, variable=x, command=ch).pack(side="left")
                ttk.Label(w, text="(none = all)", style="Hint.TLabel").pack(side="left", padx=4)
            vars_[key] = v; w.grid(row=r, column=1, sticky="w", padx=2, pady=1)
        return values

    def family_changed(self):
        """a setting of the built effect changed in the main window: the effect and its text follow at once"""
        c = self.cur
        if c is None or not c.get("built") or self.famvals is None: return
        fam, old = c["built"]; o = self.famvals()
        if o == old: return
        if not self.apply(quiet=True):                # the card can't be applied now (say, an invalid cost): the settings go back
            self.after(1, self.reset_settings); return
        self.apply_family(c, fam, o)
        r = self.rec(c)                               # the ticked abilities stay; the effect's own bits are the new form's
        for k, var in enumerate(self.fv):
            o_, b_ = fpos(k, r); want, has = var.get(), r[o_] >> b_ & 1
            if want and not has: c["or_bits"].append([o_, b_])
            if not want and has: c.setdefault("clear_bits", []).append([o_, b_])
        self.effl.config(text="%s%s" % (fam, "" if fam_tested(fam, o) else "  (not tried in a duel yet)"))
        self.rules.delete("1.0", "end"); self.rules.insert("1.0", self.rules_of(c))
        ref = self.cur_text(c)
        self.reft.config(state="normal"); self.reft.delete("1.0", "end"); self.reft.insert("1.0", ref); self.reft.config(state="disabled")
        self.mark(); self.rule_hint()

    def reset_settings(self):
        """the settings widgets of the built effect show the card's stored settings again"""
        c = self.cur
        for w_ in self.setf.winfo_children(): w_.destroy()
        self.famvals = None
        if c is not None and not self.is_old(c) and c.get("built") and c["built"][0] in FAMILIES:
            self.famvals = self.family_form(self.setf, c["built"][0], c["built"][1], self.family_changed)

    def sort_by(self, col):
        self.sortrev = (not self.sortrev) if self.sortcol == col else False; self.sortcol = col; self.fill_list()

    def fill_list(self):
        q = self.q.get().lower().strip(); kind, fciv, ftype = self.fkind.get(), self.fciv.get(), self.ftype.get()
        rows = []
        for c in [self.old_entry(i) for i in range(1, 696)] + self.cards:
            i = c["id"]; name = re.sub(r"<[^>]*>", ", ", c["full"])
            if q and q not in name.lower() and q not in c["name"].lower() and q != str(i): continue
            if kind == "Original" and i > 695 or kind == "New" and (i < 697 or c.get("custom")) or kind == "Custom" and not c.get("custom") \
                    or kind == "Edited" and i not in self.old: continue
            r = self.rec(c); multi = len(c.get("civs", [])) > 1
            if fciv == "Multicolored" and not multi or fciv in CIVS and CIVS.index(fciv) not in (c.get("civs") or [r[0]]): continue
            if ftype != "All types" and (ftype == "Spell") != (r[2] == 1): continue
            fl = tuple(k for k in range(6) if has_flag(r, k)); more = self.fmore.get()
            if not self.fabil <= set(fl): continue
            if more != MORE[0]:
                if more == MORE[1]:
                    if not (r[8] >> 2 & 1 or self.plus_auto(c, c.get("rules"))): continue
                elif more == MORE[-1]:
                    if fl: continue
                elif not has_flag(r, [n for n, _ in FLAGS].index(more)): continue
            pw = struct.unpack_from("<H", r, 6)[0]; self._fl = getattr(self, "_fl", {}); self._fl[i] = fl
            rows.append((c, (i, name + ("  [custom]" if c.get("custom") else "  [edited]" if i in self.old else ""),
                             "/".join(CIVS[x][:1] for x in c["civs"]) + (" multi" if len(c["civs"]) == 2 else "") if multi else CIVS[r[0]], r[3], "" if r[2] == 1 else pw), r[0]))
        key = {"id": lambda x: x[1][0], "name": lambda x: x[1][1].lower(), "civ": lambda x: (x[2], x[1][0]), "cost": lambda x: (x[1][3], x[1][0]),
               "pow": lambda x: (x[1][4] or 0, x[1][0])}[self.sortcol]
        rows.sort(key=key, reverse=self.sortrev)
        self.lb.delete(*self.lb.get_children()); self.shown = [x[0] for x in rows]
        for k, (c, vals, civ) in enumerate(rows):
            self.lb.insert("", "end", iid=str(c["id"]), values=vals, image=self.rowimg(c["id"], self._fl[c["id"]]),
                           tags=("c%d" % civ,) + (("mod",) if c.get("custom") or c["id"] in self.old else ()) + (("odd",) if k & 1 else ()))
        for col, text in self.heads.items():
            self.lb.heading(col, text=text + ((" \u25bc" if self.sortrev else " \u25b2") if col == self.sortcol else ""))
        self.count.config(text="%d cards" % len(rows))
        for val, (b, col) in self.chips.items():
            on = self.fciv.get() == val; b.config(bg=(SEL if val in CIVS else col) if on else FIELD, fg="#14161c" if on else col)
        for k, b in self.abchips.items(): b.config(bg=ACC if k in self.fabil else FIELD, fg="#14161c" if k in self.fabil else FG)
        if self.cur is not None and self.lb.exists(str(self.cur["id"])):
            self._quiet = True; self.lb.selection_set(str(self.cur["id"])); self.lb.see(str(self.cur["id"])); self.after_idle(lambda: setattr(self, "_quiet", False))
            self.lb.focus(str(self.cur["id"]))        # (the arrow keys go on from here)

    def select_id(self, i):
        """(tests, new card) select card i as if clicked"""
        self._quiet = False
        if not (1 <= i <= 695 or any(c["id"] == i for c in self.cards)): return      # (a card that is gone)
        if self.lb.exists(str(i)): self.lb.selection_set(str(i)); self.lb.see(str(i))
        self.update_idletasks(); self.on_select(force=i)

    def on_select(self, e=None, force=None):
        if getattr(self, "_quiet", False) and force is None: return
        s = self.lb.selection()
        i = force if force is not None else (int(s[0]) if s else None)
        if i is None or (self.cur is not None and self.cur["id"] == i and force is None): return
        if self.cur is not None and not self.apply(quiet=True):
            if self.lb.exists(str(self.cur["id"])):
                self._quiet = True; self.lb.selection_set(str(self.cur["id"])); self.after_idle(lambda: setattr(self, "_quiet", False))
            else: self.lb.selection_set(())
            return
        c = self.cur; changed = c is not None and self.snap[1] != (self.old.get(c["id"]) if self.is_old(c) else c)
        self.cur = self.old_entry(i) if i < 696 else next(c for c in self.cards if c["id"] == i)
        if changed:                                   # the list row of the card just left (the next click / key may already wait: not quiet)
            y = self.lb.yview()[0]; self.fill_list(); self.lb.yview_moveto(y); self._quiet = False
        self.show()

    def snapshot(self):
        """remember the selected card as it is now (its last accepted state; restore() goes back to it)"""
        c = self.cur
        self.snap = None if c is None else (c["id"], copy.deepcopy(self.old.get(c["id"]) if self.is_old(c) else c))

    def restore(self):
        """the selected card goes back to its last accepted state (a draft that can't be saved is dropped)"""
        if self.cur is None or not getattr(self, "snap", None) or self.snap[0] != self.cur["id"]: return
        i, was = self.snap
        if self.is_old(self.cur):
            if was is None: self.old.pop(i, None)
            else: self.old[i] = copy.deepcopy(was)
            self.cur = self.old_entry(i)
        else: self.cur.clear(); self.cur.update(copy.deepcopy(was))

    def show(self):
        self.snapshot()
        c = self.cur; r = self.rec(c); v = self.v
        v["full"].set(c["full"].replace("<nl2>", " / ")); v["name"].set(c["name"])
        self.civsel = [r[0]] + [x for x in c.get("civs", []) if x != r[0]]; self.civ_lock = self.is_old(c); self.draw_civs()
        v["cost"].set(str(r[3])); v["power"].set(str(struct.unpack_from("<H", r, 6)[0]))
        v["race"].set(self.races[r[1] - 1] if 0 < r[1] <= len(self.races) else "(none)")
        v["rarity"].set(RAR[r[5]] if r[5] < 5 else "C"); v["number"].set(c.get("number", "").strip())
        auto = self.plus_auto(c, c.get("rules")); stored = c.get("plus", self.plus_auto(c, None) if self.is_old(c) else auto)
        v["plus"].set("auto" if stored == auto else "yes" if stored else "no")
        for k, var in enumerate(self.fv): var.set(int(has_flag(r, k)))
        self.rules.delete("1.0", "end"); self.rules.insert("1.0", self.rules_of(c)); self.rules.edit_reset()
        old = self.is_old(c); kind = "Spell" if r[2] == 1 else "Creature"
        self.fullhint.config(text="/ = second line" if old else "")
        self.head.config(text="%d  %s" % (c["id"], re.sub(r"<[^>]*>", ", ", c["full"])))
        self.info.config(text=kind + (", original card" + (" (edited)" if c["id"] in self.old else "") if old
                                      else ", custom card" if c.get("custom") else ", new card"))
        self.w["number"].config(state="disabled" if old else "normal")
        self.w["power"].config(state="disabled" if r[2] == 1 else "normal")
        self.effb.config(state="disabled" if old else "normal"); self.textb.config(state="normal")
        for w_ in self.setf.winfo_children(): w_.destroy()
        self.famvals = None
        if not old and c.get("built") and c["built"][0] in FAMILIES:
            self.famvals = self.family_form(self.setf, c["built"][0], c["built"][1], self.family_changed)
        self.delb.config(text="Undo edits" if old else "Delete", state="normal" if (c["id"] in self.old or c.get("custom")) else "disabled")
        if old:
            self.effl.config(text="Its own effect (an original card's effect can't be changed). ")
            ref = self.dm3[c["id"]][1]
        else:
            b = c["base"]; e = c.get("effect", b); own = [k for k in c if k not in BASIC and k not in ("base", "effect", "or_bits", "clear_bits")]
            if c.get("built"): self.effl.config(text="%s%s" % (c["built"][0], "" if c["built"][0] not in FAMILIES or fam_tested(*c["built"]) else "  (not tried in a duel yet)"))
            else:
                words = []
                for k in own:                         # its own effect data, in words
                    w_ = OWNWORDS.get(k, "more of its own")
                    if w_ not in words: words.append(w_)
                self.effl.config(text="Works like  %d %s%s" % (e, self.dm3.get(e, ("?",))[0], "   \u00b7   with " + ", ".join(words[:5]) if words else ""))
            ref = self.cur_text(c) if (c.get("built") and c["built"][0] in FAMILIES) or self.cur_text(c) == "" else self.dm3.get(e, ("", ""))[1]
        self.set_ref("Its original text" if old else "What it does" if c.get("built") else "Text of the card it works like")
        ref = re.sub(r"\{K\w+\}\s*", "\u30fb", ref)
        self.reft.config(state="normal"); self.reft.delete("1.0", "end"); self.reft.insert("1.0", ref); self.reft.config(state="disabled")
        self.dupb.config(state="normal")
        for var, x in zip(self.crop, c.get("small", [0.12, 0.17, 0.76])): var.set(x)
        self.rule_hint(); self.show_art(); self.show_face()

    def old_state(self):
        """an original card: "Undo edits" and "(edited)" as its entry is now"""
        c = self.cur
        if c is None or not self.is_old(c): return
        self.delb.config(state="normal" if c["id"] in self.old else "disabled")
        self.info.config(text=("Spell" if self.rec(c)[2] == 1 else "Creature") + ", original card" + (" (edited)" if c["id"] in self.old else ""))

    def show_art(self):
        c = self.cur
        if c is None: return
        try: im = Image.open(self.art_path(c)).convert("RGB")
        except Exception:
            from PIL import ImageDraw
            ph = Image.new("RGB", (240, 200), (42, 47, 61)); fi = self.face_img(c["id"]) if self.is_old(c) else None
            x = 12 if self.rec(c)[2] == 1 else 16
            if fi is not None: ph = fi.crop((x, 25, x + 80, 92)).resize((240, 200), Image.NEAREST)      # its own picture, from the card face
            else: ImageDraw.Draw(ph).text((120, 100), "original picture" if self.is_old(c) else "no picture file", fill=(143, 150, 168), anchor="mm")
            self.imgs["art"] = ImageTk.PhotoImage(ph); self.artl.config(image=self.imgs["art"], text=""); return
        im = as_scan(im, self.art_box(c)); sx, sy = im.size[0] / 735, im.size[1] / 1037
        box = self.art_box(c); box = (box[0] * sx, box[1] * sy, box[2] * sx, box[3] * sy)
        art = im.crop(tuple(int(x) for x in box)).resize((240, 200), Image.LANCZOS)
        fl, ft, fw = [var.get() for var in self.crop]
        from PIL import ImageDraw
        w = 240 * fw; h = w * 16 / 26 * (200 / 240) / ((box[3] - box[1]) / (box[2] - box[0])); self.boxfrac = (fw, h / 200)
        ImageDraw.Draw(art).rectangle((240 * fl, 200 * ft, 240 * fl + w, 200 * ft + h), outline=(255, 255, 0), width=2)
        self.imgs["art"] = ImageTk.PhotoImage(art); self.artl.config(image=self.imgs["art"], text="")

    def rom(self):
        """the built ROM's bytes (read again only after a build)"""
        mt = os.path.getmtime(ROMOUT)
        if getattr(self, "_rom", (0, None))[0] != mt: self._rom = (mt, open(ROMOUT, "rb").read()); self._th = {}; self._row = {}
        return self._rom[1]

    def thumb(self, i):
        """card i's list miniature from the built ROM (24 x 16, 3 x 2 tiles 8bpp, palette 0x21D4F0), twice the size; "" if none"""
        try:
            rom = self.rom()
            if i not in self._th:
                sys.path.insert(0, os.path.join(P, "tools"))
                from lzscan import lz77
                tab = struct.unpack_from("<I", rom, 0x3E170)[0] - 0x08000000
                a = struct.unpack_from("<I", rom, tab + 4 * (i - 1))[0]
                d = lz77(rom, a - 0x08000000)[0]
                px = bytes(d[((y // 8) * 3 + x // 8) * 64 + (y % 8) * 8 + x % 8] for y in range(16) for x in range(24))
                im = Image.frombytes("P", (24, 16), px); pal = []
                for k in range(256):
                    v = struct.unpack_from("<H", rom, 0x21D4F0 + 2 * k)[0]; pal += [(v & 31) * 8, (v >> 5 & 31) * 8, (v >> 10 & 31) * 8]
                im.putpalette(pal); self._thpil = getattr(self, "_thpil", {}); self._thpil[i] = im.convert("RGB").resize((48, 32), Image.NEAREST)
                self._th[i] = ImageTk.PhotoImage(self._thpil[i])
            return self._th[i]
        except Exception: return ""

    def icon(self, k, size):
        """ability FLAGS[k]'s icon as on the card faces (cut from a DM3 card's face), size x size; None if the ROM has none"""
        self._ic = getattr(self, "_ic", {})
        if (k, size) not in self._ic:
            f = self.face_img(ICONSRC[k])
            if f is None: return ""
            im = f.crop(ICONBOX).convert("RGBA"); bg = im.getpixel((0, 0)); px = im.load()
            for x, y in ((0, 0), (13, 0), (0, 13), (13, 13)):        # the card's background in the corners -> clear
                st = [(x, y)]
                while st:
                    a, b = st.pop()
                    if 0 <= a < 14 and 0 <= b < 14 and px[a, b][3] and sum(px[a, b][:3]) > 150 and abs(a - x) + abs(b - y) < 5:
                        px[a, b] = (0, 0, 0, 0); st += [(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)]
            self._ic[(k, "pil")] = im; self._ic[(k, size)] = ImageTk.PhotoImage(im.resize((size, size), Image.NEAREST if size % 14 == 0 else Image.LANCZOS))
        return self._ic[(k, size)]

    def rowimg(self, i, fl):
        """a list row's picture: the miniature and the card's ability icons"""
        try: self.rom()
        except OSError: return ""
        self._row = getattr(self, "_row", {})
        if (i, fl) not in self._row:
            t = self.thumb(i); im = Image.new("RGBA", (118, 32), (0, 0, 0, 0))
            if t: im.paste(self._thpil[i], (0, 0))
            for n, k in enumerate(fl[:3]):
                if self.icon(k, 18): ic = self._ic[(k, "pil")].resize((20, 20), Image.LANCZOS); im.paste(ic, (54 + 21 * n, 6), ic)
            self._row[(i, fl)] = ImageTk.PhotoImage(im)
        return self._row[(i, fl)]

    def face_img(self, i, en=False):
        """card i's face (104 x 147) from the built ROM (table PAIRS: LZ picture + palette, tools/cardface_layout.json); None if not there"""
        try:
            sys.path.insert(0, os.path.join(P, "tools")); sys.path.insert(0, D)
            from lzscan import lz77
            from face import pix, rgb
            if en:                                    # the game's own face: build/DM3_EN.gba, table 0x6AAA88
                if not hasattr(self, "_en"): self._en = open(ENROM, "rb").read()
                rom = self._en
            else: rom = self.rom()
            a, p = struct.unpack_from("<II", rom, (0x6AAA88 if en else PAIRS) + 8 * (i - 1))
            if not (0x08000000 < a < 0x0A000000): return None
            d = lz77(rom, a - 0x08000000)[0]; pal = rom[p - 0x08000000:p - 0x08000000 + 512]
            im = Image.new("RGB", (104, 147))
            for (x, y), val in pix(d).items():
                if 0 <= x < 104 and 0 <= y < 147: im.putpixel((x, y), rgb(pal, val))
            return im
        except Exception: return None

    def show_face(self):
        im = self.face_img(self.cur["id"])
        if im is None: self.facel.config(image="", text="(not in the built ROM yet)"); return
        self.imgs["face"] = ImageTk.PhotoImage(im.resize((208, 294), Image.NEAREST))
        self.facel.config(image=self.imgs["face"], text="")

    # ---------------------------------------------------------------- editing
    def apply(self, quiet=False):
        """form -> the card's entry; False (and a message) if a value is not valid"""
        c = self.cur
        if c is None: return True
        v = {k: var.get().translate(TYPED).strip() for k, var in self.v.items()}
        try:
            cost, power = int(v["cost"]), int(v["power"] or 0)
            r_ = self.rec(c); spell = r_[2] == 1
            assert cost == r_[3] or cost in self.digits()[0], "No card of the game has cost %d, so its digit can't be drawn. Costs: %s." % (
                cost, ", ".join(str(x) for x in sorted(self.digits()[0])))
            same_civs = list(self.civsel) == [r_[0]] + [x for x in c.get("civs", []) if x != r_[0]]
            assert spell or (power == struct.unpack_from("<H", r_, 6)[0] and same_civs) or self.power_ok(power, self.civsel), \
                "Power %d can't be drawn on the card: use 500 to 9500, or one of %s." % (power, ", ".join(str(x) for x in sorted(x for x in self.digits()[1] if x > 9999)))
            bad = [l for l in self.rules_lines() if l.startswith("#") and not re.match(r"#[0-9a-fA-F]{2}( |$)", l)]
            assert not bad, "A rules line can't start with # (that marks an icon line): %s" % bad[0][:30]
            bad = no_glyph(self.rules_lines()) if self.rules_lines() != c.get("rules") else []
            assert not bad, "The game font has no character for: %s   (rules text)" % " ".join(bad)
            assert len(self.rules_lines()) <= 18, "The rules text has %d lines in the game; 18 is the most." % len(self.rules_lines())
            assert self.is_old(c) or all(32 <= ord(ch) < 127 for ch in v["number"]), "Number: plain letters and digits only."
            assert v["full"] and v["name"], "Both names are needed."
            assert v["name"] == c["name"] or len(v["name"]) <= 17, "The list name can have 17 characters at most."
            assert v["name"] == c["name"] or re.fullmatch(r"[A-Za-z0-9 '\-.!?:/]+", v["name"]), "The list name can only have letters, digits, spaces and ' - . ! ? : /"
            full = v["full"].replace("<nl2>", " / ")
            assert full == c["full"].replace("<nl2>", " / ") or max(px(x.strip()) for x in (full.split("/", 1) if self.is_old(c) else [full])) <= 240, \
                "The full name is too wide for the card screen (%d of 240 pixels)." % px(full)
            bad = no_glyph([full]) if full != c["full"].replace("<nl2>", " / ") else []
            assert not bad, "The game font has no character for: %s   (full name)" % " ".join(bad)
        except (ValueError, AssertionError) as e:
            messagebox.showerror("Card editor", str(e) if isinstance(e, AssertionError) else "Cost and power must be numbers."); return False
        if self.is_old(c): return self.apply_old(c, v, cost, power, quiet)
        old = json.dumps(c, sort_keys=True); keep = copy.deepcopy(c); r0 = self.rec(c); base = self.erec(c["base"])
        c["full"], c["name"] = v["full"], v["name"]
        civs = list(self.civsel); civ = civs[0]
        if civs != [r0[0]] + [x for x in c.get("civs", []) if x != r0[0]]:
            c["civ"] = civ; c["frame"] = "auto"; c.pop("frames", None); c.pop("civs", None)
            if len(civs) > 1: c["civs"] = civs; c["frames"] = "auto"
        c["cost"], c["rarity"] = cost, RAR.index(v["rarity"])
        if base[2] != 1: c["power"] = power
        c["race"] = self.races.index(v["race"]) + 1 if v["race"] in self.races else 0
        c["number"] = ("%7s" % v["number"])[:7]; c["plus"] = self.plus_auto(c, self.rules_lines()) if v["plus"] == "auto" else v["plus"] == "yes"
        ob = [list(x) for x in c.get("or_bits", [])]; cb = [list(x) for x in c.get("clear_bits", [])]
        for k, var in enumerate(self.fv):
            o, b = fpos(k, base); want, has = var.get(), base[o] >> b & 1
            ob = [x for x in ob if x != [o, b]]; cb = [x for x in cb if x != [o, b]]
            if want and not has: ob.append([o, b])
            if not want and has: cb.append([o, b])
        if sorted(ob) != sorted(list(x) for x in keep.get("or_bits", [])) or sorted(cb) != sorted(list(x) for x in keep.get("clear_bits", [])):
            c["frame"] = "auto"                   # other ability icons on the face
            if len(c.get("civs", [])) > 1: c["frames"] = "auto"
        c["or_bits"] = ob
        if cb: c["clear_bits"] = cb
        else: c.pop("clear_bits", None)
        lines = self.rules_lines()
        if lines: c["rules"] = lines
        elif self.no_text(dict(c, rules=keep["rules"]) if "rules" in keep else {k: v for k, v in c.items() if k != "rules"}):
            c["rules"] = []                       # an explicit "no text" (else the game shows the base card's text)
        else: c.pop("rules", None)
        small = [round(var.get(), 3) for var in self.crop]
        if small != [0.12, 0.17, 0.76] or "small" in c: c["small"] = small
        same = lambda k: c.get(k) == keep.get(k)
        if self.rec(c) == r0 and all(same(k) for k in ("full", "name", "number", "plus", "rules", "civs")) \
                and c.get("small", [0.12, 0.17, 0.76]) == keep.get("small", [0.12, 0.17, 0.76]):
            c.clear(); c.update(keep)             # nothing really changed: keep the entry as it was written
        if c["name"] != keep["name"] or (c.get("effect", c["base"]) == DAVA) != (DAVAMSG in c.get("msg_for", {})): dava_msg(c)
        if c["name"] != keep["name"]: own_name(c, keep)
        if json.dumps(c, sort_keys=True) != old: self.mark()
        if not quiet: self.fill_list(); self.show()
        return True

    def digits(self):
        """(costs, creature powers) that a card face of the game shows: what the build can copy digits from"""
        if not hasattr(self, "_dig"):
            rs = [self.erec(i) for i in range(1, 696)]; rs = [r for r in rs if r[5] != 5]
            self._dig = ({r[3] for r in rs}, {struct.unpack_from("<H", r, 6)[0] for r in rs if r[2] != 1})
        return self._dig

    def power_ok(self, power, civs):
        """build_new.py patch_digits: a face with that power, or a 4-digit power put together digit by digit, or (3 digits) a face of
        each of the card's civilizations with n * 10, its last digit cut"""
        pw = self.digits()[1]; four = [str(x) for x in pw if 1000 <= x <= 9999]
        if not hasattr(self, "_pwciv"):
            self._pwciv = {(r[0], struct.unpack_from("<H", r, 6)[0]) for r in (self.erec(i) for i in range(1, 696)) if r[5] != 5 and r[2] != 1}
        return power in pw or (1000 <= power <= 9999 and all(any(f[j] == ch for f in four) for j, ch in enumerate(str(power)))) \
            or (100 <= power <= 999 and all((k, power * 10) in self._pwciv for k in civs))

    def rules_lines(self):
        """the text box as the game's lines (wrapped at the game's width); the card's stored lines if the text was not changed"""
        text = self.rules.get("1.0", "end").strip(); lines = []
        cur = (self.cur or {}).get("rules")
        if cur and [x.rstrip() for x in text.split("\n") if x.strip()] == self.paras(cur): return cur
        for para in text.translate(TYPED).split("\n"):
            para = para.rstrip()
            if not para: continue
            if para.startswith("#"): lines.append(para); continue
            wr = wrap(para.lstrip("*"))
            lines += [("*" if para.startswith("*") else "") + wr[0]] + wr[1:]
        return lines

    def apply_old(self, c, v, cost, power, quiet):
        """an original card: only what differs from the game's own card is kept (old_edits.json)"""
        i = c["id"]; base = self.erec(i); before = json.dumps(self.old.get(i), sort_keys=True)
        v = dict(v, full=re.sub(r"\s*/\s*", "<nl2>", v["full"], count=1) if "<nl2>" in self.dm3[i][2] or "/" in v["full"] else v["full"])
        n = {"id": i, "name": v["name"], "full": v["full"]}
        civ = CIVS.index(v["civ"]); race = self.races.index(v["race"]) + 1 if v["race"] in self.races else 0
        if civ != base[0]: n["civ"] = civ
        if cost != base[3]: n["cost"] = cost
        if base[2] != 1 and power != struct.unpack_from("<H", base, 6)[0]: n["power"] = power
        if race != base[1]: n["race"] = race
        if base[5] < 5 and RAR.index(v["rarity"]) != base[5]: n["rarity"] = RAR.index(v["rarity"])
        ob, cb = [], []
        for k, var in enumerate(self.fv):
            o, b = fpos(k, base); want, has = var.get(), base[o] >> b & 1
            if want and not has: ob.append([o, b])
            if not want and has: cb.append([o, b])
        if ob: n["or_bits"] = ob
        if cb: n["clear_bits"] = cb
        lines = self.rules_lines()
        if lines: n["rules"] = lines
        want = self.plus_auto(c, lines) if v["plus"] == "auto" else v["plus"] == "yes"
        if want != self.plus_auto(c, None): n["plus"] = want
        if c.get("art"):
            n["art"] = c["art"]; small = [round(var.get(), 3) for var in self.crop]
            if small != [0.12, 0.17, 0.76]: n["small"] = small
        if len(n) == 3 and (n["name"], n["full"]) == (self.dm3[i][0], self.dm3[i][2]): self.old.pop(i, None)
        else: self.old[i] = n
        self.cur = self.old_entry(i)
        if json.dumps(self.old.get(i), sort_keys=True) != before: self.mark()
        if not quiet: self.fill_list(); self.show()
        return True

    def pick_art(self):
        c = self.cur
        if c is None: return
        fn = filedialog.askopenfilename(title="Picture for " + c["full"], filetypes=[("Pictures", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"), ("All files", "*.*")])
        if not fn: return
        try: im = Image.open(fn).convert("RGB")
        except Exception as e: messagebox.showerror("Card editor", "Can't read that picture: %s" % e); return
        im = as_scan(im, self.art_box(c))
        os.makedirs(CUSTOM, exist_ok=True)
        c["art"] = self.new_art(im, "%d" % c["id"]); self.mark(); self.show_art()
        if self.is_old(c): self.apply(quiet=True)

    def catalog(self):
        """[(kind, id, name, text, when set, what set)] of every card, built once"""
        if not hasattr(self, "_cat"):
            self._cat = []
            for i, n in sorted(self.dm3.items()):
                text = re.sub(r"\{K\w+\}\s*", "・", n[1])
                self._cat.append(("dm3", i, n[0], text) + categories(text, self.erec(i)[2] == 1))
        new = []
        for c in self.cards:
            text = "\n".join(self.paras(c["rules"])) if "rules" in c else re.sub(r"\{K\w+\}\s*", "・", self.dm3.get(c.get("base"), ("", ""))[1])
            new.append(("new", c["id"], c["full"], text) + categories(text, self.rec(c)[2] == 1))
        return self._cat + new

    def pick_card(self, title, hint, done):
        """a dialog over all cards with category filters; done(kind 'new' / 'dm3', id) on OK"""
        win = tk.Toplevel(self); win.title(title); win.geometry("640x620"); win.transient(self); win.grab_set()
        ttk.Label(win, text=hint, wraplength=610, justify="left").pack(anchor="w", padx=8, pady=6)
        fr = ttk.Frame(win); fr.pack(fill="x", padx=8)
        when = tk.StringVar(value="Any time"); what = tk.StringVar(value="Any effect"); q = tk.StringVar()
        ttk.Label(fr, text="When").pack(side="left")
        cw = ttk.Combobox(fr, textvariable=when, values=["Any time", "Spell"] + [x[0] for x in WHEN], width=30, state="readonly"); cw.pack(side="left", padx=4)
        ttk.Label(fr, text="What").pack(side="left", padx=(8, 0))
        ca = ttk.Combobox(fr, textvariable=what, values=["Any effect"] + [x[0] for x in WHAT] + ["Keywords only / none"], width=26, state="readonly"); ca.pack(side="left", padx=4)
        e = ttk.Entry(win, textvariable=q); e.pack(fill="x", padx=8, pady=(6, 0)); e.focus_set()
        ttk.Label(win, text="Search by name or by words of the rules text", style="Hint.TLabel").pack(anchor="w", padx=8)
        lb = tk.Listbox(win, activestyle="none"); lb.pack(fill="both", expand=True, padx=8, pady=4)
        cnt = ttk.Label(win, text="", style="Hint.TLabel"); cnt.pack(anchor="w", padx=8)
        txt = tk.Text(win, height=6, wrap="word", state="disabled", font=("Segoe UI", 9), foreground=FG); txt.pack(fill="x", padx=8)
        src = self.catalog(); shown = []
        def fill(*a):
            shown.clear(); lb.delete(0, "end"); w = q.get().lower()
            for s_ in src:
                if when.get() != "Any time" and when.get() not in s_[4]: continue
                if what.get() != "Any effect" and what.get() not in s_[5]: continue
                if w in s_[2].lower() or w in s_[3].lower(): shown.append(s_); lb.insert("end", "%d  %s" % (s_[1], s_[2]))
            cnt.config(text="%d cards" % len(shown))
        def sel(*a):
            if not lb.curselection(): return
            txt.config(state="normal"); txt.delete("1.0", "end"); txt.insert("1.0", shown[lb.curselection()[0]][3] or "(no text)"); txt.config(state="disabled")
        def ok(*a):
            if not lb.curselection(): return
            kind, i = shown[lb.curselection()[0]][:2]; win.destroy(); done(kind, i)
        q.trace_add("write", fill); fill(); lb.bind("<<ListboxSelect>>", sel); lb.bind("<Double-Button-1>", ok)
        cw.bind("<<ComboboxSelected>>", fill); ca.bind("<<ComboboxSelected>>", fill)
        win.bind("<Return>", ok); win.bind("<Escape>", lambda e: win.destroy())
        e.bind("<Down>", lambda ev: (lb.focus_set(), lb.selection_clear(0, "end"), lb.selection_set(0), lb.activate(0), sel()))
        ttk.Button(win, text="Choose", command=ok).pack(pady=6)

    def apply_family(self, c, fam, o):
        """c gets the effect of family fam with settings o (FAMILIES): fields, rules text, "built" for editing it again"""
        fields, text = FAMILIES[fam][2](o); fields = dict(fields)
        self.effect_from(c, "dm3", fields.pop("base"))
        c["effect"] = c["base"]; c.update(fields); c["built"] = [fam, o]    # (an evolution creature's effect: record of 187, "effect" = that card)
        c["rules"] = []
        for para in text.split("\n"):                 # ("*" opens a new bullet paragraph, as in rules_lines)
            wr = wrap(para.lstrip("*")); c["rules"] += [("*" if para.startswith("*") else "") + wr[0]] + wr[1:]
        return text

    def effect_from(self, c, kind, i):
        """c gets what card i does: its "base" / "effect" and other effect data; c's own stats, names and picture stay"""
        r = self.rec(c); keep = {k: c[k] for k in BASIC if k in c and k != "built"}
        src = copy.deepcopy(next(x for x in self.cards if x["id"] == i)) if kind == "new" else {"base": i, "or_bits": []}
        sr = self.rec(dict(src, id=0)); spell = sr[2] == 1; was_spell = r[2] == 1
        # a spell that becomes a creature takes the chosen card's race and power; otherwise the card keeps its own
        keep.update(civ=r[0], cost=r[3], rarity=r[5] if r[5] < 5 else 0, race=0 if spell else (sr[1] if was_spell or not r[1] else r[1]))
        if spell: keep.pop("power", None)
        else: keep["power"] = struct.unpack_from("<H", sr if was_spell else r, 6)[0]
        keep["frame"] = "auto"
        if len(keep.get("civs", [])) > 1: keep["frames"] = "auto"
        else: keep.pop("frames", None)
        c.clear(); c.update({"id": keep.pop("id")}); c.update(keep); c.update({k: v for k, v in src.items() if k not in BASIC})
        c.setdefault("or_bits", [])

    def copy_text(self):
        """the rules box gets the text of the card whose effect this card has (or the original card's own text)"""
        c = self.cur
        if c is None: return
        src = c["id"] if self.is_old(c) else c.get("effect", c["base"])
        text = self.dm3.get(src, ("", ""))[1]
        if not self.is_old(c) and (c.get("built") or self.cur_text(c) == ""): text = self.cur_text(c)      # (a plain record 187 with its own text: nothing)
        lines = [re.sub(r"^(\{K\d+\}\s*|\u30fb)", "*", l) for l in text.split("\n") if l.strip()]
        self.rules.delete("1.0", "end"); self.rules.insert("1.0", "\n".join(lines)); self.rule_hint()

    def new_card(self, src=None):
        """a new card as a copy of a card chosen in the dialog (src True: of the selected card, without the dialog)"""
        if self.cur is not None and not self.apply(quiet=True): return
        used = {c["id"] for c in self.cards}; nid = next((i for i in range(697, MAXID + 1) if i not in used), None)
        if nid is None: messagebox.showerror("Card editor", "No free card id left (697-%d)." % MAXID); return
        def done(kind, i):
            if self.idbound(i): return
            if kind == "new":
                c = copy.deepcopy(next(x for x in self.cards if x["id"] == i))
            else:
                e = self.old_entry(i); r = self.rec(e); text = "\n".join(e.get("rules") or []) or self.dm3[i][1]
                c = {"name": e["name"][:17], "full": re.sub(r"<[^>]*>", ", ", e["full"]), "base": i, "frame": "auto", "civ": r[0], "race": r[1], "cost": r[3],
                     "power": struct.unpack_from("<H", r, 6)[0], "rarity": r[5] if r[5] < 5 else 0, "or_bits": [list(x) for x in e.get("or_bits", [])],
                     "number": "   1/1 ", "plus": e.get("plus", bool(re.search(r"[Pp]ower attacker|gets \+\d+ power", text)))}
                for k in ("clear_bits", "rules", "small"):
                    if k in e: c[k] = copy.deepcopy(e[k])
                c["art"] = e.get("art") or self.own_art(i, nid) or "?"
                if r[2] == 1: c.pop("power")
            c["id"] = nid; c["custom"] = True; c["full"] += " (copy)" if px(c["full"] + " (copy)") <= 240 else ""
            dava_msg(c)                               # (a new card: the message with its own list name)
            self.cards.append(c); self.cards.sort(key=lambda x: x["id"]); self.mark()
            self.q.set(""); self.fkind.set("All cards"); self.fciv.set("All civilizations"); self.ftype.set("All types")
            self.cur = None; self.fill_list(); self.select_id(nid)
        if src and self.cur is not None: return done("dm3" if self.is_old(self.cur) else "new", self.cur["id"])
        self.pick_card("New card %d: copy which card?" % nid, "The new card starts as a copy of the card you choose. Search by name or by words of the rules text:", done)

    def new_art(self, im, stem):
        """picture im as a new file custom_art/<stem>_<n>.png (never over a file another card may use) -> its "art" value"""
        os.makedirs(CUSTOM, exist_ok=True); n = 1
        while os.path.exists(os.path.join(CUSTOM, "%s_%d.png" % (stem, n))): n += 1
        fn = os.path.join(CUSTOM, "%s_%d.png" % (stem, n)); im.save(fn)
        self.newfiles = getattr(self, "newfiles", []) + [fn]
        return "../custom_art/%s_%d.png" % (stem, n)

    def own_art(self, i, nid):
        """original card i's picture, from its card face in the game (the input ROM), as a picture file for card nid"""
        f = self.face_img(i, en=True)
        if f is None: return None
        a = [struct.unpack_from("<I", self._en, 0x6AAA88 + 8 * k)[0] for k in range(695)]
        if a.count(a[i - 1]) > 1: return None          # the card back that all cards without a picture share
        x, box = (12, WIKI_BOX_SP) if self.erec(i)[2] == 1 else (16, WIKI_BOX)
        card = Image.new("RGB", (735, 1037)); card.paste(f.crop((x, 25, x + 80, 92)).resize((box[2] - box[0], box[3] - box[1]), Image.NEAREST), box[:2])
        return self.new_art(card, "%d_from_%d" % (nid, i))

    def delete_card(self):
        c = self.cur
        if c is None: return
        if self.is_old(c):
            if c["id"] in self.old and messagebox.askyesno("Card editor", "Undo all changes to %d %s?" % (c["id"], c["full"])):
                del self.old[c["id"]]; self.cur = self.old_entry(c["id"]); self.mark(); self.fill_list(); self.show()
            return
        if not c.get("custom"):
            messagebox.showinfo("Card editor", "Only custom cards can be deleted here."); return
        if not messagebox.askyesno("Card editor", "Delete %d %s?" % (c["id"], c["full"])): return
        self.cards.remove(c); self.cur = None; self.mark(); self.fill_list()

    # ---------------------------------------------------------------- save / build
    def save(self):
        if self.cur is not None and not self.apply(quiet=True): return False
        return self.save_all()

    def save_all(self):
        """both card files, together: the changed ones are written to .tmp, both live files backed up to work/ (not if nothing
        changed: the backup would lose the version before the last change), then the changed ones replaced (a file that stays
        the same is not touched: a save of one file is one replace). If the second can't be replaced the first is put back
        (through a temporary file and a replace, never by writing into the live file)"""
        try: os.makedirs(os.path.join(D, "work"), exist_ok=True); pending = there(PENDING)
        except OSError as e: messagebox.showerror("Card editor", "Not saved: the card folder can't be read (%s)." % e); return False
        if pending:                                   # an earlier save of this session is still half done: finish it first, or don't save
            msg = recover()
            if msg: messagebox.showerror("Card editor", "Not saved.\n" + msg.replace("start the editor again", "save again").replace("start again", "save again")); return False
        new = (("[" + ",\n ".join(json.dumps(c, ensure_ascii=False) for c in self.cards) + "]\n", SPEC, "cards_spec_editor_prev.json"),
               ("[" + ",\n ".join(json.dumps(self.old[i], ensure_ascii=False) for i in sorted(self.old)) + "]\n", OLDSPEC, "old_edits_editor_prev.json"))
        done = []
        try:
            was = [sha_file(fn) for text, fn, prev in new]                 # the versions this save replaces (None: no such file yet)
            had = [h is not None for h in was]
            chg = [sha(text) != h for (text, fn, prev), h in zip(new, was)]
            for (text, fn, prev), ch in zip(new, chg):
                json.loads(text)
                if ch:
                    with open(fn + ".tmp", "w", encoding="utf-8") as f: f.write(text); f.flush(); os.fsync(f.fileno())
            for (text, fn, prev), h in zip(new, had):
                if h and any(chg): shutil.copyfile(fn, os.path.join(D, "work", prev + ".tmp")); os.replace(os.path.join(D, "work", prev + ".tmp"), os.path.join(D, "work", prev))
            with open(PENDING + ".tmp", "w", encoding="utf-8") as f:       # what this save writes and what it replaces (recover() reads it
                json.dump({"spec": sha(new[0][0]), "old": sha(new[1][0]), "was_spec": was[0], "was_old": was[1]}, f); f.flush(); os.fsync(f.fileno())
            os.replace(PENDING + ".tmp", PENDING)                           # after a crash); published once both backups exist
            for (text, fn, prev), h, ch in zip(new, had, chg):
                if ch: os.replace(fn + ".tmp", fn); done.append((fn, prev, h))
        except Exception as e:
            back = ""
            for fn, prev, h in done:                  # not both: the replaced file goes back to what it was
                try:
                    if h: shutil.copyfile(os.path.join(D, "work", prev), fn + ".back"); os.replace(fn + ".back", fn)
                    else: os.remove(fn)
                except Exception as e2:
                    back += "\n%s could NOT be put back (%s): it now holds the new cards, the other file does not. Its previous version is work/%s." % (os.path.basename(fn), e2, prev)
            # (a file that could not be put back: the marker and old_edits.json.tmp stay, so the next save or the next start finishes it)
            for x in [] if back else [fn + e_ for text, fn, prev in new for e_ in (".tmp", ".back")] + [PENDING + ".tmp", PENDING]:
                try: os.remove(x)                     # (in any order: with both files as they were, a marker left over is only removed)
                except OSError: pass
            if back: self.keepfiles = True            # a live file may use the new pictures: they stay
            messagebox.showerror("Card editor", "Saving failed: %s\n%s" % (e, back.strip() or "Nothing was saved; both files are as before.")); return False
        try: os.remove(PENDING)
        except OSError: pass
        self.keepfiles = False                        # (an earlier failed put-back is settled by now)
        prevs = []; known = True
        for text, fn, prev in new:                    # the previous versions in work/ keep their pictures too
            try: prevs += json.load(open(os.path.join(D, "work", prev), encoding="utf-8"))
            except FileNotFoundError: continue
            except Exception: known = False           # a backup that can't be read: no picture is removed this time
        used = {os.path.basename(c["art"]) for c in list(self.cards) + list(self.old.values()) + prevs if isinstance(c, dict) and c.get("art")}
        for fn in getattr(self, "newfiles", []) if known else []:      # pictures tried and replaced since the last save
            if os.path.basename(fn) not in used:
                try: os.remove(fn)
                except OSError: pass
        self.newfiles = []
        self.mark(False); self.fill_list(); self.snapshot(); self.old_state()
        return True

    def drop_new_files(self):
        """pictures written since the last save that no saved card uses (closing without saving)"""
        for fn in ([] if getattr(self, "keepfiles", False) else getattr(self, "newfiles", [])):
            try: os.remove(fn)
            except OSError: pass
        self.newfiles = []

    def say(self, text):
        self.log.config(state="normal"); self.log.insert("end", text); self.log.see("end"); self.log.config(state="disabled")

    def build(self):
        if getattr(self, "building", False) or not self.save(): return
        self.building = True
        self.set_ref("Build log"); self.status.config(text="building... (about a minute)"); self.log.config(state="normal"); self.log.delete("1.0", "end"); self.log.config(state="disabled")
        self.buildb.config(state="disabled"); self.prog.pack(side="left", padx=4); self.prog.start(12)
        def run():
            exe = sys.executable.replace("pythonw.exe", "python.exe")
            env = {k: x for k, x in os.environ.items() if not k.startswith("NC_")}
            env.update(NC_SPEC=SPEC, NC_OLD=OLDSPEC, NC_OUT=ROMOUT)
            if NODM2: env["NC_NODM2"] = "1"
            try:
                p = subprocess.run([exe, os.path.join(D, "build_new.py")], cwd=D, capture_output=True, text=True, errors="replace", env=env,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                out = (p.stdout + p.stderr).strip().split("\n")
                ok = p.returncode == 0 and any(l.startswith("written") for l in out)
            except Exception as e: out, ok = ["The build could not be started: %s" % e], False
            self.after(0, lambda: (setattr(self, "building", False), self.fill_list() if ok else None, self.prog.stop(), self.prog.pack_forget(), self.buildb.config(state="normal"), self.say("\n".join(out[-12:]) + "\n"),
                                   self.status.config(text="built: build/private/DM3_NEW.gba" if ok else "BUILD FAILED - see the log below"),
                                   self.show_face() if ok and self.cur else None))
        threading.Thread(target=run, daemon=True).start()

    def on_close(self):
        discard = False
        if self.cur is not None and not self.apply(quiet=True):             # the form's own changes count; a wrong value: fix it or drop it
            if not messagebox.askyesno("Card editor", "This card's values can't be saved as they are.\nClose anyway and lose the changes to this card?"): return
            discard = True; self.restore(); self.show()      # (the form too: the editor may stay open)
        if self.dirty:
            a = messagebox.askyesnocancel("Card editor", "Save the changes before closing?")
            if a is None: return
            if a and (self.save_all() if discard else self.save()) is False: return
            if not a: self.drop_new_files()
        try:
            if STATE_ON: json.dump({"geometry": self.geometry(), "card": self.cur["id"] if self.cur else 1}, open(STATE, "w", encoding="utf-8"))
        except Exception: pass
        self.destroy()

def sha(text): return hashlib.sha256(text.encode("utf-8")).hexdigest()
def there(fn):
    """is there such a file? (a file that can't be looked at raises OSError: that is not "missing")"""
    try: os.stat(fn); return True
    except FileNotFoundError: return False

def sha_file(fn):
    """the file's hash; None if there is no such file; a file that can't be read, or isn't text, raises (its version is unknown)"""
    try: f = open(fn, encoding="utf-8", newline="")
    except FileNotFoundError: return None
    with f:
        try: return sha(f.read().replace("\r\n", "\n"))
        except UnicodeDecodeError: raise ValueError("%s is not readable text" % os.path.basename(fn))

def recover():
    """after a crash during a save -> None, or a message (the editor must not start: the pending save is kept).
    save_pending.json (written before the first file is replaced, removed after the last) names by hash the two new
    versions and the two versions they replace; a save replaces only the files it changes. The decision uses the two
    live files alone, so it is the same however often recovery is interrupted:
    both new -> done; both the replaced versions -> not started, or put back; the spec new and old_edits.json the
    replaced version (only when the save changed both) -> finished with old_edits.json.tmp, which must be the version
    the marker names; anything else is a state this save never produced: nothing is touched."""
    tmps = [SPEC + ".tmp", OLDSPEC + ".tmp", SPEC + ".back", OLDSPEC + ".back", PENDING + ".tmp"]
    keepmsg = ("The last save may have stopped halfway, and its state can't be read now (%s).\nNothing was deleted. Close the program "
               "that uses the card files and start the editor again. If a file itself is damaged: put the pair of card files you want "
               "in place and delete save_pending.json. %s")
    general = ("work/ holds the last backups (cards_spec_editor_prev.json, old_edits_editor_prev.json), but it is not known "
               "whether they are the versions that save replaced.")
    ishash = lambda x: isinstance(x, str) and re.fullmatch("[0-9a-f]{64}", x) is not None
    try: pending = there(PENDING)
    except OSError as e: return keepmsg % (e, general)
    if pending:
        try:                                          # unreadable or not a marker: the save's state is unknown -> keep everything
            m = json.load(open(PENDING, encoding="utf-8"))
            if not (isinstance(m, dict) and ishash(m.get("spec")) and ishash(m.get("old"))
                    and all(k in m and (m[k] is None or ishash(m[k])) for k in ("was_spec", "was_old"))): raise ValueError("not a save marker")
            hs, ho = sha_file(SPEC), sha_file(OLDSPEC)
        except Exception as e: return keepmsg % (e, general)
        if hs == m["spec"] and ho == m["old"]: pass   # both are the new versions
        elif hs == m["was_spec"] and ho == m["was_old"]: pass          # not started, or put back: nothing was committed
        elif hs == m["spec"] and ho == m["was_old"]:  # the first of two replaced: the pending file finishes it, or everything stays
            try: ht = sha_file(OLDSPEC + ".tmp")
            except Exception as e: return keepmsg % (e, prev_advice(m))
            if ht != m["old"]:
                return ("The last save stopped halfway: cards_spec.json is the new version, old_edits.json is not, and the pending "
                        "file old_edits.json.tmp is missing or damaged.\nPut the pair of card files you want in place and delete "
                        "save_pending.json, then start again. " + prev_advice(m))
            try: os.replace(OLDSPEC + ".tmp", OLDSPEC)
            except OSError as e:
                return ("The last save stopped halfway and can't be finished now: old_edits.json can't be replaced (%s).\n"
                        "Nothing was deleted. Close the program that uses the file and start the editor again." % e)
        else: return keepmsg % ("the card files are not the versions that save wrote or replaced", prev_advice(m))
        try: os.remove(PENDING)                       # (the leftovers below are not needed for any decision)
        except OSError as e: return "save_pending.json can't be removed (%s). Close the program that uses it and start again." % e
    for x in tmps:
        try: os.remove(x)
        except OSError: pass
    return None

def prev_advice(m):
    """where the versions a save replaced are, from its marker: a file that did not exist then has no backup, and a backup
    in work/ counts only if it is that version"""
    out = []
    for k, fn, prev in (("was_spec", SPEC, "cards_spec_editor_prev.json"), ("was_old", OLDSPEC, "old_edits_editor_prev.json")):
        name = os.path.basename(fn)
        if m[k] is None: out.append("%s did not exist before that save (going back means deleting it; work/%s is from an earlier save)." % (name, prev)); continue
        try: same = sha_file(os.path.join(D, "work", prev)) == m[k]
        except Exception: same = False
        out.append("The version of %s before that save is work/%s." % (name, prev) if same else
                   "work/%s is NOT the version of %s before that save (missing, unreadable or older): don't use it for that." % (prev, name))
    return " ".join(out)

def one_instance():
    """only one editor at a time (two would overwrite each other's saves): a lock on work/editor.lock, held until the process ends"""
    try: os.makedirs(os.path.join(D, "work"), exist_ok=True)
    except OSError as e: return "The folder work/ can't be created or used (%s)." % e
    try:
        import msvcrt
        f = open(os.path.join(D, "work", "editor.lock"), "a+"); f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        return f
    except ImportError: return True
    except OSError: return None

if __name__ == "__main__":
    lock = one_instance(); err = "The card editor is already open." if lock is None else lock if isinstance(lock, str) else recover()
    if err:
        r_ = tk.Tk(); r_.withdraw(); messagebox.showerror("Card editor", err); r_.destroy()
    elif not os.path.exists(ENROM):
        r_ = tk.Tk(); r_.withdraw()
        messagebox.showerror("Card editor", "The English ROM is missing:\n%s\n\nBuild it first (README.md, \"Setting up\")." % ENROM); r_.destroy()
    else:
        try: app_ = App()
        except Exception:
            import traceback
            messagebox.showerror("Card editor", "The editor could not start:\n\n" + traceback.format_exc()[-1500:]
                                 + "\nIf a card file is damaged: work/ has the version before the last save that changed something."); sys.exit(1)
        app_.mainloop()
