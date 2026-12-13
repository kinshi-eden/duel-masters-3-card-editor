# Variable-width font (VWF) design notes

Tools: armips v0.11.0 in tools/armips (official GitHub release, SHA-256
ead4c8282867255c9e47cd8855383422d82e31908721405a5b7191b95125262b of the .7z).

## How the game draws 12x16 text today (mode 0x0C)

Text state struct in RAM at 0x02010010 (offsets):
- 0x26 (byte) font mode: 0x08 = 8x8 font, 0x0C = 12x16 font
- 0x2C  pointer to the next script byte
- 0x34  current glyph code
- 0x38  map index of the current line start (newline handler 0x4610: += 0x40 i.e. two map rows, or 0x60)
- 0x4C  current map index (tilemap entry, 32 entries per row; bottom half of a glyph = +32)
- 0x50  characters drawn in this line (bit 0 = even/odd); newline resets to 0
- 0x54  tile counter (VRAM tile index), advanced by 0x4C90(n) which wraps inside [cfg+0x0C, cfg+0x0E]
- 0x88  VRAM base for text tiles, 0x8C tilemap base, 0x90 pointer to the box config
  (cfg+0x10 palette << 12, cfg+0x12/0x13 colors for the 8x8 font, cfg+0x34 selects the second 12x16 font)

Per-character drawing, typewriter renderer at 0x4E48-0x4EC2:
- even char: 0x4C90(6) allocates 6 tiles (t..t+5) for the pair, glyph drawn by 0x3FC0 -> 0x3DBC into the
  buffer 0x020105F8, copied with CpuSet (0x89AEC) / merged with 0x3F44; map entries t, t+1 (top) and
  t+2, t+3 (bottom); 0x4C += 2
- odd char: right half of column 2 (tiles t+1, t+3) + column 3 (t+4 top, t+5 bottom); 0x4C += 1
- so 2 characters = 3 tile columns = 24 px; a line holds 19 glyphs (measured in game)

Second renderer (whole strings at once, probably menus): around 0x5460-0x56D6, same state fields.

12x16 font glyphs: 96 bytes, 6 bytes per row (4 bytes = 8 px in the first tile column, 2 bytes = 4 px),
4bpp, colors used: 13 (background), 2, 8, 15 (ink). Second font at 0x18EAFC uses 0 as background.

## Plan

1. New code (armips, placed in free space 0x7B6000+, before the inserted text; inserted text moves up):
   - keep a pixel cursor per line (candidate: upper 16 bits of state+0x50, so the existing
     "newline sets 0x50 = 0" also resets x; must check every reader of 0x50 - list in this file below)
   - for each glyph: width from a width table; columns touched = x>>3 .. (x+w-1)>>3;
     a column is allocated (2 tiles via 0x4C90(2), filled with the background color, map entries
     [0x38]+col and +32) the first time it is touched; the last column's tiles are the most recent
     allocation, so partially filled columns can be completed
   - copy glyph pixels (non-background only) into the 1-3 affected columns at bit offset x&7
   - x += width
2. Hook both renderers' mode 0x0C branches (0x4E48 and the menu renderer) with a BL to the new routine.
3. English font: new 4bpp glyphs (A-Z, a-z, digits, punctuation) using colors 15/8/2 with background 13,
   plus a width table; placed in free space. Japanese glyph codes stay unchanged so untranslated text still works.
4. insert.py: measure lines in pixels (box width ~228 px = 19 x 12) instead of characters.

## Readers/writers of the line-state fields (0x3000-0x5800)
0x50: 3FB2 44B0 4508 456E 463C 4660 48DA 4E36 4E3A 4E4C 4EBC 4EC0 4EFC 4F00 4FBA 5120 52BE 5490 5494 54A2
      552E 5532 561C 5620 5634 569A 569E 56D2 56D6
0x54: 4020 4060 40AA 410C 4498 44F4 455A 4CA4 4CA8 4CB2 4E0C 4E60 4E8E 4ECC 546A 54B2 54D8 5502 55F2 5644 566E 56A2
0x4C: 400A 40E8 412A 41C2 4492 44EE 4554 4638 465C 4E30 4E34 4E84 4EB4 4EB8 4EF0 4EF4 4FB6 511C 52BA 548A 548E
      54D2 54FA 54FE 5522 5526 5616 561A 5668 5694 5698 56C6 56CA 57AA
0x38: 3328 4494 44F0 4556 4614 4634 4636 4648 465A 4FB8 5122 52C0 57AC

## Status (implemented)
- tools/vwf.asm: vwf_char at 0x087B6000 (+ en_widths, en_font); hooks in three renderers:
  typewriter 0x4E4C->0x4F02, inline numbers 0x54A2->0x5534, player name (<CMD 0A>) 0x5634->0x56D8.
- state+0x50 now holds the pixel x of the line. Columns (2 tiles each) are allocated with 0x4C90(2) and
  filled with the background rows of glyph 0; only colors 8 and 15 are drawn.
- English text is ASCII; codes 0x20-0x7E use the English font (tools/build_font.py), others the Japanese
  12x16 font at 12 px. Side effect: untranslated hiragana in 0x61-0x7E shows as lowercase garbage.
- Line limit 228 px (insert.py checks). Choice menus: <CMD 17 x1 y1 x2 y2> cursor positions are fixed,
  so option words must sit where the Japanese ones were (use full-width spaces 　 = 12 px, spaces = 4 px).
- Build: python tools/build.py SCRIPTDIR NAME -> build/NAME.gba + .bps
- PSP test 1: dialogue VWF works (mixed case, ~30 chars/line). Player name was garbled -> name and number
  renderers hooked in test 2 (not yet verified).

## Self-testing in an emulator (no PSP needed)
- tools/mgba-dev: mGBA development build (0.11, official build server), needed for --script.
- tools/emu_run.py ROM PLAN: generates a Lua script, runs mGBA muted (-C mute=1), follows the plan
  (wait / press / mash / shot / save / load / quit), writes screenshots + states to emu/.
  The dev build's key and register APIs fail ("invoking failed"), so keys are injected by a breakpoint at
  0x080039E8 that overwrites the game's key RAM (0x03003878/0x03003870 held, 0x03004A14 new presses).
- tools/montage.py OUT COLS IMG...: contact sheet of screenshots.
- emu/title.ss (title screen), emu/nameentry.ss (name entry after New Game). States are safe to reuse with
  new builds because they are taken before any script text is running.
- Route: title -> START -> A (はじめから) -> name entry -> START, A -> "Is this OK?" -> A -> chapter card -> intro.
- Test 2 (emulator): player name now correct ("S-sorry, ショウ!"), mixed-case dialogue fine,
  "Is this OK? Yes No" fine (all 7 copies translated in script_en_test).

## Cursor fix (choice menus)
- VWF now allocates tiles exactly like the original: groups of 3 columns (24 px) from 0x4C90(6),
  top row t, t+1, t+4 / bottom row t+2, t+3, t+5 (game code depends on this layout).
- Choice cursors (<CMD 05/17/18/25-29 x y ...>) are drawn at column x (8 px units from the line start) as a
  12x16 glyph that rewrites that column and the whole next one (16 px). Option words must start at x*8+16;
  merge.py now places every {@...} on a choice line automatically from the command's x values.
- Verified in mGBA: "▶ Yes" / "▶No" draw cleanly, nothing cut.

## All three text modes (session: VWF everywhere)
- vwf_char handles mode 0x08 (8x8), 0x0C (12x16) and others (16x16), with the original tile layouts:
  8x8: 1 column / 1 tile, counter advanced after drawing (0x4C90(1)); 16x16: 2 columns / 4 tiles TL,TR,BL,BR,
  advanced after drawing (0x4C90(4)); 12x16: 3 columns / 6 tiles, advanced before (0x4C90(6)).
  8x8/16x16 draw in box cfg +0x12 (text color) on +0x13 (background); new tiles are cleared to the background.
- Hooks (9): typewriter 0x4E08/0x4E4C/0x4EC8 -> 0x4F02, numbers 0x546A/0x54A2/0x5502 -> 0x5534,
  name 0x55F2/0x5634/0x56A2 -> 0x56D8.
- Fonts: 8x8 mode uses en_vwf8 (thin 5x7, tools/build_font_vwf8.py, en_widths8.json); 16x16 mode uses the
  12x16 English glyphs (ink only); Japanese glyphs keep 8/12/16 px.
- VWF code+fonts now 0x7B6000-0x7BC000; translated text starts at 0x7BC000.
- Duel hand bar = 8x8 mode, 11-tile budget = 88 px. gen_cardnames.py warns when a short name is wider;
  translation/cards/short_overrides.tsv holds 21 hand-bar abbreviations (detail screen keeps full names).
- Card detail header = 16x16 mode: "Name" / "Title" on two lines.
- Verified in mGBA: hand bar names, detail header, dialogue, choice cursor, home menu, intro.
