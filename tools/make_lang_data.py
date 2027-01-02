"""make_lang_data.py EN_BUILD OUT.json [--rom JP_ROM] [--nc EN_NC_PAGE_DATA.json] CODE=NAME=SOURCE ...
Writes the data of the other languages for the patcher page with a language picker (make_patcher_html.py ... OUT.json).
EN_BUILD is the build folder of the English build (DM3_EN.bps, DM3_EN_base.gba, oldcards_addon.json). Each further
language is CODE=NAME=SOURCE, for example  de=Deutsch=../de/build/DM3_DE . SOURCE is either
  a build name with its folder (FOLDER/DM3_XX: DM3_XX_base.gba, DM3_XX_extras.bps, DM3_XX_oldcards_addon.json), or
  a finished patcher page of that language (.html): its main patch is applied to the Japanese ROM that is named with
    --rom FILE, and its extras patch and checksums are taken over.
For each language the file holds: the checksums of its three ROMs (translation only, with the extras, with the
Duel Masters 2 pictures), its extras patch, and lang_bps, a patch that turns the English translation-only ROM into
that language's (a few hundred KB, where a patch from the Japanese ROM has 3 MB). The page texts of a language are
tools/lang/patcher_text_CODE.json. With --nc (the English build/nc/nc_page_data.json) a language whose build folder
has nc/ (newcards/make_share.py --no-page in that language's project) also gets its new cards, see nc_data. Everything else that the page needs for the old cards (name edits, thumbnail
templates, positions) must be the same as in the English build; the script stops if it is not."""
import sys, os, re, json, gzip, base64, zlib
T = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, T)
import bps_any
a = sys.argv[1:]
rom = ncf = None
if "--nc" in a: i = a.index("--nc"); ncf = a[i + 1]; del a[i:i + 2]
if "--rom" in a: i = a.index("--rom"); rom = a[i + 1]; del a[i:i + 2]
if len(a) < 3: raise SystemExit(__doc__)
EN, OUT, LANGS = a[0], a[1], a[2:]
crc = lambda b: "%08X" % zlib.crc32(b)
emb = lambda b: base64.b64encode(gzip.compress(b, 9, mtime=0)).decode()
unb = lambda s: gzip.decompress(base64.b64decode(s))
tgt = lambda p: "%08X" % int.from_bytes(p[-8:-4], "little")
en_base = open(os.path.join(EN, "DM3_EN_base.gba"), "rb").read()
en_addon = json.load(open(os.path.join(EN, "oldcards_addon.json")))
assert tgt(open(os.path.join(EN, "DM3_EN.bps"), "rb").read()) == crc(en_base), "DM3_EN.bps and DM3_EN_base.gba are from different builds"
SAME = [k for k in en_addon if k not in ("main_crc", "full_crc")]
out = dict(en_base_crc=crc(en_base), langs=[dict(code="en", name="English")])
en_nc = json.load(open(ncf)) if ncf else None
def nc_data(code, src):
    """the added cards of a language (build/nc of its project, newcards/make_share.py --no-page): the values that
    differ from the English data, and two small patches. The page applies the English cards patch to this language's
    ROM without its checks (that gives X) and then "bps", X -> the language's ROM with the old and new cards; "hide"
    turns that ROM into the one with the old cards only."""
    d = os.path.join(os.path.dirname(src), "nc"); L = json.load(open(os.path.join(d, "nc_page_data.json")))
    rd = lambda f: open(f, "rb").read()
    main, want = rd(src + "_main.gba"), rd(os.path.join(d, "DM3_NCF.gba"))
    assert crc(main) == L["src_crc"] and crc(want) == L["crc"], code + ": build/nc is not one build with " + src
    x = bps_any.apply(main, unb(en_nc["bps"])); p = bps_any.encode(x, want)
    assert bps_any.apply(x, p) == want, code + ": cards patch check failed"
    own = {k: v for k, v in L.items() if k not in ("bps", "hide") and en_nc.get(k) != v}
    print("   cards %s, old cards only %s, patch %d bytes packed, values of its own: %s" % (L["crc"], L["of_crc"], len(gzip.compress(p, 9)), sorted(own)))
    return dict(own, bps=emb(p), hide=L["hide"])
for spec in LANGS:
    code, name, src = spec.split("=", 2)
    text = os.path.join("lang", "patcher_text_%s.json" % code)
    if not os.path.exists(os.path.join(T, text)): raise SystemExit("no page texts for %s: tools/%s" % (code, text))
    if src.lower().endswith(".html"):
        if not rom: raise SystemExit("%s: a page as source needs --rom JAPANESE_ROM (Rev 1)" % code)
        h = open(src, encoding="utf-8").read()
        d = json.loads(h[h.index("const A = ") + 10:h.index(";\nconst N = ")])
        base = bps_any.apply(open(rom, "rb").read(), unb(d["main_bps"])); extras = unb(d["extras_bps"])
        addon = {k: d[k] for k in en_addon}
    else:
        base = open(src + "_base.gba", "rb").read(); extras = open(src + "_extras.bps", "rb").read()
        addon = json.load(open(src + "_oldcards_addon.json"))
    diff = [k for k in SAME if addon.get(k) != en_addon[k]]
    if diff: raise SystemExit("%s: the old-card data differs from the English build in %s" % (code, diff))
    assert int.from_bytes(extras[-12:-8], "little") == zlib.crc32(base) and tgt(extras) == addon["main_crc"], code + ": extras patch, ROM and add-on data are from different builds"
    p = bps_any.encode(en_base, base)
    assert bps_any.apply(en_base, p) == base, code + ": language patch check failed"
    out["langs"].append(dict(code=code, name=name, text=text, base_crc=crc(base), main_crc=addon["main_crc"], full_crc=addon["full_crc"],
                             lang_bps=emb(p), extras_bps=emb(extras)))
    print("%s (%s): %s, language patch %d bytes (%d packed)" % (code, name, crc(base), len(p), len(gzip.compress(p, 9))))
    if en_nc and not src.lower().endswith(".html"): out["langs"][-1]["nc"] = nc_data(code, src)
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
print("wrote", OUT)
