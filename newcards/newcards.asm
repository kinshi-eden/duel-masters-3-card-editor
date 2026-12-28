; newcards.asm - new card ids 697..NC_LAST (see analysis/newcards/PLAN.md)
; armips newcards.asm -strequ IN in.gba -strequ OUT out.gba -equ NC_LAST n ... (build_new.py passes all -equ)
; The seen / count arrays (save + 0x1954 / + 0x1C0C, 696 entries each) live in EWRAM (NC_SEEN / NC_COUNT, 1024
; entries; all code that addresses them was redirected by build_new.py). The save keeps ids 0-695 where they always
; were (copied in at load, out at save); ids 696-NC_MAXID go to an extension block in SRAM (bank + 0x2000) linked to
; the main block by its checksum, so a save made by another build simply loads without the new cards. Version 1
; blocks (ids 696-767, builds before stage 2) are still read.
.gba
.thumb
.open IN, OUT, 0x08000000

SAVE     equ 0x020132D8
NSEEN    equ NC_SEEN
NCOUNT   equ NC_COUNT
EXTTMP   equ NC_EXTTMP
EXTN     equ (NC_MAXID - 695)   ; ids 696..NC_MAXID in the extension block (version 2)
EXTLEN   equ (16 + 2 * EXTN)    ; 16-byte header + seen + count
SAV_LOAD equ readu32(IN, 0x0007574C)    ; the English build's sav_load (far_jump at 0x08075748)
BANKSAVE equ 0x0807576D        ; per-bank save (r0 = SRAM bank) -> r0 (0 = ok)
SRAMRD   equ 0x08089B21        ; (sram src, ram dst, len)
SRAMWR   equ 0x08089C59        ; (ram src, sram dst, len) -> 0 = ok
ADDCARD  equ 0x0803F6FD        ; (id, n)
SS_PEND  equ 0x02039800        ; Silent Skill queue: SS_N record pointers (0-terminated)
SS_N     equ 8
SS_CUR   equ 0x02039820        ; the record whose Silent Skill is running (0 = none)
SS_AGAIN equ 0x02039824        ; a Silent Skill to run once more (NC_SS n > 1: "up to n" = up to n runs)
SS_REP   equ 0x02039828        ; byte: runs left after this one; +1: 1 = the running one is its first run
SM_ARM   equ 0x0203982C        ; repeated summon effect (NC_RPT n > 1): the card whose trigger check just passed
SM_CARD  equ 0x02039830        ; the card whose repeats are running (set after its first run)
SM_AGAIN equ 0x02039834        ; the card to run once more (started by nc_ss_tick)
SM_LEFT  equ 0x02039838        ; byte: runs left after the next one
NC2_CARD equ 0x02039910        ; two-step summon effect (NC_ALIAS2): the card (armed by nc_trigchk)
NC2_Q    equ 0x0203A120        ; 8 words: the player's cards whose second step still waits (several shield triggers in one turn)
GR_N     equ 0x02039920        ; granted abilities: number of record copies (GR_IDS / GR_RECS)
GR_IDS   equ 0x02039924        ; 16 x u16 card ids
GR_RECS  equ 0x02039944        ; 16 x 32-byte card records with the granted bits
ACT_CARD equ 0x02039B4C        ; the card of the last targeted action (nc_actset) - for nc_lookmsg; 0 at an effect's end
EVO_SEEN equ 0x02039E40        ; 82 bytes: 1 = that record's entry as an evolution creature was seen (Copper Locust)
LNB      equ 0x02039EA0        ; 2 bytes: Live and Breathe casts per player this turn
SNB      equ 0x02039EA2        ; 2 bytes: Slash and Burn casts per player this turn
DRAWN    equ 0x02039EA4        ; 2 bytes: cards drawn per player since his last turn start (Gigavrand)
PUTLAT   equ 0x02039EA6        ; byte: 1 = an own "put into the battle zone" / reveal runs (not a summon, not a draw)
ATKLAT   equ 0x02039EA8        ; the attacker whose attack's state 63 ran (Dolzark / Bubble Scarab once per attack)
CD_PEND  equ 0x02039F10        ; Cosmic Darts: the player's shield spell to cast at the next Main idle (nc_ss_tick)
LASTDR   equ 0x02039EAC        ; the last drawn record (a draw that goes on to the shields is not counted)
PW_TURN  equ 0x02039EB0        ; 82 bytes: +n * 1000 power until the end of the turn per record (Bubble Scarab)
TRUCE    equ 0x02039E34        ; 2 bytes: civilization mask per player whose Miraculous Truce runs (until his next turn)
TURNLAT  equ 0x02039E36        ; byte: the mode whose turn-start code ran (once per mana step)
FX_N     equ 0x02039E30        ; byte: the number of cards nc_fxrun code 9 moved (NC_MAXN 0xFE)
ACT_NUM  equ 0x02039E38        ; byte: the action number of the last targeted action (nc_actset)
RNG      equ 0x02039E28        ; nc_rand state
LAST_GY  equ 0x02039E2C        ; u16: the id of the last card moved from a graveyard to a hand (nc_tozone)
EFF_OVR  equ 0x02039E20        ; card, +4 u16 id: nc_effid answers that id for the card (a "trig" card's execution alias)
FORCE    equ 0x02039DC0        ; 82 bytes: 1 + the player whose effect makes that record "attack if able" (until his next turn)
PA_TURN  equ 0x02039D60        ; 82 bytes: "power attacker +n * 1000 until the end of the turn" per record (FX code 6)
SP_RUN   equ 0x02039D50        ; the spell whose "trig" entry runs (nc_st300 code 0x3F; 0 again at the next Main idle)
FX_BUF   equ 0x02039C00        ; nc_fxrun scratch: up to 82 record pointers (0x148 bytes)
TG_LIST  equ 0x02039BAC        ; 4 x (owner, abilities, civilizations, -): Silent Skill grants for this turn
CHK_CARD equ 0x02039BA8        ; the card whose "can its effect run" check runs (nc_trigchk) - for nc_powlim
BROKE    equ 0x02039B54        ; 82 bytes: 1 = that record (a creature) broke a shield this turn (nc_tozone)
SB_ACT   equ 0x02039B50        ; 1 = a Silent Skill shield break runs (nc_st405 -> state 234 ... back to mode 9)
AURA_ANY equ 0x02039B48        ; byte: 1 = a creature with NC_AURA is in a battle zone
NC2_PH   equ 0x02039914        ; byte: 1 = its first step runs, 2 = its second step; +1: 1 = a step runs
YW_DEPTH equ 0x02039840        ; "can't be chosen" wrappers: nesting depth; entry d (1..14) at YW_DEPTH + 8 * d
YW_N     equ 0x020398C0        ; number of swapped records
YW_LIST  equ 0x020398C4        ; up to 8 x (record, its own id u16)

.macro far_jump, at, reg, target
.org at
    ldr  reg, [@@ptr]
    bx   reg
@@ptr:
    .word target + 1
.endmacro

; ------------------------------------------------------------------ hooks
.if readu32(IN, 0x00075748) != 0x47084900
.error "save load hook 0x08075748 is not the English build's far_jump"
.endif
.org 0x0807574C
    .word nc_load + 1

.if readu32(IN, 0x00075804) != 0x20E0B510
.error "0x08075804 is not the original save-all routine"
.endif
    far_jump 0x08075804, r1, nc_save

.if readu32(IN, 0x00040B64) != 0x4657B5F0
.error "0x08040B64 is not the original new-game clear"
.endif
    far_jump 0x08040B64, r3, nc_newgame

; ------------------------------------------------------------------ Link Trade: "does a 40-card deck remain?"
; 0x0806B9F4 (card trade) and 0x08067F64 (deck trade) fill a u16 array of free copies per id, sized for 696 ids. Now
; in LT_CNT with room for ids 0-NC_MAXID.
LT_CNT   equ 0x0203A200        ; 2 * (NC_MAXID + 1) bytes
.if readu32(IN, 0x0006BAC0) != 0x0201F8A4 || readu32(IN, 0x0006BAC8) != 0x2B7 || readu32(IN, 0x00068048) != 0x0201F0CA || readu32(IN, 0x000680A8) != 0x0201F0CA || readu32(IN, 0x00068050) != 0x2B7
.error "Link Trade array literals"
.endif
.if readu32(IN, 0x00067F88) != 0x3F1E1C1F || readu32(IN, 0x00067FDC) != 0x301E1C28 || readu32(IN, 0x00068060) != 0x0201F0AC
.error "Link Trade code"
.endif
.org 0x0806BAC0
    .word LT_CNT
.org 0x0806BAC8
    .word NC_MAXID
.org 0x08068048
    .word LT_CNT
.org 0x08068050
    .word NC_MAXID
.org 0x080680A8
    .word LT_CNT
.org 0x08067F88
    ldr  r7, [0x08068060]                 ; (was the array - 0x1E)
    nop
.org 0x08067FDC
    ldr  r0, [0x08068048]                 ; (was r5 + 0x1E)
    nop

; ------------------------------------------------------------------ card-detail panel of a multicolored card
; The screen setup (0x08045E..-0x0804628x) picks its panel set by the card's DB civilization and class from two
; pointer tables: 0x086ACB24 (10 x tiles, palette) and 0x086ACB74 (10 x map, digits, rarity, set, survivor), read
; through 9 literals, all in that function. Now: its first read calls nc_panel, which copies both tables to PANEL_T
; and puts the card's merged set (NC_PANELID / NC_PANELSETS, build_new.py) into the entry the card will use, loads
; the second civilization's palette into BG palette bank 11 and returns the tile pointer; the other 8 literals
; point at the RAM copy.
PANEL_T  equ 0x0203A000        ; 0x118 bytes: copy of 0x086ACB24 (0x50) + 0x086ACB74 (200); +0x118 PANEL_F (byte)
.if readu32(IN, 0x00045F7C) != 0x086ACB24 || readu32(IN, 0x00045FD8) != 0x086ACB24 || readu32(IN, 0x00046264) != 0x086ACB74
.error "card detail: panel table literals not found"
.endif
.org 0x08045F2C
    ldr  r3, [0x08045F7C]
    bl   @@bx
    b    0x08045F8E
@@bx:
    bx   r3
    mov  r12, r3               ; 0x08045F36: trampoline of the sprite writer call 0x08002FFC -> nc_oam
    ldr  r3, [0x08045F3C]
    bx   r3
    .word nc_oam + 1
; The triggered-effect list index ([0x02010860 + 0x26E], one byte: 256 entries at most; the list has 140 DM3
; entries + one per new card with an effect) becomes 16 bits at TRIG_IX: the 7 literals 0x26E -> TRIG_IX's offset
; and their byte loads / stores -> halfword (the scan counter [sp + 0x28] is 16 bits already).
TRIG_IX  equ 0x0203A11C        ; u16: index of the running entry in the triggered-effect list
TRIG_OFF equ TRIG_IX - 0x02010860
.if readu32(IN, 0x0001C5D4) != 0x26E || readu32(IN, 0x0002070C) != 0x26E || readu32(IN, 0x000207CC) != 0x26E || readu32(IN, 0x00020830) != 0x26E
.error "trigger index literals (1)"
.endif
.if readu32(IN, 0x000209AC) != 0x26E || readu32(IN, 0x00020EBC) != 0x26E || readu32(IN, 0x00021828) != 0x26E
.error "trigger index literals (2)"
.endif
.if readu16(IN, 0x0001C5B4) != 0x7801 || readu32(IN, 0x000206FA) != 0x70027812 || readu16(IN, 0x000207A8) != 0x7801 || readu16(IN, 0x000207F8) != 0x7801
.error "trigger index loads (1)"
.endif
.if readu16(IN, 0x00020980) != 0x7801 || readu16(IN, 0x00020E82) != 0x7802 || readu32(IN, 0x0002180C) != 0x70027812
.error "trigger index loads (2)"
.endif
.org 0x0801C5D4
    .word TRIG_OFF
.org 0x0802070C
    .word TRIG_OFF
.org 0x080207CC
    .word TRIG_OFF
.org 0x08020830
    .word TRIG_OFF
.org 0x080209AC
    .word TRIG_OFF
.org 0x08020EBC
    .word TRIG_OFF
.org 0x08021828
    .word TRIG_OFF
.org 0x0801C5B4
    ldrh r1, [r0]
.org 0x080206FA
    ldrh r2, [r2]
    strh r2, [r0]
.org 0x080207A8
    ldrh r1, [r0]
.org 0x080207F8
    ldrh r1, [r0]
.org 0x08020980
    ldrh r1, [r0]
.org 0x08020E82
    ldrh r2, [r0]
.org 0x0802180C
    ldrh r2, [r2]
    strh r2, [r0]

.if readu32(IN, 0x00002FFC) != 0xFCB0F7FF
.error "0x08002FFC is not the sprite writer call"
.endif
.org 0x08002FFC
    bl   0x08045F36
.org 0x08045F7C
    .word nc_panel + 1
.org 0x08045FD8
    .word PANEL_T
.org 0x0804601C
    .word PANEL_T + 0x50
.org 0x08046070
    .word PANEL_T + 0x50
.org 0x080460F0
    .word PANEL_T + 0x50
.org 0x08046144
    .word PANEL_T + 0x50
.org 0x080461AC
    .word PANEL_T + 0x50
.org 0x08046200
    .word PANEL_T + 0x50
.org 0x08046264
    .word PANEL_T + 0x50

; ------------------------------------------------------------------ password NEWCARDS (table entry 89 -> reward 0x2A)
; Repeatable (no used flag): 4 more copies of every new card each time (counts stay capped at 9).
PW_INDEX  equ readu32(IN, 0x0004CF74)   ; the English build's pw_index (+1)
OLD_CARDS equ readu32(IN, 0x0004D164)   ; the English build's old_cards (+1)
.if readu32(IN, 0x007BB4C4) != 0 || readu32(IN, 0x007BB4C8) != 0
.error "password table entry 89 is not empty"
.endif
.org 0x087BB4C4                          ; entry 89: "NEWCARDS " + c (byte 0x13), chars at c & 7
    .byte 0x4E + 0x70, 0x45 + 0x70, 0x57 + 0x70, 0x43 + 0x70, 0x41 + 0x70, 0x52 + 0x70, 0x44 + 0x70, 0x53 + 0x70
    .byte 0x20 + 0x70, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x70
.org 0x0804CF74
    .word nc_pw_index + 1
.org 0x0804D164
    .word nc_reward + 1

; ------------------------------------------------------------------ effect ids (new cards reuse DM3 effect code)
; 0x0802F7C8 = the engine's effect-id routine (record -> card id; card 668 copies another creature's id), called by
; most card-id dispatchers (jump tables and compare chains). Replaced by nc_effid, which also maps a new card's id
; to the DM3 card whose effect it copies (NC_ALIAS table, build_new.py). The freed bytes hold trampolines for three
; direct loads (ldrh rX, [rY, #0x18]) that feed other dispatchers; at each of them r1 is free (written next).
.if readu32(IN, 0x0002F7C8) != 0x1C02B500 || readu32(IN, 0x0002F7CC) != 0x20A78B11
.error "0x0802F7C8 is not the original effect-id routine"
.endif
.if readu16(IN, 0x0002D1D2) != 0x8B00 || readu16(IN, 0x0002D1D4) != 0x1C01
.error "0x0802D1D2: unexpected code"
.endif
.if readu16(IN, 0x0002DF9C) != 0x8B00 || readu16(IN, 0x0002DF9E) != 0x1C01
.error "0x0802DF9C: unexpected code"
.endif
.if readu16(IN, 0x0002EF98) != 0x8B21 || readu16(IN, 0x0002EF9A) != 0x29E5
.error "0x0802EF98: unexpected code"
.endif
.org 0x0802F7C8
    ldr  r3, [@@p0]
    bx   r3
@@p0:
    .word nc_effid + 1
tramp_a:                                 ; from 0x0802D1D2 (switch 0x0802D1EC)
    ldr  r1, [@@pa]
    bx   r1
@@pa:
    .word nc_stub_a + 1
tramp_b:                                 ; from 0x0802DF9C (switch 0x0802DFB4)
    ldr  r1, [@@pb]
    bx   r1
@@pb:
    .word nc_stub_a + 1                  ; same code: ldrh r0, [r0, #0x18]; adds r1, r0, #0
tramp_c:                                 ; from 0x0802EF98 (compare chain of 0x0802EF48)
    ldr  r1, [@@pc]
    bx   r1
@@pc:
    .word nc_stub_c + 1
tramp_d:                                 ; from 0x080309C0 (power attacker amounts: compare chain of 0x080309A8)
    ldr  r1, [@@pd]
    bx   r1
@@pd:
    .word nc_stub_d + 1
tramp_dv:                                 ; from 0x08032E52 (Dava Torey: "discarded in the opponent's turn" flag)
    ldr  r1, [@@pe]
    bx   r1
@@pe:
    .word nc_stub_dv + 1
.if . > 0x0802F7FC
.error "effect-id trampolines overflow"
.endif
.org 0x0802D1D2
    bl   tramp_a
.org 0x0802DF9C
    bl   tramp_b
.org 0x0802EF98
    bl   tramp_c
.if readu16(IN, 0x000309C0) != 0x8B31 || readu16(IN, 0x000309C2) != 0x480C
.error "0x080309C0: unexpected code"
.endif
.org 0x080309C0
    bl   tramp_d

; 0x08032E28 marks a Dava Torey (371) in a hand for "put into the battle zone instead" when a DM3 discard effect
; hits it in the opponent's turn. It compared the physical card id; now the effect id (new cards with effect 371).
.if readu16(IN, 0x00032E52) != 0x8B11 || readu16(IN, 0x00032E54) != 0x4809 || readu32(IN, 0x00032E7C) != 0x173
.error "0x08032E52: unexpected code"
.endif
.org 0x08032E52
    bl   tramp_dv
; 0x08032850 (a marked card reaches the graveyard: which replacement) reads the physical id as well; same trampoline,
; the stub tells the two sites apart by lr and answers 371 here only for a card with effect 371.
.if readu16(IN, 0x00032870) != 0x8B19 || readu16(IN, 0x00032872) != 0x29BD
.error "0x08032870: unexpected code"
.endif
.org 0x08032870
    bl   tramp_dv

; 0x080353DC: record -> index of its card id in the u16 list 0x08213C9E (0xFFFF-terminated; the index means
; something to its callers, so the list cannot grow) or 0xFF. Replaced: the same search with the effect id.
.if readu32(IN, 0x000353DC) != 0x1C04B510 || readu32(IN, 0x000353EC) != 0x42A18B24
.error "0x080353DC is not the original list-index routine"
.endif
    far_jump 0x080353DC, r3, nc_listidx

; 0x0803F25C (24 callers): copy card id r0's short name to 0x020108E5, picking one of the three short-name tables
; by id range itself (ids 768+ would read past the third). Replaced: message 0x4400 + id through the bank table.
.if readu32(IN, 0x0003F25C) != 0x0400B530 || readu32(IN, 0x0003F260) != 0x490C0C02
.error "0x0803F25C is not the original short-name routine"
.endif
    far_jump 0x0803F25C, r3, nc_shortname


; ------------------------------------------------------------------ multicolored cards (NC_MULTI: civilization mask
; per id 697..NC_MAXID, 0 = one civilization = card DB byte 0). Rules: a multicolored card counts as each of its
; civilizations when it pays mana, needs mana of every one of them, and enters the mana zone tapped.
.if readu32(IN, 0x0002D174) != 0xB082B570 || readu32(IN, 0x000332F0) != 0x0600B5F0 || readu32(IN, 0x00027D74) != 0x1C04B5F0
.error "multicolor: unexpected code at 0x0802D174 / 0x080332F0 / 0x08027D74"
.endif
.if readu16(IN, 0x0002D148) != 0x2101 || readu16(IN, 0x0002D14A) != 0x7800 || readu16(IN, 0x0002D14C) != 0x4081
.error "multicolor: unexpected code at 0x0802D148"
.endif
.if readu16(IN, 0x00007E00) != 0x7801 || readu16(IN, 0x00007E02) != 0x2020 || readu16(IN, 0x00007E08) != 0x0600
.error "multicolor: unexpected code at 0x08007E00"
.endif
; 0x0802D174 (record -> 1 civilization missing / 2 not enough mana / 3 can pay) -> nc_paycheck; its freed bytes hold
; the trampoline for the mask builder 0x0802D104 (at 0x0802D144: the mana card's civilization bit -> its mask)
    far_jump 0x0802D174, r3, nc_paycheck
tramp_e:
    ldr  r1, [@@pe]
    bx   r1
@@pe:
    .word nc_civmask + 1
.org 0x0802D144
    bl   tramp_e                          ; r0 = id -> r0 = civilization mask
    mov  r1, r0
    nop
    nop
; 0x080332F0 (zone, civ: a card selected for payment has that civilization) -> nc_hascivsel; trampoline for the
; payment step 0x08007DFA (the card's civilization is covered) -> nc_civpaid (every civilization of the card)
    far_jump 0x080332F0, r3, nc_hascivsel
tramp_f:
    ldr  r1, [@@pf]
    bx   r1
@@pf:
    .word nc_civpaid + 1
.org 0x08007DFC
    bl   tramp_f                          ; r0 = id -> r0 = 1 if covered
    nop
    nop
    nop
    nop
; 0x08027D74 (record, zone: move a card) -> nc_tozone (the same, then multicolored cards in a mana zone are tapped)
    far_jump 0x08027D74, r3, nc_tozone


; ------------------------------------------------------------------ Wave Striker (NC_WS: per id 697..NC_MAXID 0 = no,
; 0xFF = Wave Striker, 1..254 = Wave Striker with an upgraded record NC_WSREC + 32 * (n - 1)). The ability works while
; the owner has 3 or more Wave Striker creatures in the battle zone (the card itself included).
.if readu32(IN, 0x00038A68) != 0x0AC00400 || readu32(IN, 0x0002DF90) != 0xB081B570
.error "Wave Striker: unexpected code at 0x08038A68 / 0x0802DF90"
.endif
; 0x08038A68 (id -> card record; 251 callers) -> nc_dbrec
    far_jump 0x08038A68, r1, nc_dbrec
; 0x0802DF90 (record -> can its triggered effect run; before e.g. the enter effect 0x0802063A) -> nc_trigchk
    far_jump 0x0802DF90, r3, nc_trigchk
; 0x08032FCC (record -> its graveyard, a creature with its evolution stack; 6 callers + 0x08027F24) -> nc_gyhook:
; Mystic Magician, Lamiel, Slash and Burn
.if readu32(IN, 0x00032FCC) != 0x1C04B5F0 || readu32(IN, 0x00009898) != 0x0800C680 || readu32(IN, 0x00021298) != 0xFA38F019
.error "graveyard hook / state 63 entry / Glena Vuele count call changed"
.endif
    far_jump 0x08032FCC, r1, nc_gyhook
ST63     equ readu32(IN, 0x00009898)    ; state 63's handler (an attack: the attacker and its target are set)
.org 0x08009898
    .word nc_st63
.org 0x08021298
    bl   tramp_th                         ; was bl 0x0803A70C(602 Glena Vuele, 8 | the trigger user's opponent, &n)


; ------------------------------------------------------------------ Silent Skill (NC_SS: per id 697..NC_MAXID 1 = yes)
; Start of turn, untap step (state 43, 0x0800B30A untaps the next tapped card r7): a tapped Silent Skill creature of
; the player in the battle zone stays tapped and is queued (SS_PEND). When the duel's idle task (0x080076FC) runs in
; the Main step (mode [0x02010901] = 3; started in the Mana step, the effect's return would skip the mana charge;
; started from inside 0x08025744 a deck search hangs) the first queued card's effect starts as a triggered effect
; (state 400 with the card at [0x02010860 + 0xB8]; its own trigger-list entry, spec "trig"). nc_trigchk lets a
; Silent Skill card's trigger run only then (SS_CUR), not when it is summoned. "Don't use" (state 404 -> 406 through
; 0x08021852) untaps the creature. AI creatures untap normally.
.if readu16(IN, 0x0000B30A) != 0x2101
.error "Silent Skill: unexpected code at 0x0800B30A"
.endif
.org 0x08033300
tramp_g:
    ldr  r1, [@@pg]
    bx   r1
@@pg:
    .word nc_ss_untap + 1
tramp_i:
    ldr  r1, [@@pi]
    bx   r1
@@pi:
    .word nc_ss_406 + 1
tramp_j:
    ldr  r1, [@@pj]
    bx   r1
@@pj:
    .word nc_ss_done + 1
.if . > 0x08033328
.error "Silent Skill trampolines overflow"
.endif
.org 0x0800B30A
    bl   tramp_g                          ; r0 = r7 = tapped card -> untap it or queue its Silent Skill
    nop
.if readu32(IN, 0x000076FC) != 0x4657B5F0 || readu32(IN, 0x00007700) != 0x4645464E
.error "Silent Skill: 0x080076FC is not the idle task"
.endif
.org 0x08009DF0                          ; state table 0x080097AC: state 405 (a triggered effect after "Use")
    .word nc_st405
.if readu32(IN, 0x00009C4C) != 0x08018814
.error "state table entry of state 300 moved"
.endif
.org 0x08009C4C                          ; state 300 (an effect / a spell resolves: switch on the effect id)
    .word nc_st300
.if readu32(IN, 0x00009C58) != 0x0801B394
.error "state table entry of state 303 moved"
.endif
.org 0x08009C58                          ; state 303 (the marked cards move)
    .word nc_st303
; spell numbers (in the old triggered-effect list 0x08213418, unused since build_new.py moved it): case 524 of the
; spell switch 0x0801A616 (one creature +2000 until the end of the turn: counter step 0x100000 in +0x24 bits 20-23)
; and case 120 / 479 of 0x0801886E (deck search: filter [sp + 0xC] = 1 creature) -> the card's own step / filter
.org 0x08213418
tramp_spv:
    ldr  r1, [@@pv]
    bx   r1
@@pv:
    .word nc_spstep + 1
tramp_spf:
    ldr  r0, [@@pf]
    bx   r0
@@pf:
    .word nc_spfilt + 1
tramp_nt:                                 ; from 0x0800B5EE (state 51: does the spell need a target?)
    ldr  r1, [@@pnt]
    bx   r1
.align 4
@@pnt:
    .word nc_needtgt + 1
tramp_lk3:                                ; from 0x0801A0F8 (Garatyano's "top 3 cards": movs r1, #3; strb r1, [r0])
    push {r0, r2, r3, lr}
    mov  r3, #3
    b    tramp_lk
tramp_lk4:                                ; from 0x0801A0EA (Submarine Project's "top 4 cards")
    push {r0, r2, r3, lr}
    mov  r3, #4
tramp_lk:
    ldr  r2, [@@plk]
    bx   r2
.align 4
@@plk:
    .word nc_lookn + 1
tramp_cm:                                 ; from 0x08015568 (r7 = the CPU's pick)
    ldr  r0, [@@pcm]
    bx   r0
.align 4
@@pcm:
    .word nc_cpumark + 1
tramp_tf:                                 ; from 0x080081A4 (the target filter switch; r5 = the candidate)
    ldr  r0, [@@ptf]
    bx   r0
.align 4
@@ptf:
    .word nc_tfilt + 1
tramp_th:                                 ; from 0x08021298 (a shield trigger was used: Turtle Horn)
    ldr  r3, [@@pth]
    bx   r3
.align 4
@@pth:
    .word nc_thorn + 1
.org 0x0801B1F6
    bl   tramp_spv                        ; was movs r1, #0x80; lsls r1, #13
.org 0x08019F54
    bl   tramp_spf                        ; was movs r0, #1; strb r0, [r3]
.if readu32(IN, 0x000081A4) != 0x30354648
.error "target filter switch 0x080081A4 changed"
.endif
.org 0x080081A4
    bl   tramp_tf                         ; was mov r0, sb; adds r0, #0x35
.org 0x0800B5EE
    bl   tramp_nt                         ; was bl 0x08035410 (r0 = the spell's record)
.if readu32(IN, 0x00016446) != 0xFFE3F01E || readu32(IN, 0x00017BA0) != 0xFC36F01D
.error "0x08016446 / 0x08017BA0 are not calls of 0x08035410"
.endif
.org 0x08016446
    bl   tramp_nt                         ; the AI's cast (state 216): the same check and SP_RUN reset
.org 0x08017BA0
    bl   tramp_nt                         ; a shield trigger's cast
.if readu32(IN, 0x0002116A) != 0xF951F014
.error "0x0802116A is not a call of 0x08035410"
.endif
.org 0x0802116A
    bl   tramp_nt                         ; a broken shield's trigger cast (state 454)
.if readu32(IN, 0x00009A14) != 0x080131C4 || readu32(IN, 0x00015568) != 0x21406878
.error "state 158 entry / 0x08015568 changed"
.endif
.org 0x08009A14                          ; state 158 (choose the targets)
    .word nc_st158
ST223    equ readu32(IN, 0x00009B18)    ; state 223's handler
.org 0x08009B18                          ; state 223 (back from the target choice)
    .word nc_st223
.org 0x08015568
    bl   tramp_cm                         ; was ldr r0, [r7, #4]; movs r1, #0x40 (state 161: the CPU's pick is marked)
.org 0x0801A0EA
    bl   tramp_lk4
.org 0x0801A0F8
    bl   tramp_lk3
    far_jump 0x0802683C, r3, nc_filt      ; a search filter: 0x40 + civilizations = a creature of them (own)
    far_jump 0x0803528C, r3, nc_actset    ; targeted action setup: + the card's own "up to" limit (NC_MAXN)
    far_jump 0x08034FD0, r3, nc_entsick   ; a creature enters the battle zone: summoning sickness unless speed attacker
    far_jump 0x080076FC, r3, nc_ss_tick   ; the duel's idle task (states 0-3), once per frame
.if readu32(IN, 0x0002184E) != 0x004020CB || readu32(IN, 0x00021852) != 0xFF41F003
.error "Silent Skill: unexpected code at 0x0802184E"
.endif
.org 0x08021852
    bl   tramp_i                          ; set_state(406): a triggered effect was not used ("Don't use")
.if readu16(IN, 0x000370CE) != 0x2003
.error "Silent Skill: unexpected code at 0x080370CE"
.endif
.org 0x080370D0
    bl   tramp_j                          ; set_state(3): a triggered effect returns to idle

; ------------------------------------------------------------------ message substitution (NC_MSGSUB: u16 triples
; card id, DM3 message id, own message id; 0-terminated). 0x08003B9C (message id -> text pointer, 14 callers) ->
; nc_lookmsg: while the current effect card ([0x02010918]) is a new card with an entry for that message, its own text
; (e.g. Vorg's Engine: "Destroyed creatures ... 2000 or less" instead of Vampire Silphy's 3000).
.if readu32(IN, 0x00003B9C) != 0x0A014A05 || readu32(IN, 0x00003BA0) != 0x18890089
.error "0x08003B9C is not the message lookup"
.endif
    far_jump 0x08003B9C, r2, nc_lookmsg

; ------------------------------------------------------------------ extra turns (Bombazar, Dragon of Destiny)
; DM3's turn change (0x0800F6B2, both players): the byte [0x02010860 + 0x335] counts extra turns (Balesk Baj 638 adds
; 1 at 0x08023894); when it is not 0 it goes down by 1, the player whose turn ends takes the next turn too, and
; [+0x260] |= 8. The byte's two top bits are Bombazar's now (nc_xturn / nc_xtchg): bit 7 = the next extra turn is
; Bombazar's, bit 6 = the turn that runs is that extra turn: at its end its player loses the duel.
.if readu32(IN, 0x0000F6B4) != 0x78081899 || readu32(IN, 0x0000F6B8) != 0xD00E2800
.error "0x0800F6B4 is not the extra-turn counter of the turn change"
.endif
    far_jump 0x0800F6B4, r2, nc_xtchg


; ------------------------------------------------------------------ "can't be chosen" (NC_UNTGT, e.g. Yuliana)
; DM3 keeps Petrova (id 601) out of the opponent's choices by comparing record ids with 601 in these routines
; (zone counts / lists that take 601 as the excluded id, and AI loops holding 601 in a register). Each is
; wrapped (nc_ywrap): while it runs, every NC_UNTGT card in a battle zone has id 601, restored afterwards.
; Stub (12 bytes): push {r3}; ldr r3, =copy; bx r3. The copy runs the 6 replaced instructions, then F + 12.
.if readu32(IN, 0x0003A250) != 0x1C14B5F0 || readu32(IN, 0x0003A254) != 0x0E060600 || readu32(IN, 0x0003A258) != 0x0C0F0409
.error "0x0803A250 changed ('can't be chosen' wrapper)"
.endif
.org 0x0803A250
    push {r3}
    ldr  r3, [nc_ys_803A250]
    bx   r3
    nop
nc_ys_803A250:
    .word nc_yc_803A250 + 1
.if readu32(IN, 0x0003A2C4) != 0x1C14B5F0 || readu32(IN, 0x0003A2C8) != 0x0E060600 || readu32(IN, 0x0003A2CC) != 0x0C0F0409
.error "0x0803A2C4 changed ('can't be chosen' wrapper)"
.endif
.org 0x0803A2C4
    push {r3}
    ldr  r3, [nc_ys_803A2C4]
    bx   r3
    nop
nc_ys_803A2C4:
    .word nc_yc_803A2C4 + 1
.if readu32(IN, 0x0003A3BC) != 0x464FB5F0 || readu32(IN, 0x0003A3C0) != 0xB4C04646 || readu32(IN, 0x0003A3C4) != 0x4691B081
.error "0x0803A3BC changed ('can't be chosen' wrapper)"
.endif
.org 0x0803A3BC
    push {r3}
    ldr  r3, [nc_ys_803A3BC]
    bx   r3
    nop
nc_ys_803A3BC:
    .word nc_yc_803A3BC + 1
.if readu32(IN, 0x0003A450) != 0x4647B5F0 || readu32(IN, 0x0003A454) != 0x1C15B480 || readu32(IN, 0x0003A458) != 0x0E070600
.error "0x0803A450 changed ('can't be chosen' wrapper)"
.endif
.org 0x0803A450
    push {r3}
    ldr  r3, [nc_ys_803A450]
    bx   r3
    nop
nc_ys_803A450:
    .word nc_yc_803A450 + 1
.if readu32(IN, 0x0003A4D8) != 0x464FB5F0 || readu32(IN, 0x0003A4DC) != 0xB4C04646 || readu32(IN, 0x0003A4E0) != 0x4691B081
.error "0x0803A4D8 changed ('can't be chosen' wrapper)"
.endif
.org 0x0803A4D8
    push {r3}
    ldr  r3, [nc_ys_803A4D8]
    bx   r3
    nop
nc_ys_803A4D8:
    .word nc_yc_803A4D8 + 1
.if readu32(IN, 0x0003A578) != 0x464FB5F0 || readu32(IN, 0x0003A57C) != 0xB4C04646 || readu32(IN, 0x0003A580) != 0x06001C1D
.error "0x0803A578 changed ('can't be chosen' wrapper)"
.endif
.org 0x0803A578
    push {r3}
    ldr  r3, [nc_ys_803A578]
    bx   r3
    nop
nc_ys_803A578:
    .word nc_yc_803A578 + 1
.if readu32(IN, 0x0003B600) != 0x464FB5F0 || readu32(IN, 0x0003B604) != 0xB4C04646 || readu32(IN, 0x0003B608) != 0x4691B081
.error "0x0803B600 changed ('can't be chosen' wrapper)"
.endif
.org 0x0803B600
    push {r3}
    ldr  r3, [nc_ys_803B600]
    bx   r3
    nop
nc_ys_803B600:
    .word nc_yc_803B600 + 1
.if readu32(IN, 0x00026FC8) != 0x0600B5F0 || readu32(IN, 0x00026FCC) != 0x04090E06 || readu32(IN, 0x00026FD0) != 0x468C0C09
.error "0x08026FC8 changed ('can't be chosen' wrapper)"
.endif
.org 0x08026FC8
    push {r3}
    ldr  r3, [nc_ys_8026FC8]
    bx   r3
    nop
nc_ys_8026FC8:
    .word nc_yc_8026FC8 + 1
.if readu32(IN, 0x000334B0) != 0x464FB5F0 || readu32(IN, 0x000334B4) != 0xB4C04646 || readu32(IN, 0x000334B8) != 0x0E000600
.error "0x080334B0 changed ('can't be chosen' wrapper)"
.endif
.org 0x080334B0
    push {r3}
    ldr  r3, [nc_ys_80334B0]
    bx   r3
    nop
nc_ys_80334B0:
    .word nc_yc_80334B0 + 1
.if readu32(IN, 0x00037D18) != 0x464FB5F0 || readu32(IN, 0x00037D1C) != 0xB4C04646 || readu32(IN, 0x00037D20) != 0x1C05B082
.error "0x08037D18 changed ('can't be chosen' wrapper)"
.endif
.org 0x08037D18
    push {r3}
    ldr  r3, [nc_ys_8037D18]
    bx   r3
    nop
nc_ys_8037D18:
    .word nc_yc_8037D18 + 1
.if readu32(IN, 0x00037DC0) != 0x464FB5F0 || readu32(IN, 0x00037DC4) != 0xB4C04646 || readu32(IN, 0x00037DC8) != 0x0600B083
.error "0x08037DC0 changed ('can't be chosen' wrapper)"
.endif
.org 0x08037DC0
    push {r3}
    ldr  r3, [nc_ys_8037DC0]
    bx   r3
    nop
nc_ys_8037DC0:
    .word nc_yc_8037DC0 + 1
.if readu32(IN, 0x00037F6C) != 0x464FB5F0 || readu32(IN, 0x00037F70) != 0xB4C04646 || readu32(IN, 0x00037F74) != 0x1C0D4680
.error "0x08037F6C changed ('can't be chosen' wrapper)"
.endif
.org 0x08037F6C
    push {r3}
    ldr  r3, [nc_ys_8037F6C]
    bx   r3
    nop
nc_ys_8037F6C:
    .word nc_yc_8037F6C + 1


; ------------------------------------------------------------------ multicolor: civilization checks
; DM3's generic "card of civilization C" tests (count / choose / skip cards of a civilization held in r7, r8,
; sb or [sp, #4]: bl 0x08038A68; ldrb r0, [r0]; cmp r0, rC) -> bl tramp_c*: nc_civis_* sets Z when the card has
; civilization C among all of its civilizations (nc_civmask). The trampolines use the rest of the freed
; 0x0802D174 (0x0802D184-0x0802D1C7).
.org 0x0802D184
tramp_cr7:
    push {r1}
    ldr  r1, [@@pr7]
    bx   r1
    nop
@@pr7:
    .word nc_civis_r7 + 1
tramp_cr8:
    push {r1}
    ldr  r1, [@@pr8]
    bx   r1
    nop
@@pr8:
    .word nc_civis_r8 + 1
tramp_cr9:
    push {r1}
    ldr  r1, [@@pr9]
    bx   r1
    nop
@@pr9:
    .word nc_civis_r9 + 1
tramp_cr1:
    push {r1}
    ldr  r1, [@@pr1]
    bx   r1
    nop
@@pr1:
    .word nc_civis_r1 + 1
.if . > 0x0802D1C8
.error "civilization trampolines overflow"
.endif
.if readu32(IN, 0x000349C2) != 0xF851F004 || readu32(IN, 0x000349C6) != 0x42B87800
.error "civilization check: unexpected code at 0x080349C2"
.endif
.org 0x080349C2
    bl   tramp_cr7
    nop
    nop
.if readu32(IN, 0x0003ADF0) != 0xFE3AF7FD || readu32(IN, 0x0003ADF4) != 0x42B87800
.error "civilization check: unexpected code at 0x0803ADF0"
.endif
.org 0x0803ADF0
    bl   tramp_cr7
    nop
    nop
.if readu32(IN, 0x0003B140) != 0xFC92F7FD || readu32(IN, 0x0003B144) != 0x42B87800
.error "civilization check: unexpected code at 0x0803B140"
.endif
.org 0x0803B140
    bl   tramp_cr7
    nop
    nop
.if readu32(IN, 0x0003B1B0) != 0xFC5AF7FD || readu32(IN, 0x0003B1B4) != 0x42B87800
.error "civilization check: unexpected code at 0x0803B1B0"
.endif
.org 0x0803B1B0
    bl   tramp_cr7
    nop
    nop
.if readu32(IN, 0x0003B2CC) != 0xFBCCF7FD || readu32(IN, 0x0003B2D0) != 0x42B87800
.error "civilization check: unexpected code at 0x0803B2CC"
.endif
.org 0x0803B2CC
    bl   tramp_cr7
    nop
    nop
.if readu32(IN, 0x000399AC) != 0xF85CF7FF || readu32(IN, 0x000399B0) != 0x45407800
.error "civilization check: unexpected code at 0x080399AC"
.endif
.org 0x080399AC
    bl   tramp_cr8
    nop
    nop
.if readu32(IN, 0x00039BE4) != 0xFF40F7FE || readu32(IN, 0x00039BE8) != 0x45407800
.error "civilization check: unexpected code at 0x08039BE4"
.endif
.org 0x08039BE4
    bl   tramp_cr8
    nop
    nop
.if readu32(IN, 0x00039E96) != 0xFDE7F7FE || readu32(IN, 0x00039E9A) != 0x45407800
.error "civilization check: unexpected code at 0x08039E96"
.endif
.org 0x08039E96
    bl   tramp_cr8
    nop
    nop
.if readu32(IN, 0x00039F1A) != 0xFDA5F7FE || readu32(IN, 0x00039F1E) != 0x45407800
.error "civilization check: unexpected code at 0x08039F1A"
.endif
.org 0x08039F1A
    bl   tramp_cr8
    nop
    nop
.if readu32(IN, 0x0003B6D0) != 0xF9CAF7FD || readu32(IN, 0x0003B6D4) != 0x45407800
.error "civilization check: unexpected code at 0x0803B6D0"
.endif
.org 0x0803B6D0
    bl   tramp_cr8
    nop
    nop
.if readu32(IN, 0x0003A156) != 0xFC87F7FE || readu32(IN, 0x0003A15A) != 0x45487800
.error "civilization check: unexpected code at 0x0803A156"
.endif
.org 0x0803A156
    bl   tramp_cr9
    nop
    nop
.if readu32(IN, 0x0003A5E2) != 0xFA41F7FE || readu32(IN, 0x0003A5E6) != 0x45487800
.error "civilization check: unexpected code at 0x0803A5E2"
.endif
.org 0x0803A5E2
    bl   tramp_cr9
    nop
    nop
.if readu32(IN, 0x00035F8E) != 0xFD6BF002 || readu32(IN, 0x00035F92) != 0x99017800 || readu16(IN, 0x00035F96) != 0x4288
.error "civilization check: unexpected code at 0x08035F8E"
.endif
.org 0x08035F8E
    ldr  r1, [sp, #4]
    bl   tramp_cr1
    nop
    nop


; ------------------------------------------------------------------ card file: pages 10-14 (new cards)
; The translation (oldcards_p2.asm) has 10 pages and the struct at 0x02028000 (grid u16[10][18][10] at +0x0A, then
; cursor column 0xE1A, row 0xE1C, card for the detail screen 0xE1E, cleared 0xE20 bytes; our CF_LABELMAP behind).
; Now 15 pages: the grid grows by 5 * 360 bytes, the fields behind it move by 0x708, the page wraps at 14, the
; cell / label tables grow (build_new.py), and nc_cf_page_hook (a copy of cf_page_hook) loads pages 5-14.
NCF_STRUCT equ 0x02028000
NCF_COL equ 0x1522
NCF_ROW equ 0x1524
NCF_RET equ 0x1526
NCF_LABELMAP equ 0x1528
.if readu32(IN, 0x000573A0) != 0x00000E1A
.error "card file: unexpected word at 0x080573A0"
.endif
.org 0x080573A0
    .word NCF_COL
.if readu32(IN, 0x00057420) != 0x00000E1A
.error "card file: unexpected word at 0x08057420"
.endif
.org 0x08057420
    .word NCF_COL
.if readu32(IN, 0x0005746C) != 0x00000E1A
.error "card file: unexpected word at 0x0805746C"
.endif
.org 0x0805746C
    .word NCF_COL
.if readu32(IN, 0x000574CC) != 0x00000E1A
.error "card file: unexpected word at 0x080574CC"
.endif
.org 0x080574CC
    .word NCF_COL
.if readu32(IN, 0x0005752C) != 0x00000E1A
.error "card file: unexpected word at 0x0805752C"
.endif
.org 0x0805752C
    .word NCF_COL
.if readu32(IN, 0x00057588) != 0x00000E1A
.error "card file: unexpected word at 0x08057588"
.endif
.org 0x08057588
    .word NCF_COL
.if readu32(IN, 0x0005763C) != 0x00000E1A
.error "card file: unexpected word at 0x0805763C"
.endif
.org 0x0805763C
    .word NCF_COL
.if readu32(IN, 0x0005770C) != 0x00000E1A
.error "card file: unexpected word at 0x0805770C"
.endif
.org 0x0805770C
    .word NCF_COL
.if readu32(IN, 0x000577C4) != 0x00000E1A
.error "card file: unexpected word at 0x080577C4"
.endif
.org 0x080577C4
    .word NCF_COL
.if readu32(IN, 0x000578AC) != 0x00000E1A
.error "card file: unexpected word at 0x080578AC"
.endif
.org 0x080578AC
    .word NCF_COL
.if readu32(IN, 0x000579A4) != 0x00000E1A
.error "card file: unexpected word at 0x080579A4"
.endif
.org 0x080579A4
    .word NCF_COL
.if readu32(IN, 0x00057ADC) != 0x00000E1A
.error "card file: unexpected word at 0x08057ADC"
.endif
.org 0x08057ADC
    .word NCF_COL
.if readu32(IN, 0x00057D68) != 0x00000E1A
.error "card file: unexpected word at 0x08057D68"
.endif
.org 0x08057D68
    .word NCF_COL
.if readu32(IN, 0x00057EF0) != 0x00000E1A
.error "card file: unexpected word at 0x08057EF0"
.endif
.org 0x08057EF0
    .word NCF_COL
.if readu32(IN, 0x000573A4) != 0x00000E1C
.error "card file: unexpected word at 0x080573A4"
.endif
.org 0x080573A4
    .word NCF_ROW
.if readu32(IN, 0x00057424) != 0x00000E1C
.error "card file: unexpected word at 0x08057424"
.endif
.org 0x08057424
    .word NCF_ROW
.if readu32(IN, 0x00057470) != 0x00000E1C
.error "card file: unexpected word at 0x08057470"
.endif
.org 0x08057470
    .word NCF_ROW
.if readu32(IN, 0x000574D0) != 0x00000E1C
.error "card file: unexpected word at 0x080574D0"
.endif
.org 0x080574D0
    .word NCF_ROW
.if readu32(IN, 0x00057528) != 0x00000E1C
.error "card file: unexpected word at 0x08057528"
.endif
.org 0x08057528
    .word NCF_ROW
.if readu32(IN, 0x00057584) != 0x00000E1C
.error "card file: unexpected word at 0x08057584"
.endif
.org 0x08057584
    .word NCF_ROW
.if readu32(IN, 0x00057644) != 0x00000E1C
.error "card file: unexpected word at 0x08057644"
.endif
.org 0x08057644
    .word NCF_ROW
.if readu32(IN, 0x00057714) != 0x00000E1C
.error "card file: unexpected word at 0x08057714"
.endif
.org 0x08057714
    .word NCF_ROW
.if readu32(IN, 0x00057EF8) != 0x00000E1C
.error "card file: unexpected word at 0x08057EF8"
.endif
.org 0x08057EF8
    .word NCF_ROW
.if readu32(IN, 0x00057A44) != 0x00000E1E
.error "card file: unexpected word at 0x08057A44"
.endif
.org 0x08057A44
    .word NCF_RET
.if readu32(IN, 0x00057A7C) != 0x00000E1E
.error "card file: unexpected word at 0x08057A7C"
.endif
.org 0x08057A7C
    .word NCF_RET
.if readu32(IN, 0x0005805C) != 0x00000E1E
.error "card file: unexpected word at 0x0805805C"
.endif
.org 0x0805805C
    .word NCF_RET
.if readu32(IN, 0x00058058) != 0x05000388
.error "card file: unexpected word at 0x08058058"
.endif
.org 0x08058058
    .word 0x05000000 + NCF_LABELMAP / 4
.if readu32(IN, 0x0005714C) != 0x08B16000
.error "card file: unexpected word at 0x0805714C"
.endif
.org 0x0805714C
    .word NC_CFGRID
.if readu32(IN, 0x000571FC) != 0x08B16E10
.error "card file: unexpected word at 0x080571FC"
.endif
.org 0x080571FC
    .word NC_CFCELLS
.if readu32(IN, 0x00057278) != 0x08B16E10
.error "card file: unexpected word at 0x08057278"
.endif
.org 0x08057278
    .word NC_CFCELLS
.if readu16(IN, 0x00057212) != 0x2114
.error "card file: unexpected code at 0x08057212"
.endif
.org 0x08057212
    .halfword 0x211E
.if readu32(IN, 0x000572D8) != 0x08B16E40
.error "card file: unexpected word at 0x080572D8"
.endif
.org 0x080572D8
    .word NC_CFLABELS
.if readu32(IN, 0x00057310) != 0x08B16E40
.error "card file: unexpected word at 0x08057310"
.endif
.org 0x08057310
    .word NC_CFLABELS
.if readu32(IN, 0x00057D60) != 0x08B16E40
.error "card file: unexpected word at 0x08057D60"
.endif
.org 0x08057D60
    .word NC_CFLABELS
.if readu16(IN, 0x000572A0) != 0x210A
.error "card file: unexpected code at 0x080572A0"
.endif
.org 0x080572A0
    .halfword 0x210F
.if readu16(IN, 0x00057B78) != 0x2809
.error "card file: unexpected code at 0x08057B78"
.endif
.org 0x08057B78
    .halfword 0x280E
.if readu16(IN, 0x00057B7C) != 0x3809
.error "card file: unexpected code at 0x08057B7C"
.endif
.org 0x08057B7C
    .halfword 0x380E
.if readu16(IN, 0x00057B96) != 0x3109
.error "card file: unexpected code at 0x08057B96"
.endif
.org 0x08057B96
    .halfword 0x310E
.if readu32(IN, 0x00057188) != 0x087BB551
.error "card file: unexpected word at 0x08057188"
.endif
.org 0x08057188
    .word nc_cf_page_hook + 1

; ------------------------------------------------------------------ multicolor: two colours on the small duel cards
; 0x08038B84(card record, buffer) builds a card's map entries for the duel (2 x 4 x 4 u16: frame from a template per
; civilization, 0x08259A90 creatures / 0x08259D10 spells, cost / power digits with palette bank civilization + 6;
; one caller, 0x080392C2, which then copies them to the BG maps, turned for the opponent's cards). nc_cardframe runs
; it, then a multicolored card's cells get the palette bank of the civilization the pattern nc_cfpat gives them
; (by the number of civilizations; 2: a vertical line after column NC_SPLITCOL). Face-down cards (+1 bit 3) stay as they are.
.if readu32(IN, 0x00038B84) != 0x4657B5F0 || readu32(IN, 0x00038B88) != 0x4645464E
.error "0x08038B84 is not the duel card map builder"
.endif
    far_jump 0x08038B84, r3, nc_cardframe

; ------------------------------------------------------------------ power bonuses / power-dependent breakers
; 0x0803BA98(record, &power) = the creature's power now (card power + the bonuses +0x1C / +0x20, battle zone only;
; 32 callers: battles, "power N or less", the AI, the display) -> nc_power adds a new card's bonus (NC_POWB, 8 bytes
; per id: what to count, see nc_powcount) at every read. Breakers: 0x08031708 sets the breaker count from a card-id
; chain; at 0x08031718 nc_brkid gives that chain NC_BRK's DM3 id instead (630 Izorist Vhal: double breaker at 6000
; or more; 637 Ogrist Vhal: also triple at 15000 or more). Their tests read the power through 0x0803BA98.
.if readu32(IN, 0x0003BA98) != 0x1C04B530 || readu32(IN, 0x0003BA9C) != 0x8B201C0D
.error "0x0803BA98 is not the power routine"
.endif
    far_jump 0x0803BA98, r3, nc_power
.if readu32(IN, 0x0003BA48) != 0x1C04B530 || readu32(IN, 0x0003BA4C) != 0x8B201C0D
.error "0x0803BA48 is not the cost routine"
.endif
    far_jump 0x0803BA48, r3, nc_cost
.if readu32(IN, 0x0002785C) != 0x1C04B5F0 || readu32(IN, 0x00027860) != 0x8B201C0D
.error "0x0802785C is not the evolution race check"
.endif
    far_jump 0x0802785C, r3, nc_evocheck
.if readu16(IN, 0x00031718) != 0x8B31 || readu16(IN, 0x0003171A) != 0x4808 || readu32(IN, 0x0003173C) != 0x0000020D
.error "0x08031718 is not the breaker id chain"
.endif
.org 0x0802D1B4
tramp_brk:
    ldr  r1, [@@pbrk]
    bx   r1
@@pbrk:
    .word nc_brkid + 1
.if . > 0x0802D1C8
.error "breaker trampoline overflow"
.endif
.org 0x08031718
    bl   tramp_brk                        ; ldrh r1, [r6, #0x18]; ldr r0, =0x20D

; ------------------------------------------------------------------ blocks if able (NC_BLKF)
; The defender's block choice runs in the duel's idle task (mode [0x02010901] = 31, "Block"; the attacker at
; [0x02010860 + 0xA4], the attacked card at +0xA8). R there = "don't block": 0x080092CC sets r6 = 0x820, r7 = state
; 263 ("Don't block. Is that OK?") and joins the common tail 0x080096A6 -> 0x080096DE (message r6, state r7, sound).
; nc_blkcheck: while the defender has an untapped NC_BLKF creature in the battle zone (not under an evolution
; creature) and the attacker can be blocked (record 16.5 clear), r6 = r7 = 0: R does nothing (the error sound).
.if readu32(IN, 0x000092CC) != 0x01362682 || readu32(IN, 0x000092D0) != 0xE1E84F00 || readu32(IN, 0x000092D4) != 0x00000107
.error "0x080092CC is not the don't-block key"
.endif
.org 0x0802D1BC
tramp_blk:
    ldr  r3, [@@pblk]
    bx   r3
@@pblk:
    .word nc_blkcheck + 1
.if . > 0x0802D1C8
.error "block trampoline overflow"
.endif
.org 0x080092CC
    bl   tramp_blk
    cmp  r7, #0
    bne  @@go
    b    0x080096DE
@@go:
    b    0x080096A6

; ------------------------------------------------------------------ two-step summon effects (NC_ALIAS2)
; A card with a second trigger-list entry (id 0x8000 | id, spec "trig2") and a second effect alias (NC_ALIAS2):
; nc_trigchk arms it (NC2_CARD, phase 1); when its first step ends (0x080370D0) or is declined / impossible
; (0x08021852) nc_two_end sets phase 2 and starts the card again (SM_AGAIN -> nc_ss_tick -> state 400); in that
; run the scan compare in state 400 (0x08020632, tramp_ns) uses id 0x8000 | id and nc_map_effect gives NC_ALIAS2.
.if readu16(IN, 0x00020632) != 0x8B38 || readu16(IN, 0x00020634) != 0x4288
.error "0x08020632 is not the trigger-list scan compare"
.endif
.org 0x08033328
tramp_ns:
    push {r3}
    ldr  r3, [@@pns]
    bx   r3
    nop
@@pns:
    .word nc_scanid + 1
; the per-creature status refresh 0x080325C4 (after each game event): its summoning-sickness / speed attacker check
; 0x08031D50 goes through nc_sick, which first rebuilds the granted abilities (a creature that just entered the
; battle zone is not in them before the next idle frame)
tramp_sick:
    push {r3}
    ldr  r3, [@@psk]
    bx   r3
    nop
@@psk:
    .word nc_sick + 1
; the target filter's "power 4000 or less" (0x080088CC, filters 0x13 / 0x88) -> r0 = the limit (nc_powlim); r0 only
tramp_plim:
    ldr  r0, [@@ppl]
    bx   r0
@@ppl:
    .word nc_powlim + 1
.if . > 0x08033348
.error "scan trampoline overflow"
.endif
.org 0x080088CC
    bl   tramp_plim                       ; was movs r0, #0xFA; lsls r0, #4 (4000)
.org 0x080325F2
    bl   tramp_sick
.org 0x08020632
    bl   tramp_ns                         ; ldrh r0, [r7, #0x18]; cmp r0, r1

.org 0x09000000
; (fixed address 0x09000000: build_new.py points old_cards at it)
; OLDCARDS also gives 4 of every new card: old_cards calls this instead of add_card (build_new.py repoints it)
nc_give:
    push {r4, lr}
    mov  r4, r0
    ldr  r3, =ADDCARD
    bl   bx_r3
    ldr  r0, =360
    cmp  r4, r0
    bne  @@done
    ldr  r4, =697
@@g:
    ldr  r1, =697                        ; only ids that are cards (effect-id entry set, build_new.py)
    sub  r1, r4, r1
    lsl  r1, r1, #1
    ldr  r2, =NC_ALIAS
    ldrh r1, [r2, r1]
    cmp  r1, #0
    beq  @@skip
    mov  r0, r4
    mov  r1, #4
    ldr  r3, =ADDCARD
    bl   bx_r3
@@skip:
    add  r4, #1
    ldr  r0, =NC_LAST + 1
    cmp  r4, r0
    blt  @@g
@@done:
    pop  {r4}
    pop  {r0}
    bx   r0
bx_r3:
    bx   r3

; (0x08002FFC via the trampoline at 0x08045F36: r0 = OAM entry, r1 = sprite, r2 = object, r12 = the caller's r3, one
; stack argument) the sprite writer 0x08002960, then the palette of a card-detail background sprite (see nc_panel)
nc_oam:
    push {r4-r6, lr}
    mov  r4, r0
    mov  r5, r2
    sub  sp, #4
    ldr  r6, [sp, #20]
    str  r6, [sp]
    mov  r3, r12
    ldr  r6, =0x08002961
    bl   @@bx6
    add  sp, #4
    cmp  r0, #0
    beq  @@o1
    ldr  r1, =(PANEL_T + 0x118)
    ldrb r1, [r1]
    cmp  r1, #0
    beq  @@o1
    ldr  r1, [r5, #4]
    ldr  r2, =0x08045CDD
    cmp  r1, r2
    bne  @@o1
    ldrb r1, [r4, #5]
    lsr  r2, r1, #4
    cmp  r2, #7
    bne  @@o1
    b    @@go
@@o1:
    pop  {r4-r6}
    pop  {r1}
    bx   r1
@@go:
    ; bands: x < 96 bank 7, 96.. 9, 112.. 10, 128.. 11, 144.. 12. A sprite wider than 16 that starts in 96..143 is
    ; shown as 16-wide pieces (OBJ tiles are mapped 2D: 16 pixels right = tile + 2): 64 x 32 -> 16 x 32, 16 x 32,
    ; 32 x 32; 32 x 32 -> 2 x 16 x 32; 32 x 16 -> 2 x 16 x 16. The caller's entry pointer ([sp, #0x21c] there) and
    ; count (r10) move on by the extra entries.
    ldrh r2, [r4, #2]
    lsl  r2, #23
    lsr  r2, #23
    cmp  r2, #96
    blo  @@one
    cmp  r2, #144
    bhs  @@one
    ldrb r0, [r4, #1]
    lsr  r0, #6
    lsl  r0, #2
    ldrb r1, [r4, #3]
    lsr  r1, #6
    orr  r0, r1                ; shape * 4 + size
    cmp  r0, #7                ; 64 x 32
    beq  @@w64
    cmp  r0, #2                ; 32 x 32
    beq  @@sq32
    cmp  r0, #6                ; 32 x 16
    bne  @@one
    mov  r0, r4
    mov  r1, #0x01             ; -> 16 x 16 (shape 0, size 1)
    bl   @@shape
    mov  r0, r4
    mov  r1, #2
    bl   @@copy
    mov  r5, #1
    b    @@bands
@@sq32:
    mov  r0, r4
    mov  r1, #0x22             ; -> 16 x 32 (shape 2, size 2)
    bl   @@shape
    mov  r0, r4
    mov  r1, #2
    bl   @@copy
    mov  r5, #1
    b    @@bands
@@w64:
    mov  r0, r4
    mov  r1, #0x22
    bl   @@shape
    mov  r0, r4
    mov  r1, #2
    bl   @@copy
    mov  r0, r4
    add  r0, #8
    mov  r1, #2
    bl   @@copy                ; third entry: 32 pixels right of the first
    mov  r0, r4
    add  r0, #16
    mov  r1, #0x02             ; 32 x 32
    bl   @@shape
    mov  r5, #2
    b    @@bands
@@one:
    mov  r5, #0
@@bands:                       ; r5 = extra entries
    lsl  r0, r5, #3
    add  r1, sp, #0x22C
    ldr  r3, [r1]
    add  r3, r0
    str  r3, [r1]
    mov  r3, r10
    add  r3, r5
    mov  r10, r3
    mov  r0, #1                ; (the original's result)
@@bl:
    ldrh r2, [r4, #2]
    lsl  r2, #23
    lsr  r2, #23
    mov  r1, #7
    cmp  r2, #255
    bhi  @@bs
    cmp  r2, #96
    blo  @@bs
    mov  r1, #9
    cmp  r2, #112
    blo  @@bs
    mov  r1, #10
    cmp  r2, #128
    blo  @@bs
    mov  r1, #11
    cmp  r2, #144
    blo  @@bs
    mov  r1, #12
@@bs:
    lsl  r1, #4
    ldrb r2, [r4, #5]
    mov  r3, #0x0F
    and  r2, r3
    orr  r2, r1
    strb r2, [r4, #5]
    add  r4, #8
    sub  r5, #1
    bpl  @@bl
    b    @@out
@@shape:                       ; (r0 entry, r1 = shape << 4 | size)
    ldrb r2, [r0, #1]
    lsl  r2, #26
    lsr  r2, #26
    lsr  r3, r1, #4
    lsl  r3, #6
    orr  r2, r3
    strb r2, [r0, #1]
    ldrb r2, [r0, #3]
    lsl  r2, #26
    lsr  r2, #26
    lsl  r3, r1, #28
    lsr  r3, #28
    lsl  r3, #6
    orr  r2, r3
    strb r2, [r0, #3]
    bx   lr
@@copy:                        ; (r0 entry, r1 tiles) the next entry = this one 16 pixels right, tile + r1
    ldr  r2, [r0]
    str  r2, [r0, #8]
    ldr  r2, [r0, #4]
    str  r2, [r0, #12]
    ldrh r2, [r0, #10]
    add  r2, #16
    strh r2, [r0, #10]
    ldrh r2, [r0, #12]
    add  r2, r1
    strh r2, [r0, #12]
    bx   lr
@@out:
    pop  {r4-r6}
    pop  {r1}
    bx   r1
@@bx6:
    bx   r6

; (called from 0x08045F2C, the card-detail screen's first panel read) -> r0 = the tile set of the card 0x0201D68E
nc_panel:
    push {r4-r6, lr}
    ldr  r1, =(PANEL_T + 0x118)
    mov  r0, #0
    strb r0, [r1]
    ldr  r0, =0x086ACB24
    ldr  r4, =PANEL_T
    mov  r2, #0
    ldr  r3, =0x118
@@cp:
    ldr  r1, [r0, r2]
    str  r1, [r4, r2]
    add  r2, #4
    cmp  r2, r3
    blo  @@cp
    ldr  r0, =0x0201D68E
    ldrh r5, [r0]              ; r5 = card id
    ldr  r0, =NC_DB
    lsl  r1, r5, #5
    add  r0, r1
    ldrb r6, [r0]
    lsl  r6, #1                ; r6 = variant = civilization * 2 + (1 spell)
    ldrb r0, [r0, #2]
    cmp  r0, #1
    bne  @@cr
    add  r6, #1
@@cr:
    ldr  r0, =697
    sub  r0, r5, r0
    blo  @@x0
    ldr  r1, =(NC_MAXID - 697)
    cmp  r0, r1
    bhi  @@x0
    ldr  r1, =NC_PANELID
    ldrb r0, [r1, r0]
    cmp  r0, #0
    beq  @@x0
    sub  r0, #1
    lsl  r0, #5
    ldr  r1, =NC_PANELSETS
    add  r5, r0, r1            ; r5 = the set (8 words)
    lsl  r0, r6, #3
    add  r0, r4
    ldr  r1, [r5]
    str  r1, [r0]
    ldr  r1, [r5, #4]
    str  r1, [r0, #4]
    mov  r0, #20
    mul  r0, r6
    add  r0, #0x50
    add  r0, r4
    mov  r2, #0
@@mp:
    add  r3, r2, #2
    lsl  r3, #2
    ldr  r1, [r5, r3]
    lsl  r3, r2, #2
    str  r1, [r0, r3]
    add  r2, #1
    cmp  r2, #5
    blo  @@mp
    ldr  r0, [r5, #28]         ; the second civilization's palette -> BG bank 11
    ldr  r1, =0x05000160
    mov  r2, #0
@@pl:
    ldrh r3, [r0, r2]
    strh r3, [r1, r2]
    add  r2, #2
    cmp  r2, #32
    blo  @@pl
    ; the screen's background texture = sprites of the objects with callback 0x08045CDD, OBJ palette bank 7
    ; (graphic civilization + 6 of group 4). Behind the set's second palette: 4 object palettes (25 / 50 / 75 /
    ; 100 % of the second civilization's, build_new.py) -> OBJ banks 9-12; nc_oam gives them to those sprites by
    ; their x while PANEL_F is set
    ldr  r0, [r5, #28]
    add  r0, #32
    ldr  r1, =0x05000320
    mov  r2, #0
@@op:
    ldrh r3, [r0, r2]
    strh r3, [r1, r2]
    add  r2, #2
    cmp  r2, #128
    blo  @@op
    ldr  r1, =(PANEL_T + 0x118)
    mov  r0, #1
    strb r0, [r1]
@@x0:
    lsl  r0, r6, #3
    ldr  r0, [r4, r0]
    pop  {r4-r6}
    pop  {r1}
    bx   r1

.pool

; new game: the save struct is cleared by the original code; clear the moved arrays too, then run the original
; first instructions (the far_jump replaced them) and continue at 0x08040B6C
nc_newgame:
    ldr  r0, =NSEEN
    mov  r1, #0
    ldr  r2, =0x800
@@clr:
    str  r1, [r0]
    add  r0, #4
    sub  r2, #4
    bne  @@clr
    push {r4-r7, lr}
    mov  r7, r10
    mov  r6, r9
    mov  r5, r8
    ldr  r0, =0x08040B6D
    bx   r0

; u16 sum of the 0x1FCC bytes of the save struct -> r0
nc_sum:
    ldr  r1, =SAVE
    ldr  r2, =0x1FCC
    mov  r0, #0
@@s:
    ldrb r3, [r1]
    add  r0, r3
    add  r1, #1
    sub  r2, #1
    bne  @@s
    lsl  r0, r0, #16
    lsr  r0, r0, #16
    bx   lr

; copy(src r0, dst r1, bytes r2)
nc_copy:
    cmp  r2, #0
    beq  @@done
@@c:
    ldrb r3, [r0]
    strb r3, [r1]
    add  r0, #1
    add  r1, #1
    sub  r2, #1
    bne  @@c
@@done:
    bx   lr

.pool

; save all (replaces 0x08075804): struct <- arrays, both banks, extension blocks
nc_save:
    push {r4-r6, lr}
    ldr  r0, =NSEEN
    ldr  r1, =SAVE + 0x1954
    ldr  r2, =696
    bl   nc_copy
    ldr  r0, =NCOUNT
    ldr  r1, =SAVE + 0x1C0C
    ldr  r2, =696
    bl   nc_copy
    ; extension block: "DM3N" "EWC1", u16 main sum, u16 payload sum, u16 ~payload sum, u16 0, payload
    ldr  r4, =EXTTMP
    ldr  r0, =0x4E334D44
    str  r0, [r4]
    ldr  r0, =0x32435745                ; "EWC2"
    str  r0, [r4, #4]
    bl   nc_sum
    strh r0, [r4, #8]
    ldr  r0, =NSEEN + 696
    mov  r1, r4
    add  r1, #16
    ldr  r2, =EXTN
    bl   nc_copy
    ldr  r0, =NCOUNT + 696
    ldr  r1, =EXTTMP + 16 + EXTN
    ldr  r2, =EXTN
    bl   nc_copy
    mov  r1, r4
    add  r1, #16
    ldr  r2, =2 * EXTN
    mov  r0, #0
@@ps:
    ldrb r3, [r1]
    add  r0, r3
    add  r1, #1
    sub  r2, #1
    bne  @@ps
    strh r0, [r4, #10]
    mvn  r0, r0
    strh r0, [r4, #12]
    mov  r0, #0
    strh r0, [r4, #14]
    ; bank 0
    mov  r0, #0xE0
    lsl  r0, r0, #20
    ldr  r3, =BANKSAVE
    bl   bx_r3
    mov  r5, r0
    ldr  r0, =EXTTMP
    ldr  r1, =0x0E002000
    ldr  r2, =EXTLEN
    ldr  r3, =SRAMWR
    bl   bx_r3
    ; bank 1
    ldr  r0, =0x0E004000
    ldr  r3, =BANKSAVE
    bl   bx_r3
    and  r5, r0
    ldr  r0, =EXTTMP
    ldr  r1, =0x0E006000
    ldr  r2, =EXTLEN
    ldr  r3, =SRAMWR
    bl   bx_r3
    mov  r0, r5
    pop  {r4-r6}
    pop  {r1}
    bx   r1

.pool

; try the extension block at SRAM r0: r0 = 0 if it was valid and its cards were taken
nc_try_ext:
    push {r4, r5, lr}
    ldr  r1, =EXTTMP
    ldr  r2, =EXTLEN
    ldr  r3, =SRAMRD
    bl   bx_r3
    ldr  r4, =EXTTMP
    ldr  r0, [r4]
    ldr  r1, =0x4E334D44
    cmp  r0, r1
    bne  @@bad
    ldr  r0, [r4, #4]
    mov  r5, #72
    ldr  r1, =0x31435745                ; "EWC1": ids 696-767
    cmp  r0, r1
    beq  @@ver
    ldr  r5, =EXTN
    ldr  r1, =0x32435745                ; "EWC2"
    cmp  r0, r1
    bne  @@bad
@@ver:
    bl   nc_sum
    ldrh r1, [r4, #8]
    cmp  r0, r1
    bne  @@bad
    mov  r1, r4
    add  r1, #16
    lsl  r2, r5, #1
    mov  r0, #0
@@ps:
    ldrb r3, [r1]
    add  r0, r3
    add  r1, #1
    sub  r2, #1
    bne  @@ps
    lsl  r0, r0, #16
    lsr  r0, r0, #16
    ldrh r1, [r4, #10]
    cmp  r0, r1
    bne  @@bad
    ldrh r1, [r4, #12]
    mvn  r1, r1
    lsl  r1, r1, #16
    lsr  r1, r1, #16
    cmp  r0, r1
    bne  @@bad
    mov  r0, r4
    add  r0, #16
    ldr  r1, =NSEEN + 696
    mov  r2, r5
    bl   nc_copy
    mov  r0, r4
    add  r0, #16
    add  r0, r0, r5
    ldr  r1, =NCOUNT + 696
    mov  r2, r5
    bl   nc_copy
    mov  r0, #0
    b    @@ret
@@bad:
    mov  r0, #1
@@ret:
    pop  {r4, r5}
    pop  {r1}
    bx   r1

.pool

; save load (the English build's sav_load, then the arrays and the extension block)
nc_load:
    push {r4, lr}
    ldr  r3, =SAV_LOAD
    bl   bx_r3
    mov  r4, r0
    ldr  r0, =SAVE + 0x1954
    ldr  r1, =NSEEN
    ldr  r2, =696
    bl   nc_copy
    ldr  r0, =SAVE + 0x1C0C
    ldr  r1, =NCOUNT
    ldr  r2, =696
    bl   nc_copy
    ldr  r0, =NSEEN + 696
    mov  r1, #0
    ldr  r2, =EXTN
@@z1:
    strb r1, [r0]
    add  r0, #1
    sub  r2, #1
    bne  @@z1
    ldr  r0, =NCOUNT + 696
    ldr  r2, =EXTN
@@z2:
    strb r1, [r0]
    add  r0, #1
    sub  r2, #1
    bne  @@z2
    cmp  r4, #0
    bne  @@done
    ldr  r0, =0x0E002000
    bl   nc_try_ext
    cmp  r0, #0
    beq  @@done
    ldr  r0, =0x0E006000
    bl   nc_try_ext
@@done:
    mov  r0, r4
    pop  {r4}
    pop  {r1}
    bx   r1

.pool

nc_pw_index:                             ; caller's frame: [sp, #0x3C] = matched table entry
    ldr  r2, [sp, #0x3C]
    cmp  r2, #89
    bne  @@other
    mov  r2, #0x2A
    str  r2, [sp, #0x3C]
    ldr  r0, =nc_zero                    ; the "already entered" byte: always 0
    ldr  r1, =0x0804CF79
    bx   r1
@@other:
    ldr  r0, =PW_INDEX
    bx   r0

.pool

nc_reward:                               ; r0 = reward index (from the 0x0804D15E hook)
    cmp  r0, #0x2A
    beq  @@new
    ldr  r1, =OLD_CARDS
    bx   r1
@@new:
    ldr  r4, =697
@@g:
    ldr  r1, =697                        ; only ids that are cards (effect-id entry set, build_new.py)
    sub  r1, r4, r1
    lsl  r1, r1, #1
    ldr  r2, =NC_ALIAS
    ldrh r1, [r2, r1]
    cmp  r1, #0
    beq  @@skip
    mov  r0, r4
    mov  r1, #4
    ldr  r3, =ADDCARD
    bl   bx_r3
@@skip:
    add  r4, #1
    ldr  r0, =NC_LAST + 1
    cmp  r4, r0
    blt  @@g
    ldr  r2, =NC_MSG                     ; "<name> got the new cards!!"
    mov  r8, r2
    ldr  r3, =0x0804D173
    bx   r3
nc_zero:
    .byte 0, 0, 0, 0

.pool

; r0 = card id -> effect id (NC_ALIAS[id - 697] if set); uses r1, r2 only
nc_map_effect:
    ldr  r2, =NC2_CARD                    ; the second step of a two-step summon effect: NC_ALIAS2
    ldr  r1, [r2]
    cmp  r1, #0
    beq  @@one
    ldrb r2, [r2, #4]
    cmp  r2, #2
    bne  @@one
    ldrh r1, [r1, #0x18]
    cmp  r1, r0
    bne  @@one
    ldr  r1, =697
    sub  r1, r0, r1
    lsl  r1, r1, #1
    ldr  r2, =NC_ALIAS2
    ldrh r1, [r2, r1]
    cmp  r1, #0
    beq  @@one
    mov  r0, r1
    bx   lr
@@one:
    ldr  r1, =697
    sub  r1, r0, r1
    bmi  @@ret
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@ret
    lsl  r1, r1, #1
    ldr  r2, =NC_ALIAS
    ldrh r1, [r2, r1]
    cmp  r1, #0
    beq  @@ret
    mov  r0, r1
@@ret:
    bx   lr

.pool

; the effect-id routine (was 0x0802F7C8): r0 = duel card record -> r0 = effect id; uses r1-r3 like the original
nc_effid:
    push {lr}
    mov  r2, r0
    ldr  r1, =EFF_OVR
    ldr  r3, [r1]
    cmp  r3, r0
    bne  @@novr
    ldrh r0, [r1, #4]
    pop  {r1}
    bx   r1
@@novr:
    ldrh r1, [r2, #0x18]
    ldr  r0, =668
    cmp  r1, r0
    bne  @@own
    mov  r3, r2
    add  r3, #0x44
    ldrb r0, [r3]
    cmp  r0, #0
    beq  @@own
    sub  r0, #1
    mov  r3, #0x48
    mul  r0, r3
    ldr  r3, =0x020113BC
    add  r0, r0, r3
    ldrh r1, [r0, #0x18]
@@own:
    mov  r0, r1
    bl   nc_map_effect
    pop  {r1}
    bx   r1


.pool

; r0 = card id -> r0 = civilization mask (uses r1, r2)
nc_civmask:
    ldr  r1, =697
    sub  r1, r0, r1
    bmi  @@db
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@db
    ldr  r2, =NC_MULTI
    ldrb r2, [r2, r1]
    cmp  r2, #0
    beq  @@db
    mov  r0, r2
    bx   lr
@@db:
    lsl  r0, r0, #5
    ldr  r1, =NC_DB
    ldrb r1, [r1, r0]
    mov  r0, #1
    lsl  r0, r1
    bx   lr

.pool

; (was 0x0802D174) r0 = record -> 1 civilization missing, 2 not enough mana, 3 can pay
nc_paycheck:
    push {r4, r5, lr}
    sub  sp, #8
    mov  r4, r0
    ldrb r1, [r4, #2]
    mov  r0, #1
    and  r0, r1
    mov  r1, #0x20
    orr  r0, r1                           ; the owner's mana zone
    mov  r1, sp                           ; [sp] = untapped mana count, [sp + 1] = their civilization mask
    mov  r2, sp
    add  r2, #1
    ldr  r3, =0x0802D105
    bl   bx_r3
    mov  r0, r4
    add  r1, sp, #4                       ; [sp + 4] = cost
    ldr  r3, =0x0803BA49
    bl   bx_r3
    mov  r0, sp
    ldrb r1, [r0]
    ldr  r0, [sp, #4]
    cmp  r1, r0
    blt  @@short
    ldrh r0, [r4, #0x18]
    bl   nc_civmask
    mov  r1, sp
    ldrb r1, [r1, #1]
    and  r1, r0
    mov  r2, r0
    mov  r0, #1                           ; (movs sets the flags: compare after it)
    cmp  r1, r2
    bne  @@ret
    mov  r0, #3
    b    @@ret
@@short:
    mov  r0, #2
@@ret:
    add  sp, #8
    pop  {r4, r5}
    pop  {r1}
    bx   r1

.pool

; (was 0x080332F0) r0 = zone, r1 = civilization -> 1 if a card of the zone that is selected for payment has it
nc_hascivsel:
    push {r4-r7, lr}
    lsl  r6, r0, #24
    lsr  r6, r6, #24
    lsl  r7, r1, #24
    lsr  r7, r7, #24
    ldr  r4, =0x020113BC
    mov  r0, #1
    and  r0, r6
    beq  @@p
    ldr  r0, =0xB88
    add  r4, r4, r0
@@p:
    mov  r5, #0
@@l:
    ldrb r0, [r4, #2]
    cmp  r0, r6
    bne  @@n
    ldr  r0, [r4, #4]
    ldr  r1, =0x8000
    tst  r0, r1
    beq  @@n
    ldrh r0, [r4, #0x18]
    bl   nc_civmask
    lsr  r0, r7
    mov  r1, #1
    tst  r0, r1
    beq  @@n
    mov  r0, #1
    b    @@ret
@@n:
    add  r5, #1
    add  r4, #0x48
    cmp  r5, #0x28
    bls  @@l
    mov  r0, #0
@@ret:
    pop  {r4-r7}
    pop  {r1}
    bx   r1

.pool

; r0 = card id -> r0 = 1 if the mana selected for payment covers every civilization of the card
nc_civpaid:
    push {r4, r5, lr}
    bl   nc_civmask
    mov  r4, r0
    mov  r5, #0
@@c:
    mov  r0, r4
    lsr  r0, r5
    mov  r1, #1
    tst  r0, r1
    beq  @@next
    mov  r0, #0x20
    mov  r1, r5
    bl   nc_hascivsel
    cmp  r0, #0
    beq  @@ret
@@next:
    add  r5, #1
    cmp  r5, #5
    blt  @@c
    mov  r0, #1
@@ret:
    pop  {r4, r5}
    pop  {r1}
    bx   r1

.pool

; (was 0x08027D74) r0 = record, r1 = zone: the original move, then a multicolored card in a mana zone is tapped
nc_tozone:
    push {r4, r5, lr}
    mov  r4, r0
    lsl  r5, r1, #24
    lsr  r5, r5, #24
    ldrb r0, [r4, #2]                     ; deck -> hand: a draw (Gigavrand's DRAWN; not an own reveal)
    lsr  r0, r0, #1
    cmp  r0, #0x40
    bne  @@ndr
    lsr  r0, r5, #1
    cmp  r0, #0x20
    bne  @@ndr
    ldr  r0, =PUTLAT
    ldrb r0, [r0]
    cmp  r0, #0
    bne  @@ndr
    ldrb r1, [r4, #2]
    mov  r0, #1
    and  r1, r0
    ldr  r2, =DRAWN
    ldrb r0, [r2, r1]
    add  r0, #1
    strb r0, [r2, r1]
    ldr  r2, =LASTDR
    str  r4, [r2]
@@ndr:
    ldrb r0, [r4, #2]                     ; graveyard -> hand: LAST_GY = its id (Tanzanyte)
    mov  r1, #0xFE
    and  r0, r1
    cmp  r0, #4
    bne  @@ngy
    mov  r0, #0xFE
    and  r0, r5
    cmp  r0, #0x40
    bne  @@ngy
    ldr  r1, =NC2_CARD                    ; (only during a two-step card's first step, its owner's card)
    ldr  r0, [r1]
    cmp  r0, #0
    beq  @@ngy
    ldrb r2, [r1, #4]
    cmp  r2, #1
    bne  @@ngy
    ldrb r0, [r0, #2]
    ldrb r2, [r4, #2]
    eor  r0, r2
    mov  r2, #1
    tst  r0, r2
    bne  @@ngy
    ldrh r0, [r4, #0x18]
    ldr  r1, =LAST_GY
    strh r0, [r1]
@@ngy:
    bl   nc_brkmark
    mov  r0, #0xFE                        ; the top card of the deck, put into the mana zone by the effect (it
    and  r0, r5                           ; goes deck -> hand -> mana) of a running "to shields" Silent Skill
    cmp  r0, #0x20                        ; (SS_CUR = [0x02010918], NC_TOSH): into the shields instead
    bne  @@move
    ldrb r0, [r4, #2]
    mov  r1, #0xFE
    and  r0, r1
    cmp  r0, #0x40
    bne  @@move
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@move
    mov  r2, #8                           ; NC_TOSH bit 3: any effect of the card (a one-step summon effect)
    ldr  r1, =SS_CUR                      ; bit 0: its Silent Skill runs (SS_CUR)
    ldr  r1, [r1]
    cmp  r1, r0
    bne  @@n2
    mov  r3, #1
    orr  r2, r3
@@n2:
    ldr  r1, =NC2_CARD                    ; bit 1 / bit 2: the second / first step of its two-step effect
    ldr  r3, [r1]
    cmp  r3, r0
    bne  @@want
    ldrb r1, [r1, #4]
    mov  r3, #4
    cmp  r1, #2
    bne  @@p1
    mov  r3, #2
@@p1:
    orr  r2, r3
@@want:
    ldrh r0, [r0, #0x18]
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@move
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@move
    ldr  r1, =NC_TOSH
    ldrb r0, [r1, r0]
    tst  r0, r2
    beq  @@move
    mov  r0, #1
    and  r5, r0
    mov  r0, #0x10
    orr  r5, r0
@@move:
    ldrb r0, [r4, #2]                     ; hand -> shields (after the NC_TOSH redirect) of the card just drawn
    lsr  r0, r0, #1                       ; (Bulgluf's "top card to your shields" goes deck -> hand -> here): it
    cmp  r0, #0x20                        ; was no draw for Gigavrand
    bne  @@mv2
    lsr  r0, r5, #1
    cmp  r0, #8
    bne  @@mv2
    ldr  r2, =LASTDR
    ldr  r0, [r2]
    cmp  r0, r4
    bne  @@mv2
    mov  r0, #0
    str  r0, [r2]
    ldrb r1, [r4, #2]
    mov  r0, #1
    and  r1, r0
    ldr  r2, =DRAWN
    ldrb r0, [r2, r1]
    cmp  r0, #0
    beq  @@mv2
    sub  r0, #1
    strb r0, [r2, r1]
@@mv2:
    mov  r0, r4
    mov  r1, r5
    bl   @@orig
    ldr  r0, =0x02010901                  ; the computer's draw / mana step (mode 0x14 / 0x15): the first move there
    ldrb r0, [r0]                         ; (normally his turn-start draw) starts his turn's turn-start work (once:
    cmp  r0, #0x14                        ; TURNLAT)
    beq  @@ai
    cmp  r0, #0x15
    bne  @@nai
@@ai:
    mov  r0, #0x15
    ldr  r3, =nc_turnclr + 1
    bl   bx_r3
@@nai:
    mov  r0, #0xFE
    and  r0, r5
    cmp  r0, #0x20
    bne  @@ret
    ldrh r0, [r4, #0x18]
    bl   nc_civmask
    sub  r1, r0, #1
    tst  r0, r1                           ; more than one civilization
    beq  @@ret
    ldrb r0, [r4, #1]
    mov  r1, #0x7F
    and  r0, r1
    mov  r1, #0x24                        ; = a tapped mana card
    orr  r0, r1
    strb r0, [r4, #1]
@@ret:
    pop  {r4, r5}
    pop  {r1}
    bx   r1
@@orig:                                   ; the replaced first instructions, then the rest of 0x08027D74
    push {r4-r7, lr}
    add  r4, r0, #0
    lsl  r1, r1, #24
    lsr  r5, r1, #24
    ldr  r3, =0x08027D7D
    bx   r3

.pool


; r0 = id -> r0 = card record (Wave Striker cards: the upgraded record while active). Fast path keeps r2, r3.
nc_dbrec:
    lsl  r0, r0, #16
    lsr  r0, r0, #16
    ldr  r1, =GR_N                        ; a record with granted abilities (nc_grant_update)?
    ldr  r1, [r1]
    cmp  r1, #0
    beq  @@nogr
    push {r2, r3}
    ldr  r2, =GR_IDS
    mov  r3, #0
@@gl:
    ldrh r1, [r2]
    cmp  r1, r0
    beq  @@grf
    add  r2, #2
    add  r3, #1
    ldr  r1, =GR_N
    ldr  r1, [r1]
    cmp  r3, r1
    blt  @@gl
    pop  {r2, r3}
    b    @@nogr
@@grf:
    lsl  r3, r3, #5
    ldr  r0, =GR_RECS
    add  r0, r0, r3
    pop  {r2, r3}
    bx   lr
@@nogr:
    ldr  r1, =697
    cmp  r0, r1
    bhs  @@new
    lsl  r0, r0, #5
    ldr  r1, =NC_DB
    add  r0, r0, r1
    bx   lr
@@new:
    sub  r1, r0, r1
    push {r0, r2-r5, lr}
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@plain
    ldr  r2, =NC_WS
    ldrb r4, [r2, r1]                     ; WS slot
    cmp  r4, #0
    beq  @@plain
    cmp  r4, #0xFF
    beq  @@plain
    ldr  r0, [sp]
    bl   nc_ws_id_active
    cmp  r0, #0
    beq  @@plain
    sub  r4, #1
    lsl  r4, r4, #5
    ldr  r0, =NC_WSREC
    add  r0, r0, r4
    add  sp, #4
    pop  {r2-r5}
    pop  {r1}
    bx   r1
@@plain:
    pop  {r0}
    lsl  r0, r0, #5
    ldr  r1, =NC_DB
    add  r0, r0, r1
    pop  {r2-r5}
    pop  {r1}
    bx   r1

.pool
; r0 = id -> 1 if a player has a card with this id in the battle zone and 3+ Wave Strikers there
nc_ws_id_active:
    push {r4, r6, r7, lr}
    mov  r6, r0
    mov  r7, #0                           ; owner
@@o:
    mov  r0, r7
    mov  r1, r6
    bl   nc_ws_count                      ; r0 = Wave Strikers of owner r7, r1 = 1 if id r6 is among them
    cmp  r1, #0
    beq  @@next
    cmp  r0, #3
    bge  @@yes
@@next:
    add  r7, #1
    cmp  r7, #2
    blt  @@o
    mov  r0, #0
    b    @@ret
@@yes:
    mov  r0, #1
@@ret:
    pop  {r4, r6, r7}
    pop  {r1}
    bx   r1

.pool
; r0 = owner (0 / 1), r1 = id -> r0 = number of Wave Striker creatures in the owner's battle zone, r1 = 1 if a card
; with this id is in it (uses r2, r3, r5)
nc_ws_count:
    push {r4-r7, lr}
    mov  r6, r0
    mov  r7, r1
    ldr  r4, =0x020113BC
    mov  r0, #0                           ; count
    mov  r1, #0                           ; id seen
    mov  r5, #0
@@l:
    ldrb r2, [r4, #2]
    mov  r3, #8
    orr  r3, r6
    cmp  r2, r3
    bne  @@n
    ldrb r2, [r4, #0x1A]                  ; (a card under an evolution is no creature)
    cmp  r2, #0
    bne  @@n
    ldrh r2, [r4, #0x18]
    cmp  r2, r7
    bne  @@ws
    mov  r1, #1
@@ws:
    ldr  r3, =697
    sub  r2, r2, r3
    bmi  @@n
    ldr  r3, =NC_MAXID - 697
    cmp  r2, r3
    bhi  @@n
    ldr  r3, =NC_WS
    ldrb r2, [r3, r2]
    cmp  r2, #0
    beq  @@n
    add  r0, #1
@@n:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@l
    pop  {r4-r7}
    pop  {r2}
    bx   r2

.pool
; (wraps 0x0802DF90) r0 = record: a Wave Striker card's triggered effect runs only while its owner has 3+ of them
nc_trigchk:
    push {r4, lr}
    mov  r4, r0
    bl   nc_two_arm                       ; a two-step summon effect: NC2_CARD / phase
    mov  r0, r4
    bl   nc_trigcond                      ; NC_COND: "destroy a creature that has blocker" needs one
    cmp  r0, #0
    beq  @@no
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r2, r1, r2
    bmi  @@orig
    ldr  r3, =NC_MAXID - 697
    cmp  r2, r3
    bhi  @@orig
    ldr  r3, =NC_SS
    ldrb r3, [r3, r2]
    cmp  r3, #0
    beq  @@nss
    ldr  r3, =SS_CUR
    ldr  r3, [r3]
    cmp  r3, r4
    bne  @@no
    mov  r0, r4                           ; and only while it is still tapped in the battle zone (a Silent Skill
    bl   nc_ss_is                         ; that destroyed its own creature must not run again from the graveyard)
    cmp  r0, #0
    bne  @@orig
@@no:
    mov  r0, #0
    b    @@ret
@@nss:
    ldr  r3, =NC_WS
    ldrb r2, [r3, r2]
    cmp  r2, #0
    beq  @@orig
    ldrb r0, [r4, #2]
    mov  r2, #1
    and  r0, r2
    bl   nc_ws_count
    cmp  r0, #3
    bge  @@orig
    mov  r0, #0
    b    @@ret
@@orig:
    ldrh r1, [r4, #0x18]                  ; NC_PLIM: nc_trigcond has checked for a target; DM3's own check (its
    ldr  r2, =697                         ; fixed power limit) is skipped
    sub  r1, r1, r2
    bmi  @@chk
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@chk
    ldr  r2, =NC_PLIM
    ldrb r1, [r2, r1]
    mov  r0, #1
    cmp  r1, #0
    bne  @@ran
    mov  r0, r4                           ; NC_FX: own effect code, DM3's check of the effect card is skipped
    bl   nc_fxof
    cmp  r0, #0
    beq  @@chk
    mov  r0, #1
    b    @@ran
@@chk:
    ldr  r1, =CHK_CARD
    str  r4, [r1]
    mov  r0, r4
    bl   @@call
    ldr  r1, =CHK_CARD
    mov  r2, #0
    str  r2, [r1]
@@ran:
    cmp  r0, #0                           ; it can run: a repeated summon effect (NC_RPT) is armed for nc_ss_done
    beq  @@ret
    push {r0}
    mov  r0, r4
    bl   nc_rpt_of
    cmp  r0, #1
    bls  @@nrpt
    ldr  r1, =SM_ARM
    str  r4, [r1]
@@nrpt:
    pop  {r0}
@@ret:
    pop  {r4}
    pop  {r1}
    bx   r1
@@call:                                   ; the replaced first instructions of 0x0802DF90, then the rest
    push {r4-r6, lr}
    sub  sp, #4
    ldrb r1, [r0, #2]
    mov  r5, #1
    ldr  r3, =0x0802DF99
    bx   r3

.pool
; (was 0x0803F25C) r0 = card id -> its short name copied to 0x020108E5 (terminator 0xFC)
nc_shortname:
    push {lr}
    lsl  r0, r0, #16
    lsr  r0, r0, #16
    ldr  r1, =0x4400
    add  r0, r0, r1
    lsr  r1, r0, #8
    lsl  r1, r1, #2
    ldr  r2, =NC_MASTER
    ldr  r2, [r2, r1]
    mov  r1, #0xFF
    and  r1, r0
    lsl  r1, r1, #2
    ldr  r0, [r2, r1]
    ldr  r2, =0x02010010
    ldr  r1, =0x020108E5
    str  r1, [r2, #0x10]
    mov  r2, #0xFC
    ldr  r3, =0x0803BB69
    bl   bx_r3
    pop  {r0}
    bx   r0

.pool

; (was 0x080353DC) r0 = record -> r0 = index of its effect id in the list 0x08213C9E, or 0xFF
nc_listidx:
    push {r4, lr}
    bl   nc_effid
    mov  r4, r0
    ldr  r2, =0x08213C9E
    mov  r0, #0
    ldr  r3, =0xFFFF
@@l:
    ldrh r1, [r2]
    cmp  r1, r3
    beq  @@none
    cmp  r1, r4
    beq  @@ret
    add  r0, #1
    lsl  r0, r0, #24
    lsr  r0, r0, #24
    add  r2, #2
    b    @@l
@@none:
    mov  r0, #0xFF
@@ret:
    pop  {r4}
    pop  {r1}
    bx   r1

.pool

; ldrh r0, [r0, #0x18]; adds r1, r0, #0 (+ alias); returns to the bl at the site (lr)
nc_stub_a:
    push {r2, lr}
    ldrh r0, [r0, #0x18]
    bl   nc_map_effect
    pop  {r2}
    add  r1, r0, #0
    pop  {pc}

; ldrh r1, [r6, #0x18] (+ alias); ldr r0, =0x1C7 (the replaced pc-relative load)
nc_stub_d:
    push {r0, r2, lr}
    ldrh r0, [r6, #0x18]
    bl   nc_map_effect
    mov  r1, r0
    pop  {r0, r2}
    ldr  r0, =0x1C7
    pop  {pc}

; ldrh r1, [r2, #0x18]; ldr r0, =0x173 with the effect id (r2, r3 stay; the site compares)
nc_stub_dv:
    push {r2, r3, lr}
    mov  r0, lr
    ldr  r1, =0x08032875
    cmp  r0, r1
    beq  @@g
    mov  r0, r2
    bl   nc_effid
    mov  r1, r0
    ldr  r0, =0x173
    pop  {r2, r3, pc}
@@g:                                     ; ldrh r1, [r3, #0x18]; cmp r1, #0xBD (r0 is free at the site)
    mov  r0, r3
    bl   nc_effid
    ldr  r1, =0x173
    cmp  r0, r1
    beq  @@d
    ldr  r3, [sp, #4]
    ldrh r0, [r3, #0x18]
@@d:
    mov  r1, r0
    cmp  r1, #0xBD
    pop  {r2, r3, pc}

.pool

; ldrh r1, [r4, #0x18]; cmp r1, #0xE5 (+ alias; the flags of the cmp go back to the site)
nc_stub_c:
    push {r0, r2, lr}
    ldrh r0, [r4, #0x18]
    bl   nc_map_effect
    mov  r1, r0
    add  r2, sp, #12                      ; the caller's byte [sp]: 1 = "whenever this creature attacks" (record 12.5 / 12.6)
    ldrb r2, [r2]
    cmp  r2, #0
    bne  @@atk
    ldrh r1, [r4, #0x18]                  ; a card with the effect of an attack trigger, but its own trigger is another one
@@atk:
    pop  {r0, r2}
    cmp  r1, #0xE5
    pop  {pc}

.pool

.pool
; r0 = record: is it the player's tapped Silent Skill creature in the battle zone -> r0 = 1
nc_ss_is:
    ldrb r1, [r0, #2]
    cmp  r1, #8
    bne  @@no
    ldrb r1, [r0, #1]
    mov  r2, #4
    tst  r1, r2
    beq  @@no
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@no
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@no
    ldr  r2, =NC_SS
    ldrb r0, [r2, r1]
    bx   lr
@@no:
    mov  r0, #0
    bx   lr

.pool
; r0 = record -> r0 = its NC_RPT byte (summon effect runs n times; 0 = not a new card)
nc_rpt_of:
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@no
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@no
    ldr  r2, =NC_RPT
    ldrb r0, [r2, r1]
    bx   lr
@@no:
    mov  r0, #0
    bx   lr

.pool
; (0x0800B30A) r0 = tapped card in the untap step: untap it (0x0802BD94(card, 1)) unless it is a Silent Skill
; creature of the player; that one stays tapped and is queued
nc_ss_untap:
    push {r4, lr}
    mov  r4, r0
    ldr  r1, =0x020113BC                  ; its owner's new turn: it has not broken a shield this turn (BROKE)
    mov  r2, #0
@@bk:
    cmp  r1, r4
    beq  @@bkc
    add  r1, #0x48
    add  r2, #1
    cmp  r2, #82
    blt  @@bk
    b    @@bkx
@@bkc:
    ldr  r1, =BROKE
    mov  r3, #0
    strb r3, [r1, r2]
@@bkx:
    mov  r0, r4
    bl   nc_ss_is
    cmp  r0, #0
    beq  @@untap
    ldr  r2, =SS_PEND
    mov  r3, #0
@@find:
    ldr  r1, [r2, r3]
    cmp  r1, #0
    beq  @@put
    cmp  r1, r4                           ; already queued (a queue a duel left over)
    beq  @@ret
    add  r3, #4
    cmp  r3, #4 * (SS_N - 1)
    blt  @@find
    b    @@untap                          ; queue full
@@put:
    str  r4, [r2, r3]
    b    @@ret
@@untap:
    ldrb r0, [r4, #2]                     ; NC_STAT 8 (Terradragon Cusdalf) of its owner: his mana stays tapped
    mov  r1, #0xFE
    and  r1, r0
    cmp  r1, #0x20
    bne  @@nm
    mov  r1, #1
    and  r1, r0
    mov  r0, #8
    bl   nc_statcnt
    cmp  r0, #0
    bne  @@ret
    b    @@go
@@nm:
    lsr  r1, r0, #1                       ; NC_STAT 32 (Warped Lunatron) in a battle zone: creatures stay tapped
    cmp  r1, #4
    bne  @@go
    mov  r0, #32
    mov  r1, #0xFF
    bl   nc_statcnt
    cmp  r0, #0
    bne  @@ret
@@go:
    mov  r0, r4
    mov  r1, #1
    ldr  r3, =0x0802BD95
    bl   bx_r3
@@ret:
    pop  {r4}
    pop  {r0}
    bx   r0

.pool
; (0x080076FC, the duel's idle task; r0 = 0x03000CA0) in the Main step with a queued Silent Skill: start its effect
; (state 400 with the card at [0x02010918]) instead of this idle frame
nc_ss_tick:
    push {r0-r2, r4, r5, lr}
    bl   nc_grant_update                  ; granted abilities for this frame (blocker / slayer / speed attacker)
    ldr  r2, =SB_ACT                      ; a Silent Skill shield break is over (the battle flow ends in mode 9)?
    ldrb r1, [r2]
    cmp  r1, #0
    beq  @@nsb
    ldr  r3, =0x02010901
    ldrb r1, [r3]
    cmp  r1, #9
    bne  @@nsb
    mov  r1, #3                           ; back to the main step
    strb r1, [r3]
    mov  r1, #0
    strb r1, [r2]
    bl   nc_ss_after
@@nsb:
    ldr  r3, =0x02010901
    ldrb r3, [r3]
    cmp  r3, #2                           ; a mana step (the player's 2, the AI's 0x15): a new turn, nobody broke
    beq  @@clr                            ; a shield yet
    cmp  r3, #0x15
    bne  @@nclr
@@clr:
    push {r3}
    mov  r0, r3
    bl   nc_turnclr
    pop  {r3}
@@nclr:
    cmp  r3, #2                           ; (outside the mana steps: the turn-start latch opens again)
    beq  @@nl
    cmp  r3, #0x15
    beq  @@nl
    ldr  r1, =TURNLAT
    mov  r2, #0
    strb r2, [r1]
@@nl:
    ldr  r1, =ATKLAT                      ; (idle: the next attack's state 63 runs Dolzark / Bubble Scarab again)
    mov  r2, #0
    str  r2, [r1]
    cmp  r3, #9                           ; (the attack step's idle too: a summon that empties the hand goes there)
    beq  @@m3
    cmp  r3, #3
    bne  @@orig
@@m3:
    ldr  r2, =NC2_CARD                    ; a two-step card's step still marked running at the Main idle: its end
    ldr  r1, [r2]                         ; event was not seen (a mandatory summon effect ends through 136-138, not
    cmp  r1, #0                           ; 0x080370CE) - end it now (phase 2 / SM_AGAIN)
    beq  @@n2e
    ldrb r1, [r2, #5]
    cmp  r1, #0
    beq  @@n2e
    push {r0, r3}
    bl   nc_two_end
    pop  {r0, r3}
@@n2e:
    ldr  r2, =CD_PEND                     ; Cosmic Darts: cast the chosen shield spell (still the player's shield)
    ldr  r5, [r2]
    cmp  r5, #0
    beq  @@ncd
    mov  r1, #0
    str  r1, [r2]
    ldrb r1, [r5, #2]
    cmp  r1, #0x10
    bne  @@ncd
    mov  r0, r5                           ; (a DM3 spell that needs a target is not cast - "you may": its targets
    bl   nc_cdok                          ; are chosen before state 300, which this cast starts at)
    cmp  r0, #0
    beq  @@ncd
    ldr  r1, =0x02010918
    str  r5, [r1]
    mov  r0, r5                           ; into the casting zone 2 (as a spell played from the hand: after it
    mov  r1, #2                           ; resolves, state 301 puts it into the graveyard)
    mov  r2, #0
    bl   nc_fxmove
    ldr  r0, =300                         ; (the spell's effect directly: no cost step)
    ldr  r3, =0x080256D9
    bl   bx_r3
    pop  {r0-r2, r4, r5}
    pop  {r3}
    bx   r3
@@ncd:
    ldr  r2, =SM_AGAIN                    ; run a repeated summon effect once more?
    ldr  r5, [r2]
    cmp  r5, #0
    bne  @@smh
    ldr  r1, =SP_RUN                      ; (Main, nothing pending: no spell's "trig" entry runs)
    str  r5, [r1]
    ldr  r1, =EFF_OVR
    str  r5, [r1]
    b    @@nsm
@@smh:
    mov  r1, #0
    str  r1, [r2]
    ldrb r1, [r5, #2]                     ; still in the player's battle zone (a spell: in his graveyard)
    cmp  r1, #8
    beq  @@start2
    cmp  r1, #4
    beq  @@start2
    ldr  r2, =SM_CARD
    mov  r1, #0
    str  r1, [r2]
@@nsm:
    ldr  r4, =SS_CUR
    ldr  r2, =SS_AGAIN                    ; run the same Silent Skill once more?
    ldr  r5, [r2]
    cmp  r5, #0
    beq  @@next
    mov  r1, #0
    str  r1, [r2]
    mov  r0, r5
    bl   nc_ss_is
    cmp  r0, #0
    beq  @@next
    ldr  r2, =SS_REP
    mov  r1, #0
    strb r1, [r2, #1]                     ; not its first run
    b    @@start
@@next:
    ldr  r2, =SS_PEND
    ldr  r5, [r2]
    cmp  r5, #0
    beq  @@orig
    mov  r3, #0                           ; drop it from the queue
@@shift:
    ldr  r1, [r2, #4]
    str  r1, [r2]
    add  r2, #4
    add  r3, #1
    cmp  r3, #SS_N - 1
    blt  @@shift
    mov  r1, #0
    str  r1, [r2]
    mov  r0, r5                           ; still there (a queue left over from a duel that ended is ignored)?
    bl   nc_ss_is
    cmp  r0, #0
    beq  @@next
    sub  r0, #1                           ; NC_SS n: n - 1 more runs after this one
    ldr  r2, =SS_REP
    strb r0, [r2]
    mov  r1, #1
    strb r1, [r2, #1]                     ; its first run
@@start:
    str  r5, [r4]
@@start2:
    ldr  r1, =0x02010918
    str  r5, [r1]
    ldr  r0, =400
    ldr  r3, =0x080256D9
    bl   bx_r3
    pop  {r0-r2, r4, r5}
    pop  {r3}
    bx   r3
@@orig:                                   ; the replaced first instructions, then the rest of the idle task
    pop  {r0-r2, r4, r5}
    pop  {r3}
    mov  lr, r3
    push {r4-r7, lr}
    mov  r7, r10
    mov  r6, r9
    mov  r5, r8
    ldr  r3, =0x08007705
    bx   r3

.pool
; (0x08021852) r0 = 406 (the triggered effect is not used): a running Silent Skill that was declined -> untap
nc_ss_406:
    push {r0, r4, lr}
    ldr  r1, =ACT_CARD
    mov  r2, #0
    str  r2, [r1]
    ldr  r1, =SP_RUN
    str  r2, [r1]
    ldr  r1, =EFF_OVR
    str  r2, [r1]
    ldr  r1, =SM_ARM                      ; a declined (or impossible) run ends a repeated summon effect
    mov  r2, #0
    str  r2, [r1]                         ; SM_ARM
    str  r2, [r1, #4]                     ; SM_CARD
    str  r2, [r1, #8]                     ; SM_AGAIN
    bl   nc_two_end                       ; a two-step summon effect: its second step still runs
    ldr  r1, =SS_CUR
    ldr  r4, [r1]
    cmp  r4, #0
    beq  @@set
    ldr  r2, =0x02010918
    ldr  r2, [r2]
    cmp  r2, r4
    bne  @@set
    mov  r2, #0
    str  r2, [r1]
    ldr  r1, =SS_REP
    strb r2, [r1]                         ; no more runs
    ldrb r2, [r1, #1]
    cmp  r2, #0                           ; a later run declined: it stays tapped (the skill was used)
    beq  @@set
    mov  r0, r4
    mov  r1, #1
    ldr  r3, =0x0802BD95
    bl   bx_r3
@@set:
    pop  {r0}
    ldr  r3, =0x080256D9
    bl   bx_r3
    pop  {r4}
    pop  {r0}
    bx   r0

.pool
; (0x080370D0) r0 = 3: a triggered effect is over -> no Silent Skill is running
nc_ss_done:
    push {r0, r4, lr}
    ldr  r1, =ACT_CARD
    mov  r2, #0
    str  r2, [r1]
    ldr  r1, =SP_RUN                      ; (one resolution only: the redirect latch and the execution alias)
    str  r2, [r1]
    ldr  r1, =EFF_OVR
    str  r2, [r1]
    ldr  r1, =SS_CUR
    ldr  r0, [r1]
    mov  r2, #0
    str  r2, [r1]
    cmp  r0, #0
    bne  @@ss
    bl   nc_two_end                       ; a two-step summon effect: start its second step / finished
    mov  r2, #0
    ldr  r1, =SM_ARM                      ; a repeated summon effect (NC_RPT n) whose run is over?
    ldr  r4, [r1]
    str  r2, [r1]
    cmp  r4, #0                           ; (a summon's flow has already cleared [0x02010918] here, state 980;
    beq  @@go                             ; mode [0x02010901] is 5 while the effect runs)
    ldrb r1, [r4, #2]                     ; the player's, in the battle zone
    cmp  r1, #8
    bne  @@smend
    ldr  r1, =SM_CARD
    ldr  r2, [r1]
    cmp  r2, r4
    beq  @@smnext
    str  r4, [r1]                         ; its first run: n - 1 runs left
    mov  r0, r4
    bl   nc_rpt_of
    sub  r0, #1
    b    @@smhave
@@smnext:
    ldr  r1, =SM_LEFT
    ldrb r0, [r1]
@@smhave:
    cmp  r0, #0
    ble  @@smend
    sub  r0, #1
    ldr  r1, =SM_LEFT
    strb r0, [r1]
    ldr  r1, =SM_AGAIN
    str  r4, [r1]
    b    @@go
@@smend:
    ldr  r1, =SM_CARD
    mov  r2, #0
    str  r2, [r1]
    b    @@go
@@ss:
    ldr  r1, =SS_REP
    ldrb r2, [r1]
    cmp  r2, #0
    beq  @@go
    sub  r2, #1
    strb r2, [r1]
    ldr  r1, =SS_AGAIN
    str  r0, [r1]
@@go:
    pop  {r0}
    ldr  r3, =0x080256D9
    bl   bx_r3
    pop  {r4}
    pop  {r0}
    bx   r0

.pool
; (0x08003B9C) r0 = message id -> r0 = its text (bank table: the literal 0x08003BB4)
nc_lookmsg:
    ldr  r1, =0x0819                      ; "Attack on X! Y wins!" at the end of a duel that Bombazar's extra turn
    cmp  r0, r1                           ; ended ([0x02010860 + 0xA3] bit 7, nc_xtchg): its own text
    bne  @@nxt
    ldr  r1, =0x02010860 + 0xA3
    ldrb r1, [r1]
    lsr  r1, r1, #7
    beq  @@nxt
    ldr  r0, =NC_XTMSG
    b    @@look
@@nxt:
    push {r4, r5}
    ldr  r4, =0x02010918                  ; the current effect card, then the card of the last targeted action
    ldr  r2, [r4]
    ldr  r5, =ACT_CARD                    ; (summon effects clear 0x02010918)
    ldr  r5, [r5]
    ldr  r1, =0x08DE                      ; "The discarded Dava Torey came into the battle zone.": the card is the
    cmp  r0, r1                           ; current record of the replacement queue, [0x0201090C] (set at 0x08011018,
    bne  @@cand                           ; read at 0x0803398C), not the effect card (the discard spell)
    sub  r4, #0xC
    ldr  r2, [r4]
@@cand:
    cmp  r2, #0
    beq  @@next
    ldr  r1, =0x02000000                  ; a duel record (EWRAM)?
    cmp  r2, r1
    blo  @@next
    ldrh r2, [r2, #0x18]
    ldr  r1, =697
    cmp  r2, r1
    blo  @@next
    ldr  r1, =NC_MSGSUB
@@scan:
    ldrh r3, [r1]
    cmp  r3, #0
    beq  @@next
    cmp  r3, r2
    bne  @@skip
    ldrh r3, [r1, #2]
    cmp  r3, r0
    bne  @@skip
    ldrh r0, [r1, #4]
    b    @@done
@@skip:
    add  r1, #6
    b    @@scan
@@next:
    mov  r2, r5
    mov  r5, #0
    cmp  r2, #0
    bne  @@cand
    lsr  r1, r0, #8                       ; bank 0x0D ("X's tap ability ...") is shown before the ability runs:
    cmp  r1, #0xD                         ; the creature that is tapped for it, [0x02010908]
    bne  @@done
    cmp  r4, #0
    beq  @@done
    sub  r4, #0x10
    ldr  r2, [r4]
    mov  r4, #0
    b    @@cand
@@done:
    pop  {r4, r5}
@@look:
    ldr  r2, =0x08003BB4
    ldr  r2, [r2]
    lsr  r1, r0, #8
    lsl  r1, r1, #2
    ldr  r2, [r2, r1]
    mov  r1, #0xFF
    and  r1, r0
    lsl  r1, r1, #2
    ldr  r0, [r2, r1]
    bx   lr

.pool


; ------------------------------------------------------------------ "can't be chosen" wrappers
nc_yc_803A250:
    ldr  r3, =nc_yk_803A250 + 1
    b    nc_ywrap
.pool
nc_yk_803A250:                              ; copy of 0x0803A250's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x1C14
    .halfword 0x0600
    .halfword 0x0E06
    .halfword 0x0409
    .halfword 0x0C0F
    push {r0, r1}
    ldr  r0, =0x0803A25D
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_803A2C4:
    ldr  r3, =nc_yk_803A2C4 + 1
    b    nc_ywrap
.pool
nc_yk_803A2C4:                              ; copy of 0x0803A2C4's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x1C14
    .halfword 0x0600
    .halfword 0x0E06
    .halfword 0x0409
    .halfword 0x0C0F
    push {r0, r1}
    ldr  r0, =0x0803A2D1
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_803A3BC:
    ldr  r3, =nc_yk_803A3BC + 1
    b    nc_ywrap
.pool
nc_yk_803A3BC:                              ; copy of 0x0803A3BC's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x464F
    .halfword 0x4646
    .halfword 0xB4C0
    .halfword 0xB081
    .halfword 0x4691
    push {r0, r1}
    ldr  r0, =0x0803A3C9
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_803A450:
    ldr  r3, =nc_yk_803A450 + 1
    b    nc_ywrap
.pool
nc_yk_803A450:                              ; copy of 0x0803A450's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x4647
    .halfword 0xB480
    .halfword 0x1C15
    .halfword 0x0600
    .halfword 0x0E07
    push {r0, r1}
    ldr  r0, =0x0803A45D
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_803A4D8:
    ldr  r3, =nc_yk_803A4D8 + 1
    b    nc_ywrap
.pool
nc_yk_803A4D8:                              ; copy of 0x0803A4D8's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x464F
    .halfword 0x4646
    .halfword 0xB4C0
    .halfword 0xB081
    .halfword 0x4691
    push {r0, r1}
    ldr  r0, =0x0803A4E5
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_803A578:
    ldr  r3, =nc_yk_803A578 + 1
    b    nc_ywrap
.pool
nc_yk_803A578:                              ; copy of 0x0803A578's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x464F
    .halfword 0x4646
    .halfword 0xB4C0
    .halfword 0x1C1D
    .halfword 0x0600
    push {r0, r1}
    ldr  r0, =0x0803A585
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_803B600:
    ldr  r3, =nc_yk_803B600 + 1
    b    nc_ywrap
.pool
nc_yk_803B600:                              ; copy of 0x0803B600's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x464F
    .halfword 0x4646
    .halfword 0xB4C0
    .halfword 0xB081
    .halfword 0x4691
    push {r0, r1}
    ldr  r0, =0x0803B60D
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_8026FC8:
    ldr  r3, =nc_yk_8026FC8 + 1
    b    nc_ywrap
.pool
nc_yk_8026FC8:                              ; copy of 0x08026FC8's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x0600
    .halfword 0x0E06
    .halfword 0x0409
    .halfword 0x0C09
    .halfword 0x468C
    push {r0, r1}
    ldr  r0, =0x08026FD5
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_80334B0:
    ldr  r3, =nc_yk_80334B0 + 1
    b    nc_ywrap
.pool
nc_yk_80334B0:                              ; copy of 0x080334B0's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x464F
    .halfword 0x4646
    .halfword 0xB4C0
    .halfword 0x0600
    .halfword 0x0E00
    push {r0, r1}
    ldr  r0, =0x080334BD
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_8037D18:
    ldr  r3, =nc_yk_8037D18 + 1
    b    nc_ywrap
.pool
nc_yk_8037D18:                              ; copy of 0x08037D18's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x464F
    .halfword 0x4646
    .halfword 0xB4C0
    .halfword 0xB082
    .halfword 0x1C05
    push {r0, r1}
    ldr  r0, =0x08037D25
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_8037DC0:
    ldr  r3, =nc_yk_8037DC0 + 1
    b    nc_ywrap
.pool
nc_yk_8037DC0:                              ; copy of 0x08037DC0's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x464F
    .halfword 0x4646
    .halfword 0xB4C0
    .halfword 0xB083
    .halfword 0x0600
    push {r0, r1}
    ldr  r0, =0x08037DCD
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool
nc_yc_8037F6C:
    ldr  r3, =nc_yk_8037F6C + 1
    b    nc_ywrap
.pool
nc_yk_8037F6C:                              ; copy of 0x08037F6C's first 6 instructions, then on
    .halfword 0xB5F0
    .halfword 0x464F
    .halfword 0x4646
    .halfword 0xB4C0
    .halfword 0x4680
    .halfword 0x1C0D
    push {r0, r1}
    ldr  r0, =0x08037F79
    str  r0, [sp, #4]
    pop  {r0, pc}
.pool

; r3 = the copy to run (+1), [sp] = the caller's r3, lr = the caller's return
nc_ywrap:
    push {r0-r2}
    ldr  r0, =YW_DEPTH
    ldr  r1, [r0]
    add  r1, #1
    str  r1, [r0]
    lsl  r2, r1, #3
    add  r2, r0, r2                       ; entry d: the copy, the return address
    str  r3, [r2]
    mov  r3, lr
    str  r3, [r2, #4]
    cmp  r1, #1
    bne  @@go
    bl   nc_ysw_on                        ; outermost: swap the ids
@@go:
    pop  {r0-r2}
    pop  {r3}
    bl   @@call                           ; the routine, with the caller's registers and stack
    push {r0, r1}
    ldr  r0, =YW_DEPTH
    ldr  r1, [r0]
    lsl  r2, r1, #3
    add  r2, r0, r2
    ldr  r2, [r2, #4]
    mov  lr, r2
    sub  r1, #1
    str  r1, [r0]
    cmp  r1, #0
    bne  @@ret
    bl   nc_ysw_off                       ; outermost: restore the ids
    ldr  r0, =YW_DEPTH + 8
    ldr  r2, [r0, #4]
    mov  lr, r2
@@ret:
    pop  {r0, r1}
    bx   lr
@@call:
    push {r0-r2}
    ldr  r0, =YW_DEPTH
    ldr  r1, [r0]
    lsl  r1, r1, #3
    add  r0, r0, r1
    ldr  r0, [r0]
    str  r0, [sp, #8]
    pop  {r0, r1, pc}

.pool
; every NC_UNTGT card in a battle zone (zone 8 / 9) gets id 601; (record, id) kept in YW_LIST
nc_ysw_on:
    push {r4-r7, lr}
    ldr  r4, =0x020113BC
    mov  r5, #0
    ldr  r6, =YW_LIST
    mov  r7, #0
@@l:
    ldrb r0, [r4, #2]
    lsr  r0, r0, #1
    cmp  r0, #4
    bne  @@n
    ldrh r0, [r4, #0x18]
    ldr  r1, =697
    sub  r1, r0, r1
    bmi  @@n
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@n
    ldr  r2, =NC_UNTGT
    ldrb r2, [r2, r1]
    cmp  r2, #0
    beq  @@n
    cmp  r7, #8
    bhs  @@n
    str  r4, [r6]
    strh r0, [r6, #4]
    add  r6, #8
    add  r7, #1
    ldr  r0, =601
    strh r0, [r4, #0x18]
@@n:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@l
    ldr  r0, =YW_N
    str  r7, [r0]
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool
nc_ysw_off:
    ldr  r0, =YW_N
    ldr  r3, [r0]
    mov  r1, #0
    str  r1, [r0]
    ldr  r2, =YW_LIST
@@l:
    cmp  r3, #0
    beq  @@e
    ldr  r0, [r2]
    ldrh r1, [r2, #4]
    strh r1, [r0, #0x18]
    add  r2, #8
    sub  r3, #1
    b    @@l
@@e:
    bx   lr

.pool


; ------------------------------------------------------------------ multicolor: civilization checks (see tramp_c*)
; from tramp_c*: [sp] = the caller's r1, r0 = card id, the civilization in r7 / r8 / sb / r1 -> Z = the card has it
nc_civis_r7:
    pop  {r1}
    push {r1-r3, lr}
    mov  r1, r7
    b    nc_civis
nc_civis_r8:
    pop  {r1}
    push {r1-r3, lr}
    mov  r1, r8
    b    nc_civis
nc_civis_r9:
    pop  {r1}
    push {r1-r3, lr}
    mov  r1, r9
    b    nc_civis
nc_civis_r1:
    pop  {r1}
    push {r1-r3, lr}
nc_civis:
    push {r1}
    bl   nc_civmask
    pop  {r1}
    lsr  r0, r1
    mov  r1, #1
    and  r0, r1
    cmp  r0, #1
    pop  {r1-r3}
    pop  {r0}
    bx   r0

.pool


; ------------------------------------------------------------------ card file: page hook for 15 pages
; (copy of the translation's cf_page_hook, tools/oldcards_p2_code.asm, with the 15-page struct, NC_CFSETMAPS, and
; pages 5-14 copied once when missing)
nc_cf_page_hook:
    push {r4-r7, lr}
    sub  sp, #0x10
    ldr  r4, =NCF_STRUCT
    ldrb r0, [r4, #3]
    lsl  r0, r0, #2
    ldr  r1, =NC_CFSETMAPS
    ldr  r5, [r1, r0]
    ldr  r6, =NCF_LABELMAP
    add  r6, r4, r6
    mov  r0, lr
    ldr  r2, =0x08057BA3
    cmp  r0, r2
    beq  @@compare
    ldr  r0, [r1]
    str  r0, [r6]
@@compare:
    ldr  r0, [r6]
    cmp  r0, r5
    beq  @@cursor
    str  r5, [r6]
    ldr  r1, =NCF_STRUCT + 0x0A + 5 * 360
    ldrh r0, [r1]
    cmp  r0, #0
    bne  @@have_grid
    ldr  r0, =NC_CFGRID + 5 * 360
    ldr  r2, =1800
    swi  0x0B
@@have_grid:
    ldr  r0, =0x08B17000                  ; CF_TILES -> the blank tiles 0x52.. of the sheet in VRAM
    ldr  r1, =0x06000000 + 0x52 * 32
    ldr  r2, =0x04000000 + 13 * 8
    swi  0x0B
    ldr  r0, =NC_CFTILES                  ; the labels of pages 10-14 -> the blank tiles 0x71-0x7F
    ldr  r1, =0x06000000 + 0x71 * 32
    ldr  r2, =0x04000000 + 15 * 8
    swi  0x0B
    add  r0, r5, #0
    mov  r1, #0x40
    str  r1, [sp]
    mov  r1, #0
    str  r1, [sp, #4]
    str  r1, [sp, #8]
    mov  r2, #2
    str  r2, [sp, #0xC]
    mov  r2, #3
    mov  r3, #20
    ldr  r5, =0x0803DC79
    bl   @@via_r5
@@cursor:
    ldrb r0, [r4, #3]
    mov  r1, #180
    lsl  r1, r1, #1
    mul  r0, r1
    add  r0, #0x0A
    add  r5, r4, r0
    ldr  r7, =NCF_COL
    add  r7, r4, r7
    ldrh r1, [r7]
    ldrh r6, [r7, #2]
    mov  r3, #18
@@row:
    mov  r0, #20
    mul  r0, r6
    add  r0, r5, r0
    mov  r2, #10
@@col:
    lsl  r4, r1, #1
    ldrh r4, [r0, r4]
    cmp  r4, #0
    bne  @@found
    sub  r1, #1
    bpl  @@col_ok
    mov  r1, #9
@@col_ok:
    sub  r2, #1
    bne  @@col
    mov  r1, #0
    sub  r6, #1
    bpl  @@row_ok
    mov  r6, #17
@@row_ok:
    sub  r3, #1
    bne  @@row
    b    @@done
@@found:
    strh r1, [r7]
    strh r6, [r7, #2]
@@done:
    add  sp, #0x10
    pop  {r4-r7}
    pop  {r3}
    mov  lr, r3
    push {r4-r7, lr}
    mov  r7, r10
    mov  r6, r9
    mov  r5, r8
    ldr  r3, =0x0805718D
    bx   r3
@@via_r5:
    bx   r5

.pool


; ------------------------------------------------------------------ multicolor: duel card map entries (see the hook)
nc_cardframe:
    push {r4-r7, lr}
    sub  sp, #8                           ; [sp + i]: civilization i of the card (0 = the record's, then the others)
    mov  r4, r0
    mov  r5, r1
    bl   @@orig
    ldrb r0, [r4, #1]
    mov  r1, #8
    tst  r0, r1
    bne  @@ret                            ; face down
    ldrh r0, [r4, #0x18]
    bl   nc_civmask
    mov  r6, r0                           ; all civilizations
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r7, [r0]                         ; the first (the record's)
    mov  r0, sp
    strb r7, [r0]
    mov  r0, #1
    lsl  r0, r7
    bic  r6, r0
    beq  @@ret                            ; one civilization
    mov  r2, #1                           ; count
    mov  r1, #0
@@scan:
    mov  r0, r6
    lsr  r0, r1
    mov  r3, #1
    tst  r0, r3
    beq  @@ns
    mov  r0, sp
    strb r1, [r0, r2]
    add  r2, #1
@@ns:
    add  r1, #1
    cmp  r1, #5
    blt  @@scan
    sub  r2, #2
    lsl  r2, r2, #4
    ldr  r0, =nc_cfpat
    add  r6, r0, r2                       ; the pattern for this count
    add  r7, #6
    lsl  r7, r7, #12                      ; palette bank of the first civilization
    ldrb r0, [r4, #1]
    mov  r4, #4
    and  r4, r0                           ; tapped: the card lies sideways (pattern transposed)
    mov  r2, #0
@@k:
    mov  r0, #15
    and  r0, r2                           ; cell = row * 4 + column
    cmp  r4, #0
    beq  @@up
    mov  r1, #3
    and  r1, r0
    lsl  r1, r1, #2
    lsr  r0, r0, #2
    add  r0, r1                           ; column * 4 + row
@@up:
    ldrb r1, [r6, r0]
    cmp  r1, #0
    beq  @@next                           ; the first civilization's cell
    mov  r0, sp
    ldrb r1, [r0, r1]
    add  r1, #6
    lsl  r1, r1, #12                      ; palette bank of that civilization
    lsl  r0, r2, #1
    ldrh r3, [r5, r0]
    lsr  r0, r3, #12
    lsl  r0, r0, #12
    cmp  r0, r7
    bne  @@next
    lsl  r3, r3, #20
    lsr  r3, r3, #20
    orr  r3, r1
    lsl  r0, r2, #1
    strh r3, [r5, r0]
@@next:
    add  r2, #1
    cmp  r2, #32
    blt  @@k
@@ret:
    add  sp, #8
    pop  {r4-r7}
    pop  {r0}
    bx   r0
@@orig:                                   ; the replaced first instructions of 0x08038B84, then the rest
    push {r4-r7, lr}
    mov  r7, r10
    mov  r6, r9
    mov  r5, r8
    ldr  r3, =0x08038B8D
    bx   r3

.pool
; nc_cardframe patterns: for 2 .. 5 civilizations, 4 rows x 4 columns (the upright card uses columns 0-2) = which
; of the card's civilizations a cell shows (0 = the first). 2: a vertical line after column NC_SPLITCOL (1 or 2);
; 3: three stripes; 4: the corners of the visible frame below the picture (rows 2 / 3, left / right column; the
; rows behind the picture follow row 2), the middle column the first; 5: those corners = civilizations 1-4, the
; middle column the fifth.
nc_cfpat:
    .byte 0, NC_SPLITCOL <= 1, 1, 0,  0, NC_SPLITCOL <= 1, 1, 0,  0, NC_SPLITCOL <= 1, 1, 0,  0, NC_SPLITCOL <= 1, 1, 0
    .byte 0, 1, 2, 0,  0, 1, 2, 0,  0, 1, 2, 0,  0, 1, 2, 0
    .byte 0, 0, 1, 0,  0, 0, 1, 0,  0, 0, 1, 0,  2, 0, 3, 0
    .byte 0, 4, 1, 0,  0, 4, 1, 0,  0, 4, 1, 0,  2, 4, 3, 0
.align 4


; ------------------------------------------------------------------ power bonuses (see the hook)
nc_power:
    push {r4-r7, lr}
    mov  r4, r0
    mov  r5, r1
    bl   @@orig
    mov  r7, r0
    ldrb r0, [r4, #2]
    mov  r1, #8
    tst  r0, r1
    beq  @@ret                            ; not in a battle zone
    mov  r0, r4
    bl   nc_powbonus
    push {r0}
    mov  r0, r4
    bl   nc_auraof                        ; + the power auras of granters in its battle zone
    pop  {r1}
    add  r0, r1
    push {r0}
    mov  r0, r4                           ; + PW_TURN (until the end of the turn)
    bl   nc_pwturn
    pop  {r1}
    add  r0, r1
    push {r0}
    ldr  r0, [r4, #4]                     ; + PA_TURN while attacking (+4 bit 17)
    ldr  r1, =0x20000
    tst  r0, r1
    beq  @@npa
    mov  r0, r4
    ldr  r1, =0x020113BC
    sub  r0, r0, r1
    mov  r1, #0
@@dv:
    cmp  r0, #0x48
    blt  @@dvx
    sub  r0, #0x48
    add  r1, #1
    b    @@dv
@@dvx:
    ldr  r0, =PA_TURN
    ldrb r0, [r0, r1]
    ldr  r1, =1000
    mul  r0, r1
    pop  {r1}
    add  r0, r1
    b    @@pax
@@npa:
    pop  {r0}
@@pax:
    cmp  r0, #0
    beq  @@ret
    ldr  r1, [r5]
    add  r1, r0
    str  r1, [r5]
    add  r7, r0
@@ret:
    mov  r0, r7
    pop  {r4-r7}
    pop  {r1}
    bx   r1
@@orig:                                   ; the replaced first instructions of 0x0803BA98, then the rest
    push {r4, r5, lr}
    add  r4, r0, #0
    add  r5, r1, #0
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x0803BAA1
    bx   r3

.pool
; r0 = record -> r0 = its NC_POWB bonus. Entry: +0 zone (1 battle, 2 mana, 3 shields), +1 side (0 own, 1 the
; opponent's, 2 both), +2 tapped (0 any, 1 tapped, 2 untapped), +3 flags (1 not itself, 2 only while attacking,
; 4 count civilizations instead of cards), +4 civilization mask (0 = any), +5 amount in 1000s
nc_powbonus:
    push {r4-r6, lr}
    mov  r4, r0
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@zero
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@zero
    lsl  r1, r1, #3
    ldr  r2, =NC_POWB
    add  r5, r2, r1
    ldrb r0, [r5, #5]
    cmp  r0, #0
    beq  @@zero
    ldrb r0, [r5, #3]
    mov  r1, #2
    tst  r0, r1
    beq  @@count
    ldr  r0, [r4, #4]                     ; attacking: record +4 bit 17 (set by 0x08032614)
    mov  r1, #0x80
    lsl  r1, r1, #10
    tst  r0, r1
    beq  @@zero
@@count:
    ldrb r0, [r5, #3]                     ; flag 16: only while attacking a creature (+6: with power >= n * 1000)
    mov  r1, #16
    tst  r0, r1
    beq  @@nf16
    mov  r0, r4
    bl   nc_attacked                      ; r0 = the creature it attacks or 0
    cmp  r0, #0
    beq  @@zero
    ldrb r1, [r5, #6]
    cmp  r1, #0
    beq  @@nf16
    sub  sp, #4
    mov  r1, sp
    ldr  r3, =0x0803BA99
    bl   bx_r3
    ldr  r0, [sp]
    add  sp, #4
    ldrb r1, [r5, #6]
    ldr  r2, =1000
    mul  r1, r2
    cmp  r0, r1
    blt  @@zero
@@nf16:
    ldrb r0, [r5, #3]                     ; flag 32: only while battling a creature of the civilizations +7
    mov  r1, #32
    tst  r0, r1
    beq  @@nf32
    mov  r0, r4
    bl   nc_attacked
    cmp  r0, #0
    bne  @@foe
    ldr  r2, =0x02010860                  ; or it is attacked: the attacker +0xA4 attacks it (+0xA8)
    mov  r1, r2
    add  r1, #0xA8
    ldr  r1, [r1]
    cmp  r1, r4
    bne  @@zero
    add  r2, #0xA4
    ldr  r0, [r2]
    cmp  r0, #0
    beq  @@zero
    ldr  r1, [r0, #4]
    mov  r2, #0x80
    lsl  r2, r2, #10
    tst  r1, r2
    beq  @@zero
@@foe:
    ldrh r0, [r0, #0x18]
    bl   nc_civmask
    ldrb r1, [r5, #7]
    tst  r0, r1
    beq  @@zero
@@nf32:
    mov  r0, r4
    mov  r1, r5
    bl   nc_powcount
    ldrb r1, [r5, #5]
    mul  r0, r1
    ldr  r1, =1000
    mul  r0, r1
    b    @@ret
@@zero:
    mov  r0, #0
@@ret:
    pop  {r4-r6}
    pop  {r1}
    bx   r1

.pool
; r0 = record, r1 = its NC_POWB entry -> r0 = the count (cards, or civilizations with flag 4)
nc_powcount:
    push {r4-r7, lr}
    mov  r2, r8
    mov  r3, r9
    mov  r4, r10
    push {r2-r4}
    mov  r6, r0                           ; the card itself
    mov  r7, r1                           ; entry
    ldrb r0, [r7]
    cmp  r0, #0
    bne  @@zone
    mov  r0, #1                           ; zone 0: a fixed bonus (count 1)
    b    @@out
@@zone:
    mov  r1, #8
    cmp  r0, #1
    beq  @@z
    mov  r1, #0x20
    cmp  r0, #2
    beq  @@z
    mov  r1, #0x40
    cmp  r0, #4                           ; 4 hand, 5 graveyard
    beq  @@z
    mov  r1, #4
    cmp  r0, #5
    beq  @@z
    mov  r1, #0x10
@@z:
    mov  r8, r1                           ; zone base
    mov  r0, #0
    mov  r9, r0                           ; count
    mov  r10, r0                          ; civilization mask (flag 4)
    ldr  r4, =0x020113BC
    mov  r5, #0
@@l:
    ldrb r0, [r4, #2]
    mov  r1, #0xFE
    and  r1, r0
    cmp  r1, r8
    bne  @@n                              ; another zone
    ldrb r2, [r7, #1]
    cmp  r2, #2
    beq  @@side_ok
    mov  r1, #1
    and  r0, r1                           ; its owner
    ldrb r3, [r6, #2]
    and  r3, r1                           ; the card's owner
    eor  r3, r2                           ; side 1: the other one
    cmp  r0, r3
    bne  @@n
@@side_ok:
    mov  r0, r8
    cmp  r0, #8
    bne  @@nounder
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@n                              ; under an evolution creature
@@nounder:
    ldrb r0, [r7, #3]
    mov  r1, #1
    tst  r0, r1
    beq  @@self_ok
    cmp  r4, r6
    beq  @@n
@@self_ok:
    ldrb r0, [r7, #3]                     ; flag 8: only cards with its id
    mov  r1, #8
    tst  r0, r1
    beq  @@id_ok
    ldrh r0, [r4, #0x18]
    ldrh r1, [r6, #0x18]
    cmp  r0, r1
    bne  @@n
@@id_ok:
    ldrb r2, [r7, #2]
    cmp  r2, #0
    beq  @@tap_ok
    ldrb r0, [r4, #1]
    mov  r1, #4
    and  r0, r1                           ; tapped?
    cmp  r2, #1
    bne  @@want_untapped
    cmp  r0, #0
    beq  @@n
    b    @@tap_ok
@@want_untapped:
    cmp  r0, #0
    bne  @@n
@@tap_ok:
    ldrb r0, [r7, #4]
    ldrb r1, [r7, #3]
    mov  r2, #4
    and  r1, r2
    orr  r0, r1                           ; a civilization test or civilization count needs the mask
    cmp  r0, #0
    beq  @@take
    ldrh r0, [r4, #0x18]
    bl   nc_civmask
    ldrb r1, [r7, #3]
    mov  r2, #4
    tst  r1, r2
    beq  @@civfilter
    mov  r1, r10
    orr  r1, r0
    mov  r10, r1
    b    @@n
@@civfilter:
    ldrb r1, [r7, #4]
    tst  r0, r1
    beq  @@n
@@take:
    mov  r0, r9
    add  r0, #1
    mov  r9, r0
@@n:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@l
    ldrb r1, [r7, #3]
    mov  r2, #4
    tst  r1, r2
    beq  @@cards
    mov  r1, r10                          ; civilizations: the bits of the mask
    mov  r0, #0
@@pop:
    cmp  r1, #0
    beq  @@out
    mov  r2, #1
    and  r2, r1
    add  r0, r2
    lsr  r1, r1, #1
    b    @@pop
@@cards:
    mov  r0, r9
@@out:
    pop  {r2-r4}
    mov  r8, r2
    mov  r9, r3
    mov  r10, r4
    pop  {r4-r7}
    pop  {r1}
    bx   r1

.pool
; (0x08031718, the breaker id chain) r1 = the card's id, or NC_BRK's DM3 id for it; r0 = 0x20D as the replaced code
nc_brkid:
    ldrh r1, [r6, #0x18]
    push {r2}
    ldr  r0, =697
    sub  r0, r1, r0
    bmi  @@d
    ldr  r2, =NC_MAXID - 697
    cmp  r0, r2
    bhi  @@d
    lsl  r0, r0, #1
    ldr  r2, =NC_BRK
    ldrh r0, [r2, r0]
    cmp  r0, #0
    beq  @@d
    mov  r1, r0
@@d:
    pop  {r2}
    ldr  r0, =0x20D
    bx   lr

.pool


; ------------------------------------------------------------------ blocks if able (see the hook) -> r6, r7
nc_blkcheck:
    push {r4, r5, lr}
    mov  r6, #0x82
    lsl  r6, r6, #4                       ; message 0x820
    ldr  r7, =0x107                       ; state 263: "Don't block. Is that OK?"
    ldr  r0, =0x02010860 + 0xA4
    ldr  r4, [r0]                         ; the attacker
    cmp  r4, #0
    beq  @@ret
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #16]
    mov  r1, #0x20
    tst  r0, r1
    bne  @@ret                            ; "this creature can't be blocked"
    ldrb r5, [r4, #2]
    mov  r1, #1
    and  r5, r1
    eor  r5, r1
    add  r5, #8                           ; the defender's battle zone
    ldr  r4, =0x020113BC
    mov  r2, #0
@@l:
    ldrb r0, [r4, #2]
    cmp  r0, r5
    bne  @@n
    ldrb r0, [r4, #1]
    mov  r1, #4
    tst  r0, r1
    bne  @@n                              ; tapped
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@n                              ; under an evolution creature
    ldrh r0, [r4, #0x18]
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@n
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@n
    ldr  r1, =NC_BLKF
    ldrb r0, [r1, r0]
    cmp  r0, #0
    beq  @@n
    mov  r6, #0                           ; it must block: refuse "don't block"
    mov  r7, #0
    b    @@ret
@@n:
    add  r4, #0x48
    add  r2, #1
    cmp  r2, #82
    blt  @@l
@@ret:
    pop  {r4, r5}
    pop  {r3}
    bx   r3

.pool


; ------------------------------------------------------------------ two-step summon effects (see the hook)
; r0 = record (nc_trigchk): a card with NC_ALIAS2 -> NC2_CARD = it, phase 1 (unless its second step runs)
nc_two_arm:
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@x
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@x
    lsl  r1, r1, #1
    ldr  r2, =NC_ALIAS2
    ldrh r1, [r2, r1]
    cmp  r1, #0
    beq  @@x
    ldr  r2, =NC2_CARD
    ldr  r1, [r2]
    cmp  r1, r0
    bne  @@arm
    ldrb r1, [r2, #4]
    cmp  r1, #2
    beq  @@run                            ; its second step is being checked
    b    @@new
@@arm:                                    ; another card whose second step still waits: keep it
    cmp  r1, #0
    beq  @@new
    ldrb r3, [r2, #4]
    cmp  r3, #2
    bne  @@ph1
    ldrb r3, [r2, #5]
    cmp  r3, #0
    bne  @@new                            ; (its second step runs right now)
    b    @@keep
@@ph1:
    ldrb r3, [r1, #2]                     ; the player's spell cast in the computer's turn: still phase 1, in his
    cmp  r3, #4                           ; graveyard
    bne  @@new
@@keep:
    push {r0, r2}
    ldr  r2, =NC2_Q
    mov  r3, #8
@@q:
    ldr  r0, [r2]
    cmp  r0, #0
    beq  @@put
    add  r2, #4
    sub  r3, #1
    bne  @@q
    b    @@qx
@@put:
    str  r1, [r2]
@@qx:
    pop  {r0, r2}
@@new:
    str  r0, [r2]
    mov  r1, #1
    strb r1, [r2, #4]
    ldr  r3, =LAST_GY                     ; (a new two-step run: no graveyard return seen yet)
    mov  r1, #0
    strh r1, [r3]
@@run:
    mov  r1, #1
    strb r1, [r2, #5]                     ; a step runs (the next end event belongs to it)
@@x:
    bx   lr

.pool
; an effect is over / declined: phase 1 -> phase 2 and run the card again (if it is still in the player's battle
; zone); phase 2 -> done
nc_two_end:
    ldr  r0, =NC2_CARD
    ldr  r1, [r0]
    cmp  r1, #0
    beq  @@x
    ldrb r2, [r0, #5]
    cmp  r2, #0
    beq  @@x                              ; this step's end was handled already (406, then the effect's end)
    mov  r2, #0
    strb r2, [r0, #5]
    ldrb r2, [r0, #4]
    cmp  r2, #1
    bne  @@clear
    ldrb r2, [r1, #2]
    cmp  r2, #8
    beq  @@two
    cmp  r2, #4                           ; (or the player's spell, in his graveyard by now)
    bne  @@clear
@@two:
    mov  r2, #2
    strb r2, [r0, #4]
    ldr  r0, =SM_AGAIN
    str  r1, [r0]
    b    @@x
@@clear:                                  ; done: the next waiting card that is still there, if any
    push {r3}
@@pop:
    ldr  r1, =NC2_Q
    ldr  r2, [r1]
    str  r2, [r0]
    cmp  r2, #0
    beq  @@none
    mov  r3, #7
    push {r2}
@@sh:
    ldr  r2, [r1, #4]
    str  r2, [r1]
    add  r1, #4
    sub  r3, #1
    bne  @@sh
    str  r3, [r1]
    pop  {r2}
    ldrb r3, [r2, #2]
    cmp  r3, #4
    beq  @@go
    cmp  r3, #8
    bne  @@pop
@@go:
    mov  r3, #2
    strb r3, [r0, #4]
    ldr  r0, =SM_AGAIN
    str  r2, [r0]
    pop  {r3}
    bx   lr
@@none:
    strb r2, [r0, #4]
    pop  {r3}
@@x:
    bx   lr

.pool
; (0x08020632, from tramp_ns: [sp] = the caller's r3) r0 = the card's id (0x8000 | id in the second step of its
; two-step effect), then cmp r0, r1 as the replaced code; the flags go back
; (replaces 0x08034FD0, r0 = a creature that enters the battle zone) as the original: +4 |= 0x4000, and 0x2000
; (summoning sickness) unless it has speed attacker (DB 12.2), +0x34 bit 2, or id 0x1BB / effect 0x242 rules - but
; first the granted abilities are rebuilt, so a speed attacker grant (Mykee's Pliers) counts for it
; (replaces the entry of 0x0803528C(r0 = record, r1 = action): it copies the action's 3 bytes of 0x08213AB4 to
; 0x03000CD0 / CD5 / CD6) runs the original, then for a new card with NC_MAXN sets the limit 0x03000CD6 (actions
; 0x11 / 0x64, "opponent's shield to the graveyard", allow up to 3: Invincible Cataclysm's)
nc_actset:
    push {r0, r1, lr}
    ldr  r2, =@@back + 1
    mov  lr, r2
    push {r4-r7, lr}
    mov  r7, r9
    mov  r6, r8
    push {r6, r7}
    ldr  r3, =0x08035295
    bx   r3
@@back:
    pop  {r1-r3}                          ; record, action, the caller's lr
    push {r0, r3}
    ldr  r0, =ACT_NUM
    strb r2, [r0]
    ldr  r0, =ACT_CARD
    str  r1, [r0]
    ldrh r0, [r1, #0x18]
    ldr  r2, =697
    sub  r0, r0, r2
    bmi  @@x
    ldr  r2, =NC_MAXID - 697
    cmp  r0, r2
    bhi  @@x
    ldr  r2, =NC_MAXN
    ldrb r0, [r2, r0]
    cmp  r0, #0
    beq  @@x
    cmp  r0, #0xFD                        ; 0xFD: the number of cards in its owner's hand
    bne  @@nfd
    ldrb r2, [r1, #2]
    mov  r0, #1
    and  r2, r0
    mov  r0, #0x40
    orr  r2, r0
    mov  r0, #0
    ldr  r3, =0x020113BC
    push {r4}
    mov  r4, #82
@@hc:
    push {r1}
    ldrb r1, [r3, #2]
    cmp  r1, r2
    bne  @@hcn
    add  r0, #1
@@hcn:
    pop  {r1}
    add  r3, #0x48
    sub  r4, #1
    bne  @@hc
    pop  {r4}
    cmp  r0, #0
    bne  @@set
    mov  r0, #1
    b    @@set
@@nfd:
    cmp  r0, #0xFC                        ; 0xFC: its owner's creatures in the battle zone (Ularus)
    bne  @@nfc
    ldrb r0, [r1, #2]
    mov  r2, #1
    and  r0, r2
    ldr  r3, =nc_bzcount + 1
    bl   bx_r3
    cmp  r0, #0
    bne  @@set
    mov  r0, #1
    b    @@set
@@nfc:
    cmp  r0, #0xFE                        ; 0xFE: FX_N (as many as its first step moved; at least 1)
    bne  @@nfe
    ldr  r0, =FX_N
    ldrb r0, [r0]
    cmp  r0, #0
    bne  @@set
    mov  r0, #1
    b    @@set
@@nfe:
    cmp  r0, #0xFF                        ; 0xFF: 1 + the cards with its id in each graveyard ("Cloned" spells)
    bne  @@set
    ldrh r1, [r1, #0x18]
    mov  r0, #1
    ldr  r2, =0x020113BC
    mov  r3, #82
@@g:
    push {r3}
    ldrb r3, [r2, #2]
    lsr  r3, r3, #1
    cmp  r3, #2
    bne  @@gn
    ldrh r3, [r2, #0x18]
    cmp  r3, r1
    bne  @@gn
    add  r0, #1
@@gn:
    pop  {r3}
    add  r2, #0x48
    sub  r3, #1
    bne  @@g
@@set:
    ldr  r2, =0x03000CD6
    strb r0, [r2]
@@x:
    ldr  r0, =ACT_CARD                    ; NC_TCOND flag 32: the action's zone is both battle zones (0x83)
    ldr  r0, [r0]
    ldrh r0, [r0, #0x18]
    ldr  r2, =697
    sub  r0, r0, r2
    bmi  @@x2
    ldr  r2, =NC_MAXID - 697
    cmp  r0, r2
    bhi  @@x2
    lsl  r0, r0, #1
    ldr  r2, =NC_TCOND
    ldrb r0, [r2, r0]
    mov  r2, #32
    tst  r0, r2
    beq  @@x2
    ldr  r2, =0x03000CD0
    mov  r0, #0x83
    strb r0, [r2]
@@x2:
    pop  {r0, r3}
    bx   r3

.pool
nc_entsick:
    push {r4, lr}
    sub  sp, #4
    mov  r4, r0
    bl   nc_enterhook
    bl   nc_grant_update
    mov  r0, r4                           ; Mystic Magician / Live and Breathe / Zaltan
    ldr  r3, =nc_enter2 + 1
    bl   bx_r3
    mov  r1, #0
    mov  r0, sp
    strb r1, [r0]
    ldr  r0, [r4, #4]
    mov  r1, #0x80
    lsl  r1, r1, #7
    orr  r0, r1
    str  r0, [r4, #4]
    ldrh r0, [r4, #0x18]
    bl   nc_dbrec
    ldr  r0, [r0, #0xC]
    mov  r2, #4
    tst  r0, r2
    bne  @@ret
    ldrh r1, [r4, #0x34]
    tst  r1, r2
    bne  @@ret
    mov  r0, r4
    mov  r1, #0x80
    ldr  r3, =0x0803360D
    bl   bx_r3
    lsl  r0, r0, #24
    cmp  r0, #0
    beq  @@sick
    ldr  r0, =0x1BB
    ldrb r2, [r4, #2]
    mov  r1, #1
    and  r1, r2
    mov  r2, #8
    orr  r1, r2
    mov  r2, sp
    ldr  r3, =0x0803A70D
    bl   bx_r3
    mov  r0, sp
    ldrb r0, [r0]
    cmp  r0, #0
    bne  @@ret
@@sick:
    ldr  r0, [r4, #4]
    mov  r1, #0x80
    lsl  r1, r1, #6
    orr  r0, r1
    str  r0, [r4, #4]
@@ret:
    add  sp, #4
    pop  {r4}
    pop  {r0}
    bx   r0

.pool
nc_sick:
    pop  {r3}
    push {r0, r3, lr}
    bl   nc_grant_update
    pop  {r0, r3}
    pop  {r1}
    mov  lr, r1
    ldr  r1, =0x08031D51
    bx   r1

.pool
nc_scanid:
    pop  {r3}
    push {r2, r3, lr}
    ldrh r0, [r7, #0x18]
    ldr  r2, =NC2_CARD
    ldr  r3, [r2]
    cmp  r3, r7
    bne  @@c
    ldrb r3, [r2, #4]
    cmp  r3, #2
    bne  @@c
    ldr  r3, =0x8000
    orr  r0, r3
@@c:
    cmp  r0, r1
    pop  {r2, r3}
    pop  {pc}

.pool


; ------------------------------------------------------------------ trigger conditions (NC_COND)
; r0 = record -> r0 = 0 if its current step (bit 0 the first, bit 1 the second of a two-step effect) needs a
; creature with blocker (16.1) in the opponent's battle zone and there is none (DM3's action 0x12 "choose a creature
; that has blocker" would otherwise wait for a target that does not exist), else 1
nc_trigcond:
    push {r4-r6, lr}
    mov  r4, r0
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@ok
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@ok
    ldr  r2, =NC_SHCOND                   ; NC_SHCOND: 0x80 the opponent's shields (else its owner's), 0x40 at
    ldrb r5, [r2, r1]                     ; most (else at least), bits 0-5 how many
    cmp  r5, #0
    beq  @@nsh
    ldrb r0, [r4, #2]
    mov  r2, #1
    and  r0, r2
    lsr  r3, r5, #7
    eor  r0, r3
    add  r0, #0x10                        ; that player's shield zone
    ldr  r2, =0x020113BC
    mov  r3, #0
    mov  r6, #82
@@sc:
    ldrb r1, [r2, #2]
    cmp  r1, r0
    bne  @@scn
    add  r3, #1
@@scn:
    add  r2, #0x48
    sub  r6, #1
    bne  @@sc
    mov  r0, #0x3F
    and  r0, r5
    mov  r2, #0x40
    tst  r5, r2
    bne  @@most
    cmp  r3, r0
    blt  @@fail
    b    @@nsh0
@@most:
    cmp  r3, r0
    bgt  @@fail
@@nsh0:
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
@@nsh:
    ldr  r2, =NC_PLIM                     ; NC_PLIM n: needs an opponent's creature with power n * 1000 or less
    ldrb r5, [r2, r1]
    cmp  r5, #0
    beq  @@npl
    ldr  r2, =1000
    mul  r5, r2
    ldrb r6, [r4, #2]
    mov  r2, #1
    and  r6, r2
    eor  r6, r2
    add  r6, #8                           ; the opponent's battle zone
    push {r4, r7}
    ldr  r4, =0x020113BC
    mov  r7, #82
@@pl:
    ldrb r0, [r4, #2]
    cmp  r0, r6
    bne  @@pln
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@pln
    sub  sp, #4
    mov  r0, r4
    mov  r1, sp
    ldr  r3, =0x0803BA99
    bl   bx_r3
    ldr  r0, [sp]
    add  sp, #4
    cmp  r0, r5
    ble  @@plok
@@pln:
    add  r4, #0x48
    sub  r7, #1
    bne  @@pl
    pop  {r4, r7}
    b    @@fail
@@plok:
    pop  {r4, r7}
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
@@npl:
    ldr  r2, =NC_COND
    ldrb r5, [r2, r1]
    cmp  r5, #0
    beq  @@ok
    mov  r6, #1
    ldr  r2, =NC2_CARD
    ldr  r3, [r2]
    cmp  r3, r4
    bne  @@ph
    ldrb r3, [r2, #4]
    cmp  r3, #2
    bne  @@ph
    mov  r6, #2
@@ph:
    tst  r5, r6
    beq  @@ok
    ldrb r5, [r4, #2]
    mov  r1, #1
    and  r5, r1
    eor  r5, r1
    add  r5, #8                           ; the opponent's battle zone
    ldr  r4, =0x020113BC
    mov  r6, #0
@@l:
    ldrb r0, [r4, #2]
    cmp  r0, r5
    bne  @@n
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@n
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #16]
    mov  r1, #2
    tst  r0, r1
    bne  @@ok
@@n:
    add  r4, #0x48
    add  r6, #1
    cmp  r6, #82
    blt  @@l
@@fail:
    mov  r0, #0
    b    @@ret
@@ok:
    mov  r0, #1
@@ret:
    pop  {r4-r6}
    pop  {r1}
    bx   r1

.pool


; ------------------------------------------------------------------ static ability grants (NC_GRANT)
; Once per idle frame (nc_ss_tick): for every granter in a battle zone (NC_GRANT per id: +0 abilities 1 blocker /
; 2 slayer / 4 speed attacker, +1 civilization mask of the creatures it grants to, +2 1 = instead: its owner's
; creatures with a Silent Skill), every creature of its owner's battle zone that qualifies gets a copy of its card
; record with those bits (blocker 16.1, slayer 17.6, speed attacker 12.2) in GR_RECS, which nc_dbrec returns for its
; id. DM3 reads these bits from the record in many places (the battle routine caches the word +0x10), so the copy is
; the one way to reach them all. A record is per card id: the other player's copies of that id share it.
nc_grant_update:
    push {r4-r7, lr}
    mov  r0, r8
    mov  r1, r9
    push {r0, r1}
    ldr  r0, =GR_N
    mov  r1, #0
    str  r1, [r0]
    ldr  r0, =AURA_ANY
    strb r1, [r0]
    ldr  r4, =0x020113BC                  ; r4: the granter
    mov  r5, #0
@@g:
    ldrb r0, [r4, #2]
    mov  r1, #0xFE
    and  r1, r0
    cmp  r1, #8
    bne  @@gn
    ldrb r1, [r4, #0x1A]
    cmp  r1, #0
    bne  @@gn
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@gn
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@gn
    lsl  r1, r1, #2
    ldr  r2, =NC_AURA
    add  r2, #1
    ldrb r2, [r2, r1]
    cmp  r2, #0
    beq  @@noaura
    ldr  r2, =AURA_ANY
    mov  r3, #1
    strb r3, [r2]
@@noaura:
    ldr  r2, =NC_GRANT
    add  r7, r2, r1                       ; r7: its entry
    ldrb r1, [r7]
    cmp  r1, #0
    beq  @@gn
    mov  r8, r0                           ; its zone byte (owner = bit 0)
    ldrb r1, [r7, #3]                     ; +3 bit 0: only while its owner has 3+ Wave Strikers
    mov  r2, #1
    tst  r1, r2
    beq  @@wsok
    mov  r1, #0
    and  r0, r2
    bl   nc_ws_count
    cmp  r0, #3
    blt  @@gn
@@wsok:
    ldr  r6, =0x020113BC                  ; r6: a creature of that battle zone
    mov  r0, #0
    mov  r9, r0
@@c:
    ldrb r0, [r6, #2]
    cmp  r0, r8
    bne  @@cn
    ldrb r0, [r6, #0x1A]
    cmp  r0, #0
    bne  @@cn
    ldrb r0, [r7, #2]
    cmp  r0, #0
    beq  @@civ
    cmp  r0, #2
    bne  @@sp1
    mov  r0, r4                           ; special 2: creatures of the granter's races (its own + NC_EVO2)
    mov  r1, r6
    bl   nc_racematch
    cmp  r0, #0
    beq  @@cn
    b    @@take
@@sp1:
    ldrh r0, [r6, #0x18]                  ; special 1: creatures with a Silent Skill (NC_SS)
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@cn
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@cn
    ldr  r1, =NC_SS
    ldrb r0, [r1, r0]
    cmp  r0, #0
    beq  @@cn
    b    @@take
@@civ:
    ldrh r0, [r6, #0x18]
    bl   nc_civmask
    ldrb r1, [r7, #1]
    tst  r0, r1
    beq  @@cn
@@take:
    ldrh r0, [r6, #0x18]
    ldrb r1, [r7]
    bl   nc_grant_add
@@cn:
    add  r6, #0x48
    mov  r0, r9
    add  r0, #1
    mov  r9, r0
    cmp  r0, #82
    blt  @@c
@@gn:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@g
    ldr  r4, =0x020113BC                  ; NC_BRKRET creatures that broke a shield this turn: + DB 19.1
    mov  r5, #0
@@b:
    ldrb r0, [r4, #2]
    mov  r1, #0xFE
    and  r0, r1
    cmp  r0, #8
    beq  @@bz
    ldr  r0, =BROKE                       ; not in a battle zone (any more): no mark
    mov  r1, #0
    strb r1, [r0, r5]
    b    @@bn
@@bz:
    ldr  r0, =BROKE
    ldrb r0, [r0, r5]
    cmp  r0, #0
    beq  @@bn
    ldrh r0, [r4, #0x18]
    ldr  r1, =697
    sub  r1, r0, r1
    bmi  @@bn
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@bn
    ldr  r2, =NC_BRKRET
    ldrb r2, [r2, r1]
    cmp  r2, #0
    beq  @@bn
    mov  r1, #8
    bl   nc_grant_add
@@bn:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@b
    ldr  r7, =TG_LIST                     ; Silent Skill grants for this turn
    mov  r0, #4
    mov  r9, r0
@@t:
    ldrb r0, [r7, #1]
    cmp  r0, #0
    beq  @@tn
    ldr  r4, =0x020113BC
    mov  r5, #0
@@tc:
    ldrb r0, [r4, #2]
    ldrb r1, [r7]
    add  r1, #8
    cmp  r0, r1
    bne  @@tcn
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@tcn
    ldrh r0, [r4, #0x18]
    bl   nc_civmask
    ldrb r1, [r7, #2]
    tst  r0, r1
    beq  @@tcn
    ldrh r0, [r4, #0x18]
    ldrb r1, [r7, #1]
    bl   nc_grant_add
@@tcn:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@tc
@@tn:
    add  r7, #4
    mov  r0, r9
    sub  r0, #1
    mov  r9, r0
    bne  @@t
    bl   nc_grant_force                   ; "attacks if able" (FORCE marks, NC_STAT 1 Taunting Skyterror)
    pop  {r0, r1}
    mov  r8, r0
    mov  r9, r1
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; FORCE[k] -> its card gets 64 ("attacks each turn if able", DB 14.4); a tapped NC_STAT 1 creature during its owner's
; opponent's turn (mode [0x02010901] >= 0x13 = the computer's turn) -> each of the opponent's creatures gets it
nc_grant_force:
    push {r4-r7, lr}
    mov  r0, #64                          ; NC_STAT 64 (Lockdown Lizard): no creature has a tap ability (DB 13.0)
    mov  r1, #0xFF
    bl   nc_statcnt
    cmp  r0, #0
    beq  @@nolk
    ldr  r4, =0x020113BC
    mov  r5, #82
@@lk:
    ldrb r0, [r4, #2]
    lsr  r0, r0, #1
    cmp  r0, #4
    bne  @@lkn
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #13]
    mov  r1, #1
    tst  r0, r1
    beq  @@lkn
    ldrh r0, [r4, #0x18]
    mov  r1, #128
    bl   nc_grant_add
@@lkn:
    add  r4, #0x48
    sub  r5, #1
    bne  @@lk
@@nolk:
    bl   nc_evoseen                       ; Copper Locust
    ldr  r6, =TRUCE                       ; Miraculous Truce: the other player's creatures of those civilizations
    mov  r7, #0                           ; can't attack players (DB 14.5)
@@tr:
    ldrb r0, [r6, r7]
    cmp  r0, #0
    beq  @@trn
    ldr  r4, =0x020113BC
    mov  r5, #82
@@trl:
    ldrb r1, [r4, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@trc
    ldrb r2, [r4, #0x1A]
    cmp  r2, #0
    bne  @@trc
    mov  r2, #1
    and  r1, r2
    cmp  r1, r7
    beq  @@trc
    ldrh r0, [r4, #0x18]
    bl   nc_civmask
    ldrb r1, [r6, r7]
    tst  r0, r1
    beq  @@trc
    mov  r0, r4                           ; (not while the caster has a copy of that card in a battle zone)
    add  r1, r7, #1
    bl   nc_samecopy
    cmp  r0, #0
    bne  @@trc
    ldrh r0, [r4, #0x18]
    ldr  r1, =512
    bl   nc_grant_add
@@trc:
    add  r4, #0x48
    sub  r5, #1
    bne  @@trl
@@trn:
    add  r7, #1
    cmp  r7, #2
    blt  @@tr
    ldr  r4, =0x020113BC
    ldr  r6, =FORCE
    mov  r5, #0
@@f:
    ldrb r0, [r6, r5]
    cmp  r0, #0
    beq  @@fn
    ldrb r0, [r4, #2]
    lsr  r0, r0, #1
    cmp  r0, #4
    bne  @@fclr
    ldrb r0, [r4, #0x1A]                  ; (under an evolution: no grant from it)
    cmp  r0, #0
    bne  @@fn
    mov  r0, r4                           ; (grants go on the card id: not while another copy without the mark
    mov  r1, #0                           ; is in a battle zone - it would get it too)
    bl   nc_samecopy
    cmp  r0, #0
    bne  @@fn
    ldrh r0, [r4, #0x18]
    mov  r1, #64
    bl   nc_grant_add
    b    @@fn
@@fclr:
    mov  r0, #0                           ; (it left the battle zone)
    strb r0, [r6, r5]
@@fn:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@f
    ldr  r4, =0x020113BC                  ; NC_STAT 128 (Necrodragon Jagraveen): during its owner's opponent's turn
    mov  r5, #82                          ; (= when it blocks) it is destroyed after it battles (DB 17.5)
@@j:
    ldrb r0, [r4, #2]
    lsr  r1, r0, #1
    cmp  r1, #4
    bne  @@jn
    ldrb r1, [r4, #0x1A]
    cmp  r1, #0
    bne  @@jn
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@jn
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@jn
    ldr  r2, =NC_STAT
    ldrb r1, [r2, r1]
    mov  r2, #128
    tst  r1, r2
    beq  @@jn
    mov  r1, #1
    and  r0, r1
    ldr  r1, =0x02010901
    ldrb r1, [r1]
    mov  r2, #0
    cmp  r1, #0x13
    blo  @@jw
    mov  r2, #1
@@jw:
    cmp  r2, r0
    beq  @@jn
    ldrh r0, [r4, #0x18]
    ldr  r1, =256
    bl   nc_grant_add
@@jn:
    add  r4, #0x48
    sub  r5, #1
    bne  @@j
    ldr  r4, =0x020113BC                  ; Taunting Skyterror
    mov  r5, #82
@@t:
    ldrb r0, [r4, #2]
    lsr  r1, r0, #1
    cmp  r1, #4
    bne  @@tn
    ldrb r1, [r4, #0x1A]
    cmp  r1, #0
    bne  @@tn
    ldrb r1, [r4, #1]
    mov  r2, #4
    tst  r1, r2
    beq  @@tn                             ; not tapped
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@tn
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@tn
    ldr  r2, =NC_STAT
    ldrb r1, [r2, r1]
    mov  r2, #1
    tst  r1, r2
    beq  @@tn
    mov  r7, #1
    and  r7, r0                           ; owner
    ldr  r1, =0x02010901
    ldrb r1, [r1]
    mov  r2, #0
    cmp  r1, #0x13
    blo  @@tw
    mov  r2, #1                           ; the computer's turn
@@tw:
    cmp  r2, r7
    beq  @@tn                             ; its owner's own turn
    ldr  r6, =0x020113BC                  ; each creature of the player whose turn it is
    mov  r3, #82
@@o:
    push {r3}
    ldrb r0, [r6, #2]
    lsr  r1, r0, #1
    cmp  r1, #4
    bne  @@on
    mov  r1, #1
    and  r0, r1
    cmp  r0, r7
    beq  @@on
    ldrb r0, [r6, #0x1A]
    cmp  r0, #0
    bne  @@on
    ldrh r0, [r6, #0x18]
    mov  r1, #64
    bl   nc_grant_add
@@on:
    pop  {r3}
    add  r6, #0x48
    sub  r3, #1
    bne  @@o
@@tn:
    add  r4, #0x48
    sub  r5, #1
    bne  @@t
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool
; r0 = card id, r1 = abilities (1 blocker, 2 slayer, 4 speed attacker): its GR_RECS copy (made from its record if
; new; at most 16) gets them
nc_grant_add:
    push {r4-r6, lr}
    mov  r4, r0
    mov  r6, r1
    ldr  r2, =GR_N
    ldr  r3, [r2]
    ldr  r1, =GR_IDS
    mov  r5, #0
@@f:
    cmp  r5, r3
    bge  @@new
    lsl  r0, r5, #1
    ldrh r0, [r1, r0]
    cmp  r0, r4
    beq  @@have
    add  r5, #1
    b    @@f
@@new:
    cmp  r3, #16
    bge  @@ret
    lsl  r0, r5, #1
    strh r4, [r1, r0]
    mov  r0, r4
    bl   nc_dbrec                         ; the record (not yet in the list)
    ldr  r1, =GR_RECS
    lsl  r2, r5, #5
    add  r1, r1, r2
    ldr  r2, =0x04000008                  ; CpuSet: 8 words
    swi  0x0B
    ldr  r2, =GR_N
    add  r3, r5, #1
    str  r3, [r2]
@@have:
    ldr  r1, =GR_RECS
    lsl  r2, r5, #5
    add  r1, r1, r2
    mov  r0, #1
    tst  r6, r0
    beq  @@s
    ldrb r0, [r1, #16]
    mov  r2, #2
    orr  r0, r2
    strb r0, [r1, #16]                    ; blocker
@@s:
    mov  r0, #2
    tst  r6, r0
    beq  @@a
    ldrb r0, [r1, #17]
    mov  r2, #0x40
    orr  r0, r2
    strb r0, [r1, #17]                    ; slayer
@@a:
    mov  r0, #4
    tst  r6, r0
    beq  @@e
    ldrb r0, [r1, #12]
    mov  r2, #4
    orr  r0, r2
    strb r0, [r1, #12]                    ; speed attacker
@@e:
    mov  r0, #16
    tst  r6, r0
    beq  @@e2
    ldrb r0, [r1, #13]
    mov  r2, #4
    orr  r0, r2
    strb r0, [r1, #13]                    ; double breaker
@@e2:
    mov  r0, #32
    tst  r6, r0
    beq  @@e3
    ldrb r0, [r1, #16]
    mov  r2, #0x20
    orr  r0, r2
    strb r0, [r1, #16]                    ; can't be blocked
@@e3:
    mov  r0, #64
    tst  r6, r0
    beq  @@e4
    ldrb r0, [r1, #14]
    mov  r2, #0x10
    orr  r0, r2
    strb r0, [r1, #14]                    ; attacks each turn if able (DM3 card 78 Draglide)
@@e4:
    mov  r0, #128
    tst  r6, r0
    beq  @@e5
    ldrb r0, [r1, #13]
    mov  r2, #1
    bic  r0, r2
    strb r0, [r1, #13]                    ; no tap ability (Lockdown Lizard)
@@e5:
    ldr  r0, =256
    tst  r6, r0
    beq  @@e6
    ldrb r0, [r1, #17]
    mov  r2, #0x20
    orr  r0, r2
    strb r0, [r1, #17]                    ; destroy it after it battles (DM3 card 417 Vile Mulder)
@@e6:
    ldr  r0, =512
    tst  r6, r0
    beq  @@e7
    ldrb r0, [r1, #14]
    mov  r2, #0x20
    orr  r0, r2
    strb r0, [r1, #14]                    ; can't attack players (Miraculous Truce)
@@e7:
    mov  r0, #8
    tst  r6, r0
    beq  @@ret
    ldrb r0, [r1, #19]
    mov  r2, #2
    orr  r0, r2
    strb r0, [r1, #19]                    ; at the end of the turn, back to the hand (the flag of DM3 card 452 etc.)
@@ret:
    pop  {r4-r6}
    pop  {r0}
    bx   r0

.pool
; ------------------------------------------------------------------ power auras (NC_AURA)
; r0 = record (in a battle zone) -> r0 = the power the auras of its battle zone give it. NC_AURA per id: +0
; civilization mask of the creatures it gives power to (0 = all), +1 amount in 1000s, +2 flags (1 not itself, 2 only
; while that creature attacks, 4 only while the granter's owner has 3+ Wave Strikers)
nc_auraof:
    ldr  r1, =AURA_ANY
    ldrb r1, [r1]
    cmp  r1, #0
    bne  @@any
    mov  r0, #0
    bx   lr
@@any:
    push {r4-r7, lr}
    mov  r1, r8
    push {r1}
    mov  r6, r0                           ; r6: the creature
    ldrh r0, [r6, #0x18]
    bl   nc_civmask
    mov  r8, r0                           ; its civilizations
    mov  r7, #0                           ; total
    ldr  r4, =0x020113BC                  ; r4: a granter
    mov  r5, #0
@@l:
    ldrb r0, [r4, #2]
    ldrb r1, [r6, #2]
    cmp  r0, r1
    bne  @@n                              ; not the same battle zone
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@n
    ldrh r0, [r4, #0x18]
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@n
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@n
    lsl  r0, r0, #2
    ldr  r1, =NC_AURA
    add  r3, r1, r0                       ; r3: its entry
    ldrb r0, [r3, #1]
    cmp  r0, #0
    beq  @@n
    ldrb r2, [r3, #2]
    mov  r0, #1
    tst  r2, r0
    beq  @@self
    cmp  r4, r6
    beq  @@n
@@self:
    mov  r0, #2
    tst  r2, r0
    beq  @@att
    ldr  r0, [r6, #4]
    mov  r1, #0x80
    lsl  r1, r1, #10
    tst  r0, r1
    beq  @@n
@@att:
    mov  r0, #8                           ; flag 8: only during its owner's opponent's turn (modes 0x13+: the AI's)
    tst  r2, r0
    beq  @@trn
    ldr  r0, =0x02010901
    ldrb r0, [r0]
    mov  r1, #0
    cmp  r0, #0x13
    blo  @@pl
    mov  r1, #1                           ; r1 = whose turn
@@pl:
    ldrb r0, [r4, #2]
    mov  r2, #1
    and  r0, r2
    cmp  r0, r1
    beq  @@n                              ; its owner's own turn
    ldrb r2, [r3, #2]
@@trn:
    mov  r0, #16                          ; flag 16: only the granter's races (its own + NC_EVO2)
    tst  r2, r0
    beq  @@nrc
    push {r2, r3}
    mov  r0, r4
    mov  r1, r6
    bl   nc_racematch
    pop  {r2, r3}
    cmp  r0, #0
    beq  @@n
@@nrc:
    ldrb r0, [r3]
    cmp  r0, #0
    beq  @@civok
    mov  r1, r8
    tst  r0, r1
    beq  @@n
@@civok:
    mov  r0, #4
    tst  r2, r0
    beq  @@add
    push {r3}
    ldrb r0, [r4, #2]
    mov  r1, #1
    and  r0, r1
    mov  r1, #0
    bl   nc_ws_count
    pop  {r3}
    cmp  r0, #3
    blt  @@n
@@add:
    ldrb r0, [r3, #1]
    ldr  r1, =1000
    mul  r0, r1
    add  r7, r0
@@n:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@l
    mov  r0, r7
    pop  {r1}
    mov  r8, r1
    pop  {r4-r7}
    pop  {r1}
    bx   r1

.pool


; ------------------------------------------------------------------ Silent Skill shield breaks (NC_SSBRK)
; State 405 (the effect after "Use") -> nc_st405 (state table entry). For a running Silent Skill (SS_CUR) whose card
; has NC_SSBRK n: the battle flow's "ability breaks" path (Avalanche Giant's when blocked): +0xA4 = the card (the
; breaker), +0xCC = 0, +0xA8 = an opponent's shield, +0x277 = n (at most his shields) -> state 234 (message "X's
; ability breaks n shield(s)") -> 232 -> 530 ... the player chooses the shields, they are broken (shield triggers
; as in an attack) -> idle in mode 9 (attack step): nc_ss_tick then sets mode 3 again and ends the Silent Skill run.
; Handlers run inside the state function 0x08009868 (r0-r3 free; end: b 0x08025216).
nc_st405:
    ldr  r0, =0x02010918                  ; own effect code (NC_FX): run it, then state 301 (nothing marked: the end)
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@nfx
    bl   nc_end2of                        ; a second step whose end code is 0x80 + an FX code: that code now
    cmp  r1, #0x80
    blo  @@ne2
    sub  r1, #0x80
    push {r1}
    mov  r1, sp                           ; (a 4-byte entry on the stack: code, a = 1, b = 0)
    mov  r2, #1
    strb r2, [r1, #1]
    mov  r2, #0
    strb r2, [r1, #2]
    bl   nc_fxrun
    add  sp, #4
    ldr  r0, =301
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@ne2:
    bl   nc_isph2                         ; (the second step of a two-step card: DM3's kinds, not its FX code)
    cmp  r1, #0
    bne  @@nfx
    bl   nc_fxof
    cmp  r0, #0
    beq  @@nfx
    ldrb r1, [r0]
    cmp  r1, #0x3F                        ; (0x3F: a spell that runs its "trig" entry - DM3's own kinds; with a mark
    bne  @@n3f                            ; code in NC_FX byte 2 (its a in byte 3) the marks of that code instead)
    ldrb r1, [r0, #2]
    cmp  r1, #0x40
    blo  @@nfx
    add  r1, r0, #2
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    b    @@fxmark
@@n3f:
    cmp  r1, #0x3E                        ; 0x3E: the creature's trigger runs a DM3 spell's case (its "effect" alias)
    bne  @@n3e                            ; at state 300 (e.g. Scheming Hands for Gazer Eyes)
    ldr  r0, =300
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@n3e:
    mov  r1, r0
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    ldrb r2, [r1]
    cmp  r2, #0x41                        ; mark code 0x41 with b = 1 (Bombazar): its owner also takes an extra turn
    bne  @@nxt                            ; and loses at the end of that turn
    ldrb r3, [r1, #2]
    cmp  r3, #0
    beq  @@nxt
    push {r0-r2}
    bl   nc_xturn
    pop  {r0-r2}
@@nxt:
    cmp  r2, #0x40
    bhs  @@fxmark
    bl   nc_fxrun
    ldr  r0, =301
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@fxmark:                                 ; codes 0x40+: mark cards (+4 bit 6) as DM3's kind 3 entries do, then
    bl   nc_fxmark                        ; 405's own end of kind 3 (0x08020CC8: count, state 303 = the effect card's
    mov  r0, #2                           ; "move the marked cards" - the "effect" alias picks where they go)
    ldr  r3, =0x08025AFD
    bl   bx_r3
    ldr  r0, =0x02010860
    ldr  r1, =TRIG_OFF
    add  r0, r0, r1
    ldrh r0, [r0]
    mov  r1, #12
    mul  r0, r1
    ldr  r1, =0x080209B0                  ; (405's literal: the triggered-effect list)
    ldr  r1, [r1]
    add  r0, r0, r1
    mov  r8, r0                           ; r8 = the card's list entry
    ldr  r0, =0x08020CC9
    bx   r0
@@nfx:
    ldr  r0, =SS_CUR
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@orig
    ldr  r1, =0x02010918
    ldr  r1, [r1]
    cmp  r1, r0
    bne  @@orig
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@orig
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@orig
    ldr  r2, =NC_SSBRK
    ldrb r2, [r2, r1]
    cmp  r2, #0
    bne  @@brk
    lsl  r1, r1, #1                       ; NC_SSGR: a grant for this turn (abilities, civilizations)
    ldr  r2, =NC_SSGR
    add  r1, r1, r2
    ldrb r2, [r1]
    cmp  r2, #0
    beq  @@orig
    ldr  r3, =TG_LIST
    mov  r2, #4
@@tg:
    ldrb r0, [r3, #1]
    cmp  r0, #0
    beq  @@tgput
    add  r3, #4
    sub  r2, #1
    bne  @@tg
    b    @@none                           ; (full)
@@tgput:
    ldr  r0, =SS_CUR
    ldr  r0, [r0]
    ldrb r0, [r0, #2]
    mov  r2, #1
    and  r0, r2
    strb r0, [r3]
    ldrb r0, [r1]
    strb r0, [r3, #1]
    ldrb r0, [r1, #1]
    strb r0, [r3, #2]
    b    @@none                           ; the run is over
@@brk:
    ldr  r0, =SS_CUR
    ldr  r0, [r0]
    ldr  r3, =0x02010860
    mov  r2, r3
    add  r2, #0xA4
    str  r0, [r2]                         ; +0xA4 the breaker
    mov  r2, r3
    add  r2, #0xCC
    mov  r0, #0
    str  r0, [r2]                         ; +0xCC
    ldr  r0, =SS_CUR
    ldr  r0, [r0]
    ldrb r0, [r0, #2]
    mov  r2, #1
    and  r0, r2
    eor  r0, r2
    mov  r2, #0x10
    orr  r0, r2                           ; the opponent's shield zone
    ldr  r2, =0x020113BC
    mov  r3, #0                           ; count
    push {r4, r5}
    mov  r4, #0                           ; first shield
    mov  r5, #82
@@sh:
    ldrb r1, [r2, #2]
    cmp  r1, r0
    bne  @@shn
    add  r3, #1
    cmp  r4, #0
    bne  @@shn
    mov  r4, r2
@@shn:
    add  r2, #0x48
    sub  r5, #1
    bne  @@sh
    mov  r2, r4
    pop  {r4, r5}
    cmp  r3, #0
    beq  @@none
    ldr  r0, =0x02010860
    mov  r1, r0
    add  r1, #0xA8
    str  r2, [r1]                         ; +0xA8 a shield
    ldr  r1, =SS_CUR
    ldr  r1, [r1]
    ldrh r1, [r1, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    ldr  r2, =NC_SSBRK
    ldrb r1, [r2, r1]
    cmp  r1, r3
    bls  @@n
    mov  r1, r3
@@n:
    ldr  r2, =0x277
    add  r2, r0, r2
    strb r1, [r2]                         ; +0x277 how many
    ldr  r2, =0x03000CD2
    mov  r1, #0
    strb r1, [r2]                         ; (the states' wait counter)
    ldr  r2, =SB_ACT
    mov  r1, #1
    strb r1, [r2]
    mov  r0, #234
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@none:                                   ; no shield left: the run just ends
    bl   nc_ss_after
    mov  r0, #3
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@orig:
    ldr  r0, =0x08020974
    mov  pc, r0

.pool
; the end of a Silent Skill run outside the effect flow (as nc_ss_done): SS_CUR = 0, another run if SS_REP is left
nc_ss_after:
    ldr  r1, =ACT_CARD
    mov  r2, #0
    str  r2, [r1]
    ldr  r1, =SS_CUR
    ldr  r0, [r1]
    str  r2, [r1]
    cmp  r0, #0
    beq  @@x
    ldr  r1, =SS_REP
    ldrb r2, [r1]
    cmp  r2, #0
    beq  @@x
    sub  r2, #1
    strb r2, [r1]
    ldr  r1, =SS_AGAIN
    str  r0, [r1]
@@x:
    bx   lr

.pool


; ------------------------------------------------------------------ "if this creature broke any shields this turn"
; (from nc_tozone, r4 = a card, r5 = its new zone) a shield put into its owner's hand while the attacker / breaker
; [0x02010860 + 0xA4] is an opponent's creature in a battle zone = a break by it: BROKE[its index] = 1. Cleared in the
; mana steps (nc_ss_tick). nc_grant_update gives NC_BRKRET creatures with the mark DB 19.1 (end of turn: back to the
; hand, the code of DM3 cards 439, 444, 452, 682 - spec "effect": 452).
nc_brkmark:
    push {r4-r6, lr}
    ldrb r0, [r4, #2]
    mov  r1, #0xFE
    and  r1, r0
    cmp  r1, #0x10
    bne  @@x
    mov  r1, #0xFE
    and  r1, r5
    cmp  r1, #0x40
    bne  @@x
    eor  r0, r5
    mov  r1, #1
    tst  r0, r1
    bne  @@x                              ; the same owner
    ldr  r6, =0x02010904
    ldr  r6, [r6]                         ; the breaker
    ldr  r1, =0x020113BC
    cmp  r6, r1
    blo  @@x
    ldrb r0, [r6, #2]
    mov  r2, #0xFE
    and  r2, r0
    cmp  r2, #8
    bne  @@x
    ldrb r2, [r4, #2]
    eor  r0, r2
    mov  r2, #1
    tst  r0, r2
    beq  @@x                              ; its own shield
    mov  r0, #0
@@f:
    cmp  r1, r6
    beq  @@got
    add  r1, #0x48
    add  r0, #1
    cmp  r0, #82
    blt  @@f
    b    @@x
@@got:
    ldr  r1, =BROKE
    mov  r2, #1
    strb r2, [r1, r0]
@@x:
    pop  {r4-r6}
    pop  {r0}
    bx   r0

.pool


; ------------------------------------------------------------------ own power limit for the 4000 filter (NC_PLIM)
; (from tramp_plim, 0x080088CC) r0 = 1000 * NC_PLIM of the card of the running effect (ACT_CARD, else
; [0x02010918]) if it has one, else 4000; r1-r3 kept
nc_powlim:
    push {r1-r4, lr}
    ldr  r4, =4000
    ldr  r0, =ACT_CARD
    ldr  r0, [r0]
    bl   @@of
    cmp  r0, #0
    bne  @@have
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    bl   @@of
    cmp  r0, #0
    bne  @@have
    ldr  r0, =CHK_CARD
    ldr  r0, [r0]
    bl   @@of
    cmp  r0, #0
    beq  @@ret
@@have:
    ldr  r1, =1000
    mul  r0, r1
    mov  r4, r0
@@ret:
    mov  r0, r4
    pop  {r1-r4}
    pop  {pc}
@@of:                                     ; r0 = record -> its NC_PLIM (0 = none)
    cmp  r0, #0
    beq  @@z
    ldr  r1, =0x02000000
    cmp  r0, r1
    blo  @@z
    ldrh r0, [r0, #0x18]
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@z
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@z
    ldr  r1, =NC_PLIM
    ldrb r0, [r1, r0]
    bx   lr
@@z:
    mov  r0, #0
    bx   lr

.pool


; r0 = record -> r0 = the creature it is attacking (attacking: +4 bit 17, and it is the attacker +0xA4 whose target
; +0xA8 is a creature in a battle zone), else 0
nc_attacked:
    ldr  r1, [r0, #4]
    mov  r2, #0x80
    lsl  r2, r2, #10
    tst  r1, r2
    beq  @@no
    ldr  r2, =0x02010860
    mov  r1, r2
    add  r1, #0xA4
    ldr  r1, [r1]
    cmp  r1, r0
    bne  @@no
    add  r2, #0xA8
    ldr  r0, [r2]
    cmp  r0, #0
    beq  @@no
    ldrb r1, [r0, #2]
    mov  r2, #0xFE
    and  r1, r2
    cmp  r1, #8
    bne  @@no
    bx   lr
@@no:
    mov  r0, #0
    bx   lr

.pool


; ------------------------------------------------------------------ own search filters
; (replaces the entry of 0x0802683C(r0 = card id, r1): does it pass the search filter [0x02010860 + 0x261]?) filters
; 0x40 + mask: a creature (DB 2 bit 0 clear) with one of the civilizations of the mask (multicolored: any of them);
; 0x80 + mask: any card with one of them;
; DM3's own filters 1-17 run the original
nc_filt:
    push {r0, r1, lr}                     ; the running card's own search filter (NC_SPF, e.g. Pharzi: 2 = a spell)
    ldr  r1, =NC_SPF
    bl   nc_spbyte
    cmp  r0, #0
    beq  @@nsp
    ldr  r2, =0x02010AC1
    strb r0, [r2]
@@nsp:
    pop  {r0, r1}
    pop  {r2}
    mov  lr, r2
    ldr  r2, =0x02010AC1
    ldrb r2, [r2]
    cmp  r2, #0x40
    blo  @@orig
    push {r4, r5, lr}
    lsl  r4, r0, #16
    lsr  r4, r4, #16
    mov  r5, r2
    cmp  r5, #0x80                        ; 0x80 + mask: any card (also a spell) with one of the civilizations
    bhs  @@anyt
    mov  r0, r4
    bl   nc_dbrec
    ldrb r1, [r0, #2]
    mov  r0, #1
    tst  r1, r0
    bne  @@no
@@anyt:
    mov  r0, r4
    bl   nc_civmask
    cmp  r5, #0x60                        ; 0x60: a multicolored creature (2+ civilizations)
    bne  @@civ
    sub  r1, r0, #1
    tst  r0, r1
    beq  @@no
    b    @@yes
@@civ:
    mov  r1, #0x1F
    and  r1, r5
    tst  r0, r1
    beq  @@no
@@yes:
    mov  r0, #1
    b    @@ret
@@no:
    mov  r0, #0
@@ret:
    pop  {r4, r5}
    pop  {r1}
    bx   r1
@@orig:                                   ; the replaced first instructions, then the rest of 0x0802683C
    push {r4-r7, lr}
    lsl  r0, r0, #16
    lsr  r4, r0, #16
    lsl  r1, r1, #16
    ldr  r3, =0x08026845
    bx   r3

.pool


; ------------------------------------------------------------------ spell numbers (NC_SPV / NC_SPF)
; r0 = the card of the running effect ([0x02010918], else ACT_CARD) -> r0 = its byte in table r1 (0 = none)
nc_spbyte:
    push {r4, lr}
    mov  r4, r1
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    cmp  r0, #0
    bne  @@have
    ldr  r0, =ACT_CARD
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@z
@@have:
    ldrh r0, [r0, #0x18]
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@z
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@z
    ldrb r0, [r4, r0]
    b    @@ret
@@z:
    mov  r0, #0
@@ret:
    pop  {r4}
    pop  {r1}
    bx   r1

.pool
; (from tramp_spv, 0x0801B1F6; r0 = the mask, keep r0, r3) r1 = the counter step: NC_SPV k -> k << 20, else 1 << 20
nc_spstep:                                ; (the counter is a tally: one bit per +2000, set by 0x0803092C)
    push {r0, r3, r4, r7, lr}             ; r7 = the creature's record
    ldr  r1, =NC_SPV
    bl   nc_spbyte
    mov  r4, r0
@@more:
    cmp  r4, #1
    ble  @@done
    sub  r4, #1
    ldr  r0, =0xF00000                    ; one more bit now; DM3's own call adds the last one
    ldr  r1, =0x100000
    mov  r2, r7
    add  r2, #0x24
    ldr  r3, =0x0803092D
    bl   bx_r3
    b    @@more
@@done:
    ldr  r1, =0x100000
    pop  {r0, r3, r4, r7}
    pop  {r2}
    bx   r2

.pool
; (from tramp_spf, 0x08019F54; r3 = sp + 0xC, keep r3) [r3] = the search filter (NC_SPF, else 1 = creature), r0 = 1
nc_spfilt:
    push {r3, lr}
    ldr  r1, =NC_SPF
    bl   nc_spbyte
    cmp  r0, #0
    bne  @@f
    mov  r0, #1
@@f:
    pop  {r3}
    strb r0, [r3]
    mov  r0, #1
    pop  {r2}
    bx   r2

.pool


; ------------------------------------------------------------------ own effect code (NC_FX: code, a, b, c per id)
; r0 = record -> r0 = its NC_FX entry (0 = none)
nc_fxof:
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@no
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@no
    lsl  r1, r1, #2
    ldr  r2, =NC_FX
    add  r0, r1, r2
    ldrb r1, [r0]
    cmp  r1, #0
    bne  @@ret
@@no:
    mov  r0, #0
@@ret:
    bx   lr

.pool
; nc_fxrun(r0 = the card's record, r1 = its NC_FX entry). Codes:
;   1 draw: a cards; b = 0 its owner, 1 the opponent, 2 each player (owner first)
;   2 top a cards of the deck into the mana zone; b as for 1
nc_fxrun:
    push {r4-r7, lr}
    mov  r4, r0
    mov  r5, r1
    ldrb r6, [r4, #2]
    mov  r0, #1
    and  r6, r0                           ; r6 = owner
    ldrb r0, [r5]
    cmp  r0, #13                          ; codes 13-20: nc_fxrun2
    blo  @@old
    cmp  r0, #20
    bhi  @@old
    mov  r0, r4
    mov  r1, r5
    ldr  r3, =nc_fxrun2 + 1
    bl   bx_r3
    b    @@x
@@old:
    ldrb r0, [r5]
    cmp  r0, #1
    bne  @@d1
    b    @@draw
@@d1:
    cmp  r0, #2
    bne  @@d2
    b    @@mana
@@d2:
    cmp  r0, #3
    bne  @@d3
    b    @@untap
@@d3:
    cmp  r0, #4
    bne  @@d4
    b    @@swap
@@d4:
    cmp  r0, #5
    bne  @@d5
    b    @@wsdraw
@@d5:
    cmp  r0, #6
    bne  @@d6
    b    @@pat
@@d6:
    cmp  r0, #7
    bne  @@d7
    b    @@rdis
@@d7:
    cmp  r0, #8
    bne  @@d8
    b    @@gyname
@@d8:
    cmp  r0, #12
    bne  @@d12x
    bl   nc_racehand
    b    @@x
@@d12x:
    cmp  r0, #10
    bne  @@d10x
    bl   nc_roulette
    b    @@x
@@d10x:
    cmp  r0, #11
    bne  @@d11x
    bl   nc_truce
    b    @@x
@@d11x:
    cmp  r0, #9
    bne  @@d9
    b    @@h2m
@@d9:
    b    @@x
@@h2m:                                    ; 9: all its owner's hand cards -> his mana zone; FX_N = how many
    ldr  r4, =0x020113BC
    mov  r7, #0
    mov  r0, #82
    push {r0}
@@hl:
    ldrb r0, [r4, #2]
    mov  r1, #0x40
    orr  r1, r6
    cmp  r0, r1
    bne  @@hn
    mov  r0, r4
    mov  r1, #0x20
    orr  r1, r6
    mov  r2, #0
    bl   nc_fxmove
    add  r7, #1
@@hn:
    add  r4, #0x48
    pop  {r0}
    sub  r0, #1
    push {r0}
    bne  @@hl
    pop  {r0}
    ldr  r0, =FX_N
    strb r7, [r0]
    cmp  r7, #0                           ; nothing moved: no second step ("that many" = 0)
    beq  @@h0
    b    @@x
@@h0:
    ldr  r0, =NC2_CARD
    mov  r1, #0
    str  r1, [r0]
    strb r1, [r0, #4]
    strb r1, [r0, #5]
    b    @@x
@@rdis:                                   ; 7: a cards at random from the hand (b: 0 owner, 1 opponent, 2 each)
    ldrb r0, [r5, #2]
    cmp  r0, #1
    beq  @@rdo
    mov  r0, r6
    ldrb r1, [r5, #1]
    bl   nc_rdiscard
    ldrb r0, [r5, #2]
    cmp  r0, #2
    bne  @@x
@@rdo:
    mov  r0, r6
    mov  r1, #1
    eor  r0, r1
    ldrb r1, [r5, #1]
    bl   nc_rdiscard
    b    @@x
@@gyname:                                 ; 8: all its owner's graveyard cards with the id LAST_GY -> his hand
    ldr  r0, =LAST_GY
    ldrh r7, [r0]
    cmp  r7, #0
    beq  @@x
    ldr  r4, =0x020113BC
    mov  r0, #82
    push {r0}
@@gl:
    ldrb r0, [r4, #2]
    mov  r1, #4
    orr  r1, r6
    cmp  r0, r1
    bne  @@gn
    ldrh r0, [r4, #0x18]
    cmp  r0, r7
    bne  @@gn
    mov  r0, r4
    mov  r1, #0x40
    orr  r1, r6
    mov  r2, #0
    bl   nc_fxmove
@@gn:
    add  r4, #0x48
    pop  {r0}
    sub  r0, #1
    push {r0}
    bne  @@gl
    pop  {r0}
    b    @@x
@@pat:                                    ; 6: each of its owner's creatures: power attacker +a * 1000 this turn
    ldr  r1, =0x020113BC
    ldr  r3, =PA_TURN
    mov  r2, #82
@@pl:
    ldrb r0, [r1, #2]
    lsr  r7, r0, #1
    cmp  r7, #4
    bne  @@pn
    mov  r7, #1
    and  r0, r7
    cmp  r0, r6
    bne  @@pn
    ldrb r0, [r3]
    ldrb r7, [r5, #1]
    add  r0, r7
    strb r0, [r3]
@@pn:
    add  r1, #0x48
    add  r3, #1
    sub  r2, #1
    bne  @@pl
    b    @@x
@@untap:                                  ; 3: untap all the cards in its owner's mana zone
    ldr  r1, =0x020113BC
    mov  r2, #82
@@ul:
    ldrb r0, [r1, #2]
    mov  r3, #0x20
    orr  r3, r6
    cmp  r0, r3
    bne  @@un
    mov  r0, #0x80
    strb r0, [r1, #1]
@@un:
    add  r1, #0x48
    sub  r2, #1
    bne  @@ul
    b    @@x
@@swap:                                   ; 4: hand <-> mana zone (into the mana zone tapped); b = 2: each player
    mov  r0, r6
    bl   nc_swaphm
    ldrb r0, [r5, #2]
    cmp  r0, #2
    bne  @@x
    mov  r0, r6
    mov  r1, #1
    eor  r0, r1
    bl   nc_swaphm
    b    @@x
@@wsdraw:                                 ; 5: each player draws a card per Wave Striker creature of his
    mov  r7, #0x40
    mov  r0, r6
    bl   nc_ws_count
    mov  r1, r6
    bl   nc_ndraw
    mov  r0, r6
    mov  r1, #1
    eor  r0, r1
    push {r0}
    bl   nc_ws_count
    pop  {r1}
    bl   nc_ndraw
    b    @@x
@@draw:
    mov  r7, #0x40
    b    @@topn
@@mana:
    mov  r7, #0x20
@@topn:                                   ; a times: the top card of the deck(s) of b into zone r7
    ldrb r0, [r5, #1]
    push {r0}
@@tl:
    pop  {r0}
    cmp  r0, #0
    beq  @@x
    sub  r0, #1
    push {r0}
    ldrb r0, [r5, #2]
    cmp  r0, #1
    beq  @@topo
    mov  r0, r6
    bl   nc_topto
    ldrb r0, [r5, #2]
    cmp  r0, #2
    bne  @@tl
@@topo:
    mov  r0, r6
    mov  r1, #1
    eor  r0, r1
    bl   nc_topto
    b    @@tl
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; r0 = player, r7 = zone (0x20 / 0x40): his deck's top card into that zone of his (0x08027FBC(zone | player))
nc_topto:
    push {r4, lr}
    mov  r4, r0
    orr  r0, r7                           ; 0x08027FBC(zone | player)
    ldr  r3, =0x08027FBD
    bl   bx_r3
    cmp  r0, #0
    beq  @@ret
    mov  r1, #0x80                        ; display flags (+1) as DM3's own moves leave them: the player's hand /
    cmp  r7, #0x40                        ; mana 0x80, the computer's hand 0x02, multicolored mana 0x24 (tapped)
    bne  @@mn
    cmp  r4, #0
    beq  @@set
    mov  r1, #2
    b    @@set
@@mn:
    push {r0, r1}
    ldrh r0, [r0, #0x18]
    bl   nc_civmask
    sub  r1, r0, #1
    tst  r0, r1
    pop  {r0, r1}
    beq  @@set
    mov  r1, #0x24
@@set:
    strb r1, [r0, #1]
@@ret:
    pop  {r4}
    pop  {r0}
    bx   r0

; r0 = n, r1 = player: he draws n cards (r7 = 0x40) / puts n top cards into his mana zone (r7 = 0x20)
nc_ndraw:
    push {r4, r5, lr}
    mov  r4, r0
    mov  r5, r1
@@l:
    cmp  r4, #0
    ble  @@x
    mov  r0, r5
    bl   nc_topto
    sub  r4, #1
    b    @@l
@@x:
    pop  {r4, r5}
    pop  {r0}
    bx   r0

; r0 = player: all cards of his hand into his mana zone tapped and, at the same time, all his mana cards into his hand
nc_swaphm:
    push {r4-r7, lr}
    mov  r6, r0
    ldr  r4, =FX_BUF                      ; pass 1: the mana cards, then 0, then the hand cards, then 0
    ldr  r7, =0x020113BC
    mov  r5, #82
@@m:
    ldrb r0, [r7, #2]
    mov  r1, #0x20
    orr  r1, r6
    cmp  r0, r1
    bne  @@mn
    stmia r4!, {r7}
@@mn:
    add  r7, #0x48
    sub  r5, #1
    bne  @@m
    mov  r0, #0
    stmia r4!, {r0}
    ldr  r7, =0x020113BC
    mov  r5, #82
@@h:
    ldrb r0, [r7, #2]
    mov  r1, #0x40
    orr  r1, r6
    cmp  r0, r1
    bne  @@hn
    stmia r4!, {r7}
@@hn:
    add  r7, #0x48
    sub  r5, #1
    bne  @@h
    mov  r0, #0
    stmia r4!, {r0}
    ldr  r4, =FX_BUF                      ; pass 2: mana -> hand
@@toh:
    ldmia r4!, {r0}
    cmp  r0, #0
    beq  @@tom0
    mov  r1, #0x40
    orr  r1, r6
    mov  r2, #0
    bl   nc_fxmove
    b    @@toh
@@tom0:
@@tom:                                    ; hand -> mana, tapped
    ldmia r4!, {r0}
    cmp  r0, #0
    beq  @@x
    mov  r1, #0x20
    orr  r1, r6
    mov  r2, #1
    bl   nc_fxmove
    b    @@tom
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; nc_fxmove(r0 = record, r1 = zone, r2 = 1: tapped): 0x08027D74 (nc_tozone), then the display flags (+1): hand
; 0x80 (the computer's 0x02), mana 0x80 / tapped or multicolored 0x24
nc_fxmove:
    push {r4-r6, lr}
    mov  r4, r0
    mov  r5, r1
    mov  r6, r2
    ldrb r0, [r4, #2]                     ; out of a graveyard: lower the order (+0x1A) of the cards above it as
    mov  r1, #0xFE                        ; DM3's own returns do (0x08033198), and the card leaves with order 0
    and  r0, r1
    cmp  r0, #4
    bne  @@ngy
    mov  r0, r4
    ldr  r3, =0x08033199
    bl   bx_r3
    mov  r0, #0
    strb r0, [r4, #0x1A]
@@ngy:
    mov  r0, r4
    mov  r1, r5
    ldr  r3, =0x08027D75
    bl   bx_r3
    mov  r0, #0xFE
    and  r0, r5
    cmp  r0, #0x40
    bne  @@m
    mov  r1, #0x80
    mov  r0, #1
    tst  r0, r5
    beq  @@set
    mov  r1, #2
    b    @@set
@@m:
    cmp  r0, #0x20
    bne  @@x
    cmp  r6, #0
    beq  @@x                              ; (nc_tozone has set a multicolored card tapped)
    ldrb r1, [r4, #1]
    mov  r0, #0x7F
    and  r1, r0
    mov  r0, #0x24
    orr  r1, r0
    mov  r0, #0x80
    bic  r1, r0
@@set:
    strb r1, [r4, #1]
@@x:
    pop  {r4-r6}
    pop  {r0}
    bx   r0

.pool


; ------------------------------------------------------------------ Bombazar's extra turn (see the hook 0x0800F6B4)
; nc_xturn(r0 = the card's record), from state 405: if it is its owner's turn, one more extra turn (the game's own
; counter) and bit 7 = that turn is Bombazar's. (Put into the battle zone in the opponent's turn: nothing.)
nc_xturn:
    ldrb r1, [r0, #2]
    mov  r2, #1
    and  r1, r2                           ; owner
    ldr  r2, =0x02010860 + 0xA1           ; the mode: up to 0x13 = the player's turn
    ldrb r2, [r2]
    mov  r3, #0
    cmp  r2, #0x13
    bls  @@t
    mov  r3, #1
@@t:
    cmp  r1, r3
    bne  @@x
    ldr  r1, =0x02010860 + 0x335
    ldrb r2, [r1]
    add  r2, #1
    mov  r3, #0x80
    orr  r2, r3
    strb r2, [r1]
@@x:
    bx   lr

.pool

; (0x0800F6B4, in the turn change: r6 = the mode byte's address, [sp + 8] = 1 if the computer's turn comes next;
; back to 0x0800F6DA) the game's extra-turn step with Bombazar's two bits. Bit 6 set: the turn that ends was
; Bombazar's extra turn: its player loses - [+0xA3] = 0x80 (the reason, for nc_lookmsg) + 1 if the player lost,
; state 15 (the duel's end, as the deck-out check 0x080346EC does) and out of the state function.
nc_xtchg:
    ldr  r1, =0x02010860 + 0x335
    ldrb r0, [r1]
    mov  r2, #0x40
    tst  r0, r2
    beq  @@na
    mov  r0, #0
    strb r0, [r1]
    ldrb r0, [r6]
    mov  r2, #0x81
    cmp  r0, #0x13
    bls  @@pl
    mov  r2, #0x80
@@pl:
    ldr  r1, =0x02010860 + 0xA3
    strb r2, [r1]
    mov  r0, #15
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r1, =0x03000CA0
    mov  r0, #0
    str  r0, [r1, #0x5C]
    ldr  r0, =0x08025216
    mov  pc, r0
@@na:
    mov  r2, #0x3F
    and  r2, r0
    beq  @@none
    sub  r0, #1
    mov  r2, #0x80
    tst  r0, r2
    beq  @@st
    bic  r0, r2                           ; Bombazar's extra turn starts
    mov  r2, #0x40
    orr  r0, r2
@@st:
    strb r0, [r1]
    add  r2, sp, #8                       ; the same player again
    ldrb r0, [r2]
    mov  r1, #1
    eor  r0, r1
    strb r0, [r2]
    ldr  r2, =0x02010860 + 0x260
    ldrb r0, [r2]
    mov  r1, #8
    orr  r0, r1
    strb r0, [r2]
    b    @@ret
@@none:
    mov  r0, #0                           ; (no extra turn left: no mark either)
    strb r0, [r1]
@@ret:
    ldr  r0, =0x0800F6DB
    bx   r0

.pool


; nc_fxmark(r0 = the card's record, r1 = its NC_FX entry): mark (+4 |= 0x40) the cards of mark code [r1] (a = [r1 + 1]):
;   0x40 its owner's other creatures   0x41 all other creatures with power a * 1000   0x42 the creature with the lowest
;   power (a tie: the opponent's first)   0x43 all cards in its owner's mana zone   0x44 its owner's tapped mana cards
;   0x45 all creatures with the power p <= a * 1000 that destroys the most (opponent's minus own; a tie: the higher p)
;   0x46 all evolution creatures   0x47 its owner's shields   0x48 its owner's cards of race a in his mana zone and
;   graveyard
; Creatures = records in a battle zone (zone 8 / 9) not under an evolution (+0x1A = 0).
nc_fxmark:
    push {r4-r7, lr}
    mov  r4, r0
    mov  r5, r1
    ldrb r6, [r4, #2]
    mov  r0, #1
    and  r6, r0                           ; owner
    ldrb r0, [r5]
    cmp  r0, #0x42
    bne  @@n42
    bl   nc_lowest
    b    @@one
@@n42:
    cmp  r0, #0x4A                        ; 0x4A: first his opponent's hand creatures with power <= a * 1000 are
    bne  @@n4a                            ; discarded (Deklowaz; the "look at the hand" part is not shown)
    bl   nc_handpow
    b    @@scan
@@n4a:
    cmp  r0, #0x45
    bne  @@scan
    bl   nc_bestpow                       ; -> r0 = p (0: none)
    cmp  r0, #0
    beq  @@x
    mov  r8, r0
@@scan:
    ldr  r7, =0x020113BC
    mov  r0, #82
    push {r0}
@@l:
    mov  r0, r7
    bl   nc_markp
    cmp  r0, #0
    beq  @@n
    ldr  r0, [r7, #4]
    mov  r1, #0x40
    orr  r0, r1
    str  r0, [r7, #4]
@@n:
    add  r7, #0x48
    pop  {r0}
    sub  r0, #1
    push {r0}
    bne  @@l
    pop  {r0}
    b    @@x
@@one:
    cmp  r0, #0
    beq  @@x
    ldr  r1, [r0, #4]
    mov  r2, #0x40
    orr  r1, r2
    str  r1, [r0, #4]
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; r0 = record (r4 = card, r5 = entry, r6 = owner, r8 = p for 0x45) -> r0 = 1: mark it
nc_markp:
    push {r7, lr}
    mov  r7, r0
    ldrb r1, [r7, #2]                     ; zone
    ldrb r0, [r5]
    cmp  r0, #0x43
    beq  @@mana
    cmp  r0, #0x44
    beq  @@mana
    cmp  r0, #0x47
    beq  @@shield
    cmp  r0, #0x48
    beq  @@race
    lsr  r2, r1, #1                       ; creature codes: in a battle zone, not under an evolution
    cmp  r2, #4
    bne  @@no
    ldrb r2, [r7, #0x1A]
    cmp  r2, #0
    bne  @@no
    cmp  r0, #0x49
    blo  @@n49
    mov  r0, r7                           ; 0x49 / 0x4A: power <= a * 1000
    bl   nc_powof
    ldrb r1, [r5, #1]
    ldr  r2, =1000
    mul  r1, r2
    cmp  r0, r1
    bgt  @@no
    b    @@yes
@@n49:
    ldrb r0, [r5]
    ldrb r1, [r7, #2]
    lsr  r2, r1, #1                       ; (restore r2 for the checks below)
    cmp  r2, #4
    bne  @@no
    ldrb r2, [r7, #0x1A]
    cmp  r2, #0
    bne  @@no
    cmp  r0, #0x46
    beq  @@evo
    cmp  r0, #0x45
    beq  @@pw
    cmp  r7, r4
    beq  @@no                             ; not the card itself
    cmp  r0, #0x40
    bne  @@pw
    mov  r2, #1
    and  r1, r2
    cmp  r1, r6
    bne  @@no
    b    @@yes
@@pw:                                     ; 0x41: power a * 1000, 0x45: power r8
    mov  r0, r7
    bl   nc_powof
    ldrb r1, [r5]
    cmp  r1, #0x45
    beq  @@p45
    ldrb r1, [r5, #1]
    ldr  r2, =1000
    mul  r1, r2
    b    @@pc
@@p45:
    mov  r1, r8
@@pc:
    cmp  r0, r1
    bne  @@no
    b    @@yes
@@evo:
    ldrh r0, [r7, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #2]
    cmp  r0, #2
    bne  @@no
    b    @@yes
@@mana:
    mov  r2, #0x20
    orr  r2, r6
    cmp  r1, r2
    bne  @@no
    cmp  r0, #0x43
    beq  @@yes
    ldrb r1, [r7, #1]                     ; 0x44: tapped (+1 bit 2)
    mov  r2, #4
    tst  r1, r2
    beq  @@no
    b    @@yes
@@shield:
    mov  r2, #0x10
    orr  r2, r6
    cmp  r1, r2
    bne  @@no
    b    @@yes
@@race:
    mov  r2, #0x20
    orr  r2, r6
    cmp  r1, r2
    beq  @@rc
    mov  r2, #4
    orr  r2, r6
    cmp  r1, r2
    bne  @@no
@@rc:
    ldrh r0, [r7, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #1]
    ldrb r1, [r5, #1]
    cmp  r0, r1
    bne  @@no
@@yes:
    mov  r0, #1
    b    @@ret
@@no:
    mov  r0, #0
@@ret:
    pop  {r7}
    pop  {r1}
    bx   r1

; r0 = record -> r0 = its power (0x0803BA98 through nc_power)
nc_powof:
    push {lr}
    sub  sp, #4
    mov  r1, sp
    ldr  r3, =0x0803BA99
    bl   bx_r3
    ldr  r0, [sp]
    add  sp, #4
    pop  {r1}
    bx   r1

; (r6 = owner) -> r0 = the creature with the lowest power (a tie: the opponent's first), 0 = none
nc_lowest:
    push {r4, r5, r7, lr}
    ldr  r7, =0x020113BC
    mov  r4, #0                           ; best record
    ldr  r5, =0x7FFFFFFF                  ; best power
    mov  r0, #82
    push {r0}
@@l:
    ldrb r1, [r7, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@n
    ldrb r2, [r7, #0x1A]
    cmp  r2, #0
    bne  @@n
    mov  r0, r7
    bl   nc_powof
    cmp  r0, r5
    bgt  @@n
    blt  @@take
    ldrb r1, [r7, #2]
    mov  r2, #1
    and  r1, r2
    cmp  r1, r6
    beq  @@n
@@take:
    mov  r5, r0
    mov  r4, r7
@@n:
    add  r7, #0x48
    pop  {r0}
    sub  r0, #1
    push {r0}
    bne  @@l
    pop  {r0}
    mov  r0, r4
    pop  {r4, r5, r7}
    pop  {r1}
    bx   r1

; (r5 = entry, r6 = owner) -> r0 = the power p <= a * 1000 whose creatures are mostly the opponent's (count of his
; minus own, at least 1; a tie: the higher p), 0 = none. Candidates: the powers of the creatures in the battle zones.
nc_bestpow:
    push {r4, r5, r6, r7, lr}
    mov  r0, #0
    push {r0}                             ; [sp] = best p
    mov  r0, #0
    push {r0}                             ; [sp] = best score (must be > 0)
    ldr  r4, =0x020113BC
    mov  r7, #82
@@c:
    ldrb r1, [r4, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@cn
    ldrb r2, [r4, #0x1A]
    cmp  r2, #0
    bne  @@cn
    mov  r0, r4
    bl   nc_powof
    ldrb r1, [r5, #1]
    ldr  r2, =1000
    mul  r1, r2
    cmp  r0, r1
    bgt  @@cn
    push {r4, r7}
    mov  r4, r0                           ; p: score it
    mov  r7, #0                           ; score
    ldr  r3, =0x020113BC
    mov  r2, #82
@@s:
    ldrb r1, [r3, #2]
    lsr  r0, r1, #1
    cmp  r0, #4
    bne  @@sn
    ldrb r0, [r3, #0x1A]
    cmp  r0, #0
    bne  @@sn
    push {r1, r2, r3}
    mov  r0, r3
    bl   nc_powof
    pop  {r1, r2, r3}
    cmp  r0, r4
    bne  @@sn
    mov  r0, #1
    and  r1, r0
    cmp  r1, r6
    beq  @@own
    add  r7, #1
    b    @@sn
@@own:
    sub  r7, #1
@@sn:
    add  r3, #0x48
    sub  r2, #1
    bne  @@s
    ldr  r0, [sp, #8]                     ; best score
    cmp  r7, r0
    blt  @@sk
    bgt  @@tk
    ldr  r1, [sp, #12]                    ; same score: the higher p
    cmp  r4, r1
    ble  @@sk
@@tk:
    str  r7, [sp, #8]
    str  r4, [sp, #12]
@@sk:
    pop  {r4, r7}
@@cn:
    add  r4, #0x48
    sub  r7, #1
    bne  @@c
    pop  {r0}                             ; score
    pop  {r1}                             ; p
    cmp  r0, #0
    bgt  @@ok
    mov  r1, #0
@@ok:
    mov  r0, r1
    pop  {r4, r5, r6, r7}
    pop  {r1}
    bx   r1

.pool


; ------------------------------------------------------------------ state 300 for own effect code (spells)
; A card with NC_FX (a spell; creatures run theirs at state 405): 300's own start (0x08025F34, flag 0x20 in
; +0x25C), then nc_fxrun -> state 301, or nc_fxmark -> marked cards counted (0x0803A9D4 -> +0xB4) -> state 303
; (moved as the "effect" alias card's case does) or 301 when none.
nc_st300:
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@orig
    bl   nc_end2of                        ; a creature's targeted trigger with its own end code: after the target
    cmp  r1, #0
    beq  @@n2
    push {r0, r1}                         ; (not a 0x3F card: those come back through SP_RUN below)
    bl   nc_fxof
    mov  r2, r0
    pop  {r0, r1}
    cmp  r2, #0
    beq  @@cre
    ldrb r2, [r2]
    cmp  r2, #0x3F
    beq  @@n2
@@cre:
    cmp  r1, #3                           ; (code 3 only runs as a check before DM3's case)
    beq  @@n2
    ldrb r2, [r0, #2]
    lsr  r2, r2, #1
    cmp  r2, #4                           ; (the creature is in a battle zone: its trigger)
    bne  @@n2
    bl   nc_fxend2
    ldr  r0, =301
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@n2:
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    bl   nc_isph2
    cmp  r1, #0
    bne  @@orig
    bl   nc_fxof
    cmp  r0, #0
    beq  @@orig
    mov  r5, r0
    ldrb r2, [r5]
    cmp  r2, #0x3E                        ; (a creature running a DM3 spell's case)
    beq  @@orig
    cmp  r2, #0x3F
    bne  @@pre
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    ldr  r1, =SP_RUN
    ldr  r1, [r1]
    cmp  r1, r0
    bne  @@pre
    bl   nc_end2of                        ; back after its target: own end code instead of DM3's case?
    cmp  r1, #0
    beq  @@ovr
    cmp  r1, #3                           ; 3: the marked creatures' total power must be less than the card's,
    bne  @@e3n                            ; else none stays marked; then DM3's case (Heavyweight Dragon)
    bl   nc_powcheck
    b    @@ovr
@@e3n:
    bl   nc_fxend2
    b    @@s301
    cmp  r2, #0x3F                        ; a "trig" spell back at 300 after its target was chosen: DM3's own case
    bne  @@pre
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    ldr  r1, =SP_RUN
    ldr  r1, [r1]
    cmp  r1, r0
    beq  @@orig
@@pre:
    ldr  r3, =0x08025F35
    bl   bx_r3
    ldr  r4, =0x02010860
    ldr  r0, =0x25C
    add  r0, r4, r0
    ldr  r1, [r0]
    mov  r2, #0x20
    orr  r1, r2
    str  r1, [r0]
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    mov  r1, r5
    ldrb r2, [r5]
    cmp  r2, #0x3F
    beq  @@trig
    cmp  r2, #0x40
    bhs  @@mark
    bl   nc_fxrun
    b    @@s301
@@trig:                                   ; 0x3F: the spell's own "trig" entry runs as a creature's triggered effect
    ldr  r1, =SP_RUN                      ; (state 400 finds it in the list by the card's id; its end, state 301,
    str  r0, [r1]                         ; is the spell's own; SP_RUN: see above)
    ldr  r0, =400
    b    @@set
@@mark:
    bl   nc_fxmark
    ldr  r3, =0x0803A9D5
    bl   bx_r3
    ldr  r1, =0x02010860 + 0xB4
    str  r0, [r1]
    cmp  r0, #0
    beq  @@s301
    ldr  r0, =303
    b    @@set
@@s301:
    ldr  r0, =301
@@set:
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@ovr:
    ldrb r1, [r5, #1]                     ; NC_FX byte 1: the DM3 card whose case executes it (EFF_OVR, nc_effid)
    cmp  r1, #0
    beq  @@orig
    ldr  r2, =EFF_OVR
    str  r0, [r2]
    strh r1, [r2, #4]
@@orig:
    ldr  r0, =0x08018814
    mov  pc, r0

.pool


; r0 = card -> r1 = its own end code (NC_FX byte 3) if it applies now: a one-step card, or the second step of a
; two-step card (NC2_CARD = it, phase 2); else 0. r0 kept.
nc_end2of:
    push {r0, lr}
    mov  r1, #0
    ldrh r2, [r0, #0x18]
    ldr  r3, =697
    sub  r2, r2, r3
    bmi  @@x
    ldr  r3, =NC_MAXID - 697
    cmp  r2, r3
    bhi  @@x
    lsl  r3, r2, #2
    ldr  r1, =NC_FX
    add  r1, r3
    ldrb r3, [r1]                         ; (a 0x3F card with a mark code in byte 2: byte 3 is that code's a)
    cmp  r3, #0x3F
    bne  @@e3
    ldrb r3, [r1, #2]
    cmp  r3, #0x40
    bhs  @@no
@@e3:
    ldrb r1, [r1, #3]
    cmp  r1, #0
    beq  @@x
    lsl  r3, r2, #1
    ldr  r2, =NC_ALIAS2
    ldrh r2, [r2, r3]
    cmp  r2, #0
    beq  @@x                              ; one step
    ldr  r2, =NC2_CARD
    ldr  r3, [r2]
    cmp  r3, r0
    bne  @@no
    ldrb r3, [r2, #4]
    cmp  r3, #2
    beq  @@x
@@no:
    mov  r1, #0
@@x:
    pop  {r0}
    pop  {r2}
    bx   r2

; nc_fxend2(r0 = card, r1 = code): own execution of a targeted step (marked = chosen, +4 bit 6; unmarked here):
;   1 discard the marked cards of the card owner's hand (0x08027F24(card, 4 | owner))
;   2 the marked creatures "attack if able" until the card owner's next turn (FORCE = 1 + owner)
nc_fxend2:
    cmp  r1, #6                           ; codes 6-10: nc_fxend3
    blo  @@old
    cmp  r1, #10
    bhi  @@old
    ldr  r2, =nc_fxend3 + 1
    bx   r2
@@old:
    cmp  r1, #1                           ; known codes 1 2 4 5; others: nothing
    beq  @@k
    cmp  r1, #2
    beq  @@k
    cmp  r1, #4
    beq  @@k
    cmp  r1, #5
    beq  @@k
    bx   lr
@@k:
    cmp  r1, #4
    bne  @@n4
    b    nc_cascade
@@n4:
    cmp  r1, #5
    bne  @@n5
    b    nc_warp
@@n5:
    push {r4-r7, lr}
    mov  r7, r1
    ldrb r6, [r0, #2]
    mov  r1, #1
    and  r6, r1
    ldr  r4, =0x020113BC
    mov  r5, #0
@@l:
    ldr  r0, [r4, #4]
    mov  r1, #0x40
    tst  r0, r1
    beq  @@n
    ldrb r2, [r4, #2]
    cmp  r7, #2
    beq  @@force
    mov  r3, #0x40                        ; 1: in its owner's hand
    orr  r3, r6
    cmp  r2, r3
    bne  @@n
    bic  r0, r1
    str  r0, [r4, #4]
    mov  r0, r4
    mov  r1, #4
    orr  r1, r6
    ldr  r3, =0x08027F25                  ; (zone 4 / 5: 0x08032FCC, the graveyard pile)
    bl   bx_r3
    b    @@n
@@force:
    bic  r0, r1
    str  r0, [r4, #4]
    lsr  r2, r2, #1
    cmp  r2, #4
    bne  @@n
    ldr  r0, =FORCE
    add  r1, r6, #1
    strb r1, [r0, r5]
@@n:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@l
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; state 303 (move the marked cards the effect card's way): the second step of a two-step effect with its own end code
; (NC_FX byte 3) runs nc_fxend2 on the marked cards instead, then state 301
nc_st303:
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@orig
    bl   nc_end2of
    cmp  r1, #0
    beq  @@orig
    cmp  r1, #3                           ; (code 3 only checks before DM3's case: the marks move natively)
    beq  @@orig
    bl   nc_fxend2                        ; (r0 = card, r1 = code)
    ldr  r0, =301
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@orig:
    ldr  r0, =0x0801B394
    mov  pc, r0

.pool


; ------------------------------------------------------------------ extra target conditions (NC_TCOND: flags, n)
; (from tramp_tf at 0x080081A4, the target filter of a chosen card r5 before DM3's filter switch) the card of the
; running action (ACT_CARD, nc_actset) with NC_TCOND: flags 1 cost <= n, 2 not an evolution creature, 4 power <= n *
; 1000, 8 the opponent's card, 16 its owner's own card. Fails -> 0x08008AB0 (DM3's "can't choose": message r6, state
; r7). Passes -> r0 = sb + 0x35 (the replaced instructions), r1-r3 kept.
nc_tfilt:
    push {r1-r3, lr}
    ldrh r0, [r5, #0x18]                  ; NC_STAT 4 (Ulex): its opponent's tap actions (filters 0x08 0x0A 0x0C
    ldr  r2, =697                         ; 0x43 0x5D) can't choose it
    sub  r0, r0, r2
    bmi  @@nul
    ldr  r2, =NC_MAXID - 697
    cmp  r0, r2
    bhi  @@nul
    ldr  r2, =NC_STAT
    ldrb r0, [r2, r0]
    mov  r2, #4
    tst  r0, r2
    beq  @@nul
    mov  r0, r9
    add  r0, #0x35
    ldrb r0, [r0]
    cmp  r0, #0x08
    beq  @@ulx
    cmp  r0, #0x0A
    beq  @@ulx
    cmp  r0, #0x0C
    beq  @@ulx
    cmp  r0, #0x43
    beq  @@ulx
    cmp  r0, #0x5D
    bne  @@nul
@@ulx:
    ldr  r0, =ACT_CARD
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@nul
    bl   nc_end2of                        ; (an own end code replaces the tap: e.g. Infernal Command)
    cmp  r1, #0
    bne  @@nul
    ldrb r0, [r0, #2]
    ldrb r2, [r5, #2]
    eor  r0, r2
    mov  r2, #1
    tst  r0, r2
    bne  @@fail0
@@nul:
    ldr  r0, =ACT_CARD
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@ok
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@ok
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@ok
    lsl  r1, r1, #1
    ldr  r2, =NC_TCOND
    add  r2, r1
    ldrb r1, [r2]                         ; flags
    cmp  r1, #0
    beq  @@ok
    push {r4, r6, r7}
    mov  r4, r1
    ldrb r6, [r2, #1]                     ; n
    ldrb r7, [r0, #2]
    ldrb r3, [r5, #2]
    eor  r7, r3
    mov  r3, #1
    and  r7, r3                           ; r7 = 1: the opponent's card
    mov  r0, #8
    tst  r4, r0
    beq  @@n8
    cmp  r7, #0
    beq  @@fail
@@n8:
    mov  r0, #64                          ; 64: tapped (+1 bit 2)
    tst  r4, r0
    beq  @@n64
    ldrb r0, [r5, #1]
    mov  r3, #4
    tst  r0, r3
    beq  @@fail
@@n64:
    mov  r0, #16
    tst  r4, r0
    beq  @@n16
    cmp  r7, #0
    bne  @@fail
@@n16:
    mov  r0, #3
    tst  r4, r0
    beq  @@n12
    ldrh r0, [r5, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    mov  r1, #1
    tst  r4, r1
    beq  @@n1
    ldrb r1, [r0, #3]
    cmp  r1, r6
    bhi  @@fail
@@n1:
    mov  r1, #2
    tst  r4, r1
    beq  @@n12
    ldrb r1, [r0, #2]
    cmp  r1, #2
    beq  @@fail
@@n12:
    mov  r0, #4
    tst  r4, r0
    beq  @@pass
    mov  r0, r5
    bl   nc_powof
    ldr  r1, =1000
    mul  r1, r6
    cmp  r0, r1
    bgt  @@fail
@@pass:
    pop  {r4, r6, r7}
@@ok:
    mov  r0, r9
    add  r0, #0x35
    pop  {r1-r3}
    pop  {pc}
@@fail:
    pop  {r4, r6, r7}
@@fail0:
    pop  {r1-r3}
    pop  {r0}                             ; (the bl's return address)
    ldr  r0, =0x08008AB1
    bx   r0

.pool


; (from tramp_nt, state 51) r0 = the spell's record -> 0x08035410 (needs a target: its effect card's action), but a
; spell with NC_FX code 0x3F chooses its targets in its own "trig" entry: 0
nc_needtgt:
    push {r4, lr}
    mov  r4, r0
    ldr  r1, =SP_RUN                      ; (a new cast: no redirect of an earlier resolution is pending - the AI's
    mov  r2, #0                           ; completion path skips 0x080370D0)
    str  r2, [r1]
    ldr  r1, =EFF_OVR
    str  r2, [r1]
    bl   nc_fxof
    cmp  r0, #0
    beq  @@orig
    ldrb r0, [r0]
    cmp  r0, #0x3F
    bne  @@orig
    mov  r0, #0
    b    @@x
@@orig:
    mov  r0, r4
    ldr  r3, =0x08035411
    bl   bx_r3
@@x:
    pop  {r4}
    pop  {r1}
    bx   r1

.pool


; (from tramp_lk3 / tramp_lk4: [sp] = r0 = the count's address, r3 = DM3's count) a new card's own count (spec
; "sp_step", NC_SPV) for the "look at the top n cards" cases of Garatyano 503 / Submarine Project 620
nc_lookn:
    push {r3}
    ldr  r1, =NC_SPV
    bl   nc_spbyte
    pop  {r1}
    cmp  r0, #0
    beq  @@d
    mov  r1, r0
@@d:
    pop  {r0, r2, r3}
    strb r1, [r0]
    pop  {pc}

.pool


; r0 = the player whose turn starts: for each NC_STAT 2 creature (Spinal Parasite) of his opponent in a battle zone,
; his first creature that can attack (untapped, not summoned this turn: +4 bit 0x2000 clear) "attacks if able"
; this turn (FORCE = 1 + the Parasite's owner; cleared at that player's next turn). Chosen for him (no choice).
nc_spinal:
    push {r4-r7, lr}
    mov  r7, r0
    ldr  r4, =0x020113BC
    mov  r5, #82
@@p:
    ldrb r0, [r4, #2]
    lsr  r1, r0, #1
    cmp  r1, #4
    bne  @@pn
    ldrb r1, [r4, #0x1A]
    cmp  r1, #0
    bne  @@pn
    mov  r1, #1
    and  r0, r1
    cmp  r0, r7
    beq  @@pn
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@pn
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@pn
    ldr  r2, =NC_STAT
    ldrb r1, [r2, r1]
    mov  r2, #2
    tst  r1, r2
    beq  @@pn
    add  r6, r0, #1                       ; the mark value
    ldr  r0, =FORCE                       ; already one of r7's creatures marked by this player?
    mov  r1, #0
    ldr  r2, =0x020113BC
@@q:
    ldrb r3, [r0, r1]
    cmp  r3, r6
    bne  @@qn
    ldrb r3, [r2, #2]
    lsr  r3, r3, #1
    cmp  r3, #4
    beq  @@pn
@@qn:
    add  r2, #0x48
    add  r1, #1
    cmp  r1, #82
    blt  @@q
    ldr  r2, =0x020113BC                  ; his first creature that can attack
    mov  r1, #0
@@c:
    ldrb r3, [r2, #2]
    lsr  r0, r3, #1
    cmp  r0, #4
    bne  @@cn
    mov  r0, #1
    and  r3, r0
    cmp  r3, r7
    bne  @@cn
    ldrb r0, [r2, #0x1A]
    cmp  r0, #0
    bne  @@cn
    ldrb r0, [r2, #1]
    mov  r3, #4
    tst  r0, r3
    bne  @@cn
    ldr  r0, [r2, #4]
    ldr  r3, =0x2000
    tst  r0, r3
    bne  @@cn
    ldr  r0, =FORCE
    strb r6, [r0, r1]
    b    @@pn
@@cn:
    add  r2, #0x48
    add  r1, #1
    cmp  r1, #82
    blt  @@c
@@pn:
    add  r4, #0x48
    sub  r5, #1
    bne  @@p
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; nc_statcnt(r0 = NC_STAT flag, r1 = player, 0xFF = either) -> r0 = number of such creatures in the battle zones
nc_statcnt:
    push {r4-r7, lr}
    mov  r6, r0
    mov  r7, r1
    mov  r0, #0
    ldr  r4, =0x020113BC
    mov  r5, #82
@@l:
    ldrb r1, [r4, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@n
    cmp  r7, #0xFF
    beq  @@any
    mov  r2, #1
    and  r1, r2
    cmp  r1, r7
    bne  @@n
@@any:
    ldrb r2, [r4, #0x1A]
    cmp  r2, #0
    bne  @@n
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@n
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@n
    ldr  r2, =NC_STAT
    ldrb r1, [r2, r1]
    tst  r1, r6
    beq  @@n
    add  r0, #1
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    pop  {r4-r7}
    pop  {r1}
    bx   r1

; (0x0803BA48 cost(record, &out) -> far_jump) DM3's cost, then a creature in a hand costs 1 less per NC_STAT 16
; creature (Fever Nuts) in either battle zone, not less than 1
nc_cost:
    push {r4-r6, lr}
    mov  r4, r0
    mov  r5, r1
    bl   @@orig
    mov  r6, r0
    ldrb r0, [r4, #2]
    mov  r1, #0x40
    tst  r0, r1
    beq  @@x
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #2]
    cmp  r0, #1
    beq  @@x                              ; a spell
    mov  r0, #16
    mov  r1, #0xFF
    bl   nc_statcnt
    cmp  r0, #0
    beq  @@x
    ldr  r1, [r5]
    cmp  r1, #1
    ble  @@x
    sub  r1, r1, r0
    cmp  r1, #1
    bge  @@st
    mov  r1, #1
@@st:
    str  r1, [r5]
@@x:
    mov  r0, r6
    pop  {r4-r6}
    pop  {r1}
    bx   r1
@@orig:                                   ; the replaced first instructions of 0x0803BA48, then the rest
    push {r4, r5, lr}
    add  r4, r0, #0
    add  r5, r1, #0
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x0803BA51
    bx   r3

.pool


; ------------------------------------------------------------------ two-race evolutions (NC_EVO2: a second race)
; nc_racematch(r0 = granter record, r1 = creature record) -> r0 = 1 if the creature's race is the granter's (DB +1)
; or its NC_EVO2 race
nc_racematch:
    push {r4, r5, lr}
    mov  r4, r0
    ldrh r0, [r1, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r5, [r0, #1]
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #1]
    cmp  r0, r5
    beq  @@y
    ldrh r0, [r4, #0x18]
    bl   nc_evo2of
    cmp  r0, #0
    beq  @@x
    cmp  r0, r5
    beq  @@y
    mov  r0, #0
    b    @@x
@@y:
    mov  r0, #1
@@x:
    pop  {r4, r5}
    pop  {r1}
    bx   r1

; r0 = id -> r0 = its NC_EVO2 race (0 = none)
nc_evo2of:
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@z
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@z
    ldr  r1, =NC_EVO2
    ldrb r0, [r1, r0]
    bx   lr
@@z:
    mov  r0, #0
    bx   lr

; (far_jump 0x0802785C: r0 = a creature, r1 = the evolution card that would go on it -> 0 = it can) a new evolution
; with NC_EVO2 also goes on that race; else DM3's check (same race, id 0x1D7 any, ...)
nc_evocheck:
    push {r4, r5, lr}
    mov  r4, r0                           ; r4 = the creature, r5 = the evolution card
    mov  r5, r1
    ldrh r0, [r5, #0x18]
    bl   nc_evo2of
    cmp  r0, #0
    beq  @@orig0
    push {r0}
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #1]
    pop  {r1}
    cmp  r0, r1
    beq  @@ok
    push {r0}                             ; NC_EVO1: a first race other than its own (vortex evolutions: either of
    ldrh r0, [r5, #0x18]                  ; the two races - one creature, not two)
    ldr  r1, =697
    sub  r0, r0, r1
    ldr  r1, =NC_EVO1
    ldrb r1, [r1, r0]
    pop  {r0}
    cmp  r1, #0
    beq  @@orig0
    cmp  r0, r1
    bne  @@orig0
@@ok:
    mov  r0, #0
    b    @@x
@@orig0:
    mov  r0, r4
    mov  r1, r5
    bl   @@orig
@@x:
    pop  {r4, r5}
    pop  {r1}
    bx   r1
@@orig:                                   ; the replaced first instructions of 0x0802785C, then the rest
    push {r4-r7, lr}
    add  r4, r0, #0
    add  r5, r1, #0
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08027865
    bx   r3

.pool


; nc_rand(r0 = n) -> r0 = 0..n-1 (LCG in RNG, stirred with the scanline counter)
nc_rand:
    push {r4, lr}
    mov  r4, r0
    ldr  r2, =RNG
    ldr  r0, [r2]
    ldr  r1, =0x41C64E6D
    mul  r0, r1
    ldr  r1, =0x3039
    add  r0, r1
    ldr  r1, =0x04000006
    ldrh r1, [r1]
    eor  r0, r1
    str  r0, [r2]
    lsr  r0, r0, #16
    mov  r1, r4
    swi  0x06                             ; Div: r0 / r1 -> r1 = remainder
    mov  r0, r1
    pop  {r4}
    pop  {r1}
    bx   r1

; nc_rdiscard(r0 = player, r1 = n): n cards at random from his hand to his graveyard (not in a link duel)
nc_rdiscard:
    push {r4-r7, lr}
    mov  r6, r0
    mov  r7, r1
    ldr  r2, =0x02010860 + 0x9E           ; a link duel: nothing (the random picks would differ between the two consoles)
    ldrb r2, [r2]
    cmp  r2, #0
    bne  @@x
@@again:
    cmp  r7, #0
    beq  @@x
    sub  r7, #1
    ldr  r4, =0x020113BC                  ; count his hand
    mov  r5, #0
    mov  r2, #82
@@c:
    ldrb r0, [r4, #2]
    mov  r1, #0x40
    orr  r1, r6
    cmp  r0, r1
    bne  @@cn
    push {r2}
    mov  r0, r4
    bl   nc_keepdisc
    pop  {r2}
    cmp  r0, #0
    bne  @@cn
    add  r5, #1
@@cn:
    add  r4, #0x48
    sub  r2, #1
    bne  @@c
    cmp  r5, #0
    beq  @@x
    mov  r0, r5
    bl   nc_rand
    mov  r5, r0                           ; the k-th hand card
    ldr  r4, =0x020113BC
@@f:
    ldrb r0, [r4, #2]
    mov  r1, #0x40
    orr  r1, r6
    cmp  r0, r1
    bne  @@fn
    mov  r0, r4
    bl   nc_keepdisc
    cmp  r0, #0
    bne  @@fn
    cmp  r5, #0
    beq  @@hit
    sub  r5, #1
@@fn:
    add  r4, #0x48
    b    @@f
@@hit:
    mov  r0, r4
    mov  r1, #4
    orr  r1, r6
    ldr  r3, =0x08027F25
    bl   bx_r3
    b    @@again
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; (nc_fxmark 0x4A; r5 = entry, r6 = owner) his opponent's hand creatures with power <= a * 1000 -> graveyard
nc_handpow:
    push {r4, r7, lr}
    ldr  r4, =0x020113BC
    mov  r7, #82
@@l:
    ldrb r0, [r4, #2]
    mov  r1, #0x40
    orr  r1, r6
    mov  r2, #1
    eor  r1, r2
    cmp  r0, r1
    bne  @@n
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r1, [r0, #2]
    cmp  r1, #1
    beq  @@n                              ; a spell
    ldrh r0, [r0, #6]                     ; DB power
    ldrb r1, [r5, #1]
    ldr  r2, =1000
    mul  r1, r2
    cmp  r0, r1
    bgt  @@n
    mov  r0, r4
    bl   nc_keepdisc
    cmp  r0, #0
    bne  @@n
    mov  r0, r4
    ldrb r1, [r4, #2]
    mov  r2, #1
    and  r1, r2
    mov  r2, #4
    orr  r1, r2
    ldr  r3, =0x08027F25
    bl   bx_r3
@@n:
    add  r4, #0x48
    sub  r7, #1
    bne  @@l
    pop  {r4, r7}
    pop  {r0}
    bx   r0

; nc_powcheck(r0 = card): the total power of the marked creatures >= the card's power -> unmark them all
nc_powcheck:
    push {r0, r4-r7, lr}
    mov  r6, r0
    bl   nc_powof
    mov  r7, r0
    mov  r5, #0
    ldr  r4, =0x020113BC
    mov  r0, #82
    push {r0}
@@l:
    ldr  r0, [r4, #4]
    mov  r1, #0x40
    tst  r0, r1
    beq  @@n
    mov  r0, r4
    bl   nc_powof
    add  r5, r0
@@n:
    add  r4, #0x48
    pop  {r0}
    sub  r0, #1
    push {r0}
    bne  @@l
    pop  {r0}
    cmp  r5, r7
    blt  @@x
    ldr  r4, =0x020113BC
    mov  r2, #82
@@u:
    ldr  r0, [r4, #4]
    mov  r1, #0x40
    bic  r0, r1
    str  r0, [r4, #4]
    add  r4, #0x48
    sub  r2, #1
    bne  @@u
@@x:
    pop  {r0, r4-r7}
    pop  {r1}
    bx   r1

.pool


; (from nc_entsick, r4 = a creature entering a battle zone) NC_STAT2 1 (Gandaval's Stapler, Whirling Warrior
; Malian): every other such creature in a battle zone is tapped (+1 |= 4)
nc_enterhook:
    push {r4-r7, lr}
    mov  r7, r4

    ldr  r4, =0x020113BC
    mov  r5, #82
@@l:
    cmp  r4, r7
    beq  @@n
    ldrb r0, [r4, #2]
    lsr  r0, r0, #1
    cmp  r0, #4
    bne  @@n
    ldrh r0, [r4, #0x18]
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@n
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@n
    ldr  r1, =NC_STAT2
    ldrb r0, [r1, r0]
    mov  r1, #1
    tst  r0, r1
    beq  @@n
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@n
    ldrb r0, [r4, #1]
    mov  r1, #4
    orr  r0, r1
    strb r0, [r4, #1]
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; r0 = card -> r1 = 1 if it is in the second step of its two-step effect (NC2_CARD = it, phase 2); r0 kept
nc_isph2:
    mov  r1, #0
    ldr  r2, =NC2_CARD
    ldr  r3, [r2]
    cmp  r3, r0
    bne  @@x
    ldrb r3, [r2, #4]
    cmp  r3, #2
    bne  @@x
    mov  r1, #1
@@x:
    bx   lr

.pool


; nc_turnstart(r0 = the player whose turn starts; once, at his mana step): his Miraculous Truce ends; his NC_STAT2 4
; creatures (Wingeye Moth): if one of his creatures has more power than each of his opponent's, he draws a card
nc_turnstart:
    push {r4-r7, lr}
    mov  r6, r0
    ldr  r3, =nc_gigav + 1                ; Gigavrand (the turn that ended), then the draw counts restart
    bl   bx_r3
    ldr  r1, =SP_RUN                      ; (a tap ability next turn: nothing of the last resolution is pending)
    mov  r2, #0
    str  r2, [r1]
    ldr  r1, =EFF_OVR
    str  r2, [r1]
    ldr  r1, =TRUCE
    mov  r2, #0
    strb r2, [r1, r6]
    mov  r0, #4
    ldr  r1, =NC_STAT2
    mov  r2, r6
    bl   nc_stat2cnt
    cmp  r0, #0
    beq  @@x
    mov  r7, r0                           ; Wingeye Moths
    mov  r4, #0                           ; his best power, the opponent's best
    mov  r5, #0
    ldr  r0, =0x020113BC
    mov  r3, #82
@@l:
    push {r0, r3}
    ldrb r1, [r0, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@n
    ldrb r2, [r0, #0x1A]
    cmp  r2, #0
    bne  @@n
    mov  r2, #1
    and  r1, r2
    push {r1}
    bl   nc_powof
    pop  {r1}
    cmp  r1, r6
    bne  @@op
    cmp  r0, r4
    ble  @@n
    mov  r4, r0
    b    @@n
@@op:
    cmp  r0, r5
    ble  @@n
    mov  r5, r0
@@n:
    pop  {r0, r3}
    add  r0, #0x48
    sub  r3, #1
    bne  @@l
    cmp  r4, r5
    ble  @@x
    mov  r0, r7                           ; one card per Wingeye Moth
    mov  r1, r6
    push {r7}
    mov  r7, #0x40
    bl   nc_ndraw
    pop  {r7}
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; nc_stat2cnt(r0 = NC_STAT2 flag, r2 = player) -> r0 = his creatures with it in a battle zone
nc_stat2cnt:
    push {r4-r7, lr}
    mov  r6, r0
    mov  r7, r2
    mov  r0, #0
    ldr  r4, =0x020113BC
    mov  r5, #82
@@l:
    ldrb r1, [r4, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@n
    mov  r2, #1
    and  r1, r2
    cmp  r1, r7
    bne  @@n
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@n
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@n
    ldr  r2, =NC_STAT2
    ldrb r1, [r2, r1]
    tst  r1, r6
    beq  @@n
    ldrb r1, [r4, #0x1A]
    cmp  r1, #0
    bne  @@n
    add  r0, #1
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    pop  {r4-r7}
    pop  {r1}
    bx   r1

; (end code 4, r0 = card) Enigmatic Cascade: discard the marked cards of its owner's hand, then he draws that many
nc_cascade:
    push {r4-r7, lr}
    ldrb r6, [r0, #2]
    mov  r1, #1
    and  r6, r1
    mov  r7, #0
    ldr  r4, =0x020113BC
    mov  r5, #82
@@l:
    ldr  r0, [r4, #4]
    mov  r1, #0x40
    tst  r0, r1
    beq  @@n
    bic  r0, r1
    str  r0, [r4, #4]
    ldrb r0, [r4, #2]
    mov  r1, #0x40
    orr  r1, r6
    cmp  r0, r1
    bne  @@n
    mov  r0, r4
    mov  r1, #4
    orr  r1, r6
    ldr  r3, =0x08027F25
    bl   bx_r3
    add  r7, #1
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    mov  r0, r7
    mov  r1, r6
    mov  r7, #0x40
    bl   nc_ndraw
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; (end code 5, r0 = card) Static Warp: its owner's marked creature and the opponent's creature with the most power
; (chosen for him) stay; every other creature in the battle zones is tapped (+1 |= 4)
nc_warp:
    push {r4-r7, lr}
    ldrb r6, [r0, #2]
    mov  r1, #1
    and  r6, r1
    mov  r7, #0                           ; the opponent's best creature
    mov  r5, #0
    ldr  r4, =0x020113BC
    mov  r0, #82
    push {r0}
@@b:
    ldrb r1, [r4, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@bn
    mov  r2, #1
    and  r1, r2
    cmp  r1, r6
    beq  @@bn
    ldrb r2, [r4, #0x1A]
    cmp  r2, #0
    bne  @@bn
    mov  r0, r4
    bl   nc_powof
    cmp  r0, r5
    ble  @@bn
    mov  r5, r0
    mov  r7, r4
@@bn:
    add  r4, #0x48
    pop  {r0}
    sub  r0, #1
    push {r0}
    bne  @@b
    pop  {r0}
    ldr  r4, =0x020113BC
    mov  r5, #82
@@t:
    ldr  r0, [r4, #4]
    mov  r1, #0x40
    tst  r0, r1
    beq  @@tt
    bic  r0, r1                           ; (the chosen one: unmarked, stays untapped)
    str  r0, [r4, #4]
    b    @@tn
@@tt:
    cmp  r4, r7
    beq  @@tn
    ldrb r0, [r4, #2]
    lsr  r0, r0, #1
    cmp  r0, #4
    bne  @@tn
    ldrb r0, [r4, #2]                     ; the opponent's Ulex (NC_STAT 4) can't be tapped by it
    mov  r1, #1
    and  r0, r1
    cmp  r0, r6
    beq  @@tok
    ldrh r0, [r4, #0x18]
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@tok
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@tok
    ldr  r1, =NC_STAT
    ldrb r0, [r1, r0]
    mov  r1, #4
    tst  r0, r1
    bne  @@tn
@@tok:
    ldrb r0, [r4, #1]
    mov  r1, #4
    orr  r0, r1
    strb r0, [r4, #1]
@@tn:
    add  r4, #0x48
    sub  r5, #1
    bne  @@t
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; (fx code 10, r4 = card, r6 = owner) Roulette of Ruin: the cost c whose hand cards are the opponent's most (his
; minus own, a tie: the higher c; chosen for the player) - each player discards every card of cost c from his hand
nc_roulette:
    push {r4-r7, lr}
    mov  r7, #0                           ; best c
    mov  r5, #0                           ; best score (must be > 0)
    mov  r4, #1
@@c:
    mov  r3, #0                           ; score of cost r4
    ldr  r0, =0x020113BC
    mov  r2, #82
@@s:
    push {r0, r2, r3}
    ldrb r1, [r0, #2]
    mov  r2, #0xFE
    and  r2, r1
    cmp  r2, #0x40
    bne  @@sn
    ldrh r0, [r0, #0x18]
    push {r1}
    ldr  r3, =0x08038A69
    bl   bx_r3
    pop  {r1}
    ldrb r0, [r0, #3]
    cmp  r0, r4
    bne  @@sn
    push {r1}
    ldr  r0, [sp, #4]                     ; (the record; a card the discard pass keeps does not count)
    bl   nc_keepdisc
    pop  {r1}
    cmp  r0, #0
    bne  @@sn
    mov  r0, #1
    and  r1, r0
    ldr  r3, [sp, #8]
    cmp  r1, r6
    beq  @@own
    add  r3, #1
    b    @@sv
@@own:
    sub  r3, #1
@@sv:
    str  r3, [sp, #8]
@@sn:
    pop  {r0, r2, r3}
    add  r0, #0x48
    sub  r2, #1
    bne  @@s
    cmp  r3, r5
    blt  @@cn
    beq  @@cn
    mov  r5, r3
    mov  r7, r4
@@cn:
    add  r4, #1
    cmp  r4, #20
    ble  @@c
    cmp  r7, #0
    beq  @@x
    ldr  r4, =0x020113BC                  ; discard them
    mov  r5, #82
@@d:
    ldrb r1, [r4, #2]
    mov  r2, #0xFE
    and  r2, r1
    cmp  r2, #0x40
    bne  @@dn
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #3]
    cmp  r0, r7
    bne  @@dn
    mov  r0, r4
    bl   nc_keepdisc
    cmp  r0, #0
    bne  @@dn
    ldrb r1, [r4, #2]
    mov  r0, #1
    and  r1, r0
    mov  r0, #4
    orr  r1, r0
    mov  r0, r4
    ldr  r3, =0x08027F25
    bl   bx_r3
@@dn:
    add  r4, #0x48
    sub  r5, #1
    bne  @@d
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; (fx code 11, r6 = owner) Miraculous Truce: the civilization the opponent has most creatures of (battle zone and
; hand; chosen for the player) -> TRUCE[owner] until his next turn
nc_truce:
    push {r4-r7, lr}
    sub  sp, #8
    mov  r0, #0
    str  r0, [sp]
    str  r0, [sp, #4]                     ; 5 counters (bytes)
    ldr  r4, =0x020113BC
    mov  r5, #82
@@l:
    ldrb r1, [r4, #2]
    mov  r2, #1
    and  r2, r1
    cmp  r2, r6
    beq  @@n
    mov  r2, #0xFE
    and  r1, r2
    cmp  r1, #8
    beq  @@y
    cmp  r1, #0x40
    bne  @@n
@@y:
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r1, [r0, #2]
    cmp  r1, #1
    beq  @@n
    ldrh r0, [r4, #0x18]
    bl   nc_civmask
    mov  r1, #0
@@cv:
    mov  r2, #1
    lsl  r2, r1
    tst  r0, r2
    beq  @@cvn
    mov  r2, sp
    ldrb r3, [r2, r1]
    add  r3, #1
    strb r3, [r2, r1]
@@cvn:
    add  r1, #1
    cmp  r1, #5
    blt  @@cv
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    mov  r1, #0                           ; the most
    mov  r7, #0
    mov  r5, #0
@@m:
    mov  r2, sp
    ldrb r3, [r2, r1]
    cmp  r3, r5
    ble  @@mn
    mov  r5, r3
    mov  r7, r1
@@mn:
    add  r1, #1
    cmp  r1, #5
    blt  @@m
    mov  r0, #1
    lsl  r0, r7
    ldr  r1, =TRUCE
    strb r0, [r1, r6]
    add  sp, #8
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; (every frame) an evolution creature in a battle zone not seen there yet
; (EVO_SEEN; cleared when the record is not in a battle zone): every NC_STAT2 2 creature (Copper Locust) in the
; battle zones goes to its owner's graveyard (0x08027F24; no destroy animation)
nc_evoseen:
    push {r4-r7, lr}
    ldr  r4, =0x020113BC
    ldr  r6, =EVO_SEEN
    mov  r5, #0
    mov  r7, #0                           ; 1 = an evolution entered
@@l:
    ldrb r0, [r4, #2]
    lsr  r0, r0, #1
    cmp  r0, #4
    beq  @@bz
    mov  r0, #0
    strb r0, [r6, r5]
    b    @@n
@@bz:
    ldrb r0, [r6, r5]
    cmp  r0, #0
    bne  @@n
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@n
    ldrh r0, [r4, #0x18]                  ; (an evolution's record has no "put there this turn" bit: the first
    ldr  r3, =0x08038A69                  ; frame it is seen counts)
    bl   bx_r3
    ldrb r0, [r0, #2]
    cmp  r0, #2
    bne  @@n
    mov  r0, #1
    strb r0, [r6, r5]
    mov  r7, #1
    bl   nc_enterhook                     ; (r4 = the evolution: "another creature is put into the battle zone")
    mov  r0, r4                           ; Zaltan: an evolved Cyber Virus
    ldr  r3, =nc_zaltan + 1
    bl   bx_r3
@@n:
    add  r4, #0x48
    add  r5, #1
    cmp  r5, #82
    blt  @@l
    cmp  r7, #0
    beq  @@x
    ldr  r4, =0x020113BC
    mov  r5, #82
@@c:
    ldrb r0, [r4, #2]
    lsr  r1, r0, #1
    cmp  r1, #4
    bne  @@cn
    ldrh r1, [r4, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@cn
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@cn
    ldr  r2, =NC_STAT2
    ldrb r1, [r2, r1]
    mov  r2, #2
    tst  r1, r2
    beq  @@cn
    ldrb r1, [r4, #0x1A]                  ; (not under an evolution)
    cmp  r1, #0
    bne  @@cn
    mov  r1, #1
    and  r1, r0
    mov  r0, #4
    orr  r1, r0
    mov  r0, r4
    ldr  r3, =0x08027F25
    bl   bx_r3
@@cn:
    add  r4, #0x48
    sub  r5, #1
    bne  @@c
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; nc_samecopy(r0 = record, r1 = 0: a copy without a FORCE mark / 1 + p: a copy owned by player p) -> r0 = 1 if another
; record with the same id in a battle zone is such a copy (the id-wide grant would reach it too)
nc_samecopy:
    push {r4-r7, lr}
    mov  r7, r0
    mov  r6, r1
    ldrh r5, [r7, #0x18]
    ldr  r4, =0x020113BC
    mov  r3, #0
@@l:
    cmp  r4, r7
    beq  @@n
    ldrb r0, [r4, #2]
    lsr  r1, r0, #1
    cmp  r1, #4
    bne  @@n
    ldrh r1, [r4, #0x18]
    cmp  r1, r5
    bne  @@n
    ldrb r1, [r4, #0x1A]                  ; (a copy under an evolution does not count)
    cmp  r1, #0
    bne  @@n
    cmp  r6, #0
    bne  @@own
    ldr  r1, =FORCE
    ldrb r1, [r1, r3]
    cmp  r1, #0
    beq  @@y
    b    @@n
@@own:
    mov  r1, #1
    and  r0, r1
    add  r0, #1
    cmp  r0, r6
    beq  @@y
@@n:
    add  r4, #0x48
    add  r3, #1
    cmp  r3, #82
    blt  @@l
    mov  r0, #0
    b    @@x
@@y:
    mov  r0, #1
@@x:
    pop  {r4-r7}
    pop  {r1}
    bx   r1

; (fx code 12, r5 = entry, r6 = owner) all its owner's cards of race a in his graveyard and mana zone -> his hand
; (Diamondia; direct moves - no marks, so the two zones need no separate 303 passes)
nc_racehand:
    push {r4, r7, lr}
    ldr  r4, =0x020113BC
    mov  r7, #82
@@l:
    ldrb r0, [r4, #2]
    mov  r1, #0x20
    orr  r1, r6
    cmp  r0, r1
    beq  @@z
    mov  r1, #4
    orr  r1, r6
    cmp  r0, r1
    bne  @@n
@@z:
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #1]
    ldrb r1, [r5, #1]
    cmp  r0, r1
    bne  @@n
    mov  r0, r4
    mov  r1, #0x40
    orr  r1, r6
    mov  r2, #0
    bl   nc_fxmove
@@n:
    add  r4, #0x48
    sub  r7, #1
    bne  @@l
    pop  {r4, r7}
    pop  {r0}
    bx   r0

; r0 = record (in a hand) -> r0 = 1 if a direct discard must leave it: it has DM3's "discarded during the opponent's
; turn: into the battle zone instead" (DB 21.4, Dava Torey) and it is not its owner's turn (the replacement is not
; offered by the direct discards; the card stays in the hand)
nc_keepdisc:
    push {r4, lr}
    mov  r4, r0
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldrb r0, [r0, #21]
    mov  r1, #0x10
    tst  r0, r1
    beq  @@no
    ldr  r0, =0x02010901
    ldrb r0, [r0]
    mov  r1, #0
    cmp  r0, #0x13
    blo  @@t
    mov  r1, #1
@@t:
    ldrb r0, [r4, #2]
    mov  r2, #1
    and  r0, r2
    cmp  r0, r1
    beq  @@no
    mov  r0, #1
    b    @@x
@@no:
    mov  r0, #0
@@x:
    pop  {r4}
    pop  {r1}
    bx   r1

.pool


; state 158 (targets): a CPU-owned 0x3F card's redirected entry came through 405, which set +0x25C bit 0x10 (DM3
; spells and tap abilities don't have it); with it the CPU's selector skips building its target list
; (0x080147B4) - clear it first
nc_st158:
    ldr  r0, =0x02010860 + 0x9E           ; (a link duel: the other side's picks come from the link - native)
    ldrb r0, [r0]
    cmp  r0, #0
    bne  @@orig
    mov  r0, r9                           ; a random pick (filter 0x10, Cloned Nightmare): the CPU-owned card's picks
    add  r0, #0x35                        ; are made here at random (its queue is empty), then the native completion
    ldrb r0, [r0]                         ; through 224 discards them; the player's: native
    cmp  r0, #0x10
    bne  @@nrnd
    ldr  r0, =ACT_CARD
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@orig
    ldrb r1, [r0, #2]
    mov  r2, #1
    tst  r1, r2
    beq  @@orig
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@orig
    bl   nc_cpurand
    ldr  r0, =224
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@nrnd:
    ldr  r0, =ACT_CARD                    ; a CPU-owned new card with own target rules (0x3F, NC_MAXN or NC_TCOND):
    ldr  r0, [r0]                         ; nc_cpupick chooses for it (the CPU's queue uses the copied rows of a
    cmp  r0, #0                           ; DM3 card: other limits, no NC_TCOND), then state 223
    beq  @@orig
    ldrb r1, [r0, #2]
    mov  r2, #1
    tst  r1, r2
    beq  @@orig                           ; (the player's)
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@orig
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@orig
    ldr  r2, =NC_MAXN
    ldrb r2, [r2, r1]
    cmp  r2, #0
    bne  @@cpu
    lsl  r3, r1, #1
    ldr  r2, =NC_TCOND
    ldrb r2, [r2, r3]
    cmp  r2, #0
    bne  @@cpu
    lsl  r3, r1, #2
    ldr  r2, =NC_FX
    ldrb r2, [r2, r3]
    cmp  r2, #0x3F
    bne  @@orig
@@cpu:
    bl   nc_cpupick
    ldr  r0, =223
    ldr  r3, =0x080256D9
    bl   bx_r3
    ldr  r0, =0x08025216
    mov  pc, r0
@@orig:
    ldr  r0, =0x080131C4
    mov  pc, r0

; (from tramp_cm, state 161, r7 = the CPU's pick) r0 = [r7 + 4], r1 = 0x40 (mark it) - or 0 when the running card's
; NC_TCOND rejects it (nc_tcheck), so the CPU's pick is not marked
nc_cpumark:
    push {r2, r3, lr}
    mov  r0, r7
    bl   nc_tcheck
    mov  r1, #0x40
    cmp  r0, #0
    bne  @@ok
    mov  r1, #0
@@ok:
    ldr  r0, [r7, #4]
    pop  {r2, r3}
    pop  {pc}

; nc_tcheck(r0 = record) -> r0 = 1 if it passes the NC_TCOND of ACT_CARD (flags 1 cost <= n, 2 not evolution, 4 power
; <= n * 1000, 8 opponent's, 16 own, 64 tapped); no NC_TCOND: 1
nc_tcheck:
    push {r4-r7, lr}
    mov  r5, r0
    ldr  r0, =ACT_CARD
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@ok
    ldrh r1, [r0, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    bmi  @@ok
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@ok
    lsl  r1, r1, #1
    ldr  r2, =NC_TCOND
    add  r2, r1
    ldrb r4, [r2]
    cmp  r4, #0
    beq  @@ok
    ldrb r6, [r2, #1]
    ldrb r7, [r0, #2]
    ldrb r3, [r5, #2]
    eor  r7, r3
    mov  r3, #1
    and  r7, r3                           ; 1: the opponent's
    mov  r0, #8
    tst  r4, r0
    beq  @@n8
    cmp  r7, #0
    beq  @@no
@@n8:
    mov  r0, #16
    tst  r4, r0
    beq  @@n16
    cmp  r7, #0
    bne  @@no
@@n16:
    mov  r0, #64
    tst  r4, r0
    beq  @@n64
    ldrb r0, [r5, #1]
    mov  r3, #4
    tst  r0, r3
    beq  @@no
@@n64:
    mov  r0, #3
    tst  r4, r0
    beq  @@n12
    ldrh r0, [r5, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    mov  r1, #1
    tst  r4, r1
    beq  @@n1
    ldrb r1, [r0, #3]
    cmp  r1, r6
    bhi  @@no
@@n1:
    mov  r1, #2
    tst  r4, r1
    beq  @@n12
    ldrb r1, [r0, #2]
    cmp  r1, #2
    beq  @@no
@@n12:
    mov  r0, #4
    tst  r4, r0
    beq  @@ok
    mov  r0, r5
    bl   nc_powof
    ldr  r1, =1000
    mul  r1, r6
    cmp  r0, r1
    bgt  @@no
@@ok:
    mov  r0, #1
    b    @@x
@@no:
    mov  r0, #0
@@x:
    pop  {r4-r7}
    pop  {r1}
    bx   r1

.pool


; state 223: a CPU-owned 0x3F card whose bit 0x10 nc_st158 cleared (SP_RUN = it: its redirected entry runs) gets it
; back, so 223 resumes at state 300 as for any redirected trigger (without it a CPU cast goes 223 -> 222 -> 217,
; the mana payment)
nc_st223:
    ldr  r0, =0x02010918
    ldr  r0, [r0]
    cmp  r0, #0
    beq  @@orig
    ldr  r1, =SP_RUN
    ldr  r1, [r1]
    cmp  r1, r0
    bne  @@orig
    ldrb r1, [r0, #2]
    mov  r2, #1
    tst  r1, r2
    beq  @@orig
    bl   nc_fxof
    cmp  r0, #0
    beq  @@orig
    ldrb r0, [r0]
    cmp  r0, #0x3F
    bne  @@orig
    ldr  r0, =0x02010860 + 0x25C
    ldr  r1, [r0]
    mov  r2, #0x10
    orr  r1, r2
    str  r1, [r0]
@@orig:
    ldr  r0, =ST223
    mov  pc, r0

.pool


; nc_cpupick(r0 = the acting card, the CPU's): marks (+4 |= 0x40) up to the action's limit (0x03000CD6; NC_MAXN 0xFD
; "any number" -> none) of the records in its zone (0x03000CD0: 0-3 own hand / mana / shields / battle zone, 6-9 the
; opponent's, 0x8x both) that pass nc_tcheck (and are creatures for action 0x5A), best first: the opponent's by
; power (battle zone) or cost, its own mana cards by cost, its other own cards weakest / cheapest first.
; +0x263 = the number of picks (as state 161 counts them).
nc_cpupick:
    push {r4-r7, lr}
    mov  r7, r0
    ldr  r0, =0x03000CD6
    ldrb r0, [r0]
    cmp  r0, #0
    bne  @@lim
    mov  r0, #1
@@lim:
    ldrh r1, [r7, #0x18]
    ldr  r2, =697
    sub  r1, r1, r2
    ldr  r2, =NC_MAXN
    ldrb r1, [r2, r1]
    cmp  r1, #0xFD
    bne  @@l0
    mov  r0, #0
@@l0:
    push {r0}                             ; [sp] picks left
    mov  r0, #0
    ldr  r1, =0x02010860 + 0x263
    strb r0, [r1]
@@pick:
    ldr  r0, [sp]
    cmp  r0, #0
    beq  @@x
    sub  r0, #1
    str  r0, [sp]
    mov  r5, #0                           ; best record
    mov  r6, #0                           ; best score (> 0)
    ldr  r4, =0x020113BC
@@c:
    mov  r0, r4
    bl   nc_cpucand                       ; -> r0 = score (0 = not a candidate)
    cmp  r0, r6
    bls  @@cn
    mov  r6, r0
    mov  r5, r4
@@cn:
    add  r4, #0x48
    ldr  r0, =0x020113BC + 82 * 0x48
    cmp  r4, r0
    blo  @@c
    cmp  r5, #0
    beq  @@x
    ldr  r0, [r5, #4]
    mov  r1, #0x40
    orr  r0, r1
    str  r0, [r5, #4]
    ldr  r1, =0x02010860 + 0x263
    ldrb r0, [r1]
    add  r0, #1
    strb r0, [r1]
    b    @@pick
@@x:
    pop  {r0}
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; (nc_cpupick: r7 = the acting card) r0 = a record -> r0 = its score as a pick (0 = not a candidate)
nc_cpucand:
    push {r4-r6, lr}
    mov  r4, r0
    ldr  r1, [r4, #4]
    mov  r2, #0x40
    tst  r1, r2
    bne  @@no                             ; already picked
    ldr  r0, =0x03000CD0
    ldrb r0, [r0]
    ldrb r1, [r7, #2]
    ldrb r2, [r4, #2]
    eor  r1, r2
    mov  r2, #1
    and  r1, r2                           ; r1 = 1: the opponent's record
    mov  r6, r1
    mov  r2, #0x80
    tst  r0, r2
    beq  @@side
    mov  r2, #0x0F                        ; both sides
    and  r0, r2
    b    @@base
@@side:
    cmp  r0, #6
    blo  @@own
    sub  r0, #6
    cmp  r6, #1
    bne  @@no
    b    @@base
@@own:
    cmp  r6, #0
    bne  @@no
@@base:                                   ; r0 = 0 hand, 1 mana, 2 shields, 3 battle zone
    mov  r5, r0
    ldr  r1, =@@zt
    ldrb r1, [r1, r0]
    ldrb r2, [r4, #2]
    mov  r3, #0xFE
    and  r2, r3
    cmp  r2, r1
    bne  @@no
    cmp  r5, #3
    bne  @@nb
    ldrb r2, [r4, #0x1A]
    cmp  r2, #0
    bne  @@no
@@nb:
    mov  r0, r4
    bl   nc_tcheck
    cmp  r0, #0
    beq  @@no
    mov  r0, r4                           ; native protections: "can't be chosen" by the opponent, Ulex, and a tap
    bl   nc_cpuprot                       ; action's untapped-only target
    cmp  r0, #0
    bne  @@no
    ldrh r0, [r4, #0x18]
    ldr  r3, =0x08038A69
    bl   bx_r3
    ldr  r1, =ACT_NUM
    ldrb r1, [r1]
    cmp  r1, #0x5A
    bne  @@ncr
    ldrb r1, [r0, #2]
    cmp  r1, #1
    beq  @@no                             ; (action 0x5A: creatures only)
@@ncr:
    ldrb r0, [r0, #3]                     ; cost
    cmp  r5, #3
    bne  @@sc
    mov  r0, r4
    bl   nc_powof
    ldr  r1, =1000
    swi  0x06                             ; power / 1000 (Div r0 / r1)
@@sc:                                     ; r0 = the value (cost, or power in 1000s)
    add  r0, #1
    cmp  r6, #1
    beq  @@ret                            ; the opponent's: the more the better
    cmp  r5, #1
    beq  @@ret                            ; own mana cards: the more the better
    mov  r1, #200
    sub  r0, r1, r0                       ; own others: the less the better
    b    @@ret
@@no:
    mov  r0, #0
@@ret:
    pop  {r4-r6}
    pop  {r1}
    bx   r1
.align 4
@@zt:
    .byte 0x40, 0x20, 0x10, 0x08

.pool


; (nc_cpucand: r7 = the acting card) r0 = candidate -> r0 = 1 if a native rule forbids picking it: the opponent's
; creature that can't be chosen (NC_UNTGT, or DM3 card 601 Petrova), or for a tap action (filters 0x08 0x0A 0x0C
; 0x43 0x5D) a tapped creature or the opponent's Ulex (NC_STAT 4)
nc_cpuprot:
    push {r4, r5, lr}
    mov  r4, r0
    ldrb r0, [r7, #2]
    ldrb r1, [r4, #2]
    eor  r0, r1
    mov  r1, #1
    and  r0, r1
    mov  r5, r0                           ; 1: the opponent's
    ldrh r0, [r4, #0x18]
    cmp  r5, #0
    beq  @@tap
    ldrb r1, [r4, #2]                     ; (only in a battle zone)
    lsr  r1, r1, #1
    cmp  r1, #4
    bne  @@tap
    ldr  r1, =601
    cmp  r0, r1
    beq  @@yes
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@tap
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@tap
    ldr  r1, =NC_UNTGT
    ldrb r1, [r1, r0]
    cmp  r1, #0
    bne  @@yes
@@tap:
    mov  r0, r9
    add  r0, #0x35
    ldrb r0, [r0]
    cmp  r0, #0x08
    beq  @@t
    cmp  r0, #0x0A
    beq  @@t
    cmp  r0, #0x0C
    beq  @@t
    cmp  r0, #0x43
    beq  @@t
    cmp  r0, #0x5D
    bne  @@no
@@t:
    ldrb r0, [r4, #1]
    mov  r1, #4
    tst  r0, r1
    bne  @@yes                            ; already tapped
    cmp  r5, #0
    beq  @@no
    ldrh r0, [r4, #0x18]
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@no
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@no
    ldr  r1, =NC_STAT
    ldrb r0, [r1, r0]
    mov  r1, #4
    tst  r0, r1
    bne  @@yes
@@no:
    mov  r0, #0
    b    @@x
@@yes:
    mov  r0, #1
@@x:
    pop  {r4, r5}
    pop  {r1}
    bx   r1

.pool


; nc_cpurand(r0 = the acting card, the CPU's): marks up to the action's limit (0x03000CD6, at least 1) of the cards
; in the zone of 0x03000CD0 (nc_cpucand's rules) at random, without replacement; +0x263 = the count
nc_cpurand:
    push {r4-r7, lr}
    mov  r7, r0
    ldr  r0, =0x03000CD6
    ldrb r0, [r0]
    cmp  r0, #0
    bne  @@l
    mov  r0, #1
@@l:
    push {r0}
    mov  r0, #0
    ldr  r1, =0x02010860 + 0x263
    strb r0, [r1]
@@pick:
    ldr  r0, [sp]
    cmp  r0, #0
    beq  @@x
    sub  r0, #1
    str  r0, [sp]
    mov  r5, #0                           ; candidates
    ldr  r4, =0x020113BC
@@c:
    mov  r0, r4
    bl   nc_cpucand
    cmp  r0, #0
    beq  @@cn
    add  r5, #1
@@cn:
    add  r4, #0x48
    ldr  r0, =0x020113BC + 82 * 0x48
    cmp  r4, r0
    blo  @@c
    cmp  r5, #0
    beq  @@x
    mov  r0, r5
    bl   nc_rand
    mov  r5, r0                           ; the k-th candidate
    ldr  r4, =0x020113BC
@@f:
    mov  r0, r4
    bl   nc_cpucand
    cmp  r0, #0
    beq  @@fn
    cmp  r5, #0
    beq  @@hit
    sub  r5, #1
@@fn:
    add  r4, #0x48
    b    @@f
@@hit:
    ldr  r0, [r4, #4]
    mov  r1, #0x40
    orr  r0, r1
    str  r0, [r4, #4]
    ldr  r1, =0x02010860 + 0x263
    ldrb r0, [r1]
    add  r0, #1
    strb r0, [r1]
    b    @@pick
@@x:
    pop  {r0}
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; ================================================================== batch 28 (Dec 10): the last 19 cards
; Helpers. Records: 82 at 0x020113BC + 0x48 * k; +2 zone (8 / 9 battle, 0x10 shields, 0x20 mana, 0x40 hand, 0x80
; deck, 4 / 5 graveyard; bit 0 = owner), +0x1A order (deck: 0 = top; battle zone: nonzero = under an evolution).

; r0 = player -> r0 = 0 if it is player 0's turn (mode [0x02010901] < 0x13), else 1  (uses r1)
nc_turnp:
    ldr  r0, =0x02010901
    ldrb r0, [r0]
    mov  r1, #0
    cmp  r0, #0x13
    blo  @@x
    mov  r1, #1
@@x:
    mov  r0, r1
    bx   lr

; r0 = zone byte -> r0 = number of records in it (uses r1-r3)
nc_zcount:
    push {r4}
    ldr  r2, =0x020113BC
    mov  r3, #82
    mov  r1, #0
@@l:
    ldrb r4, [r2, #2]
    cmp  r4, r0
    bne  @@n
    add  r1, #1
@@n:
    add  r2, #0x48
    sub  r3, #1
    bne  @@l
    mov  r0, r1
    pop  {r4}
    bx   lr

; r0 = player -> r0 = his creatures in the battle zone (not under an evolution)  (uses r1-r3)
nc_bzcount:
    push {r4}
    mov  r4, #8
    orr  r0, r4
    ldr  r2, =0x020113BC
    mov  r3, #82
    mov  r1, #0
@@l:
    ldrb r4, [r2, #2]
    cmp  r4, r0
    bne  @@n
    ldrb r4, [r2, #0x1A]
    cmp  r4, #0
    bne  @@n
    add  r1, #1
@@n:
    add  r2, #0x48
    sub  r3, #1
    bne  @@l
    mov  r0, r1
    pop  {r4}
    bx   lr

; r0 = record -> r0 = its index 0..81  (uses r1)
nc_recidx:
    ldr  r1, =0x020113BC
    sub  r0, r0, r1
    mov  r1, #0
@@l:
    cmp  r0, #0x48
    blt  @@x
    sub  r0, #0x48
    add  r1, #1
    b    @@l
@@x:
    mov  r0, r1
    bx   lr

; r0 = record -> r0 = PW_TURN of it * 1000
nc_pwturn:
    push {lr}
    bl   nc_recidx
    ldr  r1, =PW_TURN
    ldrb r0, [r1, r0]
    ldr  r1, =1000
    mul  r0, r1
    pop  {r1}
    bx   r1

; r0 = id -> r0 = its NC_SS byte (0 = no Silent Skill)
nc_ssid:
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@no
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@no
    ldr  r1, =NC_SS
    ldrb r0, [r1, r0]
    bx   lr
@@no:
    mov  r0, #0
    bx   lr

; r0 = id -> r0 = its NC_STAT3 byte
nc_stat3of:
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@no
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@no
    ldr  r1, =NC_STAT3
    ldrb r0, [r1, r0]
    bx   lr
@@no:
    mov  r0, #0
    bx   lr

; nc_stat3cnt(r0 = NC_STAT3 flag, r2 = player) -> r0 = his creatures with it in his battle zone (top cards)
nc_stat3cnt:
    push {r4-r7, lr}
    mov  r6, r0
    mov  r7, r2
    mov  r5, #0
    ldr  r4, =0x020113BC
    mov  r0, #82
    push {r0}
@@l:
    ldrb r1, [r4, #2]
    mov  r2, #8
    orr  r2, r7
    cmp  r1, r2
    bne  @@n
    ldrb r1, [r4, #0x1A]
    cmp  r1, #0
    bne  @@n
    ldrh r0, [r4, #0x18]
    bl   nc_stat3of
    tst  r0, r6
    beq  @@n
    add  r5, #1
@@n:
    add  r4, #0x48
    pop  {r0}
    sub  r0, #1
    push {r0}
    bne  @@l
    pop  {r0}
    mov  r0, r5
    pop  {r4-r7}
    pop  {r1}
    bx   r1

; r0 = record -> r0 = 1 if it has Dragon in its race (NC_DRG per card id)
nc_isdragon:
    ldrh r0, [r0, #0x18]
    ldr  r1, =NC_MAXID
    cmp  r0, r1
    bhi  @@no
    ldr  r1, =NC_DRG
    ldrb r0, [r1, r0]
    bx   lr
@@no:
    mov  r0, #0
    bx   lr

; r0 = record (a creature in a battle zone) -> r0 = 1 if its opponent can choose it (not Petrova 601 / NC_UNTGT)
nc_canchoose:
    ldrh r0, [r0, #0x18]
    ldr  r1, =601
    cmp  r0, r1
    beq  @@no
    ldr  r1, =697
    sub  r0, r0, r1
    bmi  @@yes
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@yes
    ldr  r1, =NC_UNTGT
    ldrb r0, [r1, r0]
    cmp  r0, #0
    bne  @@no
@@yes:
    mov  r0, #1
    bx   lr
@@no:
    mov  r0, #0
    bx   lr

; nc_pick(r0 = zone, r1 = cost limit, r2 = flags) -> r0 = a record of that zone (0 = none): the highest cost (flag 1:
; the lowest; ties: the first record). Flags: 2 non-evolution creatures only, 4 Dragons only, 8 creatures only
; (evolutions too), 16 not marked (+4 bit 6), 32 spells only
nc_pick:
    push {r4-r7, lr}
    sub  sp, #12
    str  r0, [sp]
    str  r1, [sp, #4]
    str  r2, [sp, #8]
    mov  r6, #0
    mov  r7, #0
    ldr  r4, =0x020113BC
    mov  r5, #82
@@l:
    ldrb r0, [r4, #2]
    ldr  r1, [sp]
    cmp  r0, r1
    bne  @@n
    ldr  r2, [sp, #8]
    mov  r3, #16
    tst  r2, r3
    beq  @@nm
    ldr  r0, [r4, #4]
    mov  r3, #0x40
    tst  r0, r3
    bne  @@n
@@nm:
    mov  r3, #4
    tst  r2, r3
    beq  @@nd
    mov  r0, r4
    bl   nc_isdragon
    cmp  r0, #0
    beq  @@n
@@nd:
    ldrh r0, [r4, #0x18]
    bl   nc_dbrec
    ldrb r1, [r0, #2]                     ; type: 0 creature, 1 spell, 2 evolution
    ldr  r2, [sp, #8]
    mov  r3, #2
    tst  r2, r3
    beq  @@nt
    cmp  r1, #0
    bne  @@n
@@nt:
    mov  r3, #8
    tst  r2, r3
    beq  @@ns
    cmp  r1, #1
    beq  @@n
@@ns:
    mov  r3, #32
    tst  r2, r3
    beq  @@nc
    cmp  r1, #1
    bne  @@n
@@nc:
    ldrb r1, [r0, #3]                     ; printed cost
    ldr  r3, [sp, #4]
    cmp  r1, r3
    bgt  @@n
    cmp  r6, #0
    beq  @@take
    mov  r3, #1
    tst  r2, r3
    bne  @@low
    cmp  r1, r7
    ble  @@n
    b    @@take
@@low:
    cmp  r1, r7
    bge  @@n
@@take:
    mov  r6, r4
    mov  r7, r1
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    mov  r0, r6
    add  sp, #12
    pop  {r4-r7}
    pop  {r1}
    bx   r1

; r0 = zone -> r0 = a record of it at random (0 = none)
nc_randz:
    push {r4, r5, lr}
    mov  r5, r0
    bl   nc_zcount
    cmp  r0, #0
    beq  @@x
    bl   nc_rand
    mov  r1, r0
    ldr  r4, =0x020113BC
@@l:
    ldrb r0, [r4, #2]
    cmp  r0, r5
    bne  @@n
    cmp  r1, #0
    beq  @@hit
    sub  r1, #1
@@n:
    add  r4, #0x48
    b    @@l
@@hit:
    mov  r0, r4
@@x:
    pop  {r4, r5}
    pop  {r1}
    bx   r1

; nc_stackto(r0 = a creature, r1 = zone): it and the cards under it (its battle zone, same x / y) -> zone
nc_stackto:
    push {r4-r7, lr}
    mov  r6, r0
    mov  r7, r1
    ldrb r2, [r6, #2]
    ldr  r1, [r6, #0xC]
    ldr  r0, [r6, #8]
    push {r0-r2}                          ; [sp] x, [sp + 4] y, [sp + 8] zone
    ldr  r4, =0x020113BC
    mov  r5, #82
@@l:
    cmp  r4, r6
    beq  @@n
    ldrb r0, [r4, #2]
    ldr  r1, [sp, #8]
    cmp  r0, r1
    bne  @@n
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    beq  @@n
    ldr  r0, [r4, #8]
    ldr  r1, [sp]
    cmp  r0, r1
    bne  @@n
    ldr  r0, [r4, #0xC]
    ldr  r1, [sp, #4]
    cmp  r0, r1
    bne  @@n
    mov  r0, r4
    mov  r1, r7
    mov  r2, #0
    bl   nc_fxmove
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    add  sp, #12
    mov  r0, r6
    mov  r1, r7
    mov  r2, #0
    bl   nc_fxmove
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; nc_fromdeck(r0 = a card in a deck, r1 = zone): the cards below it move up (order +0x1A - 1), then it -> zone
nc_fromdeck:
    push {r4-r7, lr}
    mov  r6, r0
    mov  r7, r1
    ldrb r5, [r6, #0x1A]
    ldrb r3, [r6, #2]
    ldr  r4, =0x020113BC
    mov  r2, #82
@@l:
    ldrb r0, [r4, #2]
    cmp  r0, r3
    bne  @@n
    ldrb r0, [r4, #0x1A]
    cmp  r0, r5
    bls  @@n
    sub  r0, #1
    strb r0, [r4, #0x1A]
@@n:
    add  r4, #0x48
    sub  r2, #1
    bne  @@l
    mov  r0, #0
    strb r0, [r6, #0x1A]
    ldr  r0, =PUTLAT                      ; (not a draw)
    mov  r1, #1
    strb r1, [r0]
    mov  r0, r6
    mov  r1, r7
    mov  r2, #0
    bl   nc_fxmove
    ldr  r0, =PUTLAT
    mov  r1, #0
    strb r1, [r0]
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; nc_putbz(r0 = record): into its owner's battle zone untapped, then the "enters" bookkeeping (0x08034FD0 ->
; nc_entsick: summoning sickness ...) with PUTLAT set (not a summon: no Live and Breathe)
nc_putbz:
    push {r4, lr}
    mov  r4, r0
    ldr  r0, =PUTLAT
    mov  r1, #1
    strb r1, [r0]
    ldrb r1, [r4, #2]
    mov  r2, #1
    and  r1, r2
    mov  r2, #8
    orr  r1, r2
    mov  r0, r4
    mov  r2, #0
    bl   nc_fxmove
    mov  r0, #0x40
    strb r0, [r4, #1]
    mov  r0, r4
    bl   nc_entsick
    ldr  r0, =PUTLAT
    mov  r1, #0
    strb r1, [r0]
    pop  {r4}
    pop  {r0}
    bx   r0

; nc_revcre(r0 = player): he reveals cards from the top of his deck until a non-evolution creature, puts it into the
; battle zone and the rest into his graveyard (Transmogrify)
nc_revcre:
    push {r4, r5, lr}
    mov  r5, r0
@@l:
    ldr  r0, =PUTLAT
    mov  r1, #1
    strb r1, [r0]
    mov  r0, #0x40
    orr  r0, r5
    ldr  r3, =0x08027FBD                  ; the top card (briefly into his hand)
    bl   bx_r3
    ldr  r1, =PUTLAT
    mov  r2, #0
    strb r2, [r1]
    cmp  r0, #0
    beq  @@x
    mov  r4, r0
    ldrh r0, [r4, #0x18]
    bl   nc_dbrec
    ldrb r0, [r0, #2]
    cmp  r0, #0
    beq  @@cre
    mov  r0, r4
    mov  r1, #4
    orr  r1, r5
    ldr  r3, =0x08027F25
    bl   bx_r3
    b    @@l
@@cre:
    mov  r0, r4
    bl   nc_putbz
@@x:
    pop  {r4, r5}
    pop  {r0}
    bx   r0

; r0 = player, r1 = a record to keep (0: none) -> his other hand cards -> his graveyard (a DB 21.4 card in his
; opponent's turn stays: nc_keepdisc)
nc_discall:
    push {r4-r7, lr}
    mov  r6, r0
    mov  r7, r1
    ldr  r4, =0x020113BC
    mov  r5, #82
@@l:
    cmp  r4, r7
    beq  @@n
    ldrb r0, [r4, #2]
    mov  r1, #0x40
    orr  r1, r6
    cmp  r0, r1
    bne  @@n
    mov  r0, r4
    bl   nc_keepdisc
    cmp  r0, #0
    bne  @@n
    mov  r0, r4
    mov  r1, #4
    orr  r1, r6
    ldr  r3, =0x08027F25
    bl   bx_r3
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    pop  {r4-r7}
    pop  {r0}
    bx   r0

; nc_oppbest(r0 = player, r1 = power limit) -> r0 = his creature with the most power <= limit that can be chosen and is
; not the current attack's target (+0xA8), 0 = none
nc_oppbest:
    push {r4-r7, lr}
    mov  r6, #8
    orr  r6, r0
    push {r1}
    mov  r7, #0
    mov  r5, #0
    ldr  r4, =0x020113BC
    mov  r0, #82
    push {r0}
@@l:
    ldrb r0, [r4, #2]
    cmp  r0, r6
    bne  @@n
    ldrb r0, [r4, #0x1A]
    cmp  r0, #0
    bne  @@n
    ldr  r0, =0x02010860 + 0xA8
    ldr  r0, [r0]
    cmp  r0, r4
    beq  @@n
    mov  r0, r4
    bl   nc_canchoose
    cmp  r0, #0
    beq  @@n
    mov  r0, r4
    bl   nc_powof
    ldr  r1, [sp, #4]
    cmp  r0, r1
    bgt  @@n
    cmp  r7, #0
    beq  @@t
    cmp  r0, r5
    ble  @@n
@@t:
    mov  r7, r4
    mov  r5, r0
@@n:
    add  r4, #0x48
    pop  {r0}
    sub  r0, #1
    push {r0}
    bne  @@l
    add  sp, #8
    mov  r0, r7
    pop  {r4-r7}
    pop  {r1}
    bx   r1

.pool


; ------------------------------------------------------------------ FX codes 13-20 (nc_fxrun2(r0 = card, r1 = entry))
;   13 Live and Breathe: LNB[owner] + 1 (this turn)   14 Slash and Burn: SNB[owner] + 1
;   15 Rollicking Totem: a Dragon (non-evolution, the most expensive) from its owner's mana zone into his battle zone
;   16 Miraculous Meltdown: if the opponent has more shields than the owner, he keeps that many (his choice: at
;      random) and puts the rest into his hand
;   17 Gigandura: the most expensive card of the opponent's hand -> his mana zone; then his cheapest other mana
;      card -> his hand
;   18 Cosmic Darts: one of the owner's shields at random (the opponent's choice); a spell is cast for no cost at the
;      next Main idle (CD_PEND; the player's only - the computer's card does nothing)
nc_fxrun2:
    push {r4-r7, lr}
    mov  r4, r0
    ldrb r6, [r4, #2]
    mov  r0, #1
    and  r6, r0                           ; owner
    ldrb r0, [r1]
    ldr  r2, =0x02010860 + 0x9E           ; a link duel: 14, 16 and 18 do nothing (their random choices and the
    ldrb r2, [r2]                         ; player-only Cosmic Darts would differ between the two consoles)
    cmp  r2, #0
    beq  @@nlk
    cmp  r0, #14
    beq  @@x
    cmp  r0, #16
    beq  @@x
    cmp  r0, #18
    beq  @@x
@@nlk:
    cmp  r0, #13
    bne  @@n13
    ldr  r1, =LNB
    b    @@inc
@@n13:
    cmp  r0, #14
    bne  @@n14
    ldr  r1, =SNB
@@inc:
    ldrb r0, [r1, r6]
    add  r0, #1
    strb r0, [r1, r6]
    b    @@x
@@n14:
    cmp  r0, #15
    bne  @@n15
    mov  r0, #0x20
    orr  r0, r6
    mov  r1, #99
    mov  r2, #6
    bl   nc_pick
    cmp  r0, #0
    beq  @@x
    bl   nc_putbz
    b    @@x
@@n15:
    cmp  r0, #16
    bne  @@n16
    mov  r0, #0x10
    orr  r0, r6
    bl   nc_zcount
    mov  r5, r0                           ; own shields
    mov  r7, #1
    eor  r7, r6                           ; opponent
@@ml:
    mov  r0, #0x10
    orr  r0, r7
    bl   nc_zcount
    cmp  r0, r5
    ble  @@x
    mov  r0, #0x10
    orr  r0, r7
    bl   nc_randz
    cmp  r0, #0
    beq  @@x
    mov  r1, #0x40
    orr  r1, r7
    mov  r2, #0
    bl   nc_fxmove
    b    @@ml
@@n16:
    cmp  r0, #18
    bne  @@n18
    cmp  r6, #0
    bne  @@x
    mov  r0, #0x10
    bl   nc_randz
    cmp  r0, #0
    beq  @@x
    mov  r5, r0
    ldrh r0, [r5, #0x18]
    bl   nc_dbrec
    ldrb r0, [r0, #2]
    cmp  r0, #1
    bne  @@x
    ldr  r0, =CD_PEND
    str  r5, [r0]
    b    @@x
@@n18:
    cmp  r0, #17
    bne  @@x
    mov  r7, #1
    eor  r7, r6
    mov  r0, #0x40
    orr  r0, r7
    mov  r1, #99
    mov  r2, #0
    bl   nc_pick
    cmp  r0, #0
    beq  @@x
    mov  r5, r0
    mov  r1, #0x20
    orr  r1, r7
    mov  r2, #0
    bl   nc_fxmove
    ldr  r0, [r5, #4]                     ; (marked while the other one is picked)
    mov  r1, #0x40
    orr  r0, r1
    str  r0, [r5, #4]
    mov  r0, #0x20
    orr  r0, r7
    mov  r1, #99
    mov  r2, #17
    bl   nc_pick
    ldr  r1, [r5, #4]
    mov  r2, #0x40
    bic  r1, r2
    str  r1, [r5, #4]
    cmp  r0, #0
    beq  @@x
    mov  r1, #0x40
    orr  r1, r7
    mov  r2, #0
    bl   nc_fxmove
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; ------------------------------------------------------------------ end codes 6-9 (nc_fxend3(r0 = card, r1 = code)):
; own execution of the chosen (marked) cards
;   6 Transmogrify: destroy each chosen creature; its owner reveals until a non-evolution creature (nc_revcre)
;   7 Soulswap: each chosen creature -> its owner's mana zone; then a non-evolution creature there that costs <= the
;     cards in that mana zone -> the battle zone (own: the most expensive, the opponent's: the cheapest)
;   8 Rapid Reincarnation: destroy the chosen own creature; if one was destroyed, the most expensive non-evolution
;     creature of the owner's hand that costs <= his mana cards -> the battle zone
;  10 Cloned Nightmare: the chosen cards of the opponent's hand are discarded, then more at random up to 1 + the
;     Cloned Nightmares in each graveyard (DM3's face-down pick takes 1)
;   9 Miraculous Plague: of 2 chosen opponent's creatures he puts the more expensive into his hand and destroys the
;     other (1 chosen: into his hand); then the 2 most expensive cards of his mana zone: the more expensive -> his
;     hand, the other -> his graveyard
nc_takemarks:                             ; -> FX_BUF = the marked records (0-terminated, marks cleared), r0 = count
    push {r4, r5, lr}
    ldr  r4, =0x020113BC
    ldr  r2, =FX_BUF
    mov  r5, #82
    mov  r3, #0
@@l:
    ldr  r0, [r4, #4]
    mov  r1, #0x40
    tst  r0, r1
    beq  @@n
    bic  r0, r1
    str  r0, [r4, #4]
    str  r4, [r2]
    add  r2, #4
    add  r3, #1
@@n:
    add  r4, #0x48
    sub  r5, #1
    bne  @@l
    mov  r0, #0
    str  r0, [r2]
    mov  r0, r3
    pop  {r4, r5}
    pop  {r1}
    bx   r1

nc_fxend3:
    push {r4-r7, lr}
    mov  r7, r0
    mov  r6, r1
    bl   nc_takemarks
    ldrb r5, [r7, #2]
    mov  r0, #1
    and  r5, r0                           ; r5 = the card's owner
    ldr  r4, =FX_BUF
    cmp  r6, #6
    beq  @@tm
    cmp  r6, #7
    beq  @@sw
    cmp  r6, #8
    bne  @@n8
    b    @@rr
@@n8:
    cmp  r6, #10
    bne  @@n10
    b    @@cn
@@n10:
    b    @@pl
@@tm:                                     ; 6
    ldr  r0, [r4]
    cmp  r0, #0
    beq  @@x0
    add  r4, #4
    ldrb r1, [r0, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@tm
    mov  r2, #1
    and  r1, r2
    push {r1}
    bl   nc_kill
    pop  {r1}
    cmp  r0, #0
    beq  @@tm
    mov  r0, r1
    bl   nc_revcre
    b    @@tm
@@x0:
    b    @@x
@@sw:                                     ; 7
    ldr  r0, [r4]
    cmp  r0, #0
    beq  @@x0
    add  r4, #4
    ldrb r1, [r0, #2]
    lsr  r2, r1, #1
    cmp  r2, #4
    bne  @@sw
    mov  r2, #1
    and  r1, r2
    mov  r6, r1                           ; that player
    mov  r7, r0                           ; (the chosen creature; r7 = the card is no longer needed)
    mov  r2, #0x20
    orr  r1, r2
    bl   nc_stackto
    ldr  r0, [r7, #4]                     ; marked: the opponent's pick skips the creature just moved
    mov  r1, #0x40
    orr  r0, r1
    str  r0, [r7, #4]
    mov  r0, #0x20
    orr  r0, r6
    bl   nc_zcount
    mov  r1, r0
    mov  r0, #0x20
    orr  r0, r6
    mov  r2, #2
    cmp  r6, r5
    beq  @@own
    mov  r2, #3 + 16
@@own:
    bl   nc_pick
    ldr  r1, [r7, #4]
    mov  r2, #0x40
    bic  r1, r2
    str  r1, [r7, #4]
    cmp  r0, #0
    beq  @@sw
    bl   nc_putbz
    b    @@sw
@@rr:                                     ; 8
    mov  r6, #0
@@rrl:
    ldr  r0, [r4]
    cmp  r0, #0
    beq  @@rr2
    add  r4, #4
    ldrb r1, [r0, #2]
    mov  r2, #8
    orr  r2, r5
    cmp  r1, r2
    bne  @@rrl
    bl   nc_kill
    add  r6, r0
    b    @@rrl
@@rr2:
    cmp  r6, #0
    beq  @@rx
    mov  r0, #0x20
    orr  r0, r5
    bl   nc_zcount
    mov  r1, r0
    mov  r0, #0x40
    orr  r0, r5
    mov  r2, #2
    bl   nc_pick
    cmp  r0, #0
    beq  @@rx
    bl   nc_putbz
    b    @@x
@@rx:
    b    @@x
@@pl:                                     ; 9
    mov  r6, #0
    mov  r7, #0
@@pll:
    ldr  r0, [r4]
    cmp  r0, #0
    beq  @@pl2
    add  r4, #4
    ldrb r1, [r0, #2]
    mov  r2, #1
    eor  r2, r5
    mov  r3, #8
    orr  r2, r3
    cmp  r1, r2
    bne  @@pll
    cmp  r6, #0
    bne  @@sec
    mov  r6, r0
    b    @@pll
@@sec:
    cmp  r7, #0
    bne  @@pll
    mov  r7, r0
    b    @@pll
@@pl2:
    cmp  r6, #0
    beq  @@plm
    cmp  r7, #0
    beq  @@one
    ldrh r0, [r6, #0x18]
    bl   nc_dbrec
    ldrb r0, [r0, #3]
    push {r0}
    ldrh r0, [r7, #0x18]
    bl   nc_dbrec
    ldrb r1, [r0, #3]
    pop  {r0}
    cmp  r0, r1
    bge  @@keep
    mov  r0, r6
    mov  r6, r7
    mov  r7, r0
@@keep:
    mov  r0, r7
    bl   nc_kill
@@one:
    mov  r0, r6
    mov  r1, #1
    eor  r1, r5
    mov  r2, #0x40
    orr  r1, r2
    bl   nc_stackto
@@plm:
    mov  r6, #1
    eor  r6, r5                           ; the opponent
    mov  r0, #0x20
    orr  r0, r6
    mov  r1, #99
    mov  r2, #0
    bl   nc_pick
    cmp  r0, #0
    beq  @@x
    mov  r1, #0x40
    orr  r1, r6
    mov  r2, #0
    bl   nc_fxmove
    mov  r0, #0x20
    orr  r0, r6
    mov  r1, #99
    mov  r2, #0
    bl   nc_pick
    cmp  r0, #0
    beq  @@x
    mov  r1, #4
    orr  r1, r6
    ldr  r3, =0x08027F25
    bl   bx_r3
    b    @@x
@@cn:                                     ; 10 Cloned Nightmare: the chosen cards of the opponent's hand, then
    ldrh r6, [r7, #0x18]                  ; more at random up to 1 + the copies in each graveyard
    mov  r7, #1
    ldr  r2, =0x020113BC
    mov  r3, #82
@@cng:
    ldrb r0, [r2, #2]
    lsr  r0, r0, #1
    cmp  r0, #2
    bne  @@cgn
    ldrh r0, [r2, #0x18]
    cmp  r0, r6
    bne  @@cgn
    add  r7, #1
@@cgn:
    add  r2, #0x48
    sub  r3, #1
    bne  @@cng
    mov  r6, #1
    eor  r5, r6                           ; r5 = the opponent
    mov  r6, #0                           ; r6 = discarded
@@cnm:
    ldr  r0, [r4]
    cmp  r0, #0
    beq  @@cnr
    add  r4, #4
    ldrb r1, [r0, #2]
    mov  r2, #0x40
    orr  r2, r5
    cmp  r1, r2
    bne  @@cnm
    cmp  r6, r7
    bhs  @@cnm
    mov  r1, #4
    orr  r1, r5
    ldr  r3, =0x08027F25
    bl   bx_r3
    add  r6, #1
    b    @@cnm
@@cnr:
    cmp  r6, r7
    bhs  @@x
    mov  r0, #0x40
    orr  r0, r5
    bl   nc_randz
    cmp  r0, #0
    beq  @@x
    mov  r1, #4
    orr  r1, r5
    ldr  r3, =0x08027F25
    bl   bx_r3
    add  r6, #1
    b    @@cnr
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; nc_kill(r0 = a battle zone creature): destroy it unless the native protection says no (0x080382F8: Mihail) ->
; r0 = 1 if it is in a graveyard afterwards (not when Mystic Magician sent it to the hand instead)
nc_kill:
    push {r4, lr}
    mov  r4, r0
    ldr  r3, =0x080382F9
    bl   bx_r3
    lsl  r0, r0, #24
    cmp  r0, #0
    bne  @@no
    ldrb r1, [r4, #2]
    mov  r0, #1
    and  r1, r0
    mov  r0, #4
    orr  r1, r0
    mov  r0, r4
    ldr  r3, =0x08027F25
    bl   bx_r3
    ldrb r0, [r4, #2]
    lsr  r0, r0, #1
    cmp  r0, #2
    bne  @@no
    mov  r0, #1
    b    @@x
@@no:
    mov  r0, #0
@@x:
    pop  {r4}
    pop  {r1}
    bx   r1

.pool

; ------------------------------------------------------------------ the graveyard hook (far_jump 0x08032FCC)
; r0 = a record going to its graveyard. From a battle zone (= destroyed):
;   Mystic Magician (NC_STAT3 8): its owner's Silent Skill creature goes to his hand instead
;   Pharzi (NC_STAT3 128): the most expensive spell of its owner's graveyard -> his hand
;   Lamiel (NC_STAT3 1, Wave Striker: 3+ of them): destroyed in its owner's opponent's turn -> he draws a card per
;   Lamiel (only while 2+ cards are left in his deck: "may")
;   Slash and Burn (SNB of its owner's opponent): per cast, he puts his cheapest mana card and a shield (at random)
;   into his graveyard
nc_gyhook:
    push {r4-r7, lr}
    mov  r4, r0
    ldrb r0, [r4, #2]
    lsr  r1, r0, #1
    cmp  r1, #4
    beq  @@bz
    mov  r0, r4
    bl   @@orig
    b    @@ret
@@bz:
    mov  r5, #1
    and  r5, r0                           ; owner
    ldrh r0, [r4, #0x18]
    bl   nc_ssid
    cmp  r0, #0
    beq  @@nmm
    mov  r0, #8
    mov  r2, r5
    bl   nc_stat3cnt
    cmp  r0, #0
    beq  @@nmm
    mov  r0, r4
    mov  r1, #0x40
    orr  r1, r5
    bl   nc_stackto
    mov  r0, #0
    b    @@ret
@@nmm:
    mov  r6, #0                           ; Lamiel: its count and the Wave Striker condition before the move
    bl   nc_turnp
    cmp  r0, r5
    beq  @@lm0
    mov  r0, #1
    mov  r2, r5
    bl   nc_stat3cnt
    cmp  r0, #0
    beq  @@lm0
    mov  r6, r0
    mov  r0, r5
    mov  r1, #0
    bl   nc_ws_count
    cmp  r0, #3
    bge  @@lm0
    mov  r6, #0
@@lm0:
    mov  r0, r4
    bl   @@orig
    push {r0}
    ldrb r0, [r4, #2]                     ; (only if it was destroyed: now in a graveyard)
    lsr  r0, r0, #1
    cmp  r0, #2
    bne  @@x
    ldrh r0, [r4, #0x18]                  ; Pharzi (NC_STAT3 128): the most expensive spell of its owner's
    ldr  r1, =697                         ; graveyard -> his hand ("may": always)
    sub  r0, r0, r1
    bmi  @@nph
    ldr  r1, =NC_MAXID - 697
    cmp  r0, r1
    bhi  @@nph
    ldr  r1, =NC_STAT3
    ldrb r0, [r1, r0]
    mov  r1, #128
    tst  r0, r1
    beq  @@nph
    mov  r0, #4
    orr  r0, r5
    mov  r1, #99
    mov  r2, #32
    bl   nc_pick
    cmp  r0, #0
    beq  @@nph
    mov  r1, #0x40
    orr  r1, r5
    ldr  r3, =0x08027F25
    bl   bx_r3
@@nph:
    cmp  r6, #0
    beq  @@nlm
@@lml:
    mov  r0, #0x80
    orr  r0, r5
    bl   nc_zcount
    cmp  r0, #2
    blt  @@nlm
    mov  r0, r5
    mov  r7, #0x40
    bl   nc_topto
    sub  r6, #1
    bne  @@lml
@@nlm:
    mov  r0, #1
    eor  r0, r5
    ldr  r1, =SNB
    ldrb r6, [r1, r0]
@@sbl:
    cmp  r6, #0
    beq  @@x
    mov  r0, #0x20
    orr  r0, r5
    mov  r1, #99
    mov  r2, #1
    bl   nc_pick
    cmp  r0, #0
    beq  @@sbs
    mov  r1, #4
    orr  r1, r5
    ldr  r3, =0x08027F25
    bl   bx_r3
@@sbs:
    mov  r0, #0x10
    orr  r0, r5
    bl   nc_randz
    cmp  r0, #0
    beq  @@sbn
    mov  r1, #4
    orr  r1, r5
    ldr  r3, =0x08027F25
    bl   bx_r3
@@sbn:
    sub  r6, #1
    b    @@sbl
@@x:
    pop  {r0}
@@ret:
    pop  {r4-r7}
    pop  {r1}
    bx   r1
@@orig:                                   ; the replaced first instructions of 0x08032FCC, then the rest
    push {r4-r7, lr}
    add  r4, r0, #0
    ldr  r5, =0x020113BC
    mov  r6, #0
    ldr  r3, =0x08032FD5
    bx   r3

.pool


; ------------------------------------------------------------------ a creature enters (from nc_entsick, r0 = it)
;   Mystic Magician (NC_STAT3 8): its owner's Silent Skill creatures enter tapped
;   Live and Breathe (LNB, not for own puts: PUTLAT): per cast, a creature with the same id from his deck -> his
;   battle zone
;   Zaltan (NC_STAT3 64): its owner's Cyber Virus entered -> per Zaltan, he discards up to 2 (his cheapest cards, as
;   many as his opponent has creatures that can be chosen) and returns as many of the opponent's most powerful
;   creatures to his hand
nc_enter2:
    push {r4-r7, lr}
    mov  r4, r0
    ldrb r5, [r4, #2]
    mov  r0, #1
    and  r5, r0
    ldrh r0, [r4, #0x18]
    bl   nc_ssid
    cmp  r0, #0
    beq  @@nmm
    mov  r0, #8
    mov  r2, r5
    bl   nc_stat3cnt
    cmp  r0, #0
    beq  @@nmm
    ldrb r0, [r4, #1]
    mov  r1, #4
    orr  r0, r1
    strb r0, [r4, #1]
@@nmm:
    ldr  r0, =PUTLAT
    ldrb r0, [r0]
    cmp  r0, #0
    bne  @@nlb
    ldr  r0, =LNB
    ldrb r6, [r0, r5]
@@lb:
    cmp  r6, #0
    beq  @@nlb
    sub  r6, #1
    ldrh r7, [r4, #0x18]                  ; a card with its id in his deck
    ldr  r0, =0x020113BC
    mov  r1, #82
@@ls:
    ldrb r2, [r0, #2]
    mov  r3, #0x80
    orr  r3, r5
    cmp  r2, r3
    bne  @@lsn
    ldrh r2, [r0, #0x18]
    cmp  r2, r7
    beq  @@lhit
@@lsn:
    add  r0, #0x48
    sub  r1, #1
    bne  @@ls
    b    @@nlb
@@lhit:
    push {r0}
    mov  r1, #0x40
    orr  r1, r5
    bl   nc_fromdeck
    pop  {r0}
    bl   nc_putbz
    b    @@lb
@@nlb:
    mov  r0, r4
    bl   nc_zaltan
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; nc_zaltan(r0 = a creature just put into the battle zone, also an evolution: nc_evoenter): Zaltan for a Cyber Virus
nc_zaltan:
    push {r4-r7, lr}
    mov  r4, r0
    ldrb r5, [r4, #2]
    mov  r0, #1
    and  r5, r0
    ldrh r0, [r4, #0x18]                  ; Zaltan: a Cyber Virus
    bl   nc_dbrec
    ldrb r0, [r0, #1]
    cmp  r0, #RACE_CV
    bne  @@x
    mov  r0, #64
    mov  r2, r5
    bl   nc_stat3cnt
    mov  r6, r0
@@zl:
    cmp  r6, #0
    beq  @@x
    sub  r6, #1
    mov  r7, #2
@@zk:
    cmp  r7, #0
    beq  @@zl
    sub  r7, #1
    mov  r0, #1
    eor  r0, r5
    ldr  r1, =0x7FFFFFFF
    bl   nc_oppbest
    cmp  r0, #0
    beq  @@x
    push {r0}
    mov  r0, #0x40
    orr  r0, r5
    mov  r1, #99
    mov  r2, #1
    bl   nc_pick
    cmp  r0, #0
    bne  @@zd
    pop  {r0}
    b    @@x
@@zd:
    mov  r1, #4
    orr  r1, r5
    ldr  r3, =0x08027F25
    bl   bx_r3
    pop  {r0}
    mov  r1, #1
    eor  r1, r5
    mov  r2, #0x40
    orr  r1, r2
    bl   nc_stackto
    b    @@zk
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool

; nc_turnclr(r0 = the mana step's mode: 2 the player's, 0x15 the computer's): the turn-start work, from nc_ss_tick
; (each frame of a mana step) and from the computer's turn-start draw (nc_tozone: the idle task does not run in the
; computer's turn): once per mana step (TURNLAT) nc_turnstart, then the clears of the last turn's "this turn" data
nc_turnclr:
    push {r4-r7, lr}
    mov  r3, r0
    ldr  r1, =TURNLAT                     ; once per mana step: the turn-start code of the player whose turn starts
    ldrb r0, [r1]
    cmp  r0, r3
    beq  @@tl
    strb r3, [r1]
    push {r3}
    mov  r0, #0
    cmp  r3, #2
    beq  @@ts
    mov  r0, #1
@@ts:
    bl   nc_turnstart
    pop  {r3}
@@tl:
    cmp  r3, #0x15                        ; the computer's turn starts: nothing of the player's waits any more
    bne  @@nq                             ; (entries of a duel that ended)
    ldr  r1, =NC2_Q
    mov  r2, #0
    mov  r0, #32
@@cq:
    sub  r0, #4
    str  r2, [r1, r0]
    bne  @@cq
@@nq:
    ldr  r1, =BROKE
    mov  r2, #0
    mov  r0, #82
@@cl:
    sub  r0, #1
    strb r2, [r1, r0]
    bne  @@cl
    ldr  r1, =PA_TURN                     ; (and the "this turn" power attacker bonuses)
    mov  r0, #82
@@cp:
    sub  r0, #1
    strb r2, [r1, r0]
    bne  @@cp
    ldr  r1, =PW_TURN                     ; (the "this turn" power bonuses, Live and Breathe, Slash and Burn)
    mov  r0, #82
@@cw:
    sub  r0, #1
    strb r2, [r1, r0]
    bne  @@cw
    ldr  r1, =LNB
    strh r2, [r1]
    ldr  r1, =SNB
    strh r2, [r1]
    ldr  r1, =FORCE                       ; and the "attacks if able" marks of this player's effects
    mov  r0, #1
    cmp  r3, #2
    beq  @@fv
    mov  r0, #2
@@fv:
    push {r3}
    mov  r3, #82
@@cf:
    sub  r3, #1
    ldrb r2, [r1, r3]
    cmp  r2, r0
    bne  @@cfn
    mov  r2, #0
    strb r2, [r1, r3]
@@cfn:
    cmp  r3, #0
    bne  @@cf
    pop  {r3}
    push {r3}
    mov  r0, #0
    cmp  r3, #2
    beq  @@sp
    mov  r0, #1
@@sp:
    bl   nc_spinal                        ; NC_STAT 2 (Spinal Parasite) of the other player: one of r0's creatures
    pop  {r3}
    mov  r2, #0
    ldr  r1, =TG_LIST                     ; and the "this turn" grants of the last turn
    str  r2, [r1]
    str  r2, [r1, #4]
    str  r2, [r1, #8]
    str  r2, [r1, #12]
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool

; nc_cdok(r0 = a spell record) -> r0 = 1 if Cosmic Darts can cast it from state 300: a new card with its own targets
; (NC_FX 0x3F: chosen in state 300) or an effect id that is not in DM3's targeted-action list (0x08213C9E, u16,
; 0xFFFF-terminated)
nc_cdok:
    push {r4, lr}
    ldrh r0, [r0, #0x18]
    ldr  r1, =697
    sub  r1, r0, r1
    bmi  @@dm3
    ldr  r2, =NC_MAXID - 697
    cmp  r1, r2
    bhi  @@dm3
    lsl  r1, r1, #2
    ldr  r2, =NC_FX
    ldrb r1, [r2, r1]
    cmp  r1, #0x3F
    beq  @@yes
@@dm3:
    bl   nc_map_effect
    ldr  r4, =0x08213C9E
    ldr  r2, =0xFFFF
@@l:
    ldrh r1, [r4]
    cmp  r1, r2
    beq  @@yes
    add  r4, #2
    cmp  r1, r0
    bne  @@l
    mov  r0, #0
    b    @@x
@@yes:
    mov  r0, #1
@@x:
    pop  {r4}
    pop  {r1}
    bx   r1

.pool

; ------------------------------------------------------------------ Gigavrand (from nc_turnstart, r0 = the player
; whose turn starts; the turn that ended was his opponent's). DRAWN counts draws (nc_tozone) since the last turn
; start: the player whose turn ended has 1 (his turn-start draw) + his draws since; the starting player's count
; includes his turn-start draw just now. A Gigavrand (NC_STAT3 2) whose opponent drew 2 or more cards in the ended
; turn: he discards his hand (the starting player keeps his turn-start draw: it came after the end).
nc_gigav:
    push {r4-r7, lr}
    mov  r6, r0                           ; starting player
    mov  r7, #1
    eor  r7, r6                           ; the player whose turn ended
    ldr  r4, =DRAWN
    mov  r0, #2                           ; Gigavrands of the starting player: the ended turn's player's draws
    mov  r2, r6
    bl   nc_stat3cnt
    cmp  r0, #0
    beq  @@n1
    ldrb r0, [r4, r7]
    cmp  r0, #2
    blt  @@n1
    mov  r0, r7
    mov  r1, #0
    bl   nc_discall
@@n1:
    mov  r0, #2                           ; Gigavrands of the ended turn's player: the starting player's draws
    mov  r2, r7
    bl   nc_stat3cnt
    cmp  r0, #0
    beq  @@n2
    ldrb r0, [r4, r6]
    sub  r0, #1
    cmp  r0, #2
    blt  @@n2
    mov  r0, r6                           ; (his turn-start draw, the last card drawn, came after the end: it stays -
    ldr  r1, =LASTDR                      ; as if he discarded before drawing)
    ldr  r1, [r1]
    bl   nc_discall
@@n2:
    mov  r0, #1
    strb r0, [r4, r6]
    mov  r0, #0
    strb r0, [r4, r7]
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool


; ------------------------------------------------------------------ Turtle Horn (tramp_th from 0x08021298: a shield
; trigger was used; r1 = 8 | the user's opponent): DM3's Glena Vuele count, then per Turtle Horn (NC_STAT3 4) of the
; user's opponent the most expensive creature of his deck -> his hand
nc_thorn:
    push {r4, r5, lr}
    mov  r4, r1
    ldr  r3, =0x0803A70D
    bl   bx_r3
    push {r0}
    mov  r0, #1
    and  r4, r0
    mov  r0, #4
    mov  r2, r4
    bl   nc_stat3cnt
    mov  r5, r0
@@l:
    cmp  r5, #0
    beq  @@x
    sub  r5, #1
    mov  r0, #0x80
    orr  r0, r4
    mov  r1, #99
    mov  r2, #8
    bl   nc_pick
    cmp  r0, #0
    beq  @@x
    mov  r1, #0x40
    orr  r1, r4
    bl   nc_fromdeck
    b    @@l
@@x:
    pop  {r0}
    pop  {r4, r5}
    pop  {r1}
    bx   r1

.pool


; ------------------------------------------------------------------ state 63 (an attack: attacker +0xA4, its
; target +0xA8 set), once per attack (ATKLAT):
;   Super Dragon Machine Dolzark (NC_STAT3 32): the attacker is another Dragon of its owner -> per Dolzark the
;   opponent's most powerful creature with power <= 5000 (not the attack's target) -> his mana zone
;   Bubble Scarab (NC_STAT3 16): the attacked creature's owner discards his cheapest cards (k, one per Scarab at
;   most) if +3000 * k makes it win the battle; it gets +3000 * k until the end of the turn (PW_TURN)
nc_st63:
    push {r4-r7, lr}
    bl   nc_atk
    pop  {r4-r7}
    pop  {r3}
    mov  lr, r3
    ldr  r3, =ST63 + 1                ; (the table holds even Thumb addresses)
    bx   r3

nc_atk:
    push {r4-r7, lr}
    ldr  r0, =0x02010860 + 0xA4
    ldr  r4, [r0]
    cmp  r4, #0
    bne  @@a
    b    @@x
@@a:
    ldr  r1, =ATKLAT
    ldr  r2, [r1]
    cmp  r2, r4
    bne  @@new
    b    @@x
@@new:
    str  r4, [r1]
    ldrb r5, [r4, #2]
    mov  r0, #1
    and  r5, r0                           ; the attacker's owner
    mov  r0, r4
    bl   nc_isdragon
    cmp  r0, #0
    beq  @@nd
    mov  r0, #32
    mov  r2, r5
    bl   nc_stat3cnt
    mov  r6, r0
    ldrh r0, [r4, #0x18]
    bl   nc_stat3of
    mov  r1, #32
    tst  r0, r1
    beq  @@dl
    sub  r6, #1
@@dl:
    cmp  r6, #0
    ble  @@nd
    sub  r6, #1
    mov  r0, #1
    eor  r0, r5
    ldr  r1, =5000
    bl   nc_oppbest
    cmp  r0, #0
    beq  @@nd
    mov  r1, #1
    eor  r1, r5
    mov  r2, #0x20
    orr  r1, r2
    bl   nc_stackto
    b    @@dl
@@nd:
    ldr  r0, =0x02010860 + 0xA8
    ldr  r6, [r0]
    cmp  r6, #0
    beq  @@x
    ldrb r0, [r6, #2]
    lsr  r1, r0, #1
    cmp  r1, #4
    bne  @@x
    mov  r1, #1
    and  r0, r1
    mov  r7, r0                           ; defender
    mov  r0, #16
    mov  r2, r7
    bl   nc_stat3cnt
    cmp  r0, #0
    beq  @@x
    mov  r5, r0                           ; Scarabs
    mov  r0, #0x40
    orr  r0, r7
    bl   nc_zcount
    cmp  r0, r5
    bge  @@hk
    mov  r5, r0                           ; k <= hand cards
@@hk:
    ldr  r0, [r4, #4]                     ; the attacker's power as attacking (+4 bit 17: power attacker), as the
    push {r0}                             ; native attack start (0x08032614) sets it after this hook; then restored
    mov  r1, #0x80
    lsl  r1, r1, #10
    orr  r0, r1
    str  r0, [r4, #4]
    mov  r0, r4
    ldr  r3, =0x080309A9
    bl   bx_r3
    mov  r0, r4
    bl   nc_powof
    pop  {r1}
    push {r0}
    str  r1, [r4, #4]
    mov  r0, r4
    ldr  r3, =0x080309A9
    bl   bx_r3
    mov  r0, r6
    bl   nc_powof
    pop  {r1}                             ; r0 = defender's power, r1 = attacker's
    mov  r2, #0                           ; k
    ldr  r3, =3000
@@kl:
    cmp  r0, r1
    bgt  @@kok
    add  r0, r3
    add  r2, #1
    b    @@kl
@@kok:
    cmp  r2, #0
    beq  @@x
    cmp  r2, r5
    bgt  @@x
    mov  r5, r2
    mov  r0, r6
    bl   nc_recidx
    ldr  r1, =PW_TURN
    ldrb r2, [r1, r0]
    add  r2, r5
    add  r2, r5
    add  r2, r5
    strb r2, [r1, r0]
@@dk:
    cmp  r5, #0
    beq  @@x
    sub  r5, #1
    mov  r0, #0x40
    orr  r0, r7
    mov  r1, #99
    mov  r2, #1
    bl   nc_pick
    cmp  r0, #0
    beq  @@x
    mov  r1, #4
    orr  r1, r7
    ldr  r3, =0x08027F25
    bl   bx_r3
    b    @@dk
@@x:
    pop  {r4-r7}
    pop  {r0}
    bx   r0

.pool

.close
