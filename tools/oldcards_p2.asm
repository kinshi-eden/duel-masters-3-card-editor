; oldcards_p2.asm - "old cards, phase 2": every card id 1-695 is a first-class entry of the list screens.
; This file: the patches inside the game's code. oldcards_p2_code.asm: the new routines (in the VWF area).
; Data in the fixed free area 0x08B00000-0x08B17FFF is written by the Python steps (cardlist_gfx.py: the two list
; tables; cardfile_gfx.py: the card file tables); the addresses below must match the constants there.
; See NOTES.md "Old cards - phase 2".
;
; Every changed word / instruction is compared with the input ROM first, so a patch never lands on other code.

.macro p2_word, at, old, new        ; 32-bit word (literal pool entry)
.if readu32(IN, at - 0x08000000) != old
.error "oldcards_p2: the input ROM has another word here"
.endif
.org at
    .word new
.endmacro
.macro p2_op, at, old               ; 16-bit instruction: only the check; the new instruction follows the macro
.if readu16(IN, at - 0x08000000) != old
.error "oldcards_p2: the input ROM has another instruction here"
.endif
.org at
.endmacro

; ------------------------------------------------------------------------------------------------ list rows
; A card's row is found in three steps (47 call sites, all the same idiom):
;   L = 0x0803FA04(id)      id > 360: id; else u16 table 0x086AD626[id] (was 1-60 for the 60 Extra Pack cards and 0 =
;                           "no row" for the other 300; cardlist_gfx.py now stores L = id)
;   n = L - 1 (u16)
;   section = 0x0803DF74(n) index into 6 + 6 section pointers at 0x086ACC7C (list B, list A)
;   index   = 0x0803DFD4(n) row inside the section; the callers and the row copy 0x0803DC78 cut it to 8 bits
; The original functions split n into the game's six row groups (set 1-4, promo, Extra Pack). Now the tables are in
; card-id order with 128 rows per section: section = m >> 7, index = m & 0x7F with m = min(n, 695). Rows 695-767
; of the new tables are blank, so "no card" (L = 0 -> n = 0xFFFF at the 12 call sites without a test) and any
; id above 695 draw an empty row, as before.
P2_LAST_ROW equ 694                 ; n of card id 695

    p2_op 0x0803DF74, 0xB500        ; was: push {lr} ... compare chain up to 0x0803DFD0
    lsl  r0, r0, #16
    lsr  r0, r0, #16
    ldr  r1, [@@last]
    cmp  r0, r1
    bls  @@ok
    add  r0, r1, #1                 ; blank row 695
@@ok:
    lsr  r0, r0, #7
    bx   lr
@@last:
    .word P2_LAST_ROW
.if . != 0x0803DF88
.error "row section function: unexpected size"
.endif

    p2_op 0x0803DFD4, 0xB500        ; was: push {lr} ... subtraction chain up to 0x0803E036
    lsl  r0, r0, #16
    lsr  r0, r0, #16
    ldr  r1, [@@last2]
    cmp  r0, r1
    bls  @@ok2
    add  r0, r1, #1
@@ok2:
    lsl  r0, r0, #25
    lsr  r0, r0, #25
    bx   lr
    .align 4
@@last2:
    .word P2_LAST_ROW
.if . != 0x0803DFEC
.error "row index function: unexpected size"
.endif

; ------------------------------------------------------------------------------------------------ card file
; The card file (code 0x08057074-0x08058080) keeps its state in one struct: +3 page, +4 direction, +7/+8 scroll,
; +0x0A a RAM copy of the grid u16[pages][18 rows][10 columns] (card ids, 0 = no cell), then cursor column, cursor
; row and the card id handed to the detail screen. Original: 5 pages (one per civilization), struct 0x0201DED8 of
; 0x718 bytes, directly followed by other state. Now: 10 pages (0-4 as before, 5-9 = the old cards of each
; civilization grouped by set DM-01 .. DM-05), so the struct moves to free EWRAM and grows to 0xE20 bytes (+ one
; word of ours behind it, CF_LABELMAP, which is not part of the cleared struct: cf_page_hook sets it at every screen
; start):
CF_OLD       equ 0x0201DED8
CF_STRUCT    equ 0x02028000         ; 0x02020800-0x0202FFFF: no literal in the code points there, zero in all states
CF_COL       equ 0xE1A              ; = 0x0A + 10 * 360   (was 0x712)
CF_ROW       equ 0xE1C              ;                     (was 0x714)
CF_RET       equ 0xE1E              ;                     (was 0x716)
CF_LABELMAP  equ 0xE20              ; new, u32: the set-label map (an entry of CF_SETMAPS) that is drawn on BG 2
; tables written by cardfile_gfx.py
CF_GRID      equ 0x08B16000         ; u16[10][18][10] (was 0x086B390E, 5 pages)
CF_CELLS     equ 0x08B16E10         ; 21 cell records: page * 2 = not seen, + 1 = seen, 20 = empty (was 0x0862B530, 11)
CF_LABELS    equ 0x08B16E40         ; 11 civilization labels of 3x2 cells, 10 = blank (was 0x0862B4E8, 6)
CF_ANIM      equ 0x08B16EC8         ; icon animation by (direction - 1) * 16 + page (was 0x086B3904, * 5)
CF_SETMAPS   equ 0x08B16EE8         ; 10 pointers: set-label columns of each page (3 x 20 cells)
CF_TILES     equ 0x08B17000         ; CF_NTILES 4bpp tiles: the set labels of the old pages ("DM" over "01" ..)
CF_TILE0     equ 0x52               ; they are copied to the BG tiles CF_TILE0.. (blank in the card file sheet: the
CF_NTILES    equ 13                 ; sheet has 128 tiles at char base 0 and leaves 0x52-0x5E and 0x71-0x7F unused)

    p2_word 0x08057144, CF_OLD, CF_STRUCT
    p2_word 0x080571F4, CF_OLD, CF_STRUCT
    p2_word 0x080572E4, CF_OLD, CF_STRUCT
    p2_word 0x08057314, CF_OLD, CF_STRUCT
    p2_word 0x0805739C, CF_OLD, CF_STRUCT
    p2_word 0x08057468, CF_OLD, CF_STRUCT
    p2_word 0x08057638, CF_OLD, CF_STRUCT
    p2_word 0x08057688, CF_OLD, CF_STRUCT
    p2_word 0x080577C0, CF_OLD, CF_STRUCT
    p2_word 0x080578A8, CF_OLD, CF_STRUCT
    p2_word 0x080579A0, CF_OLD, CF_STRUCT
    p2_word 0x080579EC, CF_OLD, CF_STRUCT
    p2_word 0x08057A78, CF_OLD, CF_STRUCT
    p2_word 0x08057B40, CF_OLD, CF_STRUCT
    p2_word 0x08057B80, CF_OLD, CF_STRUCT
    p2_word 0x08057BB4, CF_OLD, CF_STRUCT
    p2_word 0x08057BD4, CF_OLD, CF_STRUCT
    p2_word 0x08057BEC, CF_OLD, CF_STRUCT
    p2_word 0x08057C08, CF_OLD, CF_STRUCT
    p2_word 0x08057D40, CF_OLD, CF_STRUCT
    p2_word 0x08057EEC, CF_OLD, CF_STRUCT
    p2_word 0x08057F30, CF_OLD, CF_STRUCT
    p2_word 0x08058054, CF_OLD, CF_STRUCT
    p2_word 0x080571F8, CF_OLD + 0x0A, CF_STRUCT + 0x0A          ; the grid copy
    p2_word 0x080573A0, 0x712, CF_COL
    p2_word 0x08057420, 0x712, CF_COL
    p2_word 0x0805746C, 0x712, CF_COL
    p2_word 0x080574CC, 0x712, CF_COL
    p2_word 0x0805752C, 0x712, CF_COL
    p2_word 0x08057588, 0x712, CF_COL
    p2_word 0x0805763C, 0x712, CF_COL
    p2_word 0x0805770C, 0x712, CF_COL
    p2_word 0x080577C4, 0x712, CF_COL
    p2_word 0x080578AC, 0x712, CF_COL
    p2_word 0x080579A4, 0x712, CF_COL
    p2_word 0x08057ADC, 0x712, CF_COL
    p2_word 0x08057D68, 0x712, CF_COL
    p2_word 0x08057EF0, 0x712, CF_COL
    p2_word 0x080573A4, 0x714, CF_ROW
    p2_word 0x08057424, 0x714, CF_ROW
    p2_word 0x08057470, 0x714, CF_ROW
    p2_word 0x080574D0, 0x714, CF_ROW
    p2_word 0x08057528, 0x714, CF_ROW
    p2_word 0x08057584, 0x714, CF_ROW
    p2_word 0x08057644, 0x714, CF_ROW
    p2_word 0x08057714, 0x714, CF_ROW
    p2_word 0x08057EF8, 0x714, CF_ROW
    p2_word 0x08057A44, 0x716, CF_RET
    p2_word 0x08057A7C, 0x716, CF_RET
    p2_word 0x0805805C, 0x716, CF_RET
    p2_word 0x08058058, 0x050001C6, 0x05000388      ; CpuSet fill at entry: 0xE20 bytes (was 0x718)

    p2_word 0x0805714C, 0x086B390E, CF_GRID
    ; (the grid copy loop 0x08057074 keeps its "pages 0-4" test at 0x080570D2: cf_page_hook copies pages 5-9
    ; when the first of them is shown)
    p2_op 0x08057B78, 0x2804        ; START: next page, wraps after page 9
    cmp  r0, #9
    p2_op 0x08057B7C, 0x3804
    sub  r0, #9
    p2_op 0x08057B96, 0x3104        ; SELECT: previous page, wraps from 0 to 9
    add  r1, #9

    p2_word 0x080571FC, 0x0862B530, CF_CELLS
    p2_word 0x08057278, 0x0862B530, CF_CELLS
    p2_op 0x08057212, 0x210A        ; record of an empty cell: 10 -> 20
    mov  r1, #20
    p2_word 0x080572D8, 0x0862B4E8, CF_LABELS
    p2_word 0x08057310, 0x0862B4E8, CF_LABELS
    p2_word 0x08057D60, 0x0862B4E8, CF_LABELS
    p2_op 0x080572A0, 0x2105        ; blank label: record 5 -> 10
    mov  r1, #10
    p2_word 0x080572E0, 0x086B3904, CF_ANIM
    p2_op 0x080572B2, 0x0088        ; (direction - 1) * 5 + page  ->  (direction - 1) * 16 + page
    lsl  r0, r1, #4
    p2_op 0x080572B4, 0x1840
    nop

; set labels (#1 .. EX): the original draws one 14 x 20 map (0x0862A9F8; only its first 3 columns are used) once when
; the screen opens (0x08057C9C). That draw stays. cf_page_hook draws the labels of the old pages (DM-01 .. DM-05) over
; it when the screen opens on one of them, and whenever a page change switches between the two kinds of page.
; grid redraw 0x08057184 (two callers: screen start 0x08057CBA, page change 0x08057B9E): first cf_page_hook
; (when an old page is entered or left: grid of pages 5-9, label tiles, set labels; always: a valid cursor)
.if readu32(IN, 0x00057B9E) != 0xFAF1F7FF || readu32(IN, 0x00057CBA) != 0xFA63F7FF || readu16(IN, 0x000570D2) != 0x2804 || readu32(IN, 0x00057C9C) != 0xFFECF7E5
.error "oldcards_p2: the callers of the grid redraw / the grid copy loop / the label draw are not the expected ones"
.endif
    p2_op 0x08057184, 0xB5F0        ; push {r4-r7,lr} / mov r7,r10 / mov r6,r9 / mov r5,r8 move to cf_page_hook
    ldr  r3, [@@hook]
    bx   r3
@@hook:
    .word cf_page_hook + 1

; ------------------------------------------------------------------------------------------------ duel engine
; Enchanted Soil (id 356, "put up to 2 creatures from your graveyard into your mana zone") did nothing when the
; player cast it: the test that opens the graveyard picker for spells played from the hand reads
; "id == 64 || id == 356" in Duel Masters 2 (0x0800A4C2) and "id == 64 || id == 576" here (576 = Corpse Charger
; took 356's place). soil_fix tests all three.
    p2_op 0x0800B60C, 0x8B39        ; ldrh r1,[r7,#0x18] ... bl 0x08025216 (up to 0x0800B61D)
    ldr  r0, [@@soil]
    bx   r0
@@soil:
    .word soil_fix + 1

; Eldritch Poison (id 212) is a shield trigger spell on the card, in Duel Masters 2 and in this game's own card text,
; but not in this game's card DB (0x08213EA0, 32 bytes per id): the DB got a new flag word at +24, the spell flags
; moved from +24 to +28, and for this one card the shield trigger bit (bit 0) stayed behind in the new word, where
; bit 0 belongs to a creature ability (Misha, id 549, is the only other card with it). Of the 480 cards both games
; share, this is the only one whose spell flags differ. Restored: +24 = 0, +28 = 0x51 as in Duel Masters 2.
; (The list icon and the in-duel icon, 0x08028DE0, read the same bit.)
DB_212 equ 0x08213EA0 + 212 * 32
.if readu8(IN, DB_212 + 24 - 0x08000000) != 0x01 || readu8(IN, DB_212 + 28 - 0x08000000) != 0x50
.error "oldcards_p2: the card DB entry of id 212 is not the expected one"
.endif
.org DB_212 + 24
    .byte 0x00
.org DB_212 + 28
    .byte 0x51

; The card can only be cast by destroying one of the caster's darkness creatures ("You can't cast this spell unless
; you destroy one of your darkness creatures"), but the engine does not check that: cast without one, the spell is
; put into the graveyard with no effect (from the hand too, also in the Dec 5 release). With the trigger restored
; that would cost a player the card whenever the shield is broken at such a moment and "Use" is chosen. So the
; function that decides whether a broken shield may be used as a shield trigger, 0x08030888(card instance) (one
; caller, 0x08020FC2; it tests the creature flag +0x0C bit 4 / the spell word bit 0 and the cards that forbid
; triggers: Curse Totem 532, Gigabolver 274, Fu Reil 247, Alcadeias 242), ends in trig_fix: for id 212 the answer
; stays "yes" only while its owner has a darkness creature in the battle zone; otherwise the card just goes to the
; hand, as it did before the bit was restored. Every other card: the same answer as before.
; (0x0802294A, which reads the same bit, is Bailas Gale's (589) follow-up for a spell that was used as a trigger.)
.if readu16(IN, 0x0003091C) != 0x2000 || readu16(IN, 0x0003091E) != 0xE000 || readu16(IN, 0x00030920) != 0x2001 || readu32(IN, 0x00030922) != 0xBCF0B001 || readu32(IN, 0x00030926) != 0x4708BC02 || readu16(IN, 0x0003092A) != 0x0000 || readu16(IN, 0x0003088C) != 0x1C05
.error "oldcards_p2: the end of the shield trigger test 0x08030888 is not the expected code"
.endif
    p2_op 0x08030922, 0xB001        ; add sp,#4 / pop {r4-r7} / pop {r1} / bx r1 (both exits: r0 = 0 or 1) move to trig_fix
    ldr  r1, [@@trig]
    bx   r1
    .align 4
@@trig:
    .word trig_fix + 1
.if . != 0x0803092C
.error "shield trigger hook: unexpected size"
.endif
