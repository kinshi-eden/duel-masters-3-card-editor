"""build.py SCRIPTDIR NAME
Original ROM + translated script -> build/NAME_base.gba (translation only) + build/NAME.bps, build/NAME_main.gba (with
old cards, old booster packs, ultimate decks) + build/NAME_extras.bps, and build/NAME.gba (with Duel Masters 2 art).
Steps 2-4 run twice, see build_rom().
 1. build_font.py ...  (English fonts -> build/en_font.bin, en_widths.bin, ...)
 2. insert.py          (text into free space 0x7BC000-0x7FFFFF, then 0x800000-0xAFFFFF of the 16 MB ROM)
 3. armips vwf.asm     (VWF code + fonts at 0x7B6000; includes the decklib / password / oldcards_p2 patches)
 4. graphics steps     (panel_gfx.py ... arena_gfx.py; cardlist_gfx.py writes the list rows of all 695 cards to
                        0xB00000, cardfile_gfx.py the 10-page card file tables to 0xB16000)
 5. NAME.bps / NAME_main.gba: the shareable result (no Duel Masters 2 data), + Rev 0 patches
 6. oldart_gfx.py      (optional, needs the Duel Masters 2 ROM: old card pictures and list thumbnails from 0xC00000
                        -> NAME.gba, add-on data for the patcher page), oldpacks_art.py (the old booster packs'
                        pictures from the same ROM) and make_patcher_html.py
NAME = DM3_EN is the release build (add-on data build/oldcards_addon.json, page in build/share). Any other NAME is a
test build: its add-on data and patcher page get their own names (build/NAME_oldcards_addon.json,
build/<name>_share/) and nothing of the release is touched.
Inputs: tools/ (incl. tools/banner_masks.json, the rendered banner letters, see textgfx.py banner_mask), SCRIPTDIR,
script_jp/ and translation/cards/ (card names), "Duel Masters 3.gba" (Japanese Rev 1) in the project folder;
optional there: a Rev 0 ROM (any name) and "Duel Masters 2 - Kirifuda Shoubu Ver. (Japan).gba". build/ may be
empty (checked Dec 5: a copy of just these inputs gives byte-identical results).
The patcher page needs both optional ROMs (the Rev 0 -> Rev 1 converter and the old-card add-on data). If one is
missing the page is not built, and a page left by an earlier build of the same NAME is deleted, because it would
carry that build's patch."""
import sys, os, subprocess, re, shutil
T = os.path.dirname(os.path.abspath(__file__)); B = os.path.dirname(T); OUT = os.path.join(B, "build")
sys.path.insert(0, T)
import insert
ROM = os.path.join(B, "Duel Masters 3.gba")
sdir, name = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
import zlib
# A build name must not collide with another build's files: NAME.gba, NAME_main.gba, NAME_base.gba, NAME.bps,
# NAME_extras.bps, NAME_rev0.bps and NAME.text.gba are written, and Windows file names ignore case. So "DM3_EN_main",
# "DM3_EN_base", "DM3_EN_extras" or "dm3_en" as a test name would write into the release's files (and the art step
# would put Duel Masters 2 pictures into an art-free ROM). The suffix list is SUFFIXES, used for the check and for
# the clean-up below, so a new output suffix is reserved by adding it there.
# The fixed file names in build/ (FIXED: the Rev 0 -> Rev 1 converter rev0_to_rev1.bps, shared by all builds) are
# reserved as build names too.
SUFFIXES = ["", "_main", "_base", "_extras", "_rev0"]
FIXED = ["rev0_to_rev1"]
if not re.fullmatch(r"[A-Za-z0-9]+(?:_[A-Za-z0-9]+)*", name) or re.search(r"(?i)(%s)$" % "|".join(s for s in SUFFIXES if s), name)         or (name != "DM3_EN" and name.lower() == "dm3_en") or name.lower() in FIXED:
    raise SystemExit("build name %r is not allowed: letters, digits and _ only, not ending in %s, not %s, and the "
                     "release name only as DM3_EN" % (name, " / ".join(s for s in SUFFIXES if s), " / ".join(FIXED)))
if not os.path.exists(ROM) or os.path.getsize(ROM) != 8388608 or zlib.crc32(open(ROM, "rb").read()) & 0xffffffff != 0xD2B9CFB6:
    raise SystemExit("%s must be the Japanese Rev 1 ROM (8,388,608 bytes, CRC32 D2B9CFB6): the patches and the "
                     "patcher page are made for that file" % ROM)
# Outputs of an earlier build of this name are removed first, so a build that stops half-way never leaves a new
# patch next to an old patcher page (or the other way round).
_release = name == "DM3_EN"
_stale = [name + s + e for s in SUFFIXES for e in (".gba", ".bps")] + [name + ".text.gba", name + ".art.gba",
          "oldcards_addon.json" if _release else name + "_oldcards_addon.json"]
_stale = [os.path.join(OUT, f) for f in _stale] + [os.path.join(OUT, "share" if _release else name.lower().replace("dm3_", "") + "_share", "Duel Masters 3 English Patcher.html")]
for f in _stale:
    if os.path.exists(f): os.remove(f)
subprocess.run([sys.executable, "-I", os.path.join(T, "build_font.py"), ROM, OUT], check=True, stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, "-I", os.path.join(T, "build_font8.py"), ROM, OUT], check=True, stdout=subprocess.DEVNULL)
subprocess.run([sys.executable, "-I", os.path.join(T, "build_font_vwf8.py"), OUT], check=True, stdout=subprocess.DEVNULL)
final = os.path.join(OUT, name + ".gba"); base_rom = os.path.join(OUT, name + "_base.gba"); main_rom = os.path.join(OUT, name + "_main.gba")
STEPS = ["menu_gfx.py", "sprite_gfx.py", "map_gfx.py", "date_gfx.py", "nameentry_gfx.py", "chapter_gfx.py", "race_gfx.py",
         "cardface_gfx.py", "cardlist_gfx.py", "status_gfx.py", "rules_gfx.py", "imgtext.py", "arena_gfx.py",
         "cardfile_gfx.py",                    # after imgtext.py (same sheet)
         "oldpacks_gfx.py"]                    # after imgtext.py (its pack names)
EXTRAS = {"cardfile_gfx.py", "oldpacks_gfx.py"}       # not in the translation-only ROM (cardlist_gfx.py: replaced, see below)
def build_rom(target, base):
    """Japanese ROM + script -> target. base = True: the translation-only ROM (vwf.asm BASE = 1, DM3_BASE=1 for the
    steps): no old cards (list rows, card file pages, OLDCARDS password, placeholders), no old booster packs, no
    ultimate decks. base = False: with all of them (still without anything of Duel Masters 2)."""
    env = dict(os.environ, DM3_BASE="1" if base else "0")
    text_rom = os.path.join(OUT, name + ".text.gba")
    subprocess.run([sys.executable, "-I", os.path.join(T, "insert.py"), ROM, sdir, text_rom], check=True, env=env)
    subprocess.run([sys.executable, "-I", os.path.join(T, "gen_ultdecks.py")], check=True)     # -> ultdeck_data.asm (included by vwf.asm)
    r = subprocess.run([os.path.join(T, "armips", "armips.exe"), "vwf.asm", "-strequ", "IN", text_rom, "-strequ", "OUT", target,
                        "-equ", "BASE", "1" if base else "0"], cwd=T, capture_output=True, text=True)
    print(r.stdout, r.stderr)
    if r.returncode: raise SystemExit("armips failed")
    os.remove(text_rom)
    if os.environ.get("PANEL", "1") != "0":
        subprocess.run([sys.executable, "-I", os.path.join(T, "panel_gfx.py"), target] + os.environ.get("PANEL_ARGS", "").split(), check=True, env=env)
    for st in STEPS:
        if base and st == "cardlist_gfx.py": st = "cardlist_base_gfx.py"      # the 395 original rows, rewritten in place
        if base and st in EXTRAS: continue
        subprocess.run([sys.executable, "-I", os.path.join(T, st), target], check=True, env=env)
    if not base:
        subprocess.run([sys.executable, "-I", os.path.join(T, "oldart_gfx.py"), target, "--frames"], check=True)   # no DM2 data: empty thumbnails with the right frame and cost
print("=== translation-only ROM"); build_rom(base_rom, True)
print("=== ROM with old cards, old booster packs and ultimate decks"); build_rom(main_rom, False)
# The shareable patches are made here, before anything of Duel Masters 2 is added (that needs the player's own ROM
# and is done by the patcher page, make_patcher_html.py, or by oldart_gfx.py / oldpacks_art.py below for a local
# full build): NAME.bps turns the Japanese ROM into the translation-only ROM, NAME_extras.bps turns that into the
# ROM with the old cards, old booster packs and ultimate decks. The page applies the second one only together with
# a Duel Masters 2 ROM.
src = open(ROM, "rb").read(); bas = open(base_rom, "rb").read(); dst = open(main_rom, "rb").read()
open(os.path.join(OUT, name + ".bps"), "wb").write(insert.bps(src, bas))
import bps_any
px = bps_any.encode(bas, dst)
assert bps_any.apply(bas, px) == dst, "extras patch check failed"
open(os.path.join(OUT, name + "_extras.bps"), "wb").write(px)
print("patches: %s.bps %d bytes, %s_extras.bps %d bytes" % (name, os.path.getsize(os.path.join(OUT, name + ".bps")), name, len(px)))
dst = bas                                            # the Rev 0 patch below gives the translation-only ROM as well
# optional second patch for the first release (Rev 0, CRC32 D65E3E03) if a copy of it is in the project folder: it
# turns Rev 0 into the same English ROM (Rev 1 moved code, so bps_any copies the shifted data from the source)
import glob, zlib, bps_any
rev0_patch = os.path.join(OUT, name + "_rev0.bps")
if os.path.exists(rev0_patch): os.remove(rev0_patch)       # never keep the Rev 0 patch of an earlier build
for g in glob.glob(os.path.join(B, "*.gba")):
    if os.path.getsize(g) == 8388608 and zlib.crc32(open(g, "rb").read()) & 0xffffffff == 0xD65E3E03:
        r0 = open(g, "rb").read(); p0 = bps_any.encode(r0, dst)
        assert bps_any.apply(r0, p0) == dst, "Rev 0 patch check failed"
        open(rev0_patch, "wb").write(p0)
        pc = bps_any.encode(r0, src)             # Rev 0 -> Rev 1, for the patcher page (applied before the main patch)
        assert bps_any.apply(r0, pc) == src, "Rev 0 -> Rev 1 patch check failed"
        open(os.path.join(OUT, "rev0_to_rev1.bps"), "wb").write(pc)
        print("Rev 0 patch:", name + "_rev0.bps", len(p0), "bytes"); break
# Files shared with the release build keep their names only for NAME = DM3_EN; any other build name (test builds
# such as DM3_P2) writes its own add-on data and patcher page, so a test build never touches the release files.
release = name == "DM3_EN"
addon = os.path.join(OUT, "oldcards_addon.json" if release else name + "_oldcards_addon.json")
share = os.path.join(OUT, "share" if release else name.lower().replace("dm3_", "") + "_share")
if os.path.exists(addon): os.remove(addon)
# NAME.gba, the ROM to play: with a Duel Masters 2 ROM in the project folder the main ROM + that ROM's pictures;
# without one the translation-only ROM, as the patcher page gives it (the extras come only with the DM2 ROM).
# The DM2 ROM is checked before anything is chosen, and the art steps work on NAME.art.gba, which becomes NAME.gba
# only after both succeeded: a wrong DM2 file or a failing art step leaves no NAME.gba (removed above) instead of a
# ROM with the extras but without the pictures.
DM2 = os.path.join(B, "Duel Masters 2 - Kirifuda Shoubu Ver. (Japan).gba")
if os.path.exists(DM2):
    d2 = open(DM2, "rb").read()
    if len(d2) != 8388608 or zlib.crc32(d2) & 0xffffffff != 0x4D6A5E1D:
        raise SystemExit("%s is not the supported dump (8,388,608 bytes, CRC32 4D6A5E1D): no %s was made"
                         % (os.path.basename(DM2), os.path.basename(final)))
    del d2
art = os.path.join(OUT, name + ".art.gba")
shutil.copyfile(main_rom if os.path.exists(DM2) else base_rom, art)
if not os.path.exists(DM2): print("no Duel Masters 2 ROM: %s is the translation-only ROM" % os.path.basename(final))
need = ["--need-dm2"] if os.path.exists(DM2) else []      # chosen above: both steps must then do their part
subprocess.run([sys.executable, "-I", os.path.join(T, "oldart_gfx.py"), art, "--addon", addon] + need, check=True)
# the old packs' pictures from the Duel Masters 2 ROM (optional as well; adds its addresses to the add-on data)
subprocess.run([sys.executable, "-I", os.path.join(T, "oldpacks_art.py"), art, "--addon", addon] + need, check=True)
if need:                                                  # the add-on data must describe exactly this ROM
    import json
    a = json.load(open(addon)); fc = "%08X" % (zlib.crc32(open(art, "rb").read()) & 0xffffffff)
    if "packs" not in a or a.get("full_crc") != fc:
        raise SystemExit("add-on data incomplete (packs %s, full_crc %s, ROM %s): no %s was made"
                         % ("packs" in a, a.get("full_crc"), fc, os.path.basename(final)))
os.replace(art, final)
page = os.path.join(share, "Duel Masters 3 English Patcher.html")
missing = [what for what, f in (("no Duel Masters 2 ROM in the project folder", addon),
                                ("no Rev 0 ROM in the project folder", rev0_patch)) if not os.path.exists(f)]
if not missing:
    subprocess.run([sys.executable, "-I", os.path.join(T, "make_patcher_html.py"), name, addon, page], check=True)
else:
    stale = os.path.exists(page)
    if stale: os.remove(page)
    print("WARNING: patcher page NOT built (%s)%s" % ("; ".join(missing),
          ": the page of an earlier build was deleted, it held that build's patch (%s)" % page if stale else ""))
print("built", final, "(with the extras and the DM2 art if the DM2 ROM is present, else translation only),", name + "_main.gba,", name + "_base.gba,", name + ".bps and", name + "_extras.bps (no DM2 data)")
