"""make_share.py - the SHAREABLE new-card patch (no wiki art, no Duel Masters 2 data) and its patcher page.
 1. build_new.py with NC_SHARE=1 twice: on the full build (build/DM3_EN.gba, with the DM2 pictures; the patch is made
    from it) -> build/nc/DM3_NC.gba, and on build/DM3_EN_main.gba (the same ROM without DM2 pictures) ->
    build/nc/DM3_NC_main.gba, a check build. Share mode uses placeholder pictures and takes every picture it reads
    (frames, digits, thumbnails) from DM3_EN_main.gba, from cards that have their own DM3 face there.
 2. the DM2 check: every byte the new cards change in the full build must equal the same byte of the check build
    (which holds no DM2 data at all), except the old cards' entries of the three picture tables build_new.py copies
    (pointers: they point at the DM2 pictures the player's patcher page made).
 3. build/nc/DM3_NC.bps (full build -> new cards) and the page build/nc_share/Duel Masters 3 English Patcher (New
    Cards).html: the release page (tools/make_patcher_html.py, unchanged) + the new-cards step (nc_page.py).
Nothing here reads wiki_art/ pictures (build_new.py load_art in share mode) or writes into build/share or build/private."""
import sys, os, json, subprocess, zlib, struct, gzip, base64
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); P = os.path.dirname(D); T = os.path.join(P, "tools"); B = os.path.join(P, "build")
sys.path.insert(0, T)
import bps_any
NCD = os.path.join(B, "nc"); SHARE = os.path.join(B, "nc_share"); os.makedirs(NCD, exist_ok=True); os.makedirs(SHARE, exist_ok=True)
crc = lambda b: "%08X" % (zlib.crc32(b) & 0xFFFFFFFF)
FULL, MAIN = os.path.join(B, "DM3_EN.gba"), os.path.join(B, "DM3_EN_main.gba")
missing = [what for f, what in (("oldcards_addon.json", "Duel Masters 2 ROM"), ("rev0_to_rev1.bps", "Rev 0 ROM (CRC32 D65E3E03)")) if not os.path.exists(os.path.join(B, f))]
if missing:
    raise SystemExit("make_share.py: the English ROM was built without your %s. The page needs data made from it: put it into the project folder and run tools/build.py again" % " and your ".join(missing))
addon = json.load(open(os.path.join(B, "oldcards_addon.json")))
full, main = open(FULL, "rb").read(), open(MAIN, "rb").read()
assert crc(full) == addon["full_crc"] and crc(main) == addon["main_crc"], "build/ is not one build (run tools/build.py)"

out = os.path.join(NCD, "DM3_NC.gba"), os.path.join(NCD, "DM3_NC_main.gba"); outf = os.path.join(NCD, "DM3_NCF.gba")
if "--skip-build" not in sys.argv:
    # (the third ROM is for step 4; the three builds run side by side)
    jobs = [(o, subprocess.Popen([sys.executable, os.path.join(D, "build_new.py")], env=dict(os.environ, NC_SHARE="1", NC_SRC=src, NC_OUT=o, **more),
                                 stdout=open(o + ".log", "w"), stderr=subprocess.STDOUT))
            for src, o, more in ((FULL, out[0], {}), (MAIN, out[1], {}), (MAIN, outf, {"NC_FILL_OLD": "1"}))]
    for o, r in jobs: r.wait()
    for o, r in jobs:
        if r.returncode: print(open(o + ".log").read()[-6000:]); raise SystemExit("build_new.py failed for " + o)
        os.remove(o + ".log"); print("built", o)
nc, ncm = open(out[0], "rb").read(), open(out[1], "rb").read()
info = json.load(open(out[0] + ".json"))
assert info == json.load(open(out[1] + ".json")), "the two share builds differ in their layout"

# 2. DM2 check
A = np.frombuffer(full.ljust(len(nc), b"\xFF"), np.uint8); N = np.frombuffer(nc, np.uint8); M = np.frombuffer(ncm, np.uint8)
changed = np.flatnonzero(A != N)
allowed = np.zeros(len(nc), bool)
for base, size, first in ((info["pairs"], 8, 1), (info["small"], 4, 0), (info["thumb"], 4, 1)):
    for i in range(1, 361):          # old cards: the table entries copied from the ROM they were built on
        o = base + size * (i - first); allowed[o:o + size] = True
bad = changed[(N[changed] != M[changed]) & ~allowed[changed]]
if len(bad):
    raise SystemExit("DM2 check FAILED: %d changed bytes differ from the build without DM2 pictures, first at %X" % (len(bad), bad[0]))
print("DM2 check: %d bytes changed, all from the build without DM2 pictures (%d table bytes are pointers)" %
      (len(changed), int(allowed[changed].sum())))
# the copied pointers: each must point at the same place in the full build as the original table does
for base, orig, size, first in ((info["pairs"], 0x6AAA88, 8, 1), (info["small"], 0x256E24, 4, 0), (info["thumb"], 0x6AC048, 4, 1)):
    for i in range(1, 361):
        o, w = base + size * (i - first), orig + size * (i - first)
        assert nc[o:o + size] == full[w:w + size], "table entry %X of card %d" % (o, i)

# 3. patch + free space for the player's pictures
pb = bps_any.encode(full, nc)
assert bps_any.apply(full, pb) == nc, "patch check failed"
open(os.path.join(NCD, "DM3_NC.bps"), "wb").write(pb)
end = len(nc)
while nc[end - 1] == 0xFF: end -= 1
free = ((end + 0x100) & ~0xFF, len(nc))
print("patch %d bytes; ROM %s; free for pictures %X-%X (%.1f MB)" % (len(pb), crc(nc), free[0], free[1], (free[1] - free[0]) / 2 ** 20))
data = dict(info, bps=base64.b64encode(gzip.compress(pb, 9, mtime=0)).decode(), crc=crc(nc), src_crc=crc(full), free=list(free))
for k in ("heap", "art_end"): del data[k]

# 4. without a Duel Masters 2 ROM: the new cards on build/DM3_EN_main.gba (no DM2 data in it), and the old cards that
# have no picture there get filler faces like the new cards' (build_new.py NC_FILL_OLD). Everything this build reads
# is DM3_EN_main.gba, so nothing of Duel Masters 2 can be in it. The page applies the patch main -> this ROM.
ncf = open(outf, "rb").read(); infof = json.load(open(outf + ".json"))
for k in ("db", "pairs", "small", "thumb", "cards", "lay", "art_box", "wiki_box", "small_idx", "small_rgb", "small_clear", "art_map"):
    assert infof[k] == info[k], "the filler build differs from the new-cards build in %s" % k
pf = bps_any.encode(main, ncf)
assert bps_any.apply(main, pf) == ncf, "filler patch check failed"
open(os.path.join(NCD, "DM3_NCF.bps"), "wb").write(pf)
endf = len(ncf)
while ncf[endf - 1] == 0xFF: endf -= 1
freef = ((endf + 0x100) & ~0xFF, len(ncf))
data["fill"] = dict(bps=base64.b64encode(gzip.compress(pf, 9, mtime=0)).decode(), crc=crc(ncf), free=list(freef))
print("filler patch %d bytes; ROM %s; free for pictures %X-%X (%.1f MB)" % (len(pf), crc(ncf), freef[0], freef[1], (freef[1] - freef[0]) / 2 ** 20))
json.dump(data, open(os.path.join(NCD, "nc_page_data.json"), "w"))

tmp = os.path.join(NCD, "release_page.html")
subprocess.run([sys.executable, "-I", os.path.join(T, "make_patcher_html.py"), "DM3_EN", os.path.join(B, "oldcards_addon.json"), tmp], check=True)
subprocess.run([sys.executable, "-I", os.path.join(D, "nc_page.py"), tmp, os.path.join(NCD, "nc_page_data.json"),
                os.path.join(SHARE, "Duel Masters 3 English Patcher (New Cards).html")], check=True)
os.remove(tmp)
rd = open(os.path.join(D, "share_readme.txt"), encoding="utf-8").read()
rd = rd.replace("__FULL__", crc(full)).replace("__NC__", crc(nc)).replace("__NCF__", crc(ncf)).replace("__EXAMPLE__", data["cards"][0][1])
open(os.path.join(SHARE, "README (New Cards).txt"), "w", encoding="utf-8", newline="\r\n").write(rd)
print("written", SHARE)
