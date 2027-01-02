"""export_translations.py CARDS.json.gz OUT.json [CODE=SPEC.json ...]
Writes the rules texts of the new cards (cards_spec.json, DM-09 to DM-12) in the other languages as one JSON array,
each entry linked to its card in DM API (https://github.com/SeanBrown156/dm-api; CARDS.json.gz is its bulk file,
https://api.duelsurfer.com/v1/bulk/cards.json.gz). CODE=SPEC.json is a language's translated cards_spec.json
(for example de=../../../de_work/nc/cards_spec.json); its texts are in the game's font codes and are turned back
into real letters here. Text format as in the API: abilities start with a black square, a blank line between them.
A card that copies an old card has no text of its own in the spec: it is listed with "same_text_as"."""
import sys, os, re, json, gzip, glob
D = os.path.dirname(os.path.abspath(__file__))
FONT = {   # the letters that sit in the codes of [ \ ] ^ { | } $ ` @ in each language's font (itlib.py / de_fonts.py)
    "de": {"[": "ä", "\\": "ö", "]": "ü", "^": "ß", "{": "Ä", "|": "Ö", "\x7f": "Ü"},
    "fr": {"[": "à", "\\": "è", "]": "é", "^": "ê", "{": "â", "|": "ç", "}": "ù", "$": "û", "`": "î", "@": "ô"},
    "es": {"[": "á", "\\": "é", "]": "í", "^": "ó", "{": "ú", "|": "ñ", "}": "¿", "$": "¡", "@": "Ñ"},
    "it": {"[": "à", "\\": "è", "]": "é", "^": "ì", "{": "ò", "|": "ù", "}": "È"}}
def text(rules, code):
    """the spec's lines ('#7f Keyword' = keyword with its icon, '*' starts an ability, other lines continue) -> API text"""
    ab = []
    for l in rules:
        m = re.match(r"#[0-9a-f]{2} (.*)", l)
        if m: ab.append(m[1])
        elif l.startswith("*"): ab.append(l[1:])
        elif ab: ab[-1] += " " + l
        else: ab.append(l)
    t = "\n\n".join("■ " + re.sub(r"\s+", " ", a).strip() for a in ab).replace("↺", "[tap] ")
    return "".join(FONT.get(code, {}).get(ch, ch) for ch in t)
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
api = json.load(gzip.open(sys.argv[1], "rt", encoding="utf-8")); by = {}
for kind in ("ocg:", "tcg:"):                     # (the English card game's entry wins)
    for c in api:
        if str(c.get("id", "")).startswith(kind):
            for f in c["faces"]:
                n = (f.get("name", {}).get("en") or {}).get("value")
                if n: by[norm(n)] = c
en = json.load(open(os.path.join(D, "cards_spec.json"), encoding="utf-8"))
sets = json.load(open(os.path.join(D, "card_sets.json"), encoding="utf-8"))
langs = {a.split("=")[0]: {c["id"]: c for c in json.load(open(a.split("=", 1)[1], encoding="utf-8"))} for a in sys.argv[3:]}
old = {}
for f in glob.glob(os.path.join(os.path.dirname(D), "translation", "cards", "names_en_*.tsv")):
    for l in open(f, encoding="utf-8"):
        p = l.rstrip("\n").split("\t")
        if p[0].isdigit() and int(p[0]) and len(p) > 2: old[int(p[0])] = p[2]
out = []; miss = []
for c in en:
    a = by.get(norm(c["full"])); e = {"id": a["id"] if a else None, "name_en": c["full"], "set": sets.get(c["full"]), "number": c.get("number", "").strip() or None}
    if not a: miss.append(c["full"])
    if "rules" in c:
        e["text"] = {"en": {"value": text(c["rules"], "en"), "status": "game text (Duel Masters 3 fan translation, shortened wording)"}}
        for code, spec in langs.items():
            e["text"][code] = {"value": text(spec[c["id"]]["rules"], code), "status": "machine translation, not proofread"}
    else:
        b = old.get(c.get("base")); ba = by.get(norm(b)) if b else None
        e["same_text_as"] = {"id": ba["id"] if ba else None, "name_en": b}
    out.append(e)
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("%d cards, %d with texts, %d without an API card: %s" % (len(out), sum("text" in e for e in out), len(miss), ", ".join(miss)))
