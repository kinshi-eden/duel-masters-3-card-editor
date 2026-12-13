; ---------------------------------------------------------------- deck library names and comments
; (included by vwf.asm) At power-on 0x3FD74 builds the 100 library deck records (0x020152A8, 0x138 each):
; name from bank 1EB6D4 (entry deck+57) into 8 two-byte cells at +0xFB, comment (1CF078:deck: battle cries, decks
; 70-75 deck names) into 18 cells at +0x10C. Both copies ran to the terminator, so English text spilled into the next
; fields and records (the 4th byte of the card entries). The 8x8 char map has capitals only, lowercase codes
; are kana tiles. Now: short capital names / comments from the tables below, copies stop after 8 / 18.
.org 0x0803FF16
    add  r3, #1                    ; name loop: count, stop after 8 characters
    cmp  r3, #8
    bhs  0x0803FF22
.org 0x0803FF7C
    add  r3, #1                    ; comment loop: stop after 18 characters
    cmp  r3, #18
    bhs  0x0803FFD8
.org 0x0803FF90
    .word decklib_comments
.org 0x0803FF94
    .word decklib_names - 0x39 * 4
