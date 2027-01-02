; packs_nc.asm - three booster packs for the new cards (DM-10 to DM-12) in the shop's Buy Packs screen (packs_nc.py).
; A third page of the screen, built on tools/oldpacks_hooks.asm: slots / pack numbers 11-13. UP / DOWN go through the
; pages (the game's packs - DM-01 to DM-05 - DM-10 to DM-12), LEFT / RIGHT stay inside one. What goes by pack number
; (names, positions, pictures, frames, descriptions, strip colours) only needed longer tables. Here are the places that
; cannot: the new cards' ids are not sorted by set, so a pack is a set number looked up per card, not an id range.
; The game's fourth pack, Invincible Blood, is DM-09: the two new cards of that set are added to it.
; OLD_* = the routines of oldpacks_hooks.asm that the hooks led to before (read from the ROM by packs_nc.py).
.gba
.thumb
.open IN, OUT, 0x08000000
PK          equ 0x0201DDFC
PK_FAKE     equ 0x0202F008
PK_GREYVRAM equ 0x06005000
FIRST       equ 11                  ; the first new pack number
PACKS       equ 3
BLOOD       equ 4                   ; Invincible Blood: ids 601-660 and the new cards of set 1 (DM-09)

.macro np_hook, at, target          ; the .word of an old pk_jump
.org at
    .word target + 1
.endmacro
.macro np_call, fn
    push {r4}
    ldr  r4, =fn
    mov  r12, r4
    pop  {r4}
    bl   np_bx12
.endmacro
.macro np_old, label, old           ; a pack of the game or of the old sets: on to the routine before
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    cmp  r0, #FIRST
    bcs  label
    ldr  r0, =old
    bx   r0
.endmacro

    np_hook 0x0804A800, np_base
    np_hook 0x0804B5BC, np_total
    np_hook 0x0804B5E4, np_range
    np_hook 0x0804BB80, np_frame_b
.if NC_HIDE == 0                    ; (with only the old cards ticked the page cannot be reached)
    np_hook 0x0804B8C8, np_keys
.endif
    np_hook 0x0804B8E4, np_left
    np_hook 0x0804B914, np_right

; opening screen: the two loops over the cards of the pack (r7 = card id) ask np_next for the next card
.if readu16(IN, 0x4A84E) != 0x7958 || readu16(IN, 0x4A850) != 0x2801 || readu16(IN, 0x4A90E) != 0x6809 || readu16(IN, 0x4A910) != 0x2901
.error "packs_nc: the opening screen has other code here"
.endif
.org 0x0804A84E
    nop
    ldr  r1, [@@ptr]
    bx   r1
@@ptr:
    .word np_loop1 + 1
.org 0x0804A90A
    nop
    ldr  r1, [@@ptr]
    bx   r1
@@ptr:
    .word np_loop2 + 1

.org NP_CODE
.area NP_SIZE
np_bx12:
    bx   r12

np_base:                            ; r3 = PK -> r0 = first card id, r5, r6, r3 as pk_base leaves them
    np_old @@new, OLD_BASE
@@new:
    ldr  r3, =PK_FAKE
    mov  r2, #2
    strb r2, [r3, #5]
    ldr  r5, =0x169
    ldr  r6, =0x1A5
    ldr  r0, =NC_FIRST
    ldr  r1, =0x0804A812 + 1
    bx   r1
.pool

np_next:                            ; r7 = card id -> the first card of the pack from r7 on, r0 = 1 (0: no more)
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    cmp  r0, #FIRST
    bcs  @@new
    mov  r1, r10                    ; the game's packs and the old sets: 120 or 60 cards in a row
    add  r1, #60
    ldr  r2, =PK_FAKE
    ldrb r2, [r2, #5]
    cmp  r2, #1
    bne  @@small
    add  r1, #60
@@small:
    cmp  r7, r1
    bcc  @@yes
.if NC_HIDE == 0
    cmp  r0, #BLOOD
    bne  @@no
    ldr  r1, =NC_FIRST
    cmp  r7, r1
    bcs  @@blood
    add  r7, r1, #0
@@blood:
    mov  r0, #1
    b    @@find
.endif
@@no:
    mov  r0, #0
    bx   lr
@@new:
    sub  r0, #FIRST - 2             ; 2-4 = DM-10 to DM-12, as in NP_SETS (1 byte per new card)
@@find:
    ldr  r1, =NP_SETS - NC_FIRST
    ldr  r2, =NC_LAST
@@loop:
    cmp  r7, r2
    bhi  @@no
    ldrb r3, [r1, r7]
    cmp  r3, r0
    beq  @@yes
    add  r7, #1
    b    @@loop
@@yes:
    mov  r0, #1
    bx   lr
.pool
np_loop1:                           ; the smallest number of copies the player has
    bl   np_next
    cmp  r0, #0
    beq  @@end
    ldr  r0, =0x0804A838 + 1
    bx   r0
@@end:
    ldr  r0, =0x0804A86C + 1
    bx   r0
np_loop2:                           ; the cards sorted by rarity
    bl   np_next
    cmp  r0, #0
    beq  @@end
    ldr  r0, =0x0804A8B0 + 1
    bx   r0
@@end:
    ldr  r0, =0x0804A928 + 1
    bx   r0
.pool

np_total:                           ; "cards collected": r1 = cards in the set
.if NC_HIDE == 0
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    mov  r1, #60 + NP_BLOOD
    cmp  r0, #BLOOD
    beq  @@go
.endif
    np_old @@new, OLD_TOTAL
@@new:
    ldr  r1, =NP_COUNTS - FIRST
    ldrb r1, [r1, r0]
@@go:
    ldr  r0, =0x0804B5C2 + 1
    bx   r0
.pool
np_range:                           ; ... r4 = those the player has seen (0 before), r6 = r7
    add  r6, r7, #0
.if NC_HIDE == 0
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    cmp  r0, #BLOOD
    bne  @@other
    ldr  r1, =601
    ldr  r3, =660
@@own:
    ldr  r2, =NC_SEEN
    ldrb r2, [r2, r1]
    add  r4, r4, r2
    add  r1, #1
    cmp  r1, r3
    bls  @@own
    mov  r0, #1
    b    @@add
@@other:
.endif
    np_old @@new, OLD_RANGE
@@new:
    sub  r0, #FIRST - 2
@@add:
    ldr  r1, =NC_FIRST
@@loop:
    ldr  r2, =NP_SETS - NC_FIRST
    ldrb r2, [r2, r1]
    cmp  r2, r0
    bne  @@skip
    ldr  r2, =NC_SEEN
    ldrb r2, [r2, r1]
    add  r4, r4, r2
@@skip:
    add  r1, #1
    ldr  r2, =NC_LAST
    cmp  r1, r2
    bls  @@loop
    ldr  r0, =0x0804B61A + 1
    bx   r0
.pool

np_keys:                            ; r4 = 0x03003874 (keys)
    ldrh r1, [r4]
    mov  r0, #0x30
    tst  r1, r0
    bne  @@old                      ; LEFT / RIGHT
    mov  r0, #0xC0
    tst  r1, r0
    bne  @@page
@@old:
    ldr  r0, =OLD_KEYS
    bx   r0
@@page:
    mov  r0, #0x22
    np_call 0x080886BC + 1          ; cursor sound
    ldr  r2, =PK
    ldrb r1, [r2, #5]
    mov  r3, #0                     ; r3 = page 0-2
    cmp  r1, #6
    bcc  @@from
    mov  r3, #1
    cmp  r1, #FIRST
    bcc  @@from
    mov  r3, #2
@@from:
    ldrh r0, [r4]
    lsl  r0, r0, #24
    bmi  @@down                     ; bit 7 = DOWN
    add  r3, #3                     ; UP
@@down:
    ldr  r0, =@@slots
    ldrb r0, [r0, r3]
    strb r0, [r2, #5]
    bl   np_row
    ldr  r0, =0x0804B938 + 1        ; redraw as after a cursor move
    bx   r0
.pool
@@slots:
    .byte 6, FIRST, 1               ; DOWN from page 0, 1, 2: the first pack of the next page
    .byte FIRST, 1, 6               ; UP
.align 4

np_row:                             ; the strip of grey icons of the selected slot's page
    push {lr}
    sub  sp, #16
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    cmp  r0, #FIRST
    bcs  @@new
    np_call OLD_ROW
    b    @@done
@@new:
    ldr  r0, =NP_GREY               ; the icons' tiles (LZ) where the old packs' pictures have theirs
    ldr  r0, [r0]
    ldr  r1, =PK_GREYVRAM
    np_call 0x08089AF0 + 1          ; LZ77UnCompVram
    mov  r0, #97                    ; destination 3 * 32 + 1
    str  r0, [sp]
    mov  r0, #0
    str  r0, [sp, #4]
    str  r0, [sp, #8]
    mov  r0, #2
    str  r0, [sp, #12]
    ldr  r0, =NP_ROW3
    mov  r1, #0
    mov  r2, #28
    mov  r3, #9
    np_call 0x0803DC78 + 1
@@done:
    add  sp, #16
    pop  {r0}
    bx   r0
.pool

np_frame_b:                         ; screen setup, after the maps are drawn
    np_old @@new, OLD_FRAME_B
@@new:
    bl   np_row
    ldr  r0, =PK
    ldrb r0, [r0, #5]
    add  r0, #0x5F - 6              ; as pk_frame
    str  r0, [sp]
    str  r5, [sp, #4]
    ldr  r3, =0x0804BB84 + 1
    bx   r3
.pool

np_left:
    np_old @@new, OLD_LEFT
@@new:
    bne  @@dec
    mov  r0, #FIRST + PACKS
@@dec:
    sub  r0, #1
    b    np_store
np_right:
    np_old @@new, OLD_RIGHT
@@new:
    add  r0, #1
    cmp  r0, #FIRST + PACKS
    bne  np_store
    mov  r0, #FIRST
np_store:
    ldr  r2, =PK
    strb r0, [r2, #5]
    ldr  r0, =0x0804B938 + 1
    bx   r0
.pool
.endarea
.close
