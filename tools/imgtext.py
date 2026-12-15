"""imgtext.py ROM [OUT.gba] [--preview NAME]
English text in the remaining Japanese image blocks (title menu, duel banners, deck builder, arena, shop,
rules, link screens, ...), drawn with textgfx.py. Each entry: LZ block address, sheet width in tiles, and
the edits (rectangle in sheet pixels, English text, drawing options)."""
import sys, os
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
from textgfx import Sheet, draw, draw_depth, draw_metal, draw_rings, erase_along, store, preview, FrameView, best_frame, label, Strip, JoinView, MapView, draw_banner, draw_chrome, inpaint, TileGrid

# (function, rect, text, options); M and C edit the most complete frame of a duel effect animation (screen
# coordinates, see textgfx.FrameView): M = metal style text, C = clear a rectangle
D, P, M, C, E, R, L, S, J, BN, CH, I = "depth", "plain", "metal", "clear", "erase", "rings", "label", "strip", "join", "banner", "chrome", "inpaint"
TG = "tiles"       # label on a textgfx.TileGrid: rect = (rows of tile numbers, rectangle inside that grid)
BRK = dict(out=[12, 1, 1], inn=[3], fill=[4, 5, 6, 7, 8, 9, 10, 10], span=(91, 240),
           spacing=4, ring_core=False, tol=0.08, align="left")
# J: label over several sheet rectangles joined side by side (rect = list of rects)
# L: white label on stripes/gradient (textgfx.label); S: label on a run of consecutive tiles, rect = (start
# tile, count, 0, 0)

# deck edit / trade tilesets (0x670298 deck tune, 0x66C3FC card center / trade): common labels
DECKEDIT = [   # PR (pack value, x 104-128) is drawn in main(): 5-row letters like ALL / EX / GBA
            # sort value box (BG, 3 tiles = 24 px): COST tiles 0x34-0x36, POWER 0x38-0x3A, NUMBER 0x3B-0x3D,
            # TYPE 0x3E-0x40; inside rows 8-13 (border at 14): 3x5 letters
            (L, (160, 8, 240, 16), "", {}),
            (L, (160, 8, 184, 13), "COST", dict(font="micro")), (L, (192, 8, 216, 13), "POWER", dict(font="micro")),
            (L, (216, 8, 240, 13), "NUMBER", dict(font="micro")), (S, (62, 3, 0, 0), "TYPE", dict(font="micro", valign="top")),
            # filter tabs: 3x5 letters inside the tab outline (interior rows 18-23; the tiny font covered the border)
            (L, (15, 18, 30, 24), "CIV", dict(font="micro")), (L, (64, 18, 80, 24), "", {}), (L, (65, 18, 80, 24), "VIEW", dict(font="micro")),
            (L, (167, 18, 182, 24), "PACK", dict(font="micro")), (L, (240, 18, 256, 24), "", {}), (L, (241, 18, 256, 24), "SORT", dict(font="micro")),
            (L, (224, 24, 232, 32), "", {}),
            (L, (185, 53, 215, 62), "DECK", dict(font="thin")), (L, (185, 62, 215, 70), "TUNE", dict(font="thin"))]
COPY = {0x6EEAF4: 0x9E8CC}
ANIM = {0x8EA9C, 0x9E8CC, 0xA01F4, 0xA1460, 0xA2620, 0xA3278}   # edited on their composed animation frame     # identical sheets: written from the edited copy
# frame that stays on screen at the end of the animation: its pieces show less of the sheet than the fullest frame
REST = {0x8EA9C: 31}   # DUEL START
# DUEL START in the lettering of the game's own "You Win" / "You Lose" banner (0x90A94): heavy rounded italic,
# mixed case; both words the same size
DS_FONT = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", "seguibl.ttf")
XS_DS = (1.0, 0.9, 0.8, 0.72)
MB = dict(layers=2, shear=0.2, bold=True)
TS = dict(inkset=(15, 4, 5, 6, 7, 8, 9), font="thin")
BT = dict(inkset=(15, 12, 13, 14), fonts=("bold", "thin"), align="left")
def DT(verb, who):     # title: verb cells 9-13, owner cells 14-17, "GRAVE" cells 18-20
    return [(L, (72, 3, 112, 13), verb, TS), (L, (112, 3, 144, 13), who, TS), (L, (144, 3, 168, 13), "GRAVE", TS)]
def DT2(verb):         # deck lists: verb cells 10-14, 山札 cells 16-19
    return [(L, (80, 3, 128, 13), verb, TS), (L, (128, 3, 160, 13), "DECK", TS)]
SL = dict(ink=14, ring=10, inkset=(14, 13, 12), font="bold")
DB = [(L, (23, 122, 64, 134), "BACK", BT)]
DB2 = [(L, (23, 138, 64, 150), "BACK", BT)]
DA = [(L, (23, 121, 96, 134), "PICK CARD", BT)]
# title menu words: one style for all three (white stroke 1, rings 6/7/9 as the original glyphs), size and baseline
TM = dict(layers=3, font="banner", height=7, prof=[0, 9, 7, 6, 1], valign="rect")
COPY_TILES = [[0xC6, 0xC7, 0xC8, 0xC9, None, None], [0x19, 0x1A, 0x1B, 0xCA, 0xCB, 0xCC]]   # "コピー" of the DECK COPY title
BLOCKS = {
    # title screen menu (one option shown at a time; PUSH START is already English)
    # Sprite pieces: FREE DUEL = sheet x 8-120 row 0; NEW GAME = x 152-240 row 16; CONTINUE = x 128-192 row 0
    # + x 216-240 row 16 (shared with NEW GAME: the ら of つづきから / はじめから). Each English word fits in its own
    # pieces (CONTINUE x 128-192, NEW GAME x 152-216, height 7) and the shared piece is left empty.
    0x70BC20: (32, [(D, (0, 0, 134, 16), "FREE DUEL", dict(TM)),
                    (D, (128, 0, 192, 16), "CONTINUE", dict(TM)),
                    (D, (152, 16, 216, 32), "NEW GAME", dict(TM)),
                    (L, (216, 16, 240, 32), "", dict(bg=0))]),
    # duel effect banners (animated sprites; table 0xA3C40 / 0xA3D60): banner letters (bold italic typeface)
    # shaded with the outline and colour gradient of the original glyphs
    # (drawn with draw_chrome: big condensed letters with the original's outline rings, inner bevel, a smooth
    # top-to-bottom colour ramp read off the original rows, and its drop shadow)
    0x8EA9C: (32, [(CH, (40, 40, 160, 80), "Duel", dict(out=[1, 1], inn=[5], fill=[15, 15, 14, 13, 12, 11, 10],
                                                     maxh=26, xscales=XS_DS, tol=0, font=DS_FONT)),
                   (CH, (8, 80, 130, 120), "Start", dict(out=[1, 1], inn=[5], fill=[15, 15, 14, 13, 12, 11, 10],
                                                       maxh=26, xscales=XS_DS, tol=0, font=DS_FONT))]),
    0x9E8CC: (32, [(CH, (40, 20, 216, 67), "S.TRIGGER", dict(out=[6, 3, 1], inn=[4], shadow=7,
                                                               fill=[7, 8, 9, 10, 11, 12, 11, 10, 9, 8, 7])),
                   (CH, (40, 67, 216, 132), "ACTIVATE!", dict(out=[6, 3, 1], inn=[4], shadow=7,
                                                               fill=[7, 8, 9, 10, 11, 12, 11, 10, 9, 8, 7]))]),
    # W・/T・/C・ブレイカー: the letter and dot stay, the katakana (sprite pieces cover x 91-229) -> BREAKER
    0xA01F4: (32, [(CH, (91, 59, 240, 97), "BREAKER", BRK)]),
    0xA1460: (32, [(CH, (91, 59, 240, 97), "BREAKER", BRK)]),
    0xA2620: (32, [(CH, (91, 59, 240, 97), "BREAKER", BRK)]),
    0xA3278: (32, [(CH, (8, 56, 248, 96), "TURBO RUSH", dict(out=[14, 1, 1], inn=[2], fill=[3, 4, 6, 8, 6, 4]))]),
    0x670298: (32, DECKEDIT + [
        # hover buttons = 32x24 tile blocks at x 48 / 80 / 112, y 72 (BG tile 512 + 0x126..), frame column at x0 and x0+31, text rows 78-84 / 86-92
        (L, (49, 77, 79, 85), "DECK", {}), (L, (49, 85, 79, 93), "BALANCE", {}),
        (L, (81, 77, 111, 85), "UNDO", {}), (L, (81, 85, 111, 93), "ALL", {}),
        (L, (115, 77, 141, 85), "END", {}), (L, (115, 85, 141, 93), "TUNE", {}),
        # deck balance title box: tiles 0x133-0x13B (x 152-224), end caps 0x132 / mirrored
        (L, (152, 75, 224, 86), "DECK BALANCE", {}),
        # graph header TOTAL / CREATURE / SPELL: records rewritten in main() (deck balance header)
        ]),
    0x66C3FC: (32, DECKEDIT + [
        (L, (100, 56, 128, 66), "OK", {}),
        (L, (17, 77, 47, 85), "CARD", {}), (L, (17, 85, 47, 93), "CENTER", {}),      # buttons at x 16 / 48
        (L, (49, 77, 79, 85), "UNDO", {}), (L, (49, 85, 79, 93), "ALL", {}),
        (L, (98, 74, 140, 84), "LINK", {}), (L, (102, 92, 140, 102), "TRADE", {}),
        (L, (148, 74, 224, 86), "CARDS TO GIVE", {}), (L, (150, 92, 187, 102), "GET", {})]),
    # deck edit sort menu sprites
    0x11186C: (32, [(L, (88, 2, 121, 9), "OK", {}), (L, (138, 6, 182, 13), "SORTING", {}),
                    # filter tabs: 32x8 sprites (x 192 / 224) over a tab whose inside is window x 5-26
                    (L, (192, 0, 256, 16), "", dict(bg=0)),
                    (L, (197, 0, 219, 8), "CIV", dict(font="tiny")), (L, (197, 8, 219, 16), "SORT", dict(font="tiny")),
                    (L, (229, 0, 251, 8), "PACK", dict(font="tiny")), (L, (229, 8, 251, 16), "VIEW", dict(font="tiny")),
                    # values: 32x8 sprites at x 128 / 160 / 192; the game places them at screen x 88 (DM6-9, PROMO),
                    # 90 (POWER, COST), 87 (NUMBER), 86 (TYPE): each word is centred on screen x 103
                    (L, (128, 16, 224, 32), "", dict(bg=0)),
                    (L, (130, 16, 158, 24), "DM-", dict(font="bold", align="right")), (L, (162, 16, 184, 24), "POWER", {}),
                    (L, (194, 16, 222, 24), "NUMBER", {}),
                    (L, (130, 24, 158, 32), "PROMO", {}), (L, (162, 24, 184, 32), "COST", {}),
                    (L, (194, 24, 224, 32), "TYPE", {})]),
    # deck builder tabs (card pickup) and the caution box
    0x110468: (32, [(L, (8, 2, 87, 9), "CARD PICKUP", {}), 
                    # START hint bar: sprites show sheet x 96-160 + one ending, x 160-192 (キリフダ解除, unset) or
                    # x 192-224 (キリフダセット, set): "START: TRUMP" + OFF / ON
                    (L, (100, 2, 160, 9), "", dict(inkset=(15, 7, 6, 8))),   # clear first: x 157-159 is all glyph
                    (L, (100, 2, 157, 9), "START: TRUMP", dict(font="tiny", align="right", inkset=(15, 7, 6, 8))),
                    (L, (160, 2, 185, 9), "OFF", dict(font="tiny", align="left", inkset=(15, 7, 6, 8))),
                    (L, (192, 2, 217, 9), "ON", dict(font="tiny", align="left", inkset=(15, 7, 6, 8))), (L, (54, 17, 98, 25), "CAUTION!", dict(inkset=(15, 12)))] +
        # The warnings of the CAUTION box. The box is made of sprites, 16 tiles wide; its text lines are (OAM of
        # the box "you would lose your last 40-card deck", Dec 5):
        #   line 1 = tiles 0x54-0x5D (x 160-240, y 16)                              "さいていでも1つは"
        #   line 2 = tiles 0x74-0x7D (x 160-240, y 24) + 0x94-0x97 (x 160-192, y 32) + 0x7E-0x7F (x 240-256, y 24)
        #                                                                           "40まいのデッキが" "ひつよう" "です"
        #   line 3 = tiles 0x98-0x9F (x 192-256, y 32) + 0xB4-0xBB (x 160-224, y 40)   "デッキを40まいにしてください"
        # The box's border covers the first pixels of a line, so each line starts one tile in, like the Japanese
        # ones. x 128-160 of rows 16-48 is NOT text: the 32x32 frame piece of the box (OBJ tile 0x50) lies there.
        # (Until Dec 5 "!" and "DECK 40 CARDS." were drawn from x 136: they showed up as foreign tiles inside the
        # box, and the lines lost their first letters under the border.)
        # The third warning belongs to a smaller box (11 tiles wide) of the DECK MENU: DECK CLEAR on the only
        # 40-card deck (OAM of that box, Dec 5; the sheet is loaded at OBJ tile 0x200 there):
        #   line 1 = tiles 0xBC-0xBF (x 224-256, y 40) + 0xC0-0xC3 (x 0-32, y 48)    "これがさ" "いごの "
        #   line 2 = tiles 0xC4-0xCB (x 32-96, y 48) + 0xAD (x 104-112, y 40)        "40まいデッキ" "です"
        # 64 pixels per line (+ the single tile 0xAD, which lies between frame tiles and is left blank).
        # (Until Dec 5 the two parts were drawn as "THIS IS" + one 112-pixel run "YOUR LAST 40-CARD DECK.": the
        # box showed "THIS IS YOUR LAS' / [ 40-CARD DECK." and the untouched kana of tile 0xAD.)
        [(k, r, t, dict(bg=0, inkset=(15, 12, 13, 14), font="tiny", align="left")) for k, r, t in [
            (L, (160, 16, 256, 24), ""), (L, (168, 16, 240, 24), "YOU NEED AT LEAST"),
            (L, (160, 24, 256, 32), ""), (L, (168, 24, 240, 32), "ONE 40-CARD DECK."),
            (L, (160, 32, 192, 40), ""),
            (L, (192, 32, 200, 40), ""), (J, [(200, 32, 256, 40), (160, 40, 224, 48)], "MAKE YOUR DECK 40 CARDS."),
            (L, (0, 48, 104, 56), ""), (L, (104, 40, 112, 48), ""),
            (J, [(224, 40, 256, 48), (0, 48, 32, 56)], "THIS IS YOUR LAST"),
            (L, (32, 48, 96, 56), "40-CARD DECK.")]]),
    # deck editor "ソート中" arrow (sprite, OBJ tile 0, shown while the deck list is sorted)
    0x112120: (32, [(L, (11, 4, 68, 13), "SORTING", dict(inkset=(15, 3, 4, 5, 6, 7, 8, 14)))]),
    # deck menu hexagon menu labels
    # the label box shows two 32x16 sprite halves (OBJ tiles 0x80 + 0x84 ...): DECK TUNE = x 0-64, MESSAGE =
    # x 64-128, DECK COPY = x 128-192; CLEAR / CASE / NAME show tile 0x80 ("DECK", x 0-32) + x 192-224 /
    # x 224-256 / tile 0xC1 (x 8-40, rows 48-64). Each word stays inside its half.
    0x12BA04: (32, [(L, (0, 36, 256, 44), "", {}),
                    (L, (2, 36, 30, 44), "DECK", dict(font="thin", align="right")),
                    (L, (34, 36, 62, 44), "TUNE", dict(font="thin", align="left")),
                    (L, (66, 36, 126, 44), "MESSAGE", dict(font="thin")),
                    (L, (130, 36, 190, 44), "DECK COPY", dict(font="thin")),
                    (L, (194, 36, 224, 44), "CLEAR", dict(font="thin", align="left")),
                    (L, (226, 36, 254, 44), "CASE", dict(font="thin", align="left")),
                    (L, (8, 52, 60, 61), "", {}), (L, (10, 52, 40, 60), "NAME", dict(font="thin", align="left")),
                    (L, (74, 48, 92, 56), "U/D", dict(bg=0))]),
    0x12D688: (32, [(L, (136, 2, 178, 12), "HELP", {}), (L, (198, 2, 252, 12), "BUILD DECK", {})]),
    # duel menu buttons (dark text 3 on stripes)
    0x11F2B0: (32, [(L, (64 * k + 10, 3, 64 * k + 54, 11), t, dict(ink=3, inkset=(3, 8)))
                    for k, t in enumerate(("BACK", "MY GRAVE", "OPP GRAVE", "SURRENDER"))]),
    # あと N まい (N cards left)
    0x11F9D0: (32, [(L, (200, 0, 216, 12), "", dict(bg=0))]),   # まい block (x 200-216, y 16-32): copied in main()
    # the same あと / まい tiles in the duel sprite sheet (used by the tutorial's cost counter), x 240-256 y 96-128
    0x6D8A84: (32, [(L, (240, 96, 256, 108), "", dict(bg=0))]),   # まい block (x 240-256, y 112-128): copied in main()
    # deck menu / deck select / card file / deck library titles and deck select names (white on stripes)
    0x62253C: (32, [(J, [(32, 3, 96, 14), (120, 3, 136, 14)], "DECK SELECT", dict(font="bold")),
                    (L, (136, 3, 200, 14), "DECK MENU", dict(font="bold")), (L, (200, 8, 216, 14), "", {}),
                    (L, (216, 17, 224, 23), "", {}),
                    # deck trade screen words (link only; the half-glyph pieces in rows 56-96 are left)
                    (L, (102, 48, 154, 56), "GIVE DECK", {}), (L, (164, 48, 196, 56), "GET", {}),
                    (L, (158, 56, 234, 64), "DECK TO TRADE", {}), (L, (206, 64, 256, 72), "GIVE DECK", {}),
                    (J, [(246, 56, 256, 64), (0, 64, 64, 72)], "CAN CHECK", {}), (L, (0, 72, 26, 80), "GET", {}),
                    (L, (82, 80, 160, 88), "GIVE DECK", {}), (L, (206, 80, 244, 88), "GET", {}),
                    (L, (94, 88, 130, 96), "CARD", {}),
                    # DECK COPY title (deck menu > DECK COPY; BG 3 map of the screen, Dec 5): row 0 = tiles 0x11-0x14
                    # (the "DECK" of DECK MENU above) + 0xC6-0xC9 + two plain bar tiles, row 1 = 0x31-0x34 +
                    # 0x19-0x1B + 0xCA-0xCC: the kana "コピー" were left. "COPY" goes where "MENU" follows "DECK"
                    # (2 px into the first tile). Drawn after "GIVE DECK" above, whose rectangle starts in tile 0xCC.
                    (TG, (COPY_TILES, (0, 0, 48, 16)), "", {}),
                    (TG, (COPY_TILES, (2, 3, 32, 14)), "COPY", dict(font="bold", align="left"))]),
    0x615658: (32, [(L, (30, 2, 112, 14), "DECK SELECT", dict(font="bold")),
                    (L, (128, 2, 208, 14), "SAVAGE BEAT", dict(font="bold")),   # tiles 0x0F / 0x1A (x 120-128, 208-216) are the < > caps of every deck-name button
                    (J, [(216, 2, 256, 14), (0, 18, 24, 30)], "TERMINATE", dict(font="boldn")),   # 64 px: bold is 65, boldn (6-px T) 61
                    (L, (24, 18, 88, 30), "DOMINATOR", dict(font="bold")),  # name sprite shows tiles 3-10 only
                    (L, (88, 18, 94, 30), "", {}),
                    (L, (94, 18, 146, 30), "HALO", dict(font="bold")),
                    (L, (148, 18, 218, 30), "SHADES", dict(font="bold"))]),
    # title = map 0x62A098 row 0/1 cols 1-11 (sheet x 16-96: tiles 0x01/0x21 are the end caps, mirrored at col 13; 0x0C/0x0D/0x2C are frame tiles
    0x629B10: (32, [(L, (16, 0, 96, 2), "", {}),   # top border rows (col 9 is moved to tile 0x5F in main())
                    (L, (16, 2, 96, 14), "CARD FILE", dict(font="bold")),
                    (L, (136, 18, 144, 24), "", {})]),   # tile 0x51 (title row 1, col 12): leftover glyph dot
    0x641E3C: (32, [(L, (22, 2, 108, 14), "DECK LIBRARY", dict(font="bold")),
                    (L, (192, 2, 200, 8), "", {})]),
    # tournament logos (バトルアリーナ / シーズナル チャレンジ)
    0x15B880: (32, [(BN, (96, 0, 192, 16), "BATTLE ARENA", dict(span=(96, 192)))]),
    0x15C2B8: (32, [(BN, (0, 0, 95, 32), "SEASONAL", dict(span=(0, 95))),
                    (BN, (95, 0, 192, 32), "CHALLENGE", dict(span=(95, 192)))]),
    # rival select
    0x64771C: (32, [(L, (22, 2, 120, 14), "RIVAL SELECT", dict(font="bold")),
                    (L, (217, 0, 227, 8), "DL", dict(font="tiny")), (L, (227, 0, 252, 8), "RT", dict(font="tiny")),
                    (L, (217, 8, 227, 16), "W", dict(font="tiny")),
                    (L, (90, 19, 142, 24), "PUZZLE DECK", dict(font="micro")),
                    (L, (160, 16, 208, 18), "", {})]),   # lower 2 rows of the old kana (tiles 0x54-0x59)
    # classroom background (Full-Throttle Bolshack Class sign, blackboard), edited through its tilemap
    # sign inside: rows 4-15 (x 98-150 above row 9, x 100-148 below): BOLSHACK 3x7 rows 4-10, CLASS 3x5 rows 11-15 (the visible scroll is narrower than 98-150)
    0x640080: (32, [(L, (98, 4, 150, 9), "", dict(bg=15)), (L, (100, 9, 148, 16), "", dict(bg=15)),
                    (L, (98, 4, 150, 11), "BOLSHACK", dict(ink=1, inkset=(1, 2, 3, 4, 5, 8, 9, 11, 12), font="tiny", erase=False)),
                    (L, (122, 3, 126, 4), "", dict(bg=14)),   # top of a glyph in the scroll's upper edge
                    (L, (100, 11, 148, 16), "CLASS", dict(ink=1, inkset=(1, 2, 3, 4, 5, 8, 9, 11, 12), font="micro", erase=False)),
                    (L, (102, 22, 108, 24), "", dict(bg=6)),   # dakuten of デ above the board text
                    (L, (90, 24, 158, 37), "DUEL BASICS!", dict(ink=15, inkset=(15, 14, 13, 9, 11), font="thin"))],
               (0x6418EC, 30, 20, 0)),
    # shop header: badge count label (バッジ N個)
    0x606DF4: (32, [(L, (108, 8, 140, 16), "BADGE", {}), (L, (150, 9, 160, 16), "", {})]),
    # Survivor ability scene (duel): window (frame 9) and the six Survivor names (frames 2-7)
    0x9AC40: (32, [], None, dict(
        [(9, [(L, (79, 46, 178, 57), "SURVIVOR ABILITY", dict(ink=1, inkset=(1, 3, 6, 8))),
              (L, (82, 104, 117, 114), "OK", dict(ink=12, inkset=(12, 1, 3), font="bold")),
              (L, (160, 104, 191, 114), "END", dict(ink=12, inkset=(12, 1, 3), font="bold"))])] +
        [(2 + k, [(L, (80, 73, 176, 86), n, dict(ink=1, inkset=(1, 5, 6, 7), font="thin"))]) for k, n in enumerate(
            ["FORBOS Q", "Q-TRONIC HYPERMIND", "RIPPLE LOTUS Q", "GRAVE WORM Q", "FACTORY SHELL Q", "BRIGADE SHELL Q"])])),
    # link dialogs (words placed by code; rewritten in place, white with outline 14 on stripes)
    0x161008: (32, [(L, (96, 0, 133, 16), "IS THIS", dict(inkset=(15, 14), font="thin", ring=14)),
                    (L, (143, 0, 217, 16), "OK?", dict(inkset=(15, 14), font="bold", ring=14)),
                    (L, (217, 0, 248, 16), "YES", dict(inkset=(15, 14), font="bold", ring=14)),
                    (L, (47, 16, 84, 32), "WAITING", dict(inkset=(15, 14), font="thin", ring=14)),
                    (L, (95, 16, 176, 32), "FOR PLAYER...", dict(inkset=(15, 14), font="thin", ring=14)),
                    (L, (176, 16, 204, 32), "NO", dict(inkset=(15, 14), font="bold", ring=14)),
                    (J, [(223, 16, 256, 32), (207, 32, 256, 48), (0, 48, 22, 64)], "CANCELLED.", dict(inkset=(15, 14), font="thin", ring=14)),
                    (L, (0, 32, 61, 48), "PRESS A TO", dict(inkset=(15, 14), font="thin", ring=14)),
                    (L, (71, 32, 204, 48), "RETURN TO DM CENTER", dict(inkset=(15, 14), font="thin", ring=14)),
                    (L, (27, 48, 64, 64), "", dict(inkset=(15, 14)))]),
    # Card Changer screen (text 5 on stripes), through its tilemap
    0x65AC3C: (32, [(L, (5, 2, 26, 9), "CIV", dict(ink=5, inkset=(5, 4))), (L, (69, 2, 91, 9), "VIEW", dict(ink=5, inkset=(5, 4))),
                    (L, (5, 18, 26, 25), "PACK", dict(ink=5, inkset=(5, 4))), (L, (69, 18, 91, 25), "SORT", dict(ink=5, inkset=(5, 4))),
                    (L, (145, 122, 238, 130), "START ... READ FILE", dict(ink=5, inkset=(5, 4), align="left", font="thin")),
                    (L, (145, 132, 238, 140), "A BUTTON ... OK", dict(ink=5, inkset=(5, 4), align="left", font="thin")),
                    (L, (145, 142, 238, 150), "B BUTTON ... CANCEL", dict(ink=5, inkset=(5, 4), align="left", font="thin"))],
               (0x65B850, 30, 20, 0)),
    # Tutorial picture of the card-detail screen (Bolmeteus Steel Dragon). Two raw maps over the sheet:
    # BG1 0x6D3ED4 (name header rows 0-3, ability text rows 14-19) and BG3 0x6D43C0 (the panel), 30x21, from the
    # table at 0x6F6238 / 0x6F64A8 (identical copies at 0x6D0CDC / 0x6D082C are not used by the game); both reuse
    # tiles, so the edits go through the maps (shared tiles get their own copies)
    0x6D118C: (32, [], [
        ((0x6D3ED4, 30, 21, 0, ((0x6D43C0, 30, 21),), True, 608), [
            (E, (0, 0, 160, 32), None, dict(text_vals={15}, step=(1, 0), both=True)),
            (L, (4, 1, 150, 15), "BOLMETEUS", dict(ring=1, erase=False, font="bold", align="left")),
            (L, (4, 17, 150, 31), "STEEL DRAGON", dict(ring=1, erase=False, font="bold", align="left")),
            (I, (12, 112, 226, 128), None, dict(text_vals={15, 14})),
            (L, (12, 112, 15, 128), "", dict(bg=2)),                     # end of the old W glyph in the icon tile (pal 1: colour 2 = the text box brown)
            (I, (0, 128, 226, 160), None, dict(text_vals={15, 14})),
            (L, (16, 113, 225, 127), "Double breaker", dict(erase=False, font="en", height=10, align="left")),
            (L, (4, 129, 225, 143), "Shields this creature breaks go to", dict(erase=False, font="en", align="left")),
            (L, (4, 144, 225, 158), "the graveyard instead of the hand.", dict(erase=False, font="en", align="left"))]),
        ((0x6D43C0, 30, 21, 0, ((0x6D3ED4, 30, 21),), True, 608), [
            (E, (90, 42, 122, 53), None, dict(text_vals={15, 11, 13}, step=(1, 0), both=True)),
            (L, (90, 42, 122, 53), "Power", dict(ring=11, erase=False, font="thin")),
            (E, (172, 42, 210, 53), None, dict(text_vals={15, 11, 13}, step=(1, 0), both=True)),
            (L, (172, 42, 210, 53), "Cost", dict(ring=11, erase=False, font="thin")),
            (E, (90, 57, 122, 69), None, dict(text_vals={15, 11, 13}, step=(1, 0), both=True)),
            (L, (90, 57, 122, 69), "Type", dict(ring=11, erase=False, font="thin")),
            (L, (122, 59, 226, 68), "ARMORED DRAGON", dict(bg=0, font="thin")),
            (L, (189, 76, 226, 85), "SR", dict(bg=0, inkset=(15, 4), font="bold")),
            (L, (120, 91, 166, 100), "DM-06", dict(bg=0, inkset=(15, 4), font="bold"))])]),
    # Battle Arena glyph strip (words rewritten in place within their glyph extents). The seven title-bar headers
    # (BATTLE ARENA .. LIMITED BATTLE) are re-tiled by arena_gfx.py from their 14x2 records at 0x652B98.
    0x650768: (32, [(L, r, t, dict(inkset=(15, 5, 6, 7, 8), font=None, fonts=("thin", "tiny"))) if isinstance(r[0], int) else
                    (J, r, t, dict(inkset=(15, 5, 6, 7, 8), font=None, fonts=("thin", "tiny"))) for r, t in [
        ((13, 32, 29, 43), "RND"), ((40, 32, 69, 43), ""), ((115, 32, 156, 43), "SEMIFINAL"),
        ((157, 32, 198, 43), "FINAL"),
        ((198, 32, 211, 43), "WIN"), ((211, 32, 223, 43), "-"),
        ((223, 32, 247, 43), "HAKUOH"), ([(247, 32, 256, 43), (0, 48, 15, 59)], "KOKUJO"),
        ((15, 48, 30, 59), "MIMI"), ((30, 48, 65, 59), "GYUJIRO"), ((65, 48, 108, 59), "JAMILA"),
        ((108, 48, 124, 59), "TORU"), ((124, 48, 160, 59), "REKUTA"), ((160, 48, 200, 59), "GEORGE"),
        ((200, 48, 256, 59), "BUCKETMAN"), ((0, 64, 30, 75), "NANA"), ((30, 64, 64, 75), "POKUNEN"),
        ((64, 64, 106, 75), "MEGAKICHI"), ((106, 64, 148, 75), "YUKI"), ((148, 64, 172, 75), "MIKUNI"),
        ((172, 64, 198, 75), "AIZEN"), ((198, 64, 238, 75), "ROOT"), ([(238, 64, 256, 75), (0, 80, 14, 91)], "SIGN"),
        ((14, 80, 42, 91), "OTA"), ((42, 80, 108, 91), "QP-CHAN"), ((108, 80, 176, 91), "MECHA GEORGE")]]),
    # duel card-list screens (check / select: my graveyard, opponent's graveyard, deck; evolution creature) and
    # the duel status screen; titles drawn in parts so tiles shared between screens get the same pixels
    0x5F5628: (32, [], [((0x5F67F4, 30, 20, 0), DT("CHECK -", "MY") + DB),
                        ((0x5F6CA4, 30, 20, 0), DT("CHECK -", "OPP.") + DB),
                        ((0x5F7154, 30, 20, 0), DT("SELECT -", "MY") + DA + DB2)]),
    0x5F7B24: (32, [], [((0x5F8884, 30, 20, 0), DT2("CHECK -") + DB),
                        ((0x5F8D34, 30, 20, 0), DT2("SELECT -") + DA)]),
    0x5F923C: (32, [], [((0x5FA5CC, 30, 20, 0), [(L, (72, 3, 168, 13), "EVOLUTION CREATURE", TS)] + DB)]),
    # tournament title pieces in the sheet (第 N 回戦 / 準決勝 / 決勝戦), rewritten in place (not seen in game)
    0x5F3B54: (32, [(L, r, t, dict(inkset=(15, 4, 5, 6, 7, 8), font="tiny")) if isinstance(r[0], int) else
                    (J, r, t, dict(inkset=(15, 4, 5, 6, 7, 8), font="tiny")) for r, t in [
        # (第N回戦 shares its tiles with the regular duel status screen: left as it is)
        ((56, 38, 102, 47), "FINAL"), ([(226, 29, 256, 38), (0, 38, 13, 47)], "SEMIFINAL")]],
               [((0x5F4B70, 30, 20, 0), [(L, (80, 3, 160, 13), "FREE DUEL", TS)] +
        [(L, (x0, y0, x0 + 36, y0 + 17), t, SL) for x0 in (8, 160) for y0, t in ((118, "DECK"), (136, "GRAVE"))] +
        [(L, (x0, y0, x0 + 10, y0 + 17), "", SL) for x0 in (70, 222) for y0 in (118, 136)] +
        [(L, (97, y0, 144, y0 + 8), t, dict(ink=4, inkset=(4,), font="thin")) for y0, t in
         ((113, "BACK"), (125, "MY GRAVE"), (137, "OPP GRAVE"), (149, "SURRENDER"))])]),
    # 勝利! oval 0x6C840C: rebuilt in main() (win oval)
}

def apply(rom, only=None, prev=None):
    out = []
    for addr, entry in BLOCKS.items():
        if only and addr not in only: continue
        cols, edits = entry[0], entry[1]
        from textgfx import current
        s = Sheet(rom, current(addr), cols)           # where an earlier step of this run moved it, see textgfx.MOVED
        v = FrameView(s, best_frame(rom, s, addr)) if addr in ANIM else None
        if addr in REST:                                # draw only where the resting frame shows the sheet
            from textgfx import anim_frames
            from animview import entries
            vis = {p for ps in FrameView(s, entries(rom, anim_frames(rom, addr)[REST[addr]])).map.values() for p in ps}
            v.map = {k: ps for k, ps in v.map.items() if all(p in vis for p in ps)}
        if len(entry) > 2 and isinstance(entry[2], list):   # several tilemaps: [(map info, edits), ...]
            for minfo, medits in entry[2]:
                mv = MapView(s, rom, *minfo)
                for kind, rect, text, opt in medits:
                    if kind == L: label(mv, rect, text, **opt)
                    elif kind == E: erase_along(mv, rect, **opt)
                    elif kind == I: inpaint(mv, rect, **opt)
        elif len(entry) > 2 and entry[2]: v = MapView(s, rom, *entry[2])      # edits in screen coordinates of a tilemap
        if len(entry) > 3:                              # {frame index: edits} on single animation frames
            from textgfx import anim_frames
            from animview import entries
            fr = anim_frames(rom, addr)
            for fi, fedits in entry[3].items():
                fv = FrameView(s, entries(rom, fr[fi]))
                for kind, rect, text, opt in fedits:
                    if kind == L: label(fv, rect, text, **opt)
                    elif kind == E: erase_along(fv, rect, **opt)
        for kind, rect, text, opt in edits:
            if kind == D: draw_depth(s, rect, text, **opt)
            elif kind == M: draw_metal(v or s, rect, text, **opt)
            elif kind == BN: draw_banner(v or s, rect, text, **opt)
            elif kind == CH: print("  %s: height %d, width x%.2f" % ((text,) + draw_chrome(v or s, rect, text, **opt)))
            elif kind == L: label(v or s, rect, text, **opt)
            elif kind == J:
                jv = JoinView(s, rect); label(jv, (0, 0, jv.w, jv.h), text, **opt)
            elif kind == S: label(Strip(s, rect[0], rect[1]), (0, 0, 8 * rect[1], 8), text, **opt)
            elif kind == TG: label(TileGrid(s, rect[0]), rect[1], text, **opt)
            elif kind == E: erase_along(v or s, rect, **opt)
            elif kind == R: draw_rings(v or s, rect, text, **opt)
            elif kind == C:
                for y in range(rect[1], rect[3]):
                    for x in range(rect[0], rect[2]): (v or s).put(x, y, 0)
            else: draw(s, rect, text, **opt)
        if prev:
            if isinstance(v, MapView):
                from textgfx import compose_map
                from montage import write_rgb
                img = compose_map(v, 2); write_rgb(prev + "_%X.png" % addr, len(img[0]), len(img), img)
            elif v:
                from animview import compose
                from montage import write_rgb
                img = compose(rom, s, best_frame(rom, s, addr), 2); write_rgb(prev + "_%X.png" % addr, len(img[0]), len(img), img)
            else: preview(s, prev + "_%X.png" % addr)
        out.append(store(rom, s, "0x%X" % addr))
        for dst, src in COPY.items():
            if src == addr:
                d = Sheet(rom, current(dst)); d.data = bytearray(s.data); out.append(store(rom, d, "0x%X" % dst))
    return out

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rom = bytearray(open(args[0], "rb").read()); outp = args[1] if len(args) > 1 else args[0]
    rom0 = open(os.path.join(os.path.dirname(T), "Duel Masters 3.gba"), "rb").read()   # original Japanese ROM
    prev = sys.argv[sys.argv.index("--preview") + 1] if "--preview" in sys.argv else None
    res = packs(rom) + [link_headers(rom), logo_kana(rom), tutorial_card_titles(rom)]  # first: apply() may move the same sheets
    # card file title map 0x62A098: row 0 col 9 showed the bar tile 0x02 (a gap in カードファイル); the I of FILE
    # needs its own tile there. The title is drawn over sheet x 16-96 (col 9 = tile 0x09), then tile 0x09 is
    # moved to blank tile 0x5F and restored: tile 0x09 is the small 弾 of the selected set marker (map 0x62A098
    # does not use it, the card list does); 0x52-0x5F are blank and unused on the card file screen
    import struct
    CF_I = 0x05F
    if struct.unpack_from("<H", rom, 0x62A098 + 2 * 9)[0] == 0x002: struct.pack_into("<H", rom, 0x62A098 + 2 * 9, CF_I)
    cf_old = Sheet(rom, 0x629B10).data[9 * 32:10 * 32]
    assert not any(Sheet(rom, 0x629B10).data[CF_I * 32:CF_I * 32 + 32]), "card file tile 0x5F is not blank"
    res += apply(rom, prev=prev)
    cf = Sheet(rom, struct.unpack_from("<I", rom, 0x57D44)[0] - 0x08000000)
    cf.data[CF_I * 32:CF_I * 32 + 32] = cf.data[9 * 32:10 * 32]; cf.data[9 * 32:10 * 32] = cf_old
    # set markers (弾1 ...): the 7x6 kanji 弾 -> "#" (tile 0x09 rows 1-6 when selected; tiles 0x50 rows 5-7 +
    # 0x70 rows 0-2 otherwise)
    HASH = [".F..F.", "FFFFFF", ".F..F.", ".F..F.", "FFFFFF", ".F..F."]
    for t0, y0 in ((0x09, 1), (0x50, 5)):
        for y in range(6):
            for x in range(8):
                yy = y0 + y; tt = t0 + (0x20 if yy >= 8 else 0); yy %= 8
                v = 15 if x < 6 and HASH[y][x] == "F" else 0
                cf.put((tt % 32) * 8 + x, (tt // 32) * 8 + yy, v)
    res.append(store(rom, cf, "card file I tile + set markers"))
    # PR in the pack value box (deck tune / card center sheets): inside rows 0-5 (border row 6), letters 5 rows
    # tall with 2-px strokes like the sheet's own ALL / EX / GBA
    PR = ["FFFFF..FFFFF.", "FF..FF.FF..FF", "FFFFF..FFFFF.", "FF.....FF..FF", "FF.....FF..FF"]
    for ref in (0x42CD0, 0x6DF04):
        sh = Sheet(rom, struct.unpack_from("<I", rom, ref)[0] - 0x08000000)
        for y in range(6):
            for x in range(104, 128): sh.put(x, y, 2 if y % 2 == 0 else 1)
        for y, row in enumerate(PR):
            for x, c in enumerate(row):
                if c == "F": sh.put(110 + x, y, 15)
        res.append(store(rom, sh, "PR 0x%X" % ref))
    # 勝利! -> WIN! oval (0x6C840C, OBJ pal 1). On screen the oval is six pieces: 32x32 from sheet x 8 / 40 / 72
    # (rows 0-31) at y 40, and 32x16 from (128,0) / (160,0) / (128,16) at y 72. Composed as a 96x48 canvas from
    # the Japanese pixels; the letter pixels (1-6: black, greys, white) are filled from the surrounding red, then
    # WIN! is drawn like the original letters (dark fill, white ring, black edge), centred on the oval (x 48).
    sj = Sheet(rom0, 0x6C840C)
    sw = Sheet(rom, struct.unpack_from("<I", rom, rom0.find(struct.pack("<I", 0x086C840C)))[0] - 0x08000000)
    class Oval:
        def loc(self, x, y):
            if not (0 <= x < 96 and 0 <= y < 48): return None
            if y < 32: return (8 + x, y)
            return ((128 + x, y - 32) if x < 32 else (160 + x - 32, y - 32) if x < 64 else (128 + x - 64, y - 16))
        def get(self, x, y):
            p = self.loc(x, y); return None if p is None else sw.get(*p)
        def put(self, x, y, v):
            p = self.loc(x, y)
            if p: sw.put(p[0], p[1], v)
    ov = Oval()
    for y in range(48):
        for x in range(96):
            p = ov.loc(x, y); sw.put(p[0], p[1], sj.get(*p))
    # letter area (x 14-84, rows 6-41): letters (1-6) and their light glow / streaks (12, 13) become the row's
    # base red (most common oval colour of the row outside the area), so the oval is plain behind WIN!
    # whole oval plain (as the plain oval frame before the letters appear): inside each row's oval span (outline
    # pixels 2 deep kept), letters and light streaks (1-6, 12, 13) become the row's most common red
    inside = []
    for y in range(48):
        xs = [x for x in range(96) if ov.get(x, y)]
        if len(xs) < 6: continue
        row = [ov.get(x, y) for x in xs if 8 <= ov.get(x, y) <= 11]
        base = max(set(row), key=row.count) if row else 11
        for x in range(xs[0] + 2, xs[-1] - 1):
            # letter area x 14-84 rows 6-44 also loses the letters' dark-red shadow
            if ov.get(x, y) in (1, 2, 3, 4, 5, 6, 12, 13) or (14 <= x < 84 and 6 <= y < 45 and ov.get(x, y) != base):
                ov.put(x, y, base); inside.append((x, y))
    draw_rings(ov, (6, 8, 90, 32), "WIN!", [2, 6, 1], font="banner", height=15)
    # hand-made replacement: tools/art/win_oval.png (96x48, or 384x192 at 4x), colours from
    # art/win_oval_palette.txt (indexed PNG with that palette, or RGB using those colours; magenta / transparent = 0)
    art = os.path.join(T, "art", "win_oval.png")
    if os.path.exists(art):
        from png import read_png
        WPAL = [(255, 0, 255), (32, 32, 32), (72, 72, 72), (96, 96, 96), (160, 160, 160), (216, 216, 216), (248, 248, 248),
                (160, 40, 40), (192, 48, 48), (216, 56, 56), (232, 64, 64), (248, 80, 80), (248, 128, 128), (248, 176, 176)]
        aw, ah, rows, apal = read_png(art)
        if (aw, ah) not in ((96, 48), (384, 192)): raise SystemExit("win_oval.png must be 96x48 or 384x192, is %dx%d" % (aw, ah))
        k = aw // 96; far = 0
        for y in range(48):
            for x in range(96):
                c = rows[y * k][x * k]
                if isinstance(c, int): c = apal[c] + (255,) if c < len(apal) else (255, 0, 255, 255)
                if c[3] < 128: v = 0
                else:
                    d, v = min((sum((a - b) ** 2 for a, b in zip(c[:3], q)), i) for i, q in enumerate(WPAL))
                    if d > 300: far += 1
                ov.put(x, y, v)
        print("win oval: imported %s%s" % (art, " (%d pixels not in the palette, nearest colour used)" % far if far else ""))
    res.append(store(rom, sw, "win oval (%d letter pixels filled)" % len(inside)))
    # classroom sign: the scroll's top outline (rows 1-3) still had the tops of the Japanese glyphs
    cs = Sheet(rom, struct.unpack_from("<I", rom, 0x6B40BC)[0] - 0x08000000)
    cv = MapView(cs, rom, 0x6418EC, 30, 20, 0)
    for x in range(113, 132): cv.put(x, 2, 0xD)
    for x in range(112, 135): cv.put(x, 3, 0xF)
    for x in range(116, 130): cv.put(x, 1, 0xA)
    # hand-made replacement: tools/art/sign.png = map area x 96-152, y 0-24 (56x24, or 224x96 at 4x), colours of
    # palette 8 (art/sign_palette.txt); magenta / transparent pixels become index 0
    art = os.path.join(T, "art", "sign.png")
    if os.path.exists(art):
        from png import read_png
        SPAL = [((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3) for c in struct.unpack_from("<16H", rom, 0x63FF40 + 8 * 32)]
        aw, ah, rows, apal = read_png(art)
        if (aw, ah) not in ((56, 24), (224, 96)): raise SystemExit("sign.png must be 56x24 or 224x96, is %dx%d" % (aw, ah))
        k = aw // 56; far = 0
        for y in range(24):
            for x in range(56):
                c = rows[y * k][x * k]
                if isinstance(c, int): c = apal[c] + (255,) if c < len(apal) else (255, 0, 255, 255)
                if c[3] < 128 or c[:3] == (255, 0, 255): idx = 0
                else:
                    d, idx = min((sum((a - b) ** 2 for a, b in zip(c[:3], q)), i) for i, q in enumerate(SPAL))
                    if d > 300: far += 1
                cv.put(96 + x, y, idx)
        print("classroom sign: imported %s%s" % (art, " (%d pixels not in the palette, nearest colour used)" % far if far else ""))
        for y in (22, 23):                   # board strip in the file: keep the dakuten of デ cleared (board green)
            for x in range(102, 108): cv.put(x, y, 6)
    res.append(store(rom, cs, "classroom sign top"))
    # あと N まい: the duel's "left" (sprite_gfx, sheet 0x8B8DC, まい block x 104-120 y 80-96) is copied into the two
    # other sheets that hold the same まい tiles: 0x11F9D0 (x 200-216, y 16-32) and 0x6D8A84 (x 240-256, y 112-128,
    # used by the tutorial), so every "N left" looks the same
    def cur_sheet(a):
        q = rom0.find(struct.pack("<I", 0x08000000 + a))
        while q % 4: q = rom0.find(struct.pack("<I", 0x08000000 + a), q + 1)
        return Sheet(rom, struct.unpack_from("<I", rom, q)[0] - 0x08000000)
    src = cur_sheet(0x8B8DC)
    for a, dx, dy in ((0x11F9D0, 200, 16), (0x6D8A84, 240, 112)):
        dst = cur_sheet(a)
        for y in range(16):
            for x in range(16): dst.put(dx + x, dy + y, src.get(104 + x, 80 + y))
        res.append(store(rom, dst, "left 0x%X" % a))
    # deck balance graph header: 9x2 tile records at 0x670182 (TOTAL, CREATURE, SPELL; each normal + highlighted,
    # pal 4) and copies of them in the deck tune maps. The Japanese records mix unique text tiles with the shared
    # filler (0x33D/0x35D, 0x3A9/0x3C9), so an English word cannot be centred in place: each record is rewritten
    # to a centred run of its own text tiles (TOTAL/SPELL cols 3-5, CREATURE cols 2-6), the rest filler, and every
    # copy of an old record row in 0x66E000-0x675000 is replaced. Text: 3x5 letters in record rows 6-10.
    from textgfx import small_mask
    HDR = [("TOTAL", 0x000, (0x33C, 0x33D, 0x35C, 0x35D), (3, 4, 5), [0x372, 0x373, 0x374], [0x392, 0x393, 0x394]),
           ("TOTAL", 0x4000, (0x3A8, 0x3A9, 0x3C8, 0x3C9), (3, 4, 5), [0x3AC, 0x3AD, 0x3AE], [0x3CC, 0x3CD, 0x3CE]),
           ("CREATURE", 0x000, (0x33C, 0x33D, 0x35C, 0x35D), (2, 3, 4, 5, 6), [0x375, 0x376, 0x377, 0x378, 0x379], [0x395, 0x396, 0x397, 0x398, 0x399]),
           ("CREATURE", 0x4000, (0x3A8, 0x3A9, 0x3C8, 0x3C9), (2, 3, 4, 5, 6), [0x3AF, 0x3B0, 0x3B1, 0x3B2, 0x3B3], [0x3CF, 0x3D0, 0x3D1, 0x3D2, 0x3D3]),
           ("SPELL", 0x000, (0x33C, 0x33D, 0x35C, 0x35D), (3, 4, 5), [0x37B, 0x37C, 0x37D], [0x39B, 0x39C, 0x39D]),
           ("SPELL", 0x4000, (0x3A8, 0x3A9, 0x3C8, 0x3C9), (3, 4, 5), [0x3B5, 0x3B6, 0x3B7], [0x3D5, 0x3D6, 0x3D7])]
    sh = Sheet(rom, struct.unpack_from("<I", rom, 0x42CD0)[0] - 0x08000000)
    def tpx(tid): t = tid - 0x200; return [[sh.get((t % 32) * 8 + x, (t // 32) * 8 + y) for x in range(8)] for y in range(8)]
    nrep = 0
    for k, (word, pal, (cap1, fill1, cap2, fill2), cols, top, bot) in enumerate(HDR):
        old1 = rom[0x670182 + 36 * k:0x670182 + 36 * k + 18]; old2 = rom[0x670182 + 36 * k + 18:0x670182 + 36 * k + 36]
        assert struct.unpack_from("<H", old1, 0)[0] == pal | cap1, "deck balance header records moved?"
        r1 = [pal | cap1] + [pal | fill1] * 7 + [pal | 0x400 | cap1]
        r2 = [pal | cap2] + [pal | fill2] * 7 + [pal | 0x400 | cap2]
        m = small_mask(word, "micro"); w = len(m[0]); x0 = 36 - w // 2
        for c, ta, tb in zip(cols, top, bot):
            r1[c] = pal | ta; r2[c] = pal | tb
            for tid, base, yoff in ((ta, fill1, 0), (tb, fill2, 8)):
                px = tpx(base)
                for y in range(8):
                    for x in range(8):
                        mx, my = c * 8 + x - x0, yoff + y - 6
                        v = 15 if 0 <= my < len(m) and 0 <= mx < w and m[my][mx] else px[y][x]
                        t = tid - 0x200; sh.put((t % 32) * 8 + x, (t // 32) * 8 + y, v)
        new1 = struct.pack("<9H", *r1); new2 = struct.pack("<9H", *r2)
        for old, new in ((old1, new1), (old2, new2)):
            i = rom.find(old, 0x66E000, 0x675000)
            while i >= 0:
                if i % 2 == 0: rom[i:i + 18] = new; nrep += 1
                i = rom.find(old, i + 2, 0x675000)
    res.append(store(rom, sh, "deck balance header (%d record rows)" % nrep))
    # sort popup pack value: word sprite (x 128-160 at screen x 88) + digit sprite (tiles x 48-80, row 32, at screen
    # x 112; word sprite at screen x 80). Japanese 闘魂編 1-4 -> DM- + 6-9 (as the header bar); digit at the left edge of its tile so DM-6 sits as centred as the fixed digit allows (the Invincible packs DM-06..09), digits in the sheet's 2-px style
    DIG = {"6": ["FFFFFF", "FF....", "FF....", "FFFFFF", "FF..FF", "FF..FF", "FFFFFF"],
           "7": ["FFFFFF", "....FF", "....FF", "....FF", "....FF", "....FF", "....FF"],
           "8": ["FFFFFF", "FF..FF", "FF..FF", "FFFFFF", "FF..FF", "FF..FF", "FFFFFF"],
           "9": ["FFFFFF", "FF..FF", "FF..FF", "FFFFFF", "....FF", "....FF", "FFFFFF"]}
    sh = Sheet(rom, struct.unpack_from("<I", rom, 0x165518)[0] - 0x08000000)
    for k, d in enumerate("6789"):
        for y in range(7):
            for x in range(8):
                sh.put(48 + 8 * k + x, 33 + y, 15 if x <= 5 and DIG[d][y][x] == "F" else 0)
    res.append(store(rom, sh, "popup digits"))
    print("image text: %d blocks (%s)" % (len(res), "; ".join(r for r in res if "moved" in r) or "all in place"))
    open(outp, "wb").write(rom)


# shop pack-name header: 5 records of 16 top + 16 bottom tile ids at 0x60A5EA (tileset 0x606DF4, BG tile 0);
# the default header map 0x609C74 shows record 1 in rows 0-1, cols 2-17. Records are re-tiled: each English
# name is drawn on a plain bar (tiles 0x03 / 0x23), cut into cells, deduplicated and stored in the tiles the
# records used before.
# (sheet, record table, names, header map, header column, header record, blank top tile, blank bottom tile)
PACKS = [(0x606DF4, 0x60A5EA, ["Deck Case", "Invincible Soul", "Invincible Charge", "Invincible Legend",
                               "Invincible Blood"], 0x609C74, 2, 1, 0x03, 0x23),
         (0x60BF98, 0x60CBF8, ["Invincible Soul", "Invincible Charge", "Invincible Legend", "Invincible Blood",
                               "Extra Pack"], 0x60C748, 7, 0, None, None)]
# The old-set booster packs (oldpacks_hooks.asm / oldpacks_gfx.py): their names are drawn into the same two sheets
# (new tiles are appended) and their records go to the long name tables in the packs' area; the select screen's
# sheet also gets the tiles of the strip of five grey packs.
import oldpacks_gfx as _op
PACK_EXTRA = [dict(out=_op.NAMES_S + 6 * 0x40, row=_op.ROW2), dict(out=_op.NAMES_O + 5 * 0x40, row=None)]
if os.environ.get("DM3_BASE") == "1": PACK_EXTRA = [None, None]        # translation-only ROM (build.py): no old packs

def packs(rom):
    return [pack_table(rom, *p, extra=x) for p, x in zip(PACKS, PACK_EXTRA)]

def pack_table(rom, sheet, table, names, hdr, hcol, hrec, bgt, bgb, extra=None):
    import struct
    from textgfx import Sheet, label, store
    s = Sheet(rom, sheet)
    recs = [[struct.unpack_from("<H", rom, table + 64 * r + 2 * i)[0] for i in range(32)] for r in range(len(names))]
    if bgt is None:                                    # blank cells: the first cell of the last record
        bgt, bgb = recs[-1][0] & 0x3FF, recs[-1][16] & 0x3FF
    pool = []
    for rec in recs:
        for e in rec:
            if (e & 0x3FF) not in (bgt, bgb) and (e & 0x3FF) not in pool: pool.append(e & 0x3FF)
    def tile(t): return [[s.get((t % 32) * 8 + x, (t // 32) * 8 + y) for x in range(8)] for y in range(8)]
    bgtop, bgbot = tile(bgt), tile(bgb)
    class Img:
        def __init__(self): self.p = [[bgtop[y % 8][x % 8] if y < 8 else bgbot[y % 8][x % 8] for x in range(128)] for y in range(16)]
        def get(self, x, y): return self.p[y][x] if 0 <= x < 128 and 0 <= y < 16 else None
        def put(self, x, y, v):
            if 0 <= x < 128 and 0 <= y < 16: self.p[y][x] = v
    cells = {}; newrecs = []; free = list(pool); grown = [0]
    def more():                                        # for the old packs only: a new tile at the end of the sheet
        if free: return free.pop(0)
        s.data.extend(bytes(s.tile_bytes)); s.nt += 1; grown[0] += 1
        return s.nt - 1
    for name in names + (_op.NAMES if extra else []):
        old_pack = len(newrecs) >= len(names)
        im = Img()
        from textgfx import EN_FONT, EN_WID
        x = 6
        for ch in name:                                # native 12x16 English font, white
            g = EN_FONT[ord(ch) * 96:ord(ch) * 96 + 96]
            for y in range(16):
                for xx in range(12):
                    b = g[y * 6 + xx // 2]; v = (b >> 4) if xx & 1 else b & 15
                    if v == 15: im.put(x + xx, y, 15)
            x += EN_WID.get(ord(ch), 12) - 1
        rec = []
        for half in (0, 1):
            for c in range(16):
                px = tuple(tuple(im.p[8 * half + y][8 * c + x] for x in range(8)) for y in range(8))
                if px == tuple(map(tuple, bgtop)) and half == 0: rec.append(bgt); continue
                if px == tuple(map(tuple, bgbot)) and half == 1: rec.append(bgb); continue
                if px not in cells:
                    if not free and not old_pack: raise SystemExit("shop pack names: out of tiles")
                    cells[px] = more()
                rec.append(cells[px])
        if x > 124: raise SystemExit("shop pack names: %r is %d px wide (max 124)" % (name, x))
        newrecs.append(rec)
    if s.nt > 1000: raise SystemExit("shop pack names: sheet 0x%X has %d tiles" % (sheet, s.nt))
    # the select screen (BG1-3, char base 0) shows this sheet from tile 0; with the Duel Masters 2 art pk_row unpacks
    # the grey icons of the old packs to tile 640 (oldpacks_art.GREY_TILE), so the sheet must end below it
    if extra and extra["row"] and s.nt > 640:
        raise SystemExit("shop pack names: sheet 0x%X has %d tiles, the old packs' grey icons start at tile 640" % (sheet, s.nt))
    for px, t in cells.items():
        for y in range(8):
            for x in range(8): s.put((t % 32) * 8 + x, (t // 32) * 8 + y, px[y][x])
    for r, rec in enumerate(newrecs[:len(names)]):
        for i, t in enumerate(rec): struct.pack_into("<H", rom, table + 64 * r + 2 * i, (recs[r][i] & 0xFC00) | t)
    if extra:                                          # records of the old packs: palette bits as in record 1
        for r, rec in enumerate(newrecs[len(names):]):
            for i, t in enumerate(rec): struct.pack_into("<H", rom, extra["out"] + 64 * r + 2 * i, (recs[1][i] & 0xFC00) | t)
        if extra["row"]: _op.grey_row(rom, s, more, extra["row"])
    for half in (0, 1):                                # default header map shows record hrec
        for c in range(16):
            a = hdr + 2 * (half * 30 + hcol + c)
            struct.pack_into("<H", rom, a, (struct.unpack_from("<H", rom, a)[0] & 0xFC00) | newrecs[hrec][16 * half + c])
    return store(rom, s, "pack names 0x%X (%d/%d tiles, %d new)" % (sheet, len(cells), len(pool), grown[0]))


# link screen headers (DM Center): map 0x6F4E40 (30 wide) rows 0/2/4/6 (+1) hold four 2-row header bars over
# tileset 0x6C2884 (BG tile 0, room after its 120 tiles); the text cells (cols 7-22) are redrawn on a plain
# bar (tiles 0x03 / 0x06) and get new tiles appended to the tileset.
LINKHDR = (0x6C2884, 0x6F4E40, 30, [(0, "LINK DUEL: GBA OK"), (2, "LINK DUEL: NO GBA"), (4, "LINK CARD TRADE"),
                                    (6, "LINK DECK TRADE")], 7, 24, 0x03, 0x06)

def link_headers(rom):
    import struct
    from textgfx import Sheet, label, store
    sheet, mp, w, recs, c0, c1, bgt, bgb = LINKHDR
    s = Sheet(rom, sheet)
    def tile(t): return [[s.get((t % 32) * 8 + x, (t // 32) * 8 + y) for x in range(8)] for y in range(8)]
    top, bot = tile(bgt), tile(bgb); W = 8 * (c1 - c0)
    class Img:
        def __init__(self): self.p = [[top[y][x % 8] if y < 8 else bot[y - 8][x % 8] for x in range(W)] for y in range(16)]
        def get(self, x, y): return self.p[y][x] if 0 <= x < W and 0 <= y < 16 else None
        def put(self, x, y, v):
            if 0 <= x < W and 0 <= y < 16: self.p[y][x] = v
    cells = {}
    for row, name in recs:
        im = Img()
        label(im, (0, 0, W, 16), name, font="bold", erase=False)
        for half in (0, 1):
            for c in range(c1 - c0):
                px = bytes(sum(([im.p[8 * half + y][8 * c + x] for x in range(8)] for y in range(8)), []))
                blank = bytes(sum(((top if half == 0 else bot)[y] for y in range(8)), []))
                if px == blank: t = bgt if half == 0 else bgb
                else:
                    if px not in cells:
                        cells[px] = s.nt; d = bytearray(32)
                        for i, v in enumerate(px): d[i // 2] |= v << (4 * (i & 1))
                        s.data += bytes(d); s.nt += 1
                    t = cells[px]
                a = mp + 2 * ((row + half) * w + c0 + c)
                struct.pack_into("<H", rom, a, (struct.unpack_from("<H", rom, a)[0] & 0xFC00) | t)
    return store(rom, s, "link headers 0x%X (+%d tiles)" % (sheet, len(cells)))


# title logo: the small katakana reading (デュエル・マスターズ) on a white plate above the logo, in the logo
# tileset 0x6F8134 (BG tiles from 256; the map is built at runtime: map rows 3-4, cols 15-21 use tiles
# 0x39-0x3E / 0x55-0x5B). The plate (map rows 29-34, x 118-175) is made transparent.
def tutorial_card_titles(rom):
    # The reading lesson uses its own 8bpp sheet: the creature and spell occupy
    # tiles 1–10 and 11–20 respectively, with a full sheet row between card rows.
    from textgfx import small_mask
    cards = Sheet(rom, 0x6CAA24, bpp=8)
    orig = Sheet(open(os.path.join(os.path.dirname(T), "Duel Masters 3.gba"), "rb").read(), 0x6CAA24, bpp=8)
    word = small_mask("BOLMETEUS", "tiny"); mh, mw = len(word), len(word[0])          # 7 x 35
    def flatten(x0, y0, x1, y1, light, by_row=True):
        """bar pixels -> the most common light colour of their row (or column), from the Japanese original"""
        for a in range(y0, y1) if by_row else range(x0, x1):
            line = [orig.get(b, a) if by_row else orig.get(a, b) for b in (range(x0, x1) if by_row else range(y0, y1))]
            line = [c for c in line if c >= light]
            base = max(set(line), key=line.count)
            for b in (range(x0, x1) if by_row else range(y0, y1)):
                if by_row: cards.put(b, a, base)
                else: cards.put(a, b, base)
    # upright Bolmeteus: name bar inside = rows 5-11, light part x 22-70 (rows 1-3 border, art from row 12)
    for y in range(4, 17):
        for x in range(16, 92): cards.put(x, y, orig.get(x, y))
    flatten(22, 5, 70, 12, 0x34)
    for x in range(70, 87):                  # the bar fades to dark here: each column takes its row-5 colour (no text there)
        for y in range(5, 12): cards.put(x, y, orig.get(x, 5))
    x0 = 22 + (48 - mw) // 2
    for y in range(mh):
        for x in range(mw):
            if word[y][x]: cards.put(x0 + x, 5 + y, 0x02)
    # tapped Bolmeteus (stored rotated 90 degrees clockwise): name bar = columns 245-251, rows 13-75
    flatten(245, 13, 252, 76, 0xB0, by_row=False)
    y0 = 13 + (63 - mw) // 2
    for y in range(mh):
        for x in range(mw):
            if word[y][x]: cards.put(251 - y, y0 + x, 0x82)
    label(cards, (104, 4, 163, 11), "SPIRAL GATE", ink=0x41, bg=0x7E, font="tiny")
    return store(rom, cards, "tutorial card titles")


def logo_kana(rom):
    from textgfx import Sheet, store
    s = Sheet(rom, 0x6F8134)
    cols = {3: [0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, None], 4: [0x55, 0x56, 0x57, 0x58, 0x59, 0x5A, 0x5B]}
    for Y in range(29, 36):
        for X in range(118 if Y < 35 else 122, 176 if Y < 35 else 168):
            t = cols[Y // 8][X // 8 - 15]
            if t is None: continue
            s.put((t % 32) * 8 + X % 8, (t // 32) * 8 + Y % 8, 0)
    return store(rom, s, "logo katakana 0x6F8134")

if __name__ == "__main__":
    main()
