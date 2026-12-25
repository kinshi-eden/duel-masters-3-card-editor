"""make_patcher_html.py [NAME [ADDON.json [OUT.html [NEWCARDS.json]]]]
Builds the offline all-in-one patcher page ("Duel Masters 3 English Patcher.html") from tools/patcher_page.html (page
and script) and tools/patcher_text.json (every text; the Italian build has its own file).
The player picks their Japanese Duel Masters 3 ROM (either release) and, optionally, their Duel Masters 2 ROM; the
page finds out which release it is by CRC32, applies the patches and saves one finished English ROM:
  Rev 1 (D2B9CFB6): main patch (build/DM3_EN.bps)
  Rev 0 (D65E3E03): Rev 0 -> Rev 1 converter (build/rev0_to_rev1.bps), then the main patch
  the English ROM of this build (base_crc): no main patch; Duel Masters 2 or the new cards can be added. With the old
    cards in it (full_crc) only the new cards can be added
  + Duel Masters 2: the old card pictures, as oldart_gfx.py does it (big pictures with the English-name edits from
    build/oldcards_addon.json, recompressed by a byte-exact port of panel_gfx.compress; DM2's palettes; DM2's small
    duel pictures; the list thumbnails composed from frame templates of DM3 and the small pictures), checked
    against the full build's CRC32. tools/test_patcher_page.js runs the page script on real files (Node).
  + the new cards, if the player ticks them: only in a page made with NEWCARDS.json, the data that
    newcards/make_share.py (duel-masters-3-card-editor) writes. That is the published English page. Without it the
    page has no such step and says where to find the new cards (the Italian page, and the page build.py makes).
Patches are embedded gzip + base64 and decoded with the browser's DecompressionStream. Besides the patches the page
holds the old-card add-on data of oldart_gfx.py: the name edits (computed bytes that differ from DM2's picture, with
their offsets), the thumbnail frame templates (derived from Duel Masters 3's own thumbnails, art pixels blank) and
position maps. No data of a Duel Masters 2 picture is embedded.
Page logic (tested by tools/test_patcher_page.js): a box holds a usable ROM only after its file was read and
identified; a read that is overtaken by a later pick in the same box is dropped (per-box pick number). A ROM picked in
the wrong step goes to the right one. The button is enabled by ready() alone, from the files that are in the boxes
now, and is off while a file is being read or a ROM is being made. A run works on the files that were in the boxes
when the button was pressed. The last step shows two lines: what the button would make (s3) and the result of the
last run (r3, cleared when a box changes afterwards)."""
import sys, os, re, json, gzip, base64
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); BUILD = os.path.join(B, "build")
NAME = sys.argv[1] if len(sys.argv) > 1 else "DM3_EN"          # build name: build/NAME.bps is the main patch
ADDON = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BUILD, "oldcards_addon.json")
out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(BUILD, "share", "Duel Masters 3 English Patcher.html")
NC = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else None
if NAME != "DM3_EN" and os.path.normcase(os.path.abspath(os.path.dirname(out))) == os.path.normcase(os.path.join(BUILD, "share")):
    raise SystemExit("patcher page: only the DM3_EN build may write into build/share")
a = json.load(open(ADDON))
if "packs" not in a: raise SystemExit("patcher page: %s has no pack data (oldpacks_art.py --addon did not run)" % ADDON)
def emb(f): return base64.b64encode(gzip.compress(open(os.path.join(BUILD, f), "rb").read(), 9, mtime=0)).decode()
main = open(os.path.join(BUILD, NAME + ".bps"), "rb").read()
# NAME.bps: Japanese Rev 1 -> the translation-only ROM (base_crc). NAME_extras.bps: that ROM -> the ROM with old
# cards, old booster packs and ultimate decks (main_crc), which the page applies together with a Duel Masters 2 ROM
# (the pictures from that ROM then give full_crc) or with the new cards.
extras = open(os.path.join(BUILD, NAME + "_extras.bps"), "rb").read()
assert "%08X" % int.from_bytes(extras[-8:-4], "little") == a["main_crc"], "%s_extras.bps and %s are from different builds" % (NAME, ADDON)
assert main[-8:-4] == extras[-12:-8], "%s.bps and %s_extras.bps are from different builds" % (NAME, NAME)
if NC:                                 # the patches of the new cards must fit these ROMs
    fill = gzip.decompress(base64.b64decode(NC["fill"]["bps"]))
    if NC["src_crc"] != a["full_crc"] or "%08X" % int.from_bytes(fill[-12:-8], "little") != a["main_crc"]:
        raise SystemExit("patcher page: %s was made for another build (run newcards/make_share.py again)" % sys.argv[4])
D = dict(a, rev1_crc="D2B9CFB6", rev0_crc="D65E3E03", base_crc="%08X" % int.from_bytes(main[-8:-4], "little"),
         main_bps=emb(NAME + ".bps"), extras_bps=emb(NAME + "_extras.bps"), rev0_bps=emb("rev0_to_rev1.bps"))


page = open(os.path.join(T, "patcher_page.html"), encoding="utf-8").read()
text = json.load(open(os.path.join(T, "patcher_text.json"), encoding="utf-8"))
if NC and "html_nc" not in text: raise SystemExit("patcher page: patcher_text.json has no texts for the new cards")
html, js = dict(text["html"]), dict(text["js"])
if NC: html.update(text["html_nc"], example=NC["cards"][0][1]); js.update(text["js_nc"])
def part(a, b, keep):                  # the marked parts: without their marks, or gone
    global page
    page, n = re.subn(re.escape(a) + r"\n(.*?)" + re.escape(b) + r"\n", r"\1" if keep else "", page, flags=re.S)
    assert n, "patcher_page.html has no part " + a
part("<!--nc-->", "<!--/nc-->", NC); part("/*nc*/", "/*/nc*/", NC); part("<!--plain-->", "<!--/plain-->", not NC)
i = page.index("<script>\nconst A"); j = page.index("</script>", i); body, script, end = page[page.index("<html"):i], page[i:j], page[j:]
used = set()
for _ in range(2):                     # (twice: a text may hold a name itself)
    used |= set(re.findall(r"{{(\w+)}}", body + end)); body, end = (re.sub(r"{{(\w+)}}", lambda m: html[m[1]], x) for x in (body, end))
idle = set(html) - used - {"no_nc", "no_nc_title", "example"}
assert not idle, "patcher_text.json: texts the page does not use: %s" % sorted(idle)
want = set(re.findall(r"\bT\.(\w+)", script)) | {k + v for k in ("label_", "ok_") for v in ("rev1", "rev0", "patched", "full") + (("nc", "ncf") if NC else ())}
gone = sorted(k for k in want if k not in js and (NC or "nc" not in k))      # (the names of all texts for the new cards have "nc" in them)
assert not gone and not set(js) - want, "patcher_text.json: missing %s, not used %s" % (gone, sorted(set(js) - want))
dump = lambda d: json.dumps(d, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
script = script.replace("__DATA__", dump(D), 1).replace("__NEWCARDS__", dump(NC), 1).replace("__TEXT__", dump(js), 1)
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
open(out, "w", encoding="utf-8", newline="\n").write("<!doctype html>\n" + body + script + end)
print("patcher page%s: %s (%d bytes)" % (" with the new cards" if NC else "", out, os.path.getsize(out)))
