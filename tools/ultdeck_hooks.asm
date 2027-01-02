; ultdeck_hooks.asm - a fifth deck ("ultimate deck") per rival in the Free Duel rival select.
; The game has 20 rivals with 4 decks each (deck number = 6 + 4 * rival + slot, rival 0-19); the deck list of a rival
; shows the decks the player has unlocked (count 1-4, save + 0x15CD + (rival + 1) * 0x20). This adds one more entry
; after the unlocked ones. It has no deck number of its own: choosing it starts the duel with the rival's first deck
; number (so the trump table, the duel records and everything else indexed by deck number stay valid) and sets a
; flag; the deck loader then takes the CPU's cards from ult_decks instead of the ROM deck table. Story duels, the
; arena and the Deck Library never set the flag. Data: ultdeck_data.asm (made by gen_ultdecks.py from
; translation/ultimate_decks.txt). See NOTES.md "Ultimate decks".
;
; Screen (task 0x080621A1), save base 0x020132D8:
;   +0x1F7D rival (0-19)   +0x1F7E deck list cursor   +0x1F3E rival + 1   +0x1F3C CPU deck number
;   four name windows 0xA1-0xA4 (rows 0-3); names = text ids 0x3B39 + rival * 4 + row
; With all four decks unlocked there is no fifth row on the screen: the fifth entry is shown in the fourth box (its
; name replaces the fourth deck's while the cursor is on it).
; A sixth deck: the ROM with the new cards has one more entry after the fifth (newcards/ult_nc.py). The code for it is
; in every ROM, but it is there only when ult_hdr points to a second set of decks: ult_nc.py fills in the two words,
; adds 20 more names to the text bank (ids 0x0E14-0x0E27) and lets the cursor go one entry further.
ULT_FLAG    equ 0x0202F000          ; +0 rival + 1 (1-20; 21-40 = his sixth deck), +1 0xA5 (set by A in the list; after the deck load:
                                    ; +1 0x5A, +3 the same number until the play data is taken), +2 "the fourth box
                                    ; shows the name of entry 5 or 6"
                                    ; (0x02020800-0x0202FFFF is not used by the game; the card file has 0x02028000)
ULT_SAVE    equ 0x020132D8
ULT_TEXT    equ 0x0E00              ; text ids 0x0E00 + rival: bank slot 0x0E of the master table (empty in the game)
ULT_AREA    equ 0x08B18000          ; code and data (free; after the card file tables at 0x08B16000)

.macro ult_op, at, old              ; check one instruction of the input ROM, the new code follows
.if readu16(IN, at - 0x08000000) != old
.error "ultdeck: the input ROM has another instruction here"
.endif
.org at
.endmacro
.macro ult_jump, at, old, reg, target   ; 8 bytes at a 4-aligned address: ldr reg / bx reg / .word
    ult_op at, old
    ldr  reg, [@@ptr]
    bx   reg
@@ptr:
    .word target + 1
.endmacro
.macro ult_call, fn                 ; call game code from the far area (r0-r3 are arguments)
    push {r4}
    ldr  r4, =fn + 1
    mov  r12, r4
    pop  {r4}
    bl   ult_bx12
.endmacro

; --- 1. cursor range of the deck list: 0 .. count (was 0 .. count - 1); with a sixth deck ult_nc.py makes it add r0, #1
    ult_op 0x08061EE4, 0x3801       ; sub r0, #1
    sub  r0, #0

; --- 2. highlight / box drawing 0x08061B0C: row = min(cursor, 3); then the name of the fourth box
    ult_jump 0x08061B0C, 0xB5F0, r3, ult_hl

; --- 3. name loop of the rival panel: the row after the unlocked decks gets the ultimate deck's name
    ult_jump 0x08061934, 0x046A, r3, ult_row

; --- 4. A on a deck: deck number and flag
    ult_jump 0x08061E7C, 0x7810, r3, ult_confirm

; --- 5. deck loader 0x08026CBC(side, deck): the CPU's cards from ult_decks when the flag is set
    ult_op 0x08026CC8, 0x0D89       ; lsr r1, r1, #22   (0x08026CC6 ldr r2, [literal] stays; the literal changes)
    bx   r2
.if readu32(IN, 0x00026CF8) != 0x0821D0FC
.error "ultdeck: the deck loader's literal is not the deck table"
.endif
.org 0x08026CF8
    .word ult_load + 1

; --- 6. the computer's play data of the deck (pointer table 0x0826ED78[deck], copied by 0x08076BD0 at duel start)
    ult_op 0x08025636, 0x1C20       ; add r0, r4, #0    (0x08025634 ldr r1, [literal] stays; the literal changes)
    bx   r1
.if readu32(IN, 0x000256CC) != 0x0826ED78
.error "ultdeck: the literal at 0x080256CC is not the play data table"
.endif
.org 0x080256CC
    .word ult_aiptr + 1

; --- 7. text bank 0x0E = the 20 names
.if readu32(IN, 0x0020294C + 4 * 0x0E) != 0
.error "ultdeck: text bank slot 0x0E is in use"
.endif
.org 0x0820294C + 4 * 0x0E
    .word ult_names

; --- 8. Snake Attack (card 216, in Jamira's ultimate deck only): the computer's target rule. The game has none for it (none of
; its own decks holds the card), so the computer could not choose the shield it must give up ("Choose one of your
; shields and put it into your graveyard") and was asked again forever: states 300 / 301 / 320 / 158 / 171, a freeze.
; Now the rule of the other cards with that cost (Searing Wave 224, Gigabuster, Galbazeek, ...): target type 1,
; selector 40, one card. The new-cards build copies this table, so it gets the rule from here.
ULT_TGT     equ 0x087375A0          ; 16 bytes per card id
.if readu32(IN, 0x007375A0 + 16 * 216) != 0 || readu32(IN, 0x007375A4 + 16 * 216) != 0 || readu32(IN, 0x007375A0 + 16 * 224) != 0x00010000 || readu32(IN, 0x007375A4 + 16 * 224) != 0x00010028
.error "ultdeck: the target rules of cards 216 / 224 are not the game's own"
.endif
.org ULT_TGT + 16 * 216
    .halfword 0, 1, 40, 1

.org ULT_AREA
.area 0x8000
ult_hdr:                            ; for ult_nc.py and the test tools
    .ascii "ULT6"
    .word ult_names, ult_decks, ult_ai
    .word 0, 0                      ; +16 the sixth decks, +20 their play data (20 pointers each); 0 = no sixth deck
ult_bx12:
    bx   r12

ult_count:                          ; r0 = number of unlocked decks of the selected rival, r1 = rival (0-19)
    ldr  r2, =ULT_SAVE
    ldr  r1, =0x1F7D
    ldrb r1, [r2, r1]
    add  r0, r1, #1
    lsl  r0, r0, #5
    add  r0, r0, r2
    ldr  r2, =0x15CD
    ldrb r0, [r0, r2]
    bx   lr

ult_entry:                          ; r0 = entry of the deck list (0-5) -> r0 = text id of its name, 0 = no such entry
    push {r4, lr}
    add  r4, r0, #0
    bl   ult_count                  ; r0 count, r1 rival
    cmp  r4, r0
    bcs  @@ours
    lsl  r0, r1, #2                 ; one of the game's decks
    add  r0, r0, r4
    ldr  r1, =0x3B39
    add  r0, r0, r1
    b    @@ret
@@ours:
    sub  r4, r4, r0
    ldr  r0, =ULT_TEXT
    add  r0, r0, r1
    cmp  r4, #0
    beq  @@ret                      ; the fifth deck
    cmp  r4, #1
    bne  @@none
    ldr  r1, =ult_hdr
    ldr  r1, [r1, #16]
    cmp  r1, #0
    beq  @@none
    add  r0, #20                    ; the sixth deck
    b    @@ret
@@none:
    mov  r0, #0
@@ret:
    pop  {r4}
    pop  {r1}
    bx   r1

ult_hl:                             ; replaces the entry of 0x08061B0C (no arguments)
    push {r4, r5, lr}
    ldr  r4, =ULT_SAVE + 0x1F7E
    ldrb r5, [r4]                   ; cursor
    cmp  r5, #3
    bls  @@draw
    mov  r0, #3
    strb r0, [r4]
@@draw:
    bl   @@body
    strb r5, [r4]
    ldr  r4, =ULT_FLAG
    cmp  r5, #3
    bls  @@fourth
    mov  r1, #1                     ; cursor below the fourth box: the name of that entry in the fourth box
    strb r1, [r4, #2]
    add  r0, r5, #0
    b    @@name
@@fourth:
    ldrb r1, [r4, #2]
    cmp  r1, #0
    beq  @@ret
    mov  r1, #0                     ; back on entries 1-4: the fourth entry's own name again
    strb r1, [r4, #2]
    mov  r0, #3
@@name:
    bl   ult_entry
    add  r4, r0, #0
    beq  @@ret
    mov  r0, #0xA4
    mov  r1, #0
    ult_call 0x0803D15C             ; clear the window
    add  r0, r4, #0
    mov  r1, #0xA4
    mov  r2, #0
    mov  r3, #0
    ult_call 0x0803CF5C             ; draw text id r0 in window r1
@@ret:
    pop  {r4, r5}
    pop  {r0}
    bx   r0
@@body:                             ; the replaced instructions, then on with the original
    push {r4, r5, r6, r7, lr}
    mov  r7, r10
    mov  r6, r9
    mov  r5, r8
    ldr  r3, =0x08061B14 + 1
    bx   r3
.pool

ult_row:                            ; replaces 0x08061934-0x0806194B (clear the row of a deck that is not unlocked)
    ; r5 = row (0-3), r4 -> count, r6 -> rival; [sp] is the caller's outgoing argument slot
    add  r0, r5, #0
    bl   ult_entry
    cmp  r0, #0
    beq  @@clear
    mov  r1, #0xA1
    add  r1, r1, r5
    mov  r2, #0
    mov  r3, #0
    ult_call 0x0803CF5C
    b    @@done
@@clear:
    lsl  r2, r5, #1
    add  r2, #0xC
    mov  r0, #1
    str  r0, [sp]
    mov  r0, #0
    mov  r1, #0x13
    mov  r3, #0xA
    ult_call 0x0803D44C
@@done:
    ldr  r3, =0x0806194C + 1
    bx   r3
.pool

ult_confirm:                        ; replaces 0x08061E7C-0x08061E91; r1 = save base, r2 -> rival + 1 (just stored)
    push {r5, r6}
    ldrb r3, [r2]                   ; rival + 1
    ldr  r0, =0x1F7E
    ldrb r4, [r1, r0]               ; cursor
    lsl  r0, r3, #5
    add  r0, r0, r1
    ldr  r5, =0x15CD
    ldrb r0, [r0, r5]               ; unlocked decks
    ldr  r5, =ULT_FLAG
    mov  r6, #0
    cmp  r4, r0
    bcc  @@set                      ; one of the game's decks: no flag
    sub  r4, r4, r0                 ; the fifth (0) or sixth (1) deck: the rival's first deck number, and the flag
    mov  r6, #20
    mul  r6, r4
    add  r6, r6, r3
    mov  r4, #0
    strb r6, [r5]
    mov  r6, #0xA5
    b    @@magic
@@set:
    strb r6, [r5]
@@magic:
    strb r6, [r5, #1]
    sub  r0, r3, #1
    lsl  r0, r0, #2
    add  r0, #6
    add  r0, r0, r4
    ldr  r5, =0x1F3C
    strb r0, [r1, r5]
    pop  {r5, r6}
    ldr  r3, =0x08061E92 + 1
    bx   r3
.pool

ult_load:                           ; inside 0x08026CBC: r0 = side << 24, r1 = deck << 24; result r4 -> deck list
    lsr  r1, r1, #22
    ldr  r2, =0x0821D0FC
    add  r1, r1, r2
    ldr  r4, [r1]
    cmp  r0, #0
    beq  @@ret                      ; the player's side
    ldr  r2, =ULT_FLAG
    ldrb r3, [r2, #1]
    cmp  r3, #0xA5
    bne  @@ret
    ldrb r3, [r2]
    mov  r1, #0                     ; used once
    strb r1, [r2]
    strb r1, [r2, #1]
    sub  r3, #1
    cmp  r3, #39
    bhi  @@ret
    add  r1, r3, #1                 ; for ult_aiptr, later in the same duel setup: +3 rival + 1, +1 0x5A
    strb r1, [r2, #3]
    mov  r1, #0x5A
    strb r1, [r2, #1]
    ldr  r2, =ult_decks
    cmp  r3, #20
    bcc  @@five
    ldr  r2, =ult_hdr               ; his sixth deck
    ldr  r2, [r2, #16]
    sub  r3, #20
@@five:
    lsl  r3, r3, #2
    ldr  r4, [r2, r3]
@@ret:
    ldr  r2, =0x08026CCE + 1
    bx   r2
.pool

ult_aiptr:                          ; inside the duel setup at 0x08025634: r4 = 0x02010860; result r1 -> play data
    add  r0, r4, #0
    add  r0, #0xA2
    ldrb r0, [r0]                   ; CPU deck number
    lsl  r0, r0, #2
    ldr  r1, =0x0826ED78
    ldr  r1, [r1, r0]
    ldr  r2, =ULT_FLAG
    ldrb r3, [r2, #1]
    cmp  r3, #0x5A
    bne  @@ret
    ldrb r3, [r2, #3]
    mov  r0, #0
    strb r0, [r2, #1]
    strb r0, [r2, #3]
    sub  r3, #1
    cmp  r3, #39
    bhi  @@ret
    ldr  r2, =ult_ai
    cmp  r3, #20
    bcc  @@five
    ldr  r2, =ult_hdr
    ldr  r2, [r2, #20]
    sub  r3, #20
@@five:
    lsl  r3, r3, #2
    ldr  r1, [r2, r3]
@@ret:
    mov  r0, #1
    ldr  r2, =0x08025644 + 1
    bx   r2
.pool

.include "ultdeck_data.asm"
.endarea
