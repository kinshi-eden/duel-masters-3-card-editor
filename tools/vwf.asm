; Variable-width font for Duel Masters 3 (BDUJ), all three text modes of the text engine:
;   state+0x26 == 0x08 : 8x8 1bpp font        (1 column of 1 tile per 8 px; tiles allocated after drawing)
;   state+0x26 == 0x0C : 12x16 4bpp font      (3 columns / 6 tiles per 24 px: top t,t+1,t+4 bottom t+2,t+3,t+5;
;                                              tiles allocated before drawing)
;   other              : 16x16 1bpp font      (2 columns / 4 tiles per 16 px: top t,t+1 bottom t+2,t+3; after)
; English (ASCII 0x20-0x7F, 0x7F = U-umlaut) uses en_vwf8 (8x8 mode) or en_font (12x16 / 16x16 modes);
; everything else uses the game's fonts at their normal width (8 / 12 / 16 px).
; Assemble with armips: armips vwf.asm -strequ IN in.gba -strequ OUT out.gba
; Text state struct at 0x02010010:
;   +0x26 mode, +0x34 glyph code, +0x38 line start (tilemap index), +0x4C tilemap cursor,
;   +0x50 pixel x in the line (was: char count; newline resets it to 0),
;   +0x54 tile counter (advanced by 0x08004C90(n)), +0x88 VRAM tile base, +0x8C tilemap base, +0x90 box config
;   box config: +0x10 palette, +0x12 text color, +0x13 background color (8x8 / 16x16 modes), +0x34 font B flag

.gba
.thumb
.open IN, OUT, 0x08000000

STATE      equ 0x02010010
ALLOC      equ 0x08004C91          ; void alloc_tiles(u16 n)  (thumb)
FONT_A     equ 0x08176AFC          ; Japanese 12x16 font
FONT_B     equ 0x0818EAFC          ; same, transparent background (box cfg +0x34 != 0)
FONT8JP    equ 0x081A6AFC          ; Japanese 8x8 font (original data, unchanged)
FONT16     equ 0x0817025C          ; Japanese 16x16 font (32 bytes: tiles TL, TR, BL, BR)

; ---------------------------------------------------------------- hooks
; each hook replaces one renderer branch with: call vwf_char, then jump to the renderer's common tail
.macro vwf_hook, at, resume
.org at
    ldr  r3, [@@ptr]
    bl   @@bx_r3
    b    resume
@@bx_r3:
    bx   r3
.align 4
@@ptr:
    .word vwf_char + 1
.endmacro

hook_tw8:                          ; typewriter (dialogue), 8x8 branch
    vwf_hook 0x08004E08, 0x08004F02
hook_tw12:                         ; typewriter, 12x16 branch
    vwf_hook 0x08004E4C, 0x08004F02
hook_tw16:                         ; typewriter, 16x16 branch
    vwf_hook 0x08004EC8, 0x08004F02
hook_num8:                         ; inline numbers (buffer at state+0x78)
    vwf_hook 0x0800546A, 0x08005534
hook_num12:
    vwf_hook 0x080054A2, 0x08005534
hook_num16:
    vwf_hook 0x08005502, 0x08005534
hook_name8:                        ; player name (<CMD 0A>, state 6)
    vwf_hook 0x080055F2, 0x080056D8
hook_name12:
    vwf_hook 0x08005634, 0x080056D8
hook_name16:
    vwf_hook 0x080056A2, 0x080056D8

; the separate 8bpp string printer (0x3C2C) and the cursor glyphs still use a fixed-width 8x8 font
.org 0x08003C88
    .word en_font8
.org 0x08003D74
    .word en_font8

; ---------------------------------------------------------------- duel text buffers
; The duel struct (0x02010860) has two 25-byte text buffers filled by variable-length copies:
; 0x020108CC (card names) and 0x020108E5 (opponent cries, names, messages). The byte after the second one,
; 0x020108FE (struct+0x9E), is the link-duel flag. An English string over 24 bytes wrote its 0xFF terminator
; there, the duel switched to link mode and waited forever for a second GBA ("Waiting..."). The two copy
; routines now write the whole string to a 128-byte buffer at the top of EWRAM (never used by the game) and at
; most 24 bytes to the old buffer; the text commands that print a parameter (<CMD 0B> etc.) read the new buffer.
OLD_CARD   equ 0x020108CC
OLD_MSG    equ 0x020108E5
NEW_CARD   equ 0x0203FE00
NEW_MSG    equ 0x0203FE80

.macro far_jump, at, reg, target    ; replaces a function entry (4-aligned) with ldr reg/bx reg to target
.org at
    ldr  reg, [@@ptr]
    bx   reg
@@ptr:
    .word target + 1
.endmacro

    far_jump 0x0803BB68, r3, copy_term  ; copy_term(src, dest, terminator): copy up to terminator, add 0xFF
    far_jump 0x08028110, r3, copy_textid ; copy_textid(text id, dest): copy a bank string, add 0xFF
    far_jump 0x080047D8, r2, param_0C   ; text command handlers: print the string at STATE+0x0C/+0x10/+0x14
    far_jump 0x080047F0, r2, param_10
    far_jump 0x08004808, r2, param_14

; page clear 0x08004404 (fills the text area of the box with its background tile): its last instructions -> clear_frame,
; which also takes letters out of the right frame column (see frame12)
.org 0x08004460
    ldr  r0, [clear_frame_lit]
    bx   r0
clear_frame_lit:
    .word clear_frame + 1

.include "decklib_hooks.asm"

; CPU duel heap (0x08025620: base 0x02030000, size 0x10000) ends below the duel text buffers 0x0203FE00/FE80
.org 0x08025622
    mov  r1, #0xFE                 ; size 0xFE00 (was mov r1,#0x80 / lsl r1,#9)
    lsl  r1, r1, #8

; ---------------------------------------------------------------- name entry / password screen
; The keyboard editor (0x0804C000..) serves player names, deck names, trump messages and passwords; mode byte
; 0x0201DE44 (2 = password). Tab 0's glyphs show a-z for names (nameentry_gfx.py); the password screen loads an
; unchanged hiragana copy of the keyboard sheet (pointer in PW_SHEET_SLOT, written by nameentry_gfx.py) and keeps
; the dakuten / handakuten keys working. Passwords: the table now has 96 entries (48 Japanese + 48 English).
KB_MODE      equ 0x0201DE44
PW_SHEET_SLOT equ 0x087B5FFC
.org PW_SHEET_SLOT
    .word 0x0861233C              ; replaced by the build (password keyboard sheet)
    far_jump 0x0804D3F4, r3, kb_load   ; keyboard sheet: ldr r0,=sheet / mov r1,#0 / mov r2,#3 / bl 0x3D8EC
.org 0x0804C8A2                    ; tab 0 voicing keys: only in password mode
    ldr  r0, [@@vlit]
    bx   r0
    nop
@@vlit:
    .word voice_hook + 1
.org 0x0804CF62
    cmp  r3, #0x5F                 ; password loop: 96 entries (was 0x2F)
.org 0x0804CF6E                    ; matched index 48-95 (English) -> 0-47
    ldr  r0, [@@ilit]
    bx   r0
    nop
@@ilit:
    .word pw_index + 1
.org 0x0804CF94
    .word pw_table

; ---------------------------------------------------------------- old cards, phase 2 (rows, card file, Enchanted Soil)
; BASE (armips -equ BASE 0 / 1, set by build.py): 1 = the translation-only ROM. It has no old cards (sets 1-5), no
; OLDCARDS password, no old booster packs and no ultimate decks; those are the "extras" patch, which the patcher
; page applies together with the player's Duel Masters 2 ROM or with the new cards.
.if BASE == 0
.include "oldcards_p2.asm"
.endif

; ---------------------------------------------------------------- new code / data in free space
far_jump 0x08075748, r1, sav_load      ; save load: old kana card file name -> FILE (sav_load)
; password rewards: after 0x27 (DP) and 0x28 (badges) the original falls through to 'wrong password' (0x0804D15E);
; reward 0x29 (OLDCARDS) gives 4 of every card id 1-360 (sets 1-5) with message 0xCB0 (1B30D0:176)
.if BASE == 0
.org 0x0804D15E
    ldr  r1, [@@oldlit]
    bx   r1
    nop
@@oldlit:
    .word old_cards + 1
.endif

.org 0x087B6000

; stack frame: [0] tilemap base, [4] VRAM base, [8] line start, [12] groups/columns, [16] mode,
;              [20] text color | background color << 8, [24] English glyph flag, [28] background word
vwf_char:
    push {r4-r7, lr}
    mov  r4, r8
    mov  r5, r9
    mov  r6, r10
    mov  r7, r11
    push {r4-r7}
    sub  sp, #32
    ldr  r7, =STATE

    mov  r0, r7
    add  r0, #0x80
    ldr  r1, [r0, #0x0C]           ; +0x8C tilemap
    str  r1, [sp, #0]
    ldr  r1, [r0, #0x08]           ; +0x88 VRAM tiles
    str  r1, [sp, #4]
    ldr  r1, [r7, #0x38]
    str  r1, [sp, #8]
    ldr  r6, [r0, #0x10]           ; box config
    ldrb r1, [r6, #0x12]           ; text color
    ldrb r2, [r6, #0x13]           ; background color
    lsl  r3, r2, #8
    orr  r3, r1
    str  r3, [sp, #20]
    ldr  r3, =0x11111111
    mul  r3, r2
    str  r3, [sp, #28]             ; background color in every nibble
    mov  r0, r7
    add  r0, #0x26
    ldrb r0, [r0]
    str  r0, [sp, #16]             ; mode

    ldr  r2, =FONT_A               ; r8 = 12x16 Japanese font (A or B), also the 12x16 background pattern
    ldrh r0, [r6, #0x34]
    cmp  r0, #0
    beq  @@fa
    ldr  r2, =FONT_B
@@fa:
    mov  r8, r2

    ; ---- glyph pointer r11, width r10, English flag
    ldrh r0, [r7, #0x34]
    mov  r5, #0
    ldr  r1, [sp, #16]
    cmp  r0, #0x20
    bcc  @@jp
    cmp  r0, #0x80
    bcs  @@jp
    cmp  r1, #8
    bne  @@en12
    ldr  r2, =en_widths8
    ldrb r6, [r2, r0]
    cmp  r6, #0
    beq  @@jp
    ldr  r2, =en_vwf8
    lsl  r3, r0, #3
    add  r2, r3
    b    @@en_done
@@en12:
    ldr  r2, =en_widths
    ldrb r6, [r2, r0]
    cmp  r6, #0
    beq  @@jp
    ldr  r2, =en_font
    mov  r3, #96
    mul  r3, r0
    add  r2, r3
@@en_done:
    mov  r5, #1
    b    @@gdone
@@jp:
    cmp  r1, #8
    bne  @@jp12
    ldr  r2, =FONT8JP
    lsl  r3, r0, #3
    add  r2, r3
    mov  r6, #8
    b    @@gdone
@@jp12:
    cmp  r1, #0x0C
    bne  @@jp16
    mov  r2, r8
    mov  r3, #96
    mul  r3, r0
    add  r2, r3
    mov  r6, #12
    b    @@gdone
@@jp16:
    ldr  r2, =FONT16
    lsl  r3, r0, #5
    add  r2, r3
    mov  r6, #16
@@gdone:
    mov  r11, r2
    mov  r10, r6
    str  r5, [sp, #24]

    ldr  r0, [r7, #0x50]           ; x
    mov  r9, r0

    ; ---- allocate column groups up to x + w (layouts as the original renderers)
    bl   gceil
    str  r0, [sp, #12]             ; groups already allocated in this line
@@alloc_loop:
    mov  r0, r9
    add  r0, r10
    bl   gceil                     ; groups needed
    ldr  r1, [sp, #12]
    cmp  r1, r0
    bcc  @@alloc_more
    b    @@alloc_done
@@alloc_more:
    ldr  r1, [sp, #16]
    cmp  r1, #0x0C
    beq  @@allocC
    cmp  r1, #8
    beq  @@alloc8
    ; 16x16: tiles t..t+3 = [0x54], then advance the counter by 4
    ldr  r4, [r7, #0x54]
    bl   palent
    ldr  r1, [sp, #12]
    lsl  r1, r1, #1                ; first column = groups * 2
    ldr  r2, [sp, #8]
    add  r1, r2
    lsl  r1, r1, #1
    ldr  r2, [sp, #0]
    add  r1, r2
    strh r0, [r1, #0]              ; TL = t
    add  r0, #1
    strh r0, [r1, #2]              ; TR = t+1
    add  r0, #1
    mov  r2, r1
    add  r2, #64
    strh r0, [r2, #0]              ; BL = t+2
    add  r0, #1
    strh r0, [r2, #2]              ; BR = t+3
    mov  r0, r4
    mov  r1, #4
    bl   fillbg
    mov  r0, #4
    ldr  r3, =ALLOC
    bl   bx_r3
    b    @@alloc_next
@@alloc8:
    ; 8x8: tile t = [0x54], then advance the counter by 1
    ldr  r4, [r7, #0x54]
    bl   palent
    ldr  r1, [sp, #12]
    ldr  r2, [sp, #8]
    add  r1, r2
    lsl  r1, r1, #1
    ldr  r2, [sp, #0]
    add  r1, r2
    strh r0, [r1]
    mov  r0, r4
    mov  r1, #1
    bl   fillbg
    mov  r0, #1
    ldr  r3, =ALLOC
    bl   bx_r3
    b    @@alloc_next
@@allocC:
    ; 12x16: advance by 6 first, tiles t..t+5 = [0x54]
    mov  r0, #6
    ldr  r3, =ALLOC
    bl   bx_r3
    ldr  r4, [r7, #0x54]
    bl   palent
    ldr  r1, [sp, #12]
    lsl  r2, r1, #1
    add  r1, r2                    ; first column = groups * 3
    ldr  r2, [sp, #8]
    add  r1, r2
    lsl  r1, r1, #1
    ldr  r2, [sp, #0]
    add  r1, r2
    bl   map12                     ; map the three columns (not the one on the right frame of the box)
    ; fill the 6 tiles with the background rows of glyph 0 (tiles t+2, t+3, t+5 hold rows 8..15)
    lsl  r4, r4, #5
    ldr  r2, [sp, #4]
    add  r4, r2
    mov  r6, #0
@@ftile:
    mov  r5, #0
@@frow:
    mov  r0, #0x2C
    lsr  r0, r6
    mov  r1, #1
    and  r0, r1
    lsl  r0, r0, #3
    add  r0, r5
    lsl  r1, r0, #1
    add  r0, r1
    lsl  r0, r0, #1
    mov  r1, r8
    ldrh r0, [r1, r0]
    lsl  r1, r0, #16
    orr  r0, r1
    lsl  r1, r6, #5
    lsl  r2, r5, #2
    add  r1, r2
    str  r0, [r4, r1]
    add  r5, #1
    cmp  r5, #8
    bcc  @@frow
    add  r6, #1
    cmp  r6, #6
    bcc  @@ftile
@@alloc_next:
    ldr  r1, [sp, #12]
    add  r1, #1
    str  r1, [sp, #12]
    b    @@alloc_loop
@@alloc_done:
    ldr  r1, [sp, #12]             ; columns = groups * (1, 3 or 2)
    ldr  r2, [sp, #16]
    cmp  r2, #8
    beq  @@cols_done
    cmp  r2, #0x0C
    bne  @@cols16
    lsl  r0, r1, #1
    add  r1, r0
    b    @@cols_done
@@cols16:
    lsl  r1, r1, #1
@@cols_done:
    bl   frame12                   ; tilemap cursor; draws the part of the glyph that lies on the right frame

    ; ---- draw the glyph's visible pixels
    mov  r5, #0                    ; y
@@yloop:
    mov  r4, #0                    ; px
@@xloop:
    mov  r0, r10
    cmp  r4, r0
    bcs  @@xdone
    bl   getpix
    cmp  r0, #0
    beq  @@next
    mov  r6, r0                    ; color
    mov  r0, r9
    add  r0, r4                    ; X
    lsr  r1, r0, #3                ; column
    ldr  r2, [sp, #8]
    add  r1, r2
    cmp  r5, #8
    bcc  @@top
    add  r1, #32
@@top:
    lsl  r1, r1, #1
    ldr  r2, [sp, #0]
    ldrh r1, [r2, r1]              ; tilemap entry
    lsl  r1, r1, #22
    lsr  r1, r1, #17               ; (entry & 0x3FF) * 32
    ldr  r2, [sp, #4]
    add  r1, r2
    mov  r2, #7
    and  r2, r5
    lsl  r2, r2, #2
    add  r1, r2                    ; pixel row address
    mov  r2, #7
    and  r2, r0
    lsl  r2, r2, #2                ; nibble shift
    ldr  r3, [r1]
    mov  r0, #15
    lsl  r0, r2
    bic  r3, r0
    lsl  r6, r2
    orr  r3, r6
    str  r3, [r1]
@@next:
    add  r4, #1
    cmp  r4, #16
    bcc  @@xloop
@@xdone:
    add  r5, #1
    ldr  r0, [sp, #16]
    cmp  r0, #8
    bne  @@rows16
    cmp  r5, #8
    bcc  @@yloop
    b    @@ydone
@@rows16:
    cmp  r5, #16
    bcc  @@yloop
@@ydone:

    ldr  r1, [sp, #12]             ; advance x by the glyph's width (frame12)
    mov  r0, r9
    add  r0, r1
    str  r0, [r7, #0x50]

    add  sp, #32
    pop  {r4-r7}
    mov  r8, r4
    mov  r9, r5
    mov  r10, r6
    mov  r11, r7
    pop  {r4-r7}
    pop  {r0}
    bx   r0

    .fill 22, 0                    ; unused: keeps the addresses of everything below (the new cards patch uses two of them)

; r0 = number of column groups covering r0 pixels (mode in [sp+16]; leaf, uses the caller's frame)
gceil:
    ldr  r1, [sp, #16]
    cmp  r1, #8
    bne  @@g12
    add  r0, #7
    lsr  r0, r0, #3
    bx   lr
@@g12:
    cmp  r1, #0x0C
    bne  @@g16
    add  r0, #23
    ldr  r1, =0xAAAB               ; / 24
    mul  r0, r1
    lsr  r0, r0, #20
    bx   lr
@@g16:
    add  r0, #15
    lsr  r0, r0, #4
    bx   lr

; r0 = palette bits | tile r4 (leaf)
palent:
    mov  r0, r7
    add  r0, #0x80
    ldr  r0, [r0, #0x10]
    ldrh r0, [r0, #0x10]
    lsl  r0, r0, #12
    orr  r0, r4
    bx   lr

; fill r1 tiles starting at tile r0 with the background word [sp+28] (leaf, caller's frame)
fillbg:
    lsl  r0, r0, #5
    ldr  r2, [sp, #4]
    add  r0, r2
    lsl  r1, r1, #3                ; words
    ldr  r2, [sp, #28]
@@fl:
    str  r2, [r0]
    add  r0, #4
    sub  r1, #1
    bne  @@fl
    bx   lr

; r0 = color of glyph pixel (r4 = px, r5 = y), 0 = transparent (leaf, caller's frame)
getpix:
    ldr  r3, [sp, #16]             ; mode
    ldr  r2, [sp, #24]             ; English flag
    cmp  r3, #8
    beq  @@p8
    cmp  r2, #0
    bne  @@p12
    cmp  r3, #0x0C
    beq  @@p12
    ; Japanese 16x16: byte = glyph[((y >= 8) * 2 + (px >= 8)) * 8 + (y & 7)]
    mov  r0, #0
    cmp  r5, #8
    bcc  @@q1
    mov  r0, #16
@@q1:
    cmp  r4, #8
    bcc  @@q2
    add  r0, #8
@@q2:
    mov  r1, #7
    and  r1, r5
    add  r0, r1
    mov  r1, r11
    ldrb r0, [r1, r0]
    mov  r1, #7
    and  r1, r4
    b    @@pbit
@@p8:
    mov  r1, r11
    ldrb r0, [r1, r5]              ; row y
    mov  r1, r4
@@pbit:
    lsl  r0, r1                    ; bit (7 - r1) -> bit 7
    mov  r1, #0x80
    tst  r0, r1
    beq  @@pzero
    ldr  r0, [sp, #20]
    mov  r1, #15
    and  r0, r1                    ; text color
    bx   lr
@@pzero:
    mov  r0, #0
    bx   lr
@@p12:
    lsl  r0, r5, #1
    add  r0, r5
    lsl  r0, r0, #1                ; y * 6
    lsr  r1, r4, #1
    add  r0, r1
    mov  r1, r11
    ldrb r0, [r1, r0]
    mov  r1, #1
    tst  r4, r1
    beq  @@plo
    lsr  r0, r0, #4
@@plo:
    mov  r1, #15
    and  r0, r1
    cmp  r3, #0x0C
    bne  @@p16e
    cmp  r0, #2                    ; 12x16: the background stripes (2, 13) are transparent; every other
    beq  @@pclr                    ; color keeps its index (ink 15, outline 8, the icons' colors)
    cmp  r0, #13
    bne  @@pret
@@pclr:
    mov  r0, #0
@@pret:
    bx   lr
@@p16e:
    cmp  r0, #15                   ; 16x16 mode, English glyph: ink only, in the text color
    bne  @@pzero
    ldr  r0, [sp, #20]
    mov  r1, #15
    and  r0, r1
    bx   lr

; ---------------------------------------------------------------- duel text buffers (see the hooks above)
copy_term:                         ; r0 src, r1 dest, r2 terminator
    push {r4-r7, lr}
    mov  r4, r0
    mov  r5, r1
    lsl  r1, r2, #24
    lsr  r1, r1, #24
    ldr  r3, =0x0803BB15           ; original length function (bytes before the terminator, trailing blanks cut)
    bl   bx_r3
    lsl  r6, r0, #24
    lsr  r6, r6, #24
    b    copy_both

copy_textid:                       ; r0 text id, r1 dest
    push {r4-r7, lr}
    mov  r5, r1
    ldr  r3, =0x080280F1           ; original text id -> string pointer
    bl   bx_r3
    mov  r4, r0
    mov  r6, #0
@@len:
    ldrb r0, [r4, r6]
    cmp  r0, #0xFC
    beq  copy_both
    add  r6, #1
    b    @@len

copy_both:                         ; r4 src, r5 dest, r6 length
    ldr  r7, =NEW_CARD
    ldr  r1, =OLD_CARD
    cmp  r5, r1
    beq  @@alt
    ldr  r7, =NEW_MSG
    ldr  r1, =OLD_MSG
    cmp  r5, r1
    beq  @@alt
    ldr  r3, =0xFFFF               ; any other destination: copy as before
    b    @@main
@@alt:
    mov  r0, r7
    mov  r1, r4
    mov  r2, r6
    mov  r3, #127
    bl   copy_n
    mov  r3, #24
@@main:
    mov  r0, r5
    mov  r1, r4
    mov  r2, r6
    bl   copy_n
    pop  {r4-r7}
    pop  {r0}
    bx   r0

copy_n:                            ; r0 dest, r1 src, r2 length, r3 room: copy whole characters, add 0xFF
    push {r4-r6, lr}
    mov  r4, #0
@@loop:
    cmp  r4, r2
    bcs  @@end
    ldrb r5, [r1, r4]
    lsr  r6, r5, #4
    cmp  r6, #0xF                  ; 0xF0-0xFF lead byte: two-byte character
    beq  @@two
    mov  r6, #1
    b    @@room
@@two:
    mov  r6, #2
@@room:
    add  r6, r4, r6
    cmp  r6, r3
    bhi  @@end
    strb r5, [r0, r4]
    add  r4, #1
    cmp  r4, r6
    bcs  @@loop
    ldrb r5, [r1, r4]
    strb r5, [r0, r4]
    add  r4, #1
    b    @@loop
@@end:
    mov  r5, #0xFF
    strb r5, [r0, r4]
    pop  {r4-r6}
    pop  {r0}
    bx   r0

param_0C:
    mov  r0, #0x0C
    b    param_common
param_10:
    mov  r0, #0x10
    b    param_common
param_14:
    mov  r0, #0x14
param_common:                      ; as the original handlers, but an old duel buffer reads the new one
    ldr  r1, =STATE
    ldr  r0, [r1, r0]
    ldr  r2, =OLD_CARD
    cmp  r0, r2
    bne  @@msg
    ldr  r2, =NEW_CARD
    b    @@chk
@@msg:
    ldr  r2, =OLD_MSG
    cmp  r0, r2
    bne  @@set
    ldr  r2, =NEW_MSG
@@chk:                             ; r0 old buffer, r2 new buffer
    push {r1, r3, r4, lr}
    ldrb r3, [r2]                  ; never written (0 from the power-on clear: savestate from before this patch):
    cmp  r3, #0                    ; copy the old 25-byte field into it, at most 24 bytes + 0xFF (an old field may
    bne  @@use                     ; lack its terminator)
    mov  r4, r2
    mov  r1, r0
    mov  r2, #0
@@len:
    cmp  r2, #25
    bcs  @@cp
    ldrb r3, [r1, r2]
    cmp  r3, #0xFF
    beq  @@cp
    add  r2, #1
    b    @@len
@@cp:
    mov  r0, r4
    mov  r3, #24
    bl   copy_n
    mov  r2, r4
@@use:
    mov  r0, r2
    pop  {r1, r3, r4}
    pop  {r2}
    mov  lr, r2
@@set:
    mov  r2, r1
    add  r2, #0x84
    str  r0, [r2]
    mov  r0, #6
    str  r0, [r1, #0x3C]
    mov  r0, #0
    str  r0, [r1, #0x58]
    bx   lr

bx_r3:
    bx   r3

.pool

kb_load:                           ; keyboard sheet by mode, then the original LZ loader, back to 0x0804D3FE
    ldr  r0, =KB_MODE
    ldrb r0, [r0]
    cmp  r0, #2
    bne  @@name
    ldr  r0, =PW_SHEET_SLOT
    b    @@go
@@name:
    ldr  r0, =0x0804D590           ; the original literal (updated if the sheet is relocated)
@@go:
    ldr  r0, [r0]
    mov  r1, #0
    mov  r2, #3
    ldr  r3, =0x0804D3FF
    mov  lr, r3
    ldr  r3, =0x0803D8ED
    bx   r3

voice_hook:                        ; r2 tab, r3 key code (replaces 0x0804C8A2-0x0804C8AB)
    cmp  r2, #0
    bne  @@kata
    ldr  r0, =KB_MODE
    ldrb r0, [r0]
    cmp  r0, #2
    beq  @@orig
    cmp  r3, #0x22                 ; names etc.: the voicing keys do nothing on tab 0 (a-z)
    beq  @@noop
    cmp  r3, #0x27
    beq  @@noop
    ldr  r0, =0x0804C9A9           ; any other key: the insert path
    bx   r0
@@orig:                            ; password mode: the original code
    cmp  r3, #0x22
    bne  @@hand
    ldr  r0, [sp, #0x40]
    ldr  r1, =0x0804C8AD
    bx   r1
@@hand:
    ldr  r0, =0x0804C8F9
    bx   r0
@@kata:
    ldr  r0, =0x0804C921
    bx   r0
@@noop:
    ldr  r0, =0x0804C9F7
    bx   r0

pw_index:                          ; replaces 0x0804CF6E-0x0804CF75; caller's frame: [sp, #0x3C] = matched index
    ldr  r2, [sp, #0x3C]
.if BASE == 0                      ; (the translation-only ROM has no OLDCARDS: its table entry is empty there)
    cmp  r2, #88                   ; OLDCARDS -> reward 0x29 (original entry 41 is blank; its used-flag byte is 0)
    bne  @@notold
    mov  r2, #0x29
    str  r2, [sp, #0x3C]
    b    @@same
@@notold:
.endif
    cmp  r2, #48
    blt  @@same
    sub  r2, #48
    str  r2, [sp, #0x3C]
@@same:
    ; the hook's literal lies over the original "ldr r2, [sp, #0x3C] / add r0, r2, r0" (0x0804CF74-77), so the index
    ; is added here and the code goes on at the ldrb (0x0804CF78). Until Dec 5 this returned to 0x0804CF76 without
    ; the add: every password read the used flag of password 0 (FIREHERO), so after FIREHERO all were "already
    ; entered", the repeatable ones included.
    ldr  r0, =0x020132D8 + 0x1F98
    add  r0, r0, r2
    ldr  r1, =0x0804CF79
    bx   r1

.if BASE == 0                      ; extras only, like its hook at 0x0804D15E
old_cards:                         ; r0 = reward index ([sp, #0x3C]); frame of the password routine
    cmp  r0, #0x29
    bne  @@wrong
    mov  r4, #1
@@give:
    mov  r0, r4
    mov  r1, #4
    ldr  r3, =0x0803F6FD           ; add r1 copies of card r0 (count capped at 9)
    bl   bx_r3
    add  r4, #1
    ldr  r0, =361
    cmp  r4, r0
    blt  @@give
    ldr  r0, =0x020132D8 + 0x1F98 + 0x29
    mov  r1, #1                    ; used flag of reward 0x29: the common tail sets it only for rewards 0-0x26, so
    strb r1, [r0]                  ; without this OLDCARDS worked again and again. The byte (save + 0x1FC1) is unused
                                   ; in the game and inside the 0x1FCC bytes the save routine (0x080756BC) writes;
                                   ; pw_index reads it as OLDCARDS's flag, so a second try says "already entered".
    ldr  r2, =0x0CB0               ; "<name> got every card from Sets 1-5!!"
    mov  r8, r2
    ldr  r3, =0x0804D173           ; common tail: message r8
    bx   r3
@@wrong:
    ldr  r0, =0x3973               ; "That password is wrong."
    ldr  r3, =0x0804D18F
    bx   r3
.pool
.endif

; save load 0x08075748 (SRAM bank 0, else bank 1 -> 0x020132D8; r0 = 0 on success). A game started on an
; older build holds the card file name (deck 0, 0x020133D3: 8 chars as F0,code pairs, copied from 0x6AD908 at
; new game) in kana: replace it with "  FILE  " after a successful load.
sav_load:
    push {r4, lr}
    mov  r0, #0xE0
    lsl  r0, r0, #20
    ldr  r3, =0x080756BD
    bl   bx_r3
    cmp  r0, #0
    beq  @@fix
    ldr  r0, =0x0E004000
    ldr  r3, =0x080756BD
    bl   bx_r3
    cmp  r0, #0
    bne  @@done
@@fix:
    ldr  r1, =0x020133D3
    ldr  r2, =cf_name_old
    mov  r3, #0
@@cmp:
    ldrb r0, [r1, r3]
    ldrb r4, [r2, r3]
    cmp  r0, r4
    bne  @@ok
    add  r3, #1
    cmp  r3, #16
    blt  @@cmp
    add  r2, #16
    mov  r3, #0
@@copy:
    ldrb r0, [r2, r3]
    strb r0, [r1, r3]
    add  r3, #1
    cmp  r3, #16
    blt  @@copy
@@ok:
    mov  r0, #0
@@done:
    pop  {r4}
    pop  {r1}
    bx   r1
.pool
cf_name_old:
    .byte 0xF0,0xB6, 0xF0,0x2D, 0xF0,0xEC, 0xF0,0xCC, 0xF0,0xA7, 0xF0,0xB2, 0xF0,0xD9, 0xF0,0x20
    .byte 0xF0,0x20, 0xF0,0x20, 0xF0,0x46, 0xF0,0x49, 0xF0,0x4C, 0xF0,0x45, 0xF0,0x20, 0xF0,0x20

.pool

.align 4
en_widths:
    .incbin "../build/en_widths.bin"
.align 4
en_widths8:
    .incbin "../build/en_widths8.bin"
.align 4
en_vwf8:
    .incbin "../build/en_vwf8.bin"
.align 4
en_font8:
    .incbin "../build/en_font8.bin"
.align 4
en_font:
    .incbin "../build/en_font.bin"

.include "decklib_data.asm"
.include "pwtable_data.asm"
.align 4
.if BASE == 0
.include "oldcards_p2_code.asm"
.endif

.align 4
; ---------------------------------------------------------------- right frame of the text box
; The text boxes are 30 columns wide and their text starts right of the left border, so column 28 of a line (px 224-231)
; is the box's right border: the middle column of the tenth tile group. The original maps that column only when its
; 19th character is drawn; vwf_char maps whole groups and put a blank tile over the border as soon as a line passed
; 216 px, and the page clear (28 columns) left it there with the letters of later pages in it. Now:
; - map12 leaves the border's map entry as it is;
; - frame12 draws the few pixels that a line of 225-228 px has there over a copy of the border tile;
; - clear_frame puts the border back when the page is cleared.

; Z set if column 28 of the line that starts at map index r0 is the right border; r2 = box config (r7 = STATE; leaf)
framed:
    mov  r2, #0x90
    ldr  r2, [r7, r2]
    ldrh r1, [r2, #0]              ; box: start, width
    ldrh r3, [r2, #2]
    add  r1, r3
    sub  r1, #29                   ; border column - 28
    sub  r1, r0
    lsl  r1, r1, #27               ; (mod 32)
    bx   lr

; r1 = map entry on the border: if it shows a text tile of the box r2, put the border tile back (r0, r3 used; leaf)
frame_back:
    ldrh r0, [r1]
    lsl  r0, r0, #22
    lsr  r0, r0, #22
    ldrh r3, [r2, #0x0C]           ; text tiles: first, last (a group that starts at the last one goes 5 beyond it)
    cmp  r0, r3
    bcc  @@keep
    ldrh r3, [r2, #0x0E]
    add  r3, #5
    cmp  r0, r3
    bhi  @@keep
    ldrh r0, [r2, #0x1E]           ; right border tile
    strh r0, [r1]
@@keep:
    bx   lr

; map entries of a new 12x16 group (called from vwf_char, uses its frame): r0 = entry of tile t, r1 = map address of the
; group's first column; keeps r4
map12:
    mov  r12, lr
    mov  r5, r0
    mov  r6, r1
    mov  r3, r1
    add  r3, #64
    strh r0, [r6, #0]              ; col0 top    = t
    add  r0, #2
    strh r0, [r3, #0]              ; col0 bottom = t+2
    add  r0, #2
    strh r0, [r6, #4]              ; col2 top    = t+4
    add  r0, #1
    strh r0, [r3, #4]              ; col2 bottom = t+5
    ldr  r0, [sp, #12]
    cmp  r0, #9                    ; the tenth group: columns 27-29
    bne  @@col1
    ldr  r0, [sp, #8]
    bl   framed
    bne  @@col1
    mov  r1, r6                    ; col1 is the border: a letter of an earlier text may still be there
    add  r1, #2
    bl   frame_back
    add  r1, #64
    bl   frame_back
    bx   r12
@@col1:
    add  r0, r5, #1
    strh r0, [r6, #2]              ; col1 top    = t+1
    add  r0, #2
    add  r6, #64
    strh r0, [r6, #2]              ; col1 bottom = t+3
    bx   r12

; for every glyph, after the allocation (called from vwf_char, uses its frame): r1 = columns of the line so far. Sets the
; tilemap cursor and [sp, #12] = the glyph's width; draws the pixels at x 224-231 if they lie on the border and cuts r10,
; so that vwf_char draws only the rest
frame12:
    ldr  r0, [sp, #8]
    add  r0, r1
    str  r0, [r7, #0x4C]           ; tilemap cursor after the last column
    mov  r0, r10
    str  r0, [sp, #12]
    ldr  r1, [sp, #16]
    cmp  r1, #0x0C
    bne  @@plain
    add  r0, r9                    ; x + width
    cmp  r0, #224
    bhi  @@reach
@@plain:
    bx   lr
@@reach:
    mov  r12, lr
    ldr  r0, [sp, #8]
    bl   framed
    bne  @@ret
    mov  r4, #224                  ; first glyph column on the border
    mov  r0, r9
    sub  r4, r4, r0
    bpl  @@cut
    mov  r4, #0
@@cut:
@@xloop:
    mov  r0, r10
    cmp  r4, r0
    bcs  @@xdone
    mov  r0, r9
    add  r0, r4
    cmp  r0, #232
    bcs  @@xdone
    mov  r5, #0                    ; y
@@yloop:
    bl   getpix
    cmp  r0, #0
    beq  @@next
    mov  r6, r0                    ; color
    ldr  r1, [sp, #8]
    add  r1, #28
    cmp  r5, #8
    bcc  @@top
    add  r1, #32
@@top:
    lsl  r1, r1, #1
    ldr  r2, [sp, #0]
    add  r1, r2
    bl   frame_tile                ; r1 = the column's own tile, with the border in it; r2 = its map entry
    mov  r0, #0x90
    ldr  r0, [r7, r0]
    ldrh r0, [r0, #0x10]           ; text palette
    lsr  r2, r2, #12
    cmp  r0, r2
    beq  @@put
    mov  r0, #6                    ; the border's palette: 14 = white (ink), 6 = blue (outline; it has no such gray)
    cmp  r6, #8
    beq  @@outline
    mov  r0, #14
@@outline:
    mov  r6, r0
@@put:
    mov  r2, #7
    and  r2, r5
    lsl  r2, r2, #2
    add  r1, r2                    ; pixel row address
    mov  r2, r9
    add  r2, r4
    mov  r0, #7
    and  r2, r0
    lsl  r2, r2, #2                ; nibble shift
    ldr  r3, [r1]
    mov  r0, #15
    lsl  r0, r2
    bic  r3, r0
    lsl  r6, r2
    orr  r3, r6
    str  r3, [r1]
@@next:
    add  r5, #1
    cmp  r5, #16
    bcc  @@yloop
    add  r4, #1
    b    @@xloop
@@xdone:
    mov  r4, #224
    mov  r0, r9
    sub  r4, r4, r0
    bpl  @@left
    mov  r4, #0
@@left:
    mov  r10, r4
@@ret:
    bx   r12

; r1 = map entry on the border. If it does not show the column's own text tile yet (the left neighbour's + 1: t+1, t+3),
; copy the tile it shows into that one and map it, palette kept. Returns r1 = tile address, r2 = entry (r0, r3, r8 used;
; leaf, uses vwf_char's frame)
frame_tile:
    mov  r8, r1
    ldrh r0, [r1]
    sub  r1, #2
    ldrh r2, [r1]
    add  r2, #1
    mov  r3, r0
    eor  r3, r2
    lsl  r3, r3, #22
    beq  @@have
    push {r4-r7}
    ldr  r7, [sp, #4 + 16]         ; VRAM tiles
    lsl  r4, r0, #22
    lsr  r4, r4, #17
    add  r4, r7                    ; shown tile
    lsl  r5, r2, #22
    lsr  r2, r5, #22
    lsr  r5, r5, #17
    add  r5, r7                    ; own tile
    lsr  r3, r0, #12
    lsl  r3, r3, #12
    orr  r2, r3
    mov  r1, r8
    strh r2, [r1]
    mov  r6, #0                    ; row
@@row:
    lsl  r3, r6, #2
    lsl  r7, r0, #20               ; entry bit 11: upside down
    bpl  @@novf
    mov  r7, #28
    sub  r3, r7, r3
@@novf:
    ldr  r3, [r4, r3]
    lsl  r7, r0, #21               ; entry bit 10: mirrored (the right border is the left one's tile)
    bpl  @@nohf
    mov  r1, #8
@@rev:
    lsl  r7, r7, #4
    mov  r2, #15
    and  r2, r3
    orr  r7, r2
    lsr  r3, r3, #4
    sub  r1, #1
    bne  @@rev
    mov  r3, r7
@@nohf:
    str  r3, [r5]
    add  r5, #4
    add  r6, #1
    cmp  r6, #8
    bcc  @@row
    pop  {r4-r7}
@@have:
    mov  r1, r8
    ldrh r2, [r1]
    lsl  r1, r2, #22
    lsr  r1, r1, #17
    ldr  r0, [sp, #4]
    add  r1, r0
    bx   lr

; end of the page clear 0x08004404, with its registers still on the stack
clear_frame:
    ldr  r7, =STATE
    mov  r2, #0x90
    ldr  r2, [r7, r2]
    ldrh r0, [r2, #6]              ; text start
    bl   framed
    bne  @@done
    ldrh r4, [r2, #4]              ; rows between the top and the bottom border
    sub  r4, #2
    ldrh r1, [r2, #0]
    ldrh r0, [r2, #2]
    add  r1, r0
    add  r1, #31                   ; right border, second row of the box
    lsl  r1, r1, #1
    mov  r0, #0x8C
    ldr  r0, [r7, r0]
    add  r1, r0
@@row:
    bl   frame_back
    add  r1, #64
    sub  r4, #1
    bgt  @@row
@@done:
    pop  {r3, r4}
    mov  r8, r3
    mov  r9, r4
    pop  {r4-r7}
    pop  {r0}
    bx   r0
.pool

.if . > 0x087BC000
.error "VWF area overflow"
.endif
.if BASE == 0
.include "ultdeck_hooks.asm"        ; fifth deck per Free Duel rival (code and data at 0x08B18000)
.include "oldpacks_hooks.asm"       ; booster packs for the old sets in the shop (0x08B20000)
.endif
.close
