; oldpacks_hooks.asm - five booster packs for the old sets (DM-01 to DM-05) in the shop's Buy Packs screen.
; The screen sells a deck case (slot 0) and up to four set packs (slots 1-4 = pack numbers 1-4; 5 is the Extra Pack,
; only ever given as a reward). The selected slot is the byte at 0x0201DDFC + 5 and is also the pack number the
; opening screen uses. The old sets are the pack numbers 6-10, a second "page" of the same screen: UP / DOWN switches
; between slot 1 and slot 6, LEFT / RIGHT stay inside the page. A number >= 6 means "old set" everywhere, so no
; separate flag is needed.
;   contents   the game's set packs are "first card id + 120 or 60 cards", rarity from the card data:
;              pack p (1-4): 361 + (p-1)*60, + 60 more for p > 1; pack 1 has 120 cards, the others 60.
;              The old sets have the same shape: DM-01 = ids 1-120, DM-02..05 = 121-360 in steps of 60.
;   tables     the per-pack tables (positions, name strips, pictures) had 5 entries; they are replaced by longer
;              ones in PK_AREA (literals repointed; every literal below is used by one instruction only).
;   pictures   oldpacks_gfx.py (build step) fills the name strips and, later, the pack pictures.
; See NOTES.md "Old-set boosters".
PK          equ 0x0201DDFC
PK_FAKE     equ 0x0202F008          ; 8 bytes; +5 = 1 for a 120-card pack, 2 for a 60-card pack (see pk_base)
PK_SAVE     equ 0x020132D8
PK_AREA     equ 0x08B20000          ; code, tables, later graphics (free; after the ultimate decks' area)
PK_POS      equ PK_AREA + 0x800     ; 11 x (u16 x, u16 y) by slot
PK_ART      equ PK_AREA + 0x840     ; 10 x (picture, palette) by pack number - 1 (opening screen)
PK_THIRD    equ PK_AREA + 0x890     ; 10 x picture map
PK_FRAMES   equ PK_AREA + 0x8C0     ; 10 bytes: animation frame of the opening screen
PK_NAMES_S  equ PK_AREA + 0x900     ; 11 x 0x40: name strips of the select screen, by slot (filled by oldpacks_gfx.py)
PK_NAMES_O  equ PK_AREA + 0xC00     ; 10 x 0x40: name strips of the opening screen, by pack number - 1 (same)
PK_STRIPPAL equ PK_AREA + 0x1E00    ; 5 x 16 colours: the torn-off strip of the old packs (oldpacks_gfx.py)
PK_GREYART  equ PK_AREA + 0x1EA0    ; u32: LZ tiles of the grey DM2 pack icons (oldpacks_art.py), 0 = plain icons
PK_GREYVRAM equ 0x06005000          ; where they go: BG tiles 640+ (base 0), unused on the select screen (NOTES)
PK_STRIPHIDE equ PK_AREA + 0x1EC0   ; u16 flag, then (tile, tiles) of the strip's sprites, 0xFFFF (oldpacks_gfx.py)
PK_ROW1     equ PK_AREA + 0x1000    ; 28 x 9 map entries: the game's strip of grey icons (filled by oldpacks_gfx.py)
PK_ROW2     equ PK_AREA + 0x1200    ; the same for the old packs' page (filled by imgtext.py)
PK_TEXT     equ 0x0F00              ; text ids 0x0F00-0x0F04: the five descriptions (master table slot 0x0F, empty)

.macro pk_op, at, old
.if readu16(IN, at - 0x08000000) != old
.error "oldpacks: the input ROM has another instruction here"
.endif
.org at
.endmacro
.macro pk_jump, at, old, target     ; 8 bytes at a 4-aligned address: ldr r0 / bx r0 / .word
    pk_op at, old
    ldr  r0, [@@ptr]
    bx   r0
@@ptr:
    .word target + 1
.endmacro
.macro pk_lit, at, old, new         ; a literal pool word
.if readu32(IN, at - 0x08000000) != old
.error "oldpacks: the input ROM has another literal here"
.endif
.org at
    .word new
.endmacro
.macro pk_call, fn
    push {r4}
    ldr  r4, =fn + 1
    mov  r12, r4
    pop  {r4}
    bl   pk_bx12
.endmacro

; --- opening screen: first card id (0x0804A7FC-0x0804A811) and the two "120 or 60 cards" tests
    pk_jump 0x0804A7FC, 0x795A, pk_base
    pk_lit  0x0804A898, 0x0201DDFC, PK_FAKE         ; 0x0804A86E reads "pack number" for the second test from here

; --- select screen: description text (three places that add the slot to text id 0x396B)
    pk_op   0x0804B346, 0x1C10
    bx   r2
    pk_lit  0x0804B37C, 0x0000396B, pk_desc_a + 1
    pk_op   0x0804B9A2, 0x1C18
    bx   r3
    pk_lit  0x0804B9AC, 0x0000396B, pk_desc_b + 1
    pk_op   0x0804B9BA, 0x1C10
    bx   r2
    pk_lit  0x0804B9D4, 0x0000396B, pk_desc_b + 1

; --- select screen: the coloured pack sprite (frame = slot + 0x3D) in two places
    pk_jump 0x0804B410, 0x4910, pk_frame_a
    pk_jump 0x0804BB7C, 0x7950, pk_frame_b
    pk_jump 0x0804B158, 0x1C28, pk_strip     ; opening screen: the strip torn off the pack (0x0804B158-0x0804B161)

; --- select screen: "cards collected" counter (set size, first id)
    pk_jump 0x0804B5B8, 0x7968, pk_total
    pk_jump 0x0804B5E0, 0x223C, pk_range

; --- select screen: cursor
    pk_jump 0x0804B8C4, 0x8821, pk_keys
    pk_jump 0x0804B8E0, 0x4A06, pk_left
    pk_jump 0x0804B910, 0x7959, pk_right

; --- longer tables
    pk_lit  0x0804B380, 0x0860A5EA, PK_NAMES_S
    pk_lit  0x0804B678, 0x0860A5EA, PK_NAMES_S
    pk_lit  0x0804BC14, 0x0860A5EA, PK_NAMES_S
    pk_lit  0x0804B45C, 0x086B22E6, PK_POS
    pk_lit  0x0804BC38, 0x086B22E6, PK_POS
    pk_lit  0x0804B2E8, 0x086B2250, PK_ART
    pk_lit  0x0804B2EC, 0x086B2278, PK_THIRD
    pk_lit  0x0804B2E0, 0x0860CBF8, PK_NAMES_O
    pk_lit  0x0804A5BC, 0x086B2324, PK_FRAMES
    pk_lit  0x0804B304, 0x086B2324, PK_FRAMES

; --- text bank 0x0F = the five descriptions
    pk_lit  0x0820294C + 4 * 0x0F, 0x00000000, pk_texts

.org PK_AREA
.area 0x800
pk_bx12:
    bx   r12

pk_calc:                            ; r0 = pack number (1-4, 6-10) -> r0 = first card id, r1 = cards; uses r2
    cmp  r0, #6
    bcs  @@old
    sub  r0, #1
    ldr  r1, =0x169
    b    @@go
@@old:
    sub  r0, #6
    mov  r1, #1
@@go:
    mov  r2, #60
    mul  r2, r0
    add  r1, r1, r2
    cmp  r0, #0
    beq  @@big
    add  r1, #60
    add  r0, r1, #0
    mov  r1, #60
    bx   lr
@@big:
    add  r0, r1, #0
    mov  r1, #120
    bx   lr
.pool

pk_base:                            ; replaces 0x0804A7FC-0x0804A811; r3 = PK. The two size tests that follow read
    ldrb r0, [r3, #5]               ; "pack number == 1" from r3 + 5 and (through the literal at 0x0804A898) from
    bl   pk_calc                    ; PK_FAKE + 5, so r3 is pointed at PK_FAKE, whose byte says 1 for 120 cards
    ldr  r3, =PK_FAKE
    mov  r2, #2
    cmp  r1, #120
    bne  @@set
    mov  r2, #1
@@set:
    strb r2, [r3, #5]
    ldr  r5, =0x169
    ldr  r6, =0x1A5
    ldr  r1, =0x0804A812 + 1
    bx   r1
.pool

pk_desc_id:                         ; r0 = text id of the selected slot's description; uses r1
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    cmp  r0, #6
    bcs  @@old
    ldr  r1, =0x396B
    add  r0, r0, r1
    bx   lr
@@old:
    sub  r0, #6
    ldr  r1, =PK_TEXT
    add  r0, r0, r1
    bx   lr
pk_desc_a:
    bl   pk_desc_id
    add  r1, r0, #0
    ldr  r2, =0x0804B34E + 1
    bx   r2
pk_desc_b:
    bl   pk_desc_id
    ldr  r1, =0x0804B9C0 + 1
    bx   r1
.pool

pk_frame:                           ; r0 = sprite frame of the selected slot: 0x3D + slot for the game's five,
    ldr  r0, =PK                    ; 0x5F-0x63 for the old packs (frames added to sprite set 4 by oldpacks_gfx.py)
    ldrb r0, [r0, #5]
    cmp  r0, #6
    bcc  @@own
    add  r0, #0x5F - 6 - 0x3D
@@own:
    add  r0, #0x3D
    bx   lr
pk_strip:                           ; replaces add r0,r5,#0 / mov r1,#4 / mov r2,#0x10 / bl 0x0803E538: the strip is
    mov  r0, r5                     ; frame 0x10 of sprite set 4 (r3 = its animation). The old packs show the second
    mov  r1, #4                     ; pack's strip (PK_FRAMES), the only user of palette 1 of that frame, and get
    mov  r2, #0x10                  ; their own 16 colours written over the loaded palette (see oldpacks_gfx.py)
    pk_call 0x0803E538              ; r0 = the sprite (0: none free)
    cmp  r0, #0
    beq  @@done
    ldr  r2, =PK
    ldrb r2, [r2, #5]
    cmp  r2, #6
    bcc  @@done
    sub  r2, #6
    lsl  r2, r2, #5
    ldr  r1, =PK_STRIPPAL
    add  r1, r1, r2
    ldr  r2, [r0]
    ldrb r2, [r2, #0x16]            ; first sprite palette of the frame
    add  r2, #1
    lsl  r2, r2, #5
    ldr  r3, =0x05000200
    add  r2, r2, r3
    mov  r3, #16
@@copy:
    ldrh r4, [r1]                   ; r4 is set again at 0x0804B162
    strh r4, [r2]
    add  r1, #2
    add  r2, #2
    sub  r3, #1
    bne  @@copy
    ldr  r1, =PK_STRIPHIDE          ; pack pictures from Duel Masters 2 (oldpacks_art.py sets the flag): the strip
    ldrh r2, [r1]                   ; does not fit them, so its tiles are cleared in video memory
    cmp  r2, #0
    beq  @@done
    add  r1, #2
    ldr  r3, [r0]
    ldrh r3, [r3, #8]               ; first tile of the frame
    mov  r0, #0
@@run:
    ldrh r2, [r1]
    ldr  r4, =0xFFFF
    cmp  r2, r4
    beq  @@done
    add  r2, r2, r3
    lsl  r2, r2, #5
    ldr  r4, =0x06010000
    add  r2, r2, r4
    ldrh r4, [r1, #2]
    lsl  r4, r4, #3                 ; 8 words a tile
    add  r1, #4
@@zero:
    str  r0, [r2]
    add  r2, #4
    sub  r4, #1
    bne  @@zero
    b    @@run
@@done:
    ldr  r1, =0x0804B162 + 1
    bx   r1
.pool
pk_frame_a:                         ; replaces 0x0804B410-0x0804B417
    bl   pk_frame
    ldr  r1, =0x0804A2D5
    ldr  r4, =PK
    ldr  r2, =0x0804B418 + 1
    bx   r2
pk_frame_b:                         ; replaces 0x0804BB7C-0x0804BB83 (screen setup, after the maps are drawn)
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    cmp  r0, #6
    bcc  @@frame
    bl   pk_row                     ; entered on the old packs' page: its strip
@@frame:
    bl   pk_frame
    str  r0, [sp]
    str  r5, [sp, #4]
    ldr  r3, =0x0804BB84 + 1
    bx   r3
.pool

pk_total:                           ; replaces 0x0804B5B8-0x0804B5C1: r1 = cards in the set
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    bl   pk_calc
    ldr  r0, =0x0804B5C2 + 1
    bx   r0
pk_range:                           ; replaces 0x0804B5E0-0x0804B5F7: r2 = cards in the set, r3 = first card id
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    bl   pk_calc
    add  r3, r0, #0
    add  r2, r1, #0
    ldr  r0, =0x0804B5F8 + 1
    bx   r0
.pool

pk_keys:                            ; replaces 0x0804B8C4-0x0804B8CF; r4 = 0x03003874 (keys)
    ldrh r1, [r4]
    mov  r0, #0x30
    tst  r1, r0
    beq  @@updown
    ldr  r0, =0x0804B8D0 + 1        ; LEFT / RIGHT: the game's code
    bx   r0
@@updown:
    mov  r0, #0xC0
    tst  r1, r0
    bne  @@page
    ldr  r0, =0x0804BA1E + 1        ; nothing pressed
    bx   r0
@@page:
    mov  r0, #0x22
    pk_call 0x080886BC              ; cursor sound
    ldr  r2, =PK
    ldrb r1, [r2, #5]
    mov  r0, #6                     ; from the game's packs to DM-01 ...
    cmp  r1, #6
    bcc  @@store
    mov  r0, #1                     ; ... and back to the first set pack
@@store:
    strb r0, [r2, #5]
    bl   pk_row                     ; the other page's strip of grey icons
    ldr  r0, =0x0804B938 + 1        ; redraw as after a cursor move
    bx   r0

pk_row:                             ; draws the strip of grey icons of the selected slot's page (layer 2, x 1-28, y 3-11)
    push {lr}
    sub  sp, #16
    mov  r0, #97                    ; destination 3 * 32 + 1
    str  r0, [sp]
    mov  r0, #0
    str  r0, [sp, #4]
    str  r0, [sp, #8]
    mov  r0, #2
    str  r0, [sp, #12]
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    cmp  r0, #6
    bcs  @@old
    ldr  r0, =PK_ROW1
    mov  r1, #0
    mov  r2, #28
    mov  r3, #9
    pk_call 0x0803DC78
    ldr  r0, =PK_SAVE + 0x1F3F      ; then blank the packs that are not unlocked yet, as the screen setup does
    ldrb r0, [r0]
    lsl  r1, r0, #2
    add  r1, r1, r0                 ; 5 * progress
    mov  r3, #0xF
    sub  r3, r3, r1
    add  r1, #0xE
    mov  r0, #9
    str  r0, [sp]
    mov  r0, #2
    mov  r2, #3
    pk_call 0x0803D44C
    b    @@done
@@old:
    ldr  r0, =PK_GREYART            ; pictures from Duel Masters 2: their grey icons' tiles into video memory first
    ldr  r0, [r0]                   ; (PK_ROW2 then points at them)
    cmp  r0, #0
    beq  @@plain
    ldr  r1, =PK_GREYVRAM
    pk_call 0x08089AF0              ; LZ77UnCompVram
@@plain:
    ldr  r0, =PK_ROW2
    mov  r1, #0
    mov  r2, #28
    mov  r3, #9
    pk_call 0x0803DC78
@@done:
    add  sp, #16
    pop  {r0}
    bx   r0
.pool
pk_left:                            ; replaces 0x0804B8E0-0x0804B90B
    ldr  r2, =PK
    ldrb r1, [r2, #5]
    cmp  r1, #6
    bcs  @@old
    cmp  r1, #0
    bne  @@dec
    ldr  r0, =PK_SAVE + 0x1F3F      ; from the deck case to the last unlocked pack
    ldrb r0, [r0]
    add  r0, #1
    b    @@store
@@old:
    bne  @@dec
    mov  r0, #10
    b    @@store
@@dec:
    sub  r0, r1, #1
@@store:
    strb r0, [r2, #5]
    ldr  r0, =0x0804B938 + 1
    bx   r0
pk_right:                           ; replaces 0x0804B910-0x0804B937
    ldr  r2, =PK
    ldrb r1, [r2, #5]
    cmp  r1, #6
    bcs  @@old
    ldr  r0, =PK_SAVE + 0x1F3F
    ldrb r0, [r0]
    add  r0, #1
    cmp  r1, r0
    bcc  @@inc
    mov  r0, #0
    b    @@store
@@old:
    cmp  r1, #10
    bne  @@inc
    mov  r0, #6
    b    @@store
@@inc:
    add  r0, r1, #1
@@store:
    strb r0, [r2, #5]
    ldr  r0, =0x0804B938 + 1
    bx   r0
.pool

.align 4
pk_texts:
    .word pk_t1, pk_t2, pk_t3, pk_t4, pk_t5
pk_t1: .ascii "Set 1 booster pack: Base Set." :: .byte 0xFA :: .ascii "The first 120 cards." :: .byte 0xFC
pk_t2: .ascii "Set 2 booster pack:" :: .byte 0xFA :: .ascii "Evo-Crushinators of Doom." :: .byte 0xFC
pk_t3: .ascii "Set 3 booster pack:" :: .byte 0xFA :: .ascii "Rampage of the Super Warriors." :: .byte 0xFC
pk_t4: .ascii "Set 4 booster pack:" :: .byte 0xFA :: .ascii "Shadowclash of Blinding Night." :: .byte 0xFC
pk_t5: .ascii "Set 5 booster pack:" :: .byte 0xFA :: .ascii "Survivors of the Megapocalypse." :: .byte 0xFC
.align 4
.endarea

.org PK_POS
.area 0x40
    .halfword 0x2500, 0x3F00
    .halfword 0x5700, 0x3F00
    .halfword 0x7F00, 0x3F00
    .halfword 0xA700, 0x3F00
    .halfword 0xCF00, 0x3F00
    .halfword 0x2500, 0x3F00
    .halfword 0x2F00, 0x3F00        ; slot 6: the first place, centred like the other packs
    .halfword 0x5700, 0x3F00
    .halfword 0x7F00, 0x3F00
    .halfword 0xA700, 0x3F00
    .halfword 0xCF00, 0x3F00
.endarea
.org PK_ART
.area 0x50
    .word 0x0860CF58, 0x0860CED8
    .word 0x0860DF84, 0x0860DF04
    .word 0x0860F0E4, 0x0860F064
    .word 0x08610270, 0x086101F0
    .word 0x08611300, 0x08611280
    .word 0x0860CF58, 0x0860CED8
    .word 0x0860DF84, 0x0860DF04
    .word 0x0860F0E4, 0x0860F064
    .word 0x08610270, 0x086101F0
    .word 0x08610270, 0x086101F0
.endarea
.org PK_THIRD
.area 0x28
    .word 0x0860DE74
    .word 0x0860EFD4
    .word 0x08610160
    .word 0x086111F0
    .word 0x0861228C
    .word 0x0860DE74
    .word 0x0860EFD4
    .word 0x08610160
    .word 0x086111F0
    .word 0x086111F0
.endarea
.org PK_FRAMES
.area 0x10
    .byte 3, 6, 8, 10, 12, 6, 6, 6, 6, 6
.endarea
.org PK_NAMES_S
.area 0x2C0
    .fill 0x2C0, 0                  ; filled by oldpacks_gfx.py
.endarea
.org PK_NAMES_O
.area 0x280
    .fill 0x280, 0                  ; filled by oldpacks_gfx.py
.endarea
.org PK_ROW1
.area 0x400
    .fill 0x400, 0                  ; PK_ROW1 and PK_ROW2
.endarea
.org PK_AREA + 0x1400
.area 0xC00
    .fill 0xC00, 0                  ; longer tables of sprite set 4 (frames, layouts), filled by oldpacks_gfx.py
.endarea
