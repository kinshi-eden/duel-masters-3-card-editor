"""make_share.py [--skip-build] [--no-page] - the SHAREABLE patch for the added cards and its patcher page.
No wiki art and no Duel Masters 2 data: everything is built on build/DM3_EN_main.gba, the translation with the old
cards (sets 1-5) but without their pictures, which came from a Duel Masters 2 ROM in earlier versions of the page.
 1. build_new.py with NC_SHARE=1 NC_FILL_OLD=1 twice on that ROM:
      build/nc/DM3_NCF.gba  the old and the new cards. The 300 old cards without a picture of their own get a face
                            like the new cards': frame, name, cost, power and a "?" as picture.
      build/nc/DM3_OF.gba   the same ROM for players who tick only the old cards (NC_HIDE=1): the card file keeps its
                            10 pages, the password NEWCARDS is not there and the rivals have no sixth deck. A few KB differ.
 2. build/nc/nc_page_data.json for the page: the patch DM3_EN_main -> DM3_NCF, the small patch DM3_NCF -> DM3_OF, the
    free space for pictures, the list of the old cards that can get a picture ("old": id, name, short name, 0, crop
    of the small picture) and net_pics.json (pictures the page can load from the internet), cut to those cards.
 3. the page build/nc_share/Duel Masters 3 English Patcher.html (tools/make_patcher_html.py; not with --no-page, which
    a build in another language uses: its data goes into the page of all languages, tools/make_lang_data.py --nc).
Nothing here reads wiki_art/ pictures (build_new.py load_art in share mode) or writes into build/share or build/private."""
import sys, os, json, subprocess, zlib, struct, gzip, base64, glob
D = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(D); T = os.path.join(P, "tools"); B = os.path.join(P, "build")
sys.path.insert(0, T)
import bps_any
NCD = os.path.join(B, "nc"); SHARE = os.path.join(B, "nc_share"); os.makedirs(NCD, exist_ok=True); os.makedirs(SHARE, exist_ok=True)
crc = lambda b: "%08X" % (zlib.crc32(b) & 0xFFFFFFFF)
emb = lambda b: base64.b64encode(gzip.compress(b, 9, mtime=0)).decode()
MAIN = os.path.join(B, "DM3_EN_main.gba")
addon = json.load(open(os.path.join(B, "oldcards_addon.json")))
main = open(MAIN, "rb").read()
assert crc(main) == addon["main_crc"], "build/ is not one build (run tools/build.py)"

outf, outo = os.path.join(NCD, "DM3_NCF.gba"), os.path.join(NCD, "DM3_OF.gba")
if "--skip-build" not in sys.argv:
    jobs = [(o, subprocess.Popen([sys.executable, os.path.join(D, "build_new.py")], env=dict(os.environ, NC_SHARE="1", NC_FILL_OLD="1", NC_SRC=MAIN, NC_OUT=o, **more),
                                 stdout=open(o + ".log", "w"), stderr=subprocess.STDOUT)) for o, more in ((outf, {}), (outo, {"NC_HIDE": "1"}))]
    for o, r in jobs: r.wait()
    for o, r in jobs:
        if r.returncode: print(open(o + ".log").read()[-6000:]); raise SystemExit("build_new.py failed for " + o)
        os.remove(o + ".log"); print("built", o)
ncf, of = open(outf, "rb").read(), open(outo, "rb").read()
info = json.load(open(outf + ".json"))
assert info == json.load(open(outo + ".json")) and len(ncf) == len(of), "the two builds differ in their layout"
nd = sum(a != b for a, b in zip(ncf, of))
# (the card file, the password and the sixth decks: about 20 KB)
assert 0 < nd < 0x10000, "DM3_OF.gba should differ from DM3_NCF.gba in a few KB, not in %d bytes" % nd

pf = bps_any.encode(main, ncf); assert bps_any.apply(main, pf) == ncf, "patch check failed"
ph = bps_any.encode(ncf, of); assert bps_any.apply(ncf, ph) == of, "hide patch check failed"
open(os.path.join(NCD, "DM3_NCF.bps"), "wb").write(pf); open(os.path.join(NCD, "DM3_OF.bps"), "wb").write(ph)
end = len(ncf)
while ncf[end - 1] == 0xFF: end -= 1
free = ((end + 0x100) & ~0xFF, len(ncf))
# the old cards without a picture of their own: in DM3_EN_main.gba they share one card face
fp = [struct.unpack_from("<I", main, 0x6AAA88 + 8 * (i - 1))[0] for i in range(1, 696)]
names = {}
for f in sorted(glob.glob(os.path.join(P, "translation", "cards", "names_en_*.tsv"))):
    for l in open(f, encoding="utf-8"):
        p = l.rstrip("\n").split("\t")
        if p[0].isdigit() and len(p) > 3: names[int(p[0])] = (p[2], p[3])
old = [[i, names[i][0], names[i][1], 0, 0.12, 0.17, 0.76] for i in range(1, 696) if fp.count(fp[i - 1]) > 1]
assert len(old) == 300, len(old)
print("patch %d bytes; ROM %s; old cards only %s (%d bytes differ); free for pictures %X-%X (%.1f MB)" % (len(pf), crc(ncf), crc(of), nd, free[0], free[1], (free[1] - free[0]) / 2 ** 20))
data = dict(info, bps=emb(pf), crc=crc(ncf), src_crc=crc(main), free=list(free), hide=emb(ph), of_crc=crc(of), old=old)
for k in ("heap", "art_end"): del data[k]
# the pictures the page can load from the internet when the player asks for them (a list of addresses, no picture)
net = json.load(open(os.path.join(D, "net_pics.json"), encoding="utf-8"))
ids = {c[0] for c in data["cards"]} | {c[0] for c in old}
net["cards"] = [c for c in net["cards"] if c[0] in ids]
data["net"] = net
print("pictures on the internet: %d of the 300 old cards, %d of the %d new cards" % (sum(c[0] < 697 for c in net["cards"]), sum(c[0] >= 697 for c in net["cards"]), len(data["cards"])))
json.dump(data, open(os.path.join(NCD, "nc_page_data.json"), "w"))
if "--no-page" in sys.argv:      # (a build in another language: only build/nc/nc_page_data.json, for the page of all languages)
    print("written", os.path.join(NCD, "nc_page_data.json")); raise SystemExit
subprocess.run([sys.executable, "-I", os.path.join(T, "make_patcher_html.py"), "DM3_EN", os.path.join(B, "oldcards_addon.json"),
                os.path.join(SHARE, "Duel Masters 3 English Patcher.html"), os.path.join(NCD, "nc_page_data.json")], check=True)
print("written", SHARE)
