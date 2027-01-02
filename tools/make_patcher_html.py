"""make_patcher_html.py [NAME [ADDON.json [OUT.html [NEWCARDS.json|- [LANGS.json]]]]]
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
last run (r3, cleared when a box changes afterwards).
With LANGS.json (tools/make_lang_data.py) the page holds several languages and a language picker. NAME is then the
English build; every other language brings its texts (tools/lang/patcher_text_CODE.json), the checksums of its three
ROMs, its own extras patch and a small patch that turns the English translation-only ROM into its own (lang_bps,
applied after the main patch). The page parts of each language are written into <template> elements; a short script
picks the language (the address "#lang=CODE", then the choice kept in the browser, then the browser's languages, then
English), puts that language's part into the page and gives the page script that language's data and texts. A
language without texts for the new cards gets the page part without that step."""
import sys, os, re, json, gzip, base64
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); BUILD = os.path.join(B, "build")
NAME = sys.argv[1] if len(sys.argv) > 1 else "DM3_EN"          # build name: build/NAME.bps is the main patch
ADDON = sys.argv[2] if len(sys.argv) > 2 else os.path.join(BUILD, "oldcards_addon.json")
out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(BUILD, "share", "Duel Masters 3 English Patcher.html")
NC = json.load(open(sys.argv[4])) if len(sys.argv) > 4 and sys.argv[4] != "-" else None
LANGS = json.load(open(sys.argv[5], encoding="utf-8")) if len(sys.argv) > 5 else None
if NAME != "DM3_EN" and os.path.normcase(os.path.abspath(os.path.dirname(out))) == os.path.normcase(os.path.join(BUILD, "share")):
    raise SystemExit("patcher page: only the DM3_EN build may write into build/share")
a = json.load(open(ADDON))
def emb(f): return base64.b64encode(gzip.compress(open(os.path.join(BUILD, f), "rb").read(), 9, mtime=0)).decode()
main = open(os.path.join(BUILD, NAME + ".bps"), "rb").read()
# NAME.bps: Japanese Rev 1 -> the translation-only ROM (base_crc). NAME_extras.bps: that ROM -> the ROM with old
# cards, old booster packs and ultimate decks (main_crc), which the page applies together with a Duel Masters 2 ROM
# (the pictures from that ROM then give full_crc) or with the new cards.
extras = open(os.path.join(BUILD, NAME + "_extras.bps"), "rb").read()
assert "%08X" % int.from_bytes(extras[-8:-4], "little") == a["main_crc"], "%s_extras.bps and %s are from different builds" % (NAME, ADDON)
assert main[-8:-4] == extras[-12:-8], "%s.bps and %s_extras.bps are from different builds" % (NAME, NAME)
if NC:                                 # the patch of the added cards must fit this ROM
    fill = gzip.decompress(base64.b64decode(NC["bps"]))
    if NC["src_crc"] != a["main_crc"] or "%08X" % int.from_bytes(fill[-12:-8], "little") != a["main_crc"]:
        raise SystemExit("patcher page: %s was made for another build (run newcards/make_share.py again)" % sys.argv[4])
# (of the add-on data only the checksums: the page no longer takes pictures from a Duel Masters 2 ROM. full_crc and
# dm2_crc are kept to name those files when a player picks one.)
a = {k: a[k] for k in ("main_crc", "full_crc", "dm2_crc")}
D = dict(a, rev1_crc="D2B9CFB6", rev0_crc="D65E3E03", base_crc="%08X" % int.from_bytes(main[-8:-4], "little"),
         main_bps=emb(NAME + ".bps"), extras_bps=emb(NAME + "_extras.bps"), rev0_bps=emb("rev0_to_rev1.bps"))


SRC = open(os.path.join(T, "patcher_page.html"), encoding="utf-8").read()
def cut(page, a, b, keep):             # the marked parts: without their marks, or gone
    page, n = re.subn(re.escape(a) + r"\n(.*?)" + re.escape(b) + r"\n", r"\1" if keep else "", page, flags=re.S)
    assert n, "patcher_page.html has no part " + a
    return page
dump = lambda d: json.dumps(d, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
STEP_WORDS = ("Step", "step", "Schritt", "étape", "paso", "Paso", "passo", "Passo")
def bars(cols, across):               # a flag of three stripes, side by side or stacked
    return "".join('<rect x="%d" width="12" height="24" fill="%s"/>' % (12 * i, c) if across else '<rect y="%d" width="36" height="8" fill="%s"/>' % (8 * i, c) for i, c in enumerate(cols))
FLAGS = {   # (drawn here: Windows shows no flag emoji)
    "en": '<rect width="36" height="24" fill="#012169"/><path d="M0 0l36 24M36 0L0 24" stroke="#fff" stroke-width="4.8"/><path d="M0 0l36 24M36 0L0 24" stroke="#C8102E" stroke-width="1.6"/>'
          '<path d="M18 0v24M0 12h36" stroke="#fff" stroke-width="8"/><path d="M18 0v24M0 12h36" stroke="#C8102E" stroke-width="4.8"/>',
    "it": bars(("#009246", "#fff", "#CE2B37"), True), "fr": bars(("#0055A4", "#fff", "#EF4135"), True),
    "de": bars(("#000", "#DD0000", "#FFCE00"), False),
    "es": '<rect width="36" height="24" fill="#AA151B"/><rect y="6" width="36" height="12" fill="#F1BF00"/>',
}
def render(text, nc, name):
    """the page in one language: (head and page part, script, end, texts of the script). nc: with the new cards"""
    if nc and "html_nc" not in text: raise SystemExit("patcher page: %s has no texts for the new cards" % name)
    html, js = dict(text["html"]), dict(text["js"])
    if nc:
        net = NC.get("net") or dict(cards=[], credit="", via="")     # (pictures the page can load from the internet, make_net_pics.py)
        html.update(text["html_nc"], example=NC["cards"][0][1], net_n=str(sum(c[0] >= 697 for c in net["cards"])), net_old=str(sum(c[0] < 697 for c in net["cards"])), net_credit=net["credit"], net_via=net["via"]); js.update(text["js_nc"])
    if LANGS:
        # the language step is step 1 of this page: the steps named in the texts are one later
        up = lambda v: re.sub(r"\b(%s)(&nbsp;| )(\d)\b" % "|".join(STEP_WORDS), lambda m: m[1] + m[2] + str(int(m[3]) + 1), v)
        html, js = {k: up(v) for k, v in html.items()}, {k: up(v) for k, v in js.items()}
        html["lang_options"] = "".join('<button type="button" class="flag" data-lang="%s" lang="%s"><svg viewBox="0 0 36 24" aria-hidden="true">%s</svg><span>%s</span></button>'
                                       % (l["code"], l["code"], FLAGS[l["code"]], l["name"]) for l in LANGS["langs"])
    page = cut(cut(cut(SRC, "<!--nc-->", "<!--/nc-->", nc), "<!--plain-->", "<!--/plain-->", not nc), "<!--langs-->", "<!--/langs-->", LANGS)
    page = cut(cut(page, "/*nc*/", "/*/nc*/", NC), "/*langs*/", "/*/langs*/", LANGS)      # (one script for all languages)
    i = page.index("<script>\nconst A"); j = page.index("</script>", i); body, script, end = page[page.index("<html"):i], page[i:j], page[j:]
    used = set()
    for _ in range(2):                 # (twice: a text may hold a name itself)
        used |= set(re.findall(r"{{(\w+)}}", body + end)); body, end = (re.sub(r"{{(\w+)}}", lambda m: html[m[1]], x) for x in (body, end))
    idle = set(html) - used - {"no_nc", "no_nc_title", "example", "net_n", "net_old", "net_credit", "net_via", "lang_label", "lang_options", "optional"}
    assert not idle, "%s: texts the page does not use: %s" % (name, sorted(idle))
    want = set(re.findall(r"\bT\.(\w+)", script)) | {k + v for k in ("label_", "ok_") for v in ("rev1", "rev0", "patched") + (("ncf", "of") if NC else ())}
    gone = sorted(k for k in want if k not in js and (nc or "nc" not in k))      # (the names of all texts for the new cards have "nc" in them)
    assert not gone and not set(js) - want, "%s: missing %s, not used %s" % (name, gone, sorted(set(js) - want))
    return body, script, end, js, html

def load(f): return json.load(open(f if os.path.isabs(f) else os.path.join(T, f), encoding="utf-8"))
if not LANGS:
    body, script, end, js, _ = render(load("patcher_text.json"), NC, "patcher_text.json")
    script = script.replace("__DATA__", dump(D), 1).replace("__NEWCARDS__", dump(NC), 1).replace("__TEXT__", dump(js), 1)
else:
    # one page, several languages
    # the new cards of another language: the English data, with the values that differ (LANGS.json "nc": checksums,
    # free space) and "pre" = the English patch, which the page applies before that language's small patch
    NC_JS = """((b, l) => !l ? null : l === true ? b :
  Object.assign({}, b, l, { pre: b.bps }))(%s, LANGS[LANG].nc)"""
    assert LANGS["langs"][0]["code"] == "en" and LANGS["en_base_crc"] == D["base_crc"], "LANGS.json was made for another English build (run make_lang_data.py again)"
    table, parts, first = {}, [], None
    for l in LANGS["langs"]:
        text = load(l.get("text") or "patcher_text.json"); nc = bool(NC and (l["code"] == "en" or l.get("nc")))
        body, script, end, js, html = render(text, nc, l["code"])
        k = body.index("<body>\n") + 7; top, part = body[:k], body[k:]
        nojs = re.search(r"<noscript><div.*?</div></noscript>\n", part, re.S); assert nojs, "no <noscript> part"
        part = part.replace(nojs[0], "")
        if first is None: first = (top, nojs[0], script, end)
        assert script == first[2], "the script must be the same for all languages"
        data = {k: l[k] for k in ("base_crc", "main_crc", "full_crc", "lang_bps", "extras_bps") if k in l}
        table[l["code"]] = dict(title=html["title"], too_old=html["too_old"], nc=(l.get("nc") or True) if nc else False, data=data, js=js)
        parts.append('<template id="body-%s">\n%s</template>\n' % (l["code"], part))
    top, nojs, script, end = first
    # (old syntax on purpose, as the last script of the page: a browser that cannot read the page script still shows the page)
    boot = """<script>
var LANGS = %s, LANG_KEY = "duel-masters-patcher-lang";
var LANG = (function () {
  var want = [(location.hash.match(/lang=(\\w+)/) || [])[1]], i;
  try { want.push(localStorage.getItem(LANG_KEY)); } catch (e) {}
  var nav = navigator.languages || [navigator.language || ""];
  for (i = 0; i < nav.length; i++) want.push(String(nav[i]).slice(0, 2).toLowerCase());
  for (i = 0; i < want.length; i++) if (want[i] && LANGS.hasOwnProperty(want[i])) return want[i];
  return "en";
})();
document.documentElement.lang = LANG; document.title = LANGS[LANG].title;
(function () { var t = document.getElementById("body-" + LANG); document.body.appendChild(t.content ? t.content : t); })();
</script>
""" % dump(table)
    body = top + nojs + "".join(parts) + boot
    script = (script.replace("__DATA__", "Object.assign(%s, LANGS[LANG].data)" % dump(D), 1)
              .replace("__NEWCARDS__", NC_JS % dump(NC) if NC else "null", 1).replace("__TEXT__", "LANGS[LANG].js", 1))
    end, n = re.subn(r'innerHTML = "[^"\n]*";', "innerHTML = LANGS[LANG].too_old;", end); assert n == 1
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
open(out, "w", encoding="utf-8", newline="\n").write("<!doctype html>\n" + body + script + end)
print("patcher page%s%s: %s (%d bytes)" % (" with the new cards" if NC else "", " in %d languages" % len(LANGS["langs"]) if LANGS else "", out, os.path.getsize(out)))
