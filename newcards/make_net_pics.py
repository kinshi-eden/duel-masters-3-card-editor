"""make_net_pics.py CARDS.json.gz - writes newcards/net_pics.json, the list of card pictures that the patcher page can
load from the internet when the player presses "Load pictures from the internet" (make_share.py puts the list into
the page; the page holds no picture).
CARDS.json.gz is the bulk file of DM API (https://api.duelsurfer.com/v1/bulk/cards.json.gz, https://github.com/SeanBrown156/dm-api).
For each new card of cards_spec.json, and each card of sets 1-5 (translation/cards/names_en_*.tsv: the old cards,
which have no picture of their own in the ROM), the list has the card's picture on assets.duelsurfer.com, the only picture host
of that API that lets a web page read the pixels (Access-Control-Allow-Origin: *). They are fan-made English cards
("translated-scan"), credited in the list. The small version (240 px wide) is used: the page scales to 80 x 67.
  cards: [card id, path below base, trim]   trim = where the printed card sits in the picture, [x, y, width, height]
                                            as fractions of the picture (the API's "trim"; whole picture if it has none)
Run it again when the API's pictures move, then make_share.py."""
import sys, os, re, json, gzip, glob
D = os.path.dirname(os.path.abspath(__file__))
HOST, BASE = "assets.duelsurfer.com", "https://assets.duelsurfer.com/en/lazy/thumb/"
spec = json.load(open(os.path.join(D, "cards_spec.json"), encoding="utf-8"))
api = json.load(gzip.open(sys.argv[1], "rt", encoding="utf-8"))
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
by = {}
for kind in ("tcg:", "ocg:"):          # (the English card game's entry first; if it has no picture here, the Japanese one)
    for c in api:
        if str(c.get("id", "")).startswith(kind):
            for f in c["faces"]:
                n = (f.get("name", {}).get("en") or {}).get("value")
                if n: by.setdefault(norm(n), []).append(c)
want = [(s["id"], s["full"]) for s in spec]
for f in sorted(glob.glob(os.path.join(os.path.dirname(D), "translation", "cards", "names_en_*.tsv"))):
    for l in open(f, encoding="utf-8"):
        p = l.rstrip("\n").split("\t")
        if p[0].isdigit() and len(p) > 2: want.append((int(p[0]), p[2]))
cards, none, credit = [], [], {}
for cid, full in sorted(want):
    im = [i for c in by.get(norm(full), []) for p in c.get("printings", []) for i in p.get("images", []) if i.get("host") == HOST and i.get("lang") == "en" and i.get("thumb", "").startswith(BASE)]
    if not im: none.append(full); continue
    i = im[0]; k = i.get("credit") or i.get("source") or ""; credit[k] = credit.get(k, 0) + 1
    assert re.fullmatch(r"[A-Za-z0-9._/%-]+", i["thumb"][len(BASE):]), i["thumb"]
    cards.append([cid, i["thumb"][len(BASE):], [round(v, 4) for v in i.get("trim") or [0, 0, 1, 1]]])
print("credits:", credit)
# the packs of the sets 1-5 and 10-12 (the API's ocg/sets/index.json, "pack"): official pack pictures, same host
packs = dict(base="https://assets.duelsurfer.com/packs/ocg/", files=["dm-%02d.webp" % n for n in (1, 2, 3, 4, 5, 10, 11, 12)], credit="Takara Tomy")
out = dict(base=BASE, via="DM API (duelsurfer.com)", credit=max(credit, key=credit.get), cards=cards, packs=packs)
json.dump(out, open(os.path.join(D, "net_pics.json"), "w", encoding="utf-8", newline="\n"), separators=(",", ":"))
print("%d of %d cards have a picture (%d old, %d new); none for: %s" % (len(cards), len(want), sum(c[0] < 697 for c in cards), sum(c[0] >= 697 for c in cards), ", ".join(none) or "-"))
