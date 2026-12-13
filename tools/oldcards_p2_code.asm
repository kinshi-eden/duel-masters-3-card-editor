; oldcards_p2_code.asm - new routines for oldcards_p2.asm (assembled into the VWF area by vwf.asm)
; ------------------------------------------------------------------------------------------------ new code
cf_page_hook:                       ; replaces the first instructions of the grid redraw 0x08057184; lr = its caller
    ; For a player who stays on the pages 0-4 this adds about 30 instructions to the original code path (screen
    ; start and page change), so the screen keeps its frame timing; everything else happens only when an old page
    ; (5-9) is entered or left.
    push {r4-r7, lr}
    sub  sp, #0x10
    ldr  r4, =CF_STRUCT
    ldrb r0, [r4, #3]
    lsl  r0, r0, #2
    ldr  r1, =CF_SETMAPS
    ldr  r5, [r1, r0]               ; r5 = set-label map of this page (3 x 20 cells)
    ldr  r6, =CF_LABELMAP
    add  r6, r4, r6                 ; r6 -> the map that is on screen
    mov  r0, lr
    ldr  r2, =0x08057BA3            ; called by the page change (START / SELECT)?
    cmp  r0, r2
    beq  @@compare
    ldr  r0, [r1]                   ; screen start (also when the detail panel closes): the original label draw
    str  r0, [r6]                   ; (0x08057C9C, untouched) has just drawn the labels of pages 0-4 = CF_SETMAPS[0]
@@compare:
    ldr  r0, [r6]                   ; pages 0-4 share one map (#1 .. EX), pages 5-9 another (DM-01 .. DM-05)
    cmp  r0, r5
    beq  @@cursor
    ; The page needs the other labels: an old page is entered (page change 4 -> 5 or 0 -> 9, or the screen starts
    ; on one) or left (5 -> 4, 9 -> 0).
    str  r5, [r6]
    ; The grid of pages 5-9. The game's own loop 0x08057074 copies pages 0-4 from the ROM at every screen start, as
    ; always. Pages 5-9 never change, so they are copied once, when they are needed and missing, i.e. after the
    ; struct was cleared (first cell of page 5 empty; cardfile_gfx.py makes sure it holds a card): one BIOS CpuSet
    ; of 900 halfwords. (Letting the loop copy all 10 pages cost 40,000 CPU cycles, 1/7 of a frame, at every
    ; screen start.)
    ldr  r1, =CF_STRUCT + 0x0A + 5 * 360
    ldrh r0, [r1]
    cmp  r0, #0
    bne  @@have_grid
    ldr  r0, =CF_GRID + 5 * 360
    ldr  r2, =900
    swi  0x0B
@@have_grid:
    ; the label tiles of the old pages: into the blank tiles of the sheet in VRAM (the sheet itself, an LZ block
    ; loaded when the screen opens, stays as it is; a larger LZ block also changed the frame timing of the screen)
    ldr  r0, =CF_TILES
    ldr  r1, =0x06000000 + CF_TILE0 * 32
    ldr  r2, =0x04000000 + CF_NTILES * 8        ; CpuSet: 32-bit copy, words
    swi  0x0B
    ; the set labels: the map of this page to BG 2 from cell 0x40 (row 2, column 0)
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
    ldr  r5, =0x0803DC79            ; copy cells (records, index, width, height, [sp] cell, palette, flag, BG)
    bl   @@via_r5
@@cursor:
    ; cursor: the game's own check after a page change (0x08057340, it runs after this redraw) looks for a card
    ; from the cursor to the left (wrapping) in the cursor's row; if the row is empty it goes to column 0 of the
    ; row above and leaves it at that. Pages now differ in more rows (rows 16-17, EX, exist on pages 0-4 only), so
    ; the same search is done here and continued upwards, row by row (wrapping), from column 0, until a row has a
    ; card. Wherever the original rule ends on a card this gives the same cell (fire page row 14 -> column 0 of
    ; row 13 on its neighbours), so the game's check then finds nothing to do; where the original rule would end
    ; on an empty cell (rows 15-17 of an old page) the cursor goes on to the last row with cards.
    ldrb r0, [r4, #3]
    mov  r1, #180
    lsl  r1, r1, #1                 ; 360 bytes per page
    mul  r0, r1
    add  r0, #0x0A
    add  r5, r4, r0                 ; r5 = grid of this page
    ldr  r7, =CF_COL
    add  r7, r4, r7                 ; r7 -> cursor column (u16), cursor row (u16)
    ldrh r1, [r7]
    ldrh r6, [r7, #2]
    mov  r3, #18
@@row:
    mov  r0, #20
    mul  r0, r6
    add  r0, r5, r0                 ; r0 = cells of row r6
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
    mov  r1, #0                     ; an empty row: column 0 of the row above, as in the original rule
    sub  r6, #1
    bpl  @@row_ok
    mov  r6, #17
@@row_ok:
    sub  r3, #1
    bne  @@row
    b    @@done                     ; a page without cards (cannot happen): leave the cursor
@@found:
    strh r1, [r7]
    strh r6, [r7, #2]
@@done:
    add  sp, #0x10
    pop  {r4-r7}
    pop  {r3}
    mov  lr, r3
    push {r4-r7, lr}                ; the instructions replaced at 0x08057184
    mov  r7, r10
    mov  r6, r9
    mov  r5, r8
    ldr  r3, =0x0805718D
    bx   r3
@@via_r5:
    bx   r5
.pool

soil_fix:                           ; r7 = card instance (+0x18 card id)
    ldrh r1, [r7, #0x18]
    cmp  r1, #0x40                  ; 64 Dark Reversal
    beq  @@pick
    mov  r0, #0xB2
    lsl  r0, r0, #1                 ; 356 Enchanted Soil
    cmp  r1, r0
    beq  @@pick
    mov  r0, #0x90
    lsl  r0, r0, #2                 ; 576 Corpse Charger
    cmp  r1, r0
    beq  @@pick
    ldr  r0, =0x08025217            ; every other card: the state machine's common exit (was bl 0x08025216)
    bx   r0
@@pick:
    ldr  r0, =0x0800B61F            ; open the graveyard picker
    bx   r0
.pool

trig_fix:                           ; the exit of 0x08030888 "may this broken shield be used as a shield trigger?"
    ; r0 = the function's answer (0 / 1), r5 = card instance; this is the function's epilogue, so r1-r4, r6, r7
    ; are free. Eldritch Poison (212): "yes" only while its owner has a darkness creature in the battle zone.
    ; Card instances: 82 x 0x48 bytes at 0x020113BC, +2 zone (low nibble 8 = battle zone, + bit 0 = owner, as
    ; 0x0803B49C and 0x08027430 test it), +0x18 card id; card DB byte 0 = civilization (2 = darkness).
    cmp  r0, #0
    beq  @@ret
    ldrh r1, [r5, #0x18]
    cmp  r1, #212
    bne  @@ret
    ldrb r3, [r5, #2]
    mov  r1, #1
    and  r3, r1
    add  r3, #8                     ; zone nibble of a card in this owner's battle zone
    ldr  r4, =0x020113BC
    ldr  r2, =0x08213EA0
    mov  r6, #82
@@next:
    ldrb r1, [r4, #2]
    lsl  r1, r1, #28
    lsr  r1, r1, #28
    cmp  r1, r3
    bne  @@skip
    ldrh r1, [r4, #0x18]
    lsl  r1, r1, #5
    ldrb r1, [r2, r1]
    cmp  r1, #2
    beq  @@ret                      ; a darkness creature: the spell can be cast (r0 = 1)
@@skip:
    add  r4, #0x48
    sub  r6, #1
    bne  @@next
    mov  r0, #0                     ; none: no trigger, the card goes to the hand
@@ret:
    add  sp, #4                     ; the epilogue of 0x08030888
    pop  {r4-r7}
    pop  {r1}
    bx   r1
.pool
