"""gen_cardnames.py -> translation/zz_cardnames.txt
Builds patches for every card-name bank from translation/cards/names_en_*.tsv
(columns: line, Japanese short name, English full name "Name, Title", English short name, official|unofficial).
Card banks are index-aligned:
  short names : set C 1D7BFC+1D8980+1D9408 (768), set A/B 1B7A48+1B8774 (512), padded 1B0214+1B081C (305)
  full names  : set C 1D4E84+1D6070+1D6EC4, set A 1A8134+1A8780, set B 1B5BC4+1B6D10 ("title<nl2>name")
Full names become "Name<nl2>Title" (or just "Name" when there is no title / the Japanese has no title line).
Prints names whose short form is wider than SHORT_MAX px."""
import os, re, sys, json, glob
sys.stdout.reconfigure(encoding="utf-8")
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T)
JP = os.path.join(B, "script_jp"); OUT = os.path.join(B, "translation", "zz_cardnames.txt")
_WF = os.path.join(B, "build", "en_widths.json")
if not os.path.exists(_WF): raise SystemExit("build/en_widths.json is missing: run build.py once first, it makes the font width tables")
W = {int(k, 16): v for k, v in json.load(open(_WF)).items()}
SHORT_MAX = 120
HDR = re.compile(r"^#### ([0-9A-F]{6}):(\d{3}) .*\n((?:(?!#### ).*\n?)*)", re.M)

def width(s): return sum(12 if c == "　" else W.get(ord(c), 12) for c in s)

def load(bank):
    t = open(os.path.join(JP, "bank_%s.txt" % bank), encoding="utf-8").read()
    return [(bank, int(m.group(2)), m.group(3).rstrip("\n")) for m in HDR.finditer(t)]

def concat(*banks):
    out = []
    for b in banks: out += load(b)
    return out

names = {}
for f in sorted(glob.glob(os.path.join(B, "translation", "cards", "names_en_*.tsv"))):
    for line in open(f, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5: names[p[1].strip()] = (p[2].strip(), p[3].strip(), p[4].strip())

def strip(s): return s.strip("　 ")
W8 = {int(k, 16): v for k, v in json.load(open(os.path.join(B, "build", "en_widths8.json"))).items()}
def width8(s): return sum(W8.get(0x7F if c == "Ü" else ord(c), 8) for c in s)
HANDBAR = 80   # the duel hand bar (8x8 mode) is 10 tiles wide; a name ending past px 80 wraps onto its start
OVR = {}
_of = os.path.join(B, "translation", "cards", "short_overrides.tsv")
if os.path.exists(_of):
    for line in open(_of, encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) == 2: OVR[p[0]] = p[1]
patches = []; missing = set(); wide = []

def short_en(jp):
    k = strip(jp)
    if k in names:
        en = OVR.get(names[k][1], names[k][1])
        if width8(en) > HANDBAR: print("TOO WIDE for the hand bar (%d px): %s" % (width8(en), en))
        return en
    missing.add(k); return None

def full_en(jp_short):
    k = strip(jp_short)
    if k not in names: missing.add(k); return None, None
    full = names[k][0]
    if ", " in full: n, t = full.split(", ", 1); return n, t
    return full, None

sets = [
    (concat("1D7BFC", "1D8980", "1D9408"), [concat("1D4E84", "1D6070", "1D6EC4")]),
    (concat("1B7A48", "1B8774"), [concat("1A8134", "1A8780"), concat("1B5BC4", "1B6D10")]),
]
# old list: at this index set A has Valborg, but the short names (set B) have Syrius
patches.append(("1A8780", 45, "Divine Machine Armor Valborg")); done = {("1A8780", 45)}
for shorts, fulls_list in sets:
    for i, (bank, idx, jp) in enumerate(shorts):
        if not strip(jp) or re.search(r"\[..\]|<", jp): continue
        en = short_en(jp)
        if en and (bank, idx) not in done:
            patches.append((bank, idx, en)); done.add((bank, idx))
            if width(en) > SHORT_MAX: wide.append((en, width(en)))
        for fulls in fulls_list:
            if i >= len(fulls): continue
            fb, fi, fjp = fulls[i]
            if not strip(fjp) or (fb, fi) in done: continue
            n, t = full_en(jp)
            if not n: continue
            text = "%s<nl2>%s" % (n, t) if ("<nl2>" in fjp and t) else n
            patches.append((fb, fi, text)); done.add((fb, fi))

# padded short names (1B0214+1B081C): centre in the same field width as the Japanese
for bank, idx, jp in concat("1B0214", "1B081C"):
    if not strip(jp) or re.search(r"\[..\]|<", jp): continue
    en = short_en(jp)
    if not en: continue
    lead = len(jp) - len(jp.lstrip("　"))
    field = (2 * lead + len(strip(jp))) * 12
    patches.append((bank, idx, "{^%d}%s" % (field, en)))

with open(OUT, "w", encoding="utf-8") as f:
    for bank, idx, text in patches:
        f.write("#### %s:%03d\n%s\n" % (bank, idx, text))
print("card-name patches:", len(patches), "| names known:", len(names), "| missing:", len(missing))
if missing: print("missing:", " ".join(sorted(missing))[:800])
print("short names wider than %d px: %d" % (SHORT_MAX, len(wide)))
for en, w in sorted(set(wide), key=lambda x: -x[1])[:40]: print("  %3d %s" % (w, en))
