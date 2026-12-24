"""gen_cardtext.py WIKI.json -> translation/zz_cardtext.txt
Card rules text from the official English card text (Duel Masters wiki "engtext"; community translations for
OCG-only cards), fitted to the game's card-detail box.
Card-text banks are index-aligned with the card-name banks:
  set C   text 1DD300+1E1728+1E5234  names 1D7BFC+1D8980+1D9408   (used by the duel card-detail panel)
  set B   text 1BC648+1C0808         names 1B7A48+1B8774
  kana    text 1AC2EC+1AD484         names 1B0214+1B081C (padded)
Each Japanese line that does not start with a full-width space starts an ability; its leading icon glyphs
({K278} blocker, {K279} double breaker, {K27F} shield trigger, ↺ tap, ☺ survivor, 👁 turbo rush, ...) are kept.
English abilities are paired with the Japanese ones: keywords by kind, the rest in order. Cards whose ability
lists do not pair up are reported; translation/cards/text_overrides.txt gives their text by hand
("## English card name" then the game-format lines; "@set" suffix ## Name@kana for a set-specific text).
Lines are wrapped at MAXW px with the VWF widths; continuation lines start with a full-width space."""
import os, re, sys, json, glob, collections, itertools
sys.stdout.reconfigure(encoding="utf-8")
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T)
JP = os.path.join(B, "script_jp"); OUT = os.path.join(B, "translation", "zz_cardtext.txt")
_WF = os.path.join(B, "build", "en_widths.json")
if not os.path.exists(_WF): raise SystemExit("build/en_widths.json is missing: run build.py once first, it makes the font width tables")
W = {int(k, 16): v for k, v in json.load(open(_WF)).items()}
MAXW = 216
HDR = re.compile(r"^#### ([0-9A-F]{6}):(\d{3}) .*\n((?:(?!#### ).*\n?)*)", re.M)
ICON = r"(?:\{K27[0-9A-F]\}|[☺↺👁ヽ・品])"   # 品 = the triple-breaker icon as decoded in set B

def load(*banks):
    out = []
    for b in banks:
        t = open(os.path.join(JP, "bank_%s.txt" % b), encoding="utf-8").read()
        out += [(b, int(m.group(2)), m.group(3).rstrip("\n")) for m in HDR.finditer(t)]
    return out

def tw(s):
    w = 0
    for m in re.finditer(r"\{K...\}|.", s):
        c = m.group(0)
        w += 12 if len(c) > 1 or ord(c) > 0x7F and c != "Ü" else W.get(ord(c), 12)
        if c == "Ü": w += W.get(0x7F, 12) - 12
    return w

# ---------------------------------------------------------------- Japanese side
KW_JP = [  # (regex on the text after the icons, kind)
    (r"^[WＷ]ブレイカー$", "db"), (r"^Tブレイカー$", "tb"), (r"^ブロッカー$", "blocker"),
    (r"^S・?トリガー$", "st"), (r"^スレイヤー$", "slayer"), (r"^スピードアタッカー$", "sa"),
    (r"^パワーアタッカー　?\+?(\d+)$", "pa"), (r"^チャージャー$", "charger"),
    (r"^(.+?)・?ブロッカー$", "blocker"), (r"^ハンター　?(.+)$", "hunter"),
    (r"^(?:進化|しんか)　?(.+)$", "evo"), (r"^(光|水|闇|火|自然)ステルス$", "stealth"),
    (r"^クルーブレイカー　?(.+)$", "crew"),
]

def jp_abilities(text):
    abil = []
    for line in text.split("\n"):
        if line.startswith("　") and abil: abil[-1]["lines"].append(line); continue
        m = re.match(ICON + "*", line); icons = m.group(0); rest = line[len(icons):]
        a = {"icons": icons, "lines": [line], "kind": None}
        # a survivor / turbo rush icon followed by another icon (☺{K278}ブロッカー): kind of the inner keyword
        for rx, kind in KW_JP:
            if re.match(rx, rest): a["kind"] = kind; break
        abil.append(a)
    return abil

# ---------------------------------------------------------------- English side
def clean(s):
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"'''?", "", s)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = s.replace("’", "'").replace("“", '"').replace("”", '"').replace("…", "...")
    s = re.sub(r"Evolution\s*[—–-]\s*", "Evolution: ", s)
    s = s.replace("When you put this creature,", "When you put this creature into the battle zone,")
    s = s.replace("—", " - ").replace("–", "-").replace("×", "x")
    s = re.sub(r"\s+", " ", s).strip()
    # reminder text (the game leaves it out): parentheses with 5 or more words
    s = re.sub(r"\s*\((?:[^()]*?\s){4,}[^()]*\)", "", s)
    s = re.sub(r"\s+\.", ".", s).replace('.".', '."').replace('.."', '."').replace('" .', '".')
    return s.strip()

def field(t, name):
    m = re.search(r"^\|\s*%s\s*=(.*?)(?=^\|\s*[a-zA-Z0-9]+\s*=|^\}\})" % name, t, re.M | re.S)
    return m.group(1).strip() if m else None

TPL_KW = {"Double Breaker": ("db", "Double breaker"), "Triple Breaker": ("tb", "Triple breaker"),
          "Blocker": ("blocker", "Blocker"), "Shield Trigger": ("st", "Shield trigger"),
          "Slayer": ("slayer", "Slayer"), "Speed Attacker": ("sa", "Speed attacker"),
          "Charger": ("charger", "Charger")}
CIV = {"光": "Light", "水": "Water", "闇": "Darkness", "火": "Fire", "自然": "Nature"}

KW_EN = [(r"Double breaker", "db", "Double breaker"), (r"Triple breaker", "tb", "Triple breaker"),
         (r"(?:([A-Za-z]+(?: and [a-z]+)?) )?Blocker", "blocker", None), (r"Shield trigger", "st", "Shield trigger"),
         (r"Slayer", "slayer", "Slayer"), (r"Speed attacker", "sa", "Speed attacker"),
         (r"Power attacker \+?(\d+)", "pa", "Power attacker +{0}"), (r"Charger", "charger", "Charger"),
         (r"(\w+) stealth", "stealth", "{0} stealth"), (r"Crew breaker:? -? ?(.+)", "crew", "Crew breaker: {0}"),
         (r"(.+?) Hunter", "hunter", "{0} hunter")]

def text_kw(txt):
    """plain-text keyword ("Speed attacker (reminder)") -> (kind, text without reminder)"""
    if re.match(r"^Evolution:", txt): return "evo", txt
    bare = re.sub(r"\s*\([^)]*\)\s*$", "", txt).strip().rstrip(".")
    for rx, kind, fmt in KW_EN:
        m = re.fullmatch(rx, bare, re.I)
        if m:
            if kind == "blocker": return kind, (m.group(1).capitalize() + " blocker") if m.group(1) else "Blocker"
            return kind, fmt.format(*m.groups())
    return None, txt

def en_abilities(e):
    """-> list of dicts: kind (keyword kind or None), text, wrap ('survivor'/'tap'/'turbo' or None)"""
    out = []
    e = re.sub(r"\{\{Icon\|[^}]*\}\}\s*", "", e)
    e = re.sub(r"\{\{Survivor\|\|\{\{([^}|]*)(?:\|[^}]*)?\}\}\}\}", r"{{Survivor}}{{\1}}", e)
    e = re.sub(r"\n:\s*\{\{Tap\}\}\s*", "\n\n{{Tap}}", e)
    # split templates that span several lines: protect them first
    parts = re.split(r"\n\s*\n|\n(?=■)|\n(?=\{\{)", e)
    for p in parts:
        p = p.strip()
        if not p: continue
        wrap = None
        while True:
            m = re.match(r"\{\{(Survivor|Turbo Rush|Tap Ability|Tap)\}\}\s*", p)
            if m: wrap = {"Survivor": "survivor", "Turbo Rush": "turbo"}.get(m.group(1), "tap"); p = p[m.end():]; continue
            break
        m = re.match(r"^\{\{(Tap Ability|Turbo Rush|Survivor)\|(.*)\}\}$", p, re.S)
        if m:
            out.append({"kind": None, "wrap": {"Tap Ability": "tap", "Turbo Rush": "turbo", "Survivor": "survivor"}[m.group(1)],
                        "text": clean(m.group(2))}); continue
        m = re.match(r"^\{\{([A-Za-z ]+?)(?:\|([^}]*))?\}\}\s*(.*)$", p, re.S)
        if m:
            name, arg, tail = m.group(1).strip(), (m.group(2) or "").strip(), m.group(3).strip()
            arg = arg.split("|")[0]
            if arg in ("dotless", "jp", "spell", "creature"): arg = ""
            if name == "Blocker" and arg.lower() not in ("light", "water", "darkness", "fire", "nature", "dragon"): arg = ""
            if name == "Blocker" and arg: out.append({"kind": "blocker", "wrap": wrap, "text": arg.capitalize() + " blocker"})
            elif name in TPL_KW: out.append({"kind": TPL_KW[name][0], "wrap": wrap, "text": TPL_KW[name][1]})
            elif name == "Power Attacker": out.append({"kind": "pa", "wrap": wrap, "text": "Power attacker +%s" % arg.lstrip("+")})
            elif name == "Stealth": out.append({"kind": "stealth", "wrap": wrap, "text": "%s stealth" % arg})
            elif name == "Crew Breaker": out.append({"kind": "crew", "wrap": wrap, "text": "Crew breaker: %s" % arg})
            else: out.append({"kind": "?" + name, "wrap": wrap, "text": clean(p)}); continue
            if tail: out.append({"kind": None, "wrap": None, "text": clean(tail.lstrip("■ "))})
            continue
        p = p.lstrip("■").strip()
        txt = clean(p)
        # the reminder sentence before a tap ability; the game shows only the ↺ ability itself
        if re.match(r"Instead of (?:having this creature attack|attacking with this creature), you may tap it to use its", txt): continue
        kind, txt = text_kw(txt)
        out.append({"kind": kind, "wrap": wrap, "text": txt})
    return out

# ---------------------------------------------------------------- wrapping
def wrap_lines(first_prefix, text):
    if first_prefix and not first_prefix.endswith("・"): first_prefix += " "   # a little room after an icon
    words = text.split(" "); lines = []; cur = first_prefix
    indent = "　"
    for w in words:
        trial = (cur + " " + w) if cur not in (first_prefix, indent) else cur + w
        if tw(trial) <= MAXW or cur in (first_prefix, indent): cur = trial
        else: lines.append(cur); cur = indent + w
    lines.append(cur)
    return lines

def render(jp_ab, en_ab):
    icons = jp_ab["icons"] if jp_ab else "・"
    return wrap_lines(icons, en_ab["text"])

# ---------------------------------------------------------------- pairing
def pair(jp, en):
    """-> list of output lines, or None if the abilities do not pair up"""
    jk = [a for a in jp if a["kind"]]; jn = [a for a in jp if not a["kind"]]
    ek = [a for a in en if a["kind"]]; enn = [a for a in en if not a["kind"]]
    if not jn and jk and set(a["kind"] for a in jk) <= set(a["kind"] for a in ek):
        en = [b for b in ek]; enn = []          # the game's card has only its keywords
        ek = en
        if sorted(a["kind"] for a in jk) != sorted(a["kind"] for a in ek):
            ek = []; tmp = list(en)
            for a in jk:
                j = next(j for j, b in enumerate(tmp) if b["kind"] == a["kind"]); ek.append(tmp.pop(j))
            en = ek
    if sorted(a["kind"] for a in jk) != sorted(a["kind"] for a in ek): return None
    if len(jn) != len(enn): return None
    used = set(); mapping = {}
    for i, a in enumerate(jp):
        if a["kind"]:
            j = next(j for j, b in enumerate(en) if b["kind"] == a["kind"] and j not in used)
            used.add(j); mapping[i] = j
    # non-keyword abilities: the pairing with the most shared features (numbers, zones, civilizations, ...)
    ji = [i for i, a in enumerate(jp) if not a["kind"]]
    ej = [j for j, b in enumerate(en) if not b["kind"]]
    if ji:
        jf = [feat_jp("".join(jp[i]["lines"])) for i in ji]; ef = [feat_en(en[j]["text"]) for j in ej]
        best = max(itertools.permutations(range(len(ej))),
                   key=lambda p: (sum(len(jf[k] & ef[p[k]]) for k in range(len(ji))), [-x for x in p]))
        for k, i in enumerate(ji): mapping[i] = ej[best[k]]
    out = []
    for i, a in enumerate(jp):
        out += render(a, en[mapping[i]])
        if not a["kind"] and numbers("".join(a["lines"])) != numbers(en[mapping[i]]["text"]):
            NUMWARN.append(("\n".join(a["lines"]), en[mapping[i]]["text"]))
    return out

FEATS = [("attack", "攻撃|アタック", r"\battack"), ("block", "ブロック", r"\bblock"), ("draw", "引", r"\bdraw"),
         ("mana", r"\{K273\}|マナ", r"mana zone"), ("grave", "墓地|ぼち", r"graveyard|destroy|discard"),
         ("hand", "手札|てふだ", r"\bhand"), ("shield", "シールド", r"shield"), ("untap", "アンタップ", r"\buntap"),
         ("power", "パワー", r"power"), ("spell", "呪文|じゅもん", r"\bspell"), ("deck", "山札|やまふだ", r"\bdeck"),
         ("light", "光", r"\blight\b"), ("water", "水", r"\bwater\b"), ("dark", "闇", r"\bdarkness\b"),
         ("fire", "火", r"\bfire\b"), ("nature", "自然", r"\bnature\b"), ("cost", "コスト", r"\bcost"),
         ("end", "おわり", r"\bend of"), ("put", r"でた時|でたとき|だした時", r"when you put"),
         ("tap", r"(?<!ン)タップ", r"(?<!un)tap\b"), ("player", "プレイヤー", r"\bplayers?\b")]
def feat_jp(s):
    f = {k for k, j, e in FEATS if re.search(j, s)}
    return f | {"n" + x for x in numbers(s)}
def feat_en(s):
    f = {k for k, j, e in FEATS if re.search(e, s, re.I)}
    return f | {"n" + x for x in numbers(s)}

NUMWARN = []
NUMW = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "a": "1", "an": "1", "another": "1"}
def numbers(s):
    s = re.sub(r"\{K...\}", "", s)
    n = re.findall(r"\d+", s)
    if re.search(r"[a-z]", s): n += [NUMW[w] for w in re.findall(r"(one|two|three|four|five)", s.lower())]
    return sorted(x for x in n if x != "1")

# ---------------------------------------------------------------- data
def strip(s): return s.strip("　 ")
names = {}
for f in sorted(glob.glob(os.path.join(B, "translation", "cards", "names_en_*.tsv"))):
    for line in open(f, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5: names[p[1].strip()] = p[2].strip()
wiki = json.load(open(sys.argv[1], encoding="utf-8"))
OVR = {}
_of = os.path.join(B, "translation", "cards", "text_overrides.txt")
if os.path.exists(_of):
    cur = None
    for line in open(_of, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("## "): cur = line[3:].strip(); OVR[cur] = []
        elif cur is not None and line and not line.startswith("#"): OVR[cur].append(line)

def override(olines, jp):
    """hand-written abilities -> wrapped lines, each ability with the set's own icon when the counts match"""
    ab = []
    for l in olines:
        if l.startswith("　") and ab: ab[-1][1] += " " + l.strip("　 ")
        else:
            m = re.match(ICON + "*", l); ab.append([m.group(0), l[len(m.group(0)):]])
    ja = jp_abilities(jp)
    if len(ja) == len(ab):
        for a, j in zip(ab, ja): a[0] = j["icons"]
    out = []
    for icons, text in ab: out += wrap_lines(icons, text)
    return out

sets = [("C", load("1DD300", "1E1728", "1E5234"), load("1D7BFC", "1D8980", "1D9408")),
        ("B", load("1BC648", "1C0808"), load("1B7A48", "1B8774")),
        ("kana", load("1AC2EC", "1AD484"), load("1B0214", "1B081C"))]
patches = []; fails = collections.OrderedDict(); stats = collections.Counter(); nowiki = set()
for setname, texts, nms in sets:
    for i, (bank, idx, jp) in enumerate(texts):
        if not strip(jp) or re.search(r"\[..\]|<", jp) or i >= len(nms): continue
        jn = strip(nms[i][2])
        en_name = names.get(jn)
        if not en_name: stats["no name"] += 1; continue
        key = "%s@%s" % (en_name, setname)
        if key in OVR or en_name in OVR:
            lines = override(OVR.get(key) or OVR[en_name], jp); stats["override"] += 1
        else:
            page = wiki.get(en_name)
            e = field(page, "engtext") if page else None
            if not e: nowiki.add(en_name); fails.setdefault(en_name, (setname, jp, "")); continue
            lines = pair(jp_abilities(jp), en_abilities(e))
            if lines is None:
                fails.setdefault(en_name, (setname, jp, e)); stats["unpaired"] += 1; continue
            stats["auto"] += 1
        for l in lines:
            if tw(l) > MAXW + 4: print("WIDE %d %s: %s" % (tw(l), en_name, l))
        patches.append((bank, idx, "\n".join(lines)))

with open(OUT, "w", encoding="utf-8") as f:
    for bank, idx, text in patches: f.write("#### %s:%03d\n%s\n" % (bank, idx, text))
print("card-text patches:", len(patches), dict(stats), "| cards needing hand text:", len(fails))
if "-n" in sys.argv:
    seen = set()
    for j, e in NUMWARN:
        if (j, e) in seen: continue
        seen.add((j, e)); print("~" * 10); print(j); print(" -> " + e)
if "-v" in sys.argv:
    for n, (s, jp, e) in fails.items():
        print("=" * 20, n, "(%s)" % s); print(jp); print("--"); print(e)
