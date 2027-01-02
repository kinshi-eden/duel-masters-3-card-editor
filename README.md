# Duel Masters 3 (GBA) – new cards and card editor

Tools that add newer Duel Masters cards to the English fan translation of **Duel Masters 3** (Game Boy Advance), and
a desktop editor for changing those cards or making your own.

- `newcards/card_editor.pyw` – the card editor (Windows, Tk): name, civilization, cost, power, race, abilities, rules
  text, picture, and what the card does, chosen from the game's own card effects or from adjustable effects
  ("draw 2 cards when it enters", "destroy all creatures with power 3000 or less", ...). Its Build button makes the ROM.
- `newcards/build_new.py` – adds the cards of `newcards/cards_spec.json` (236 cards of the sets DM-09 to DM-12) to
  the English ROM; `newcards/newcards.asm` is the game code for them.
- `newcards/make_share.py` – makes the patcher page `Duel Masters 3 English Patcher.html` that is published in
  [duel-masters-3-english](https://github.com/kinshi-eden/duel-masters-3-english) under `release/`: the English patch
  with the old and new cards as an optional step. `node tools/test_patcher_page.js` tests it.
  It needs an English ROM that was built with your Duel Masters 2 ROM and your Rev 0 ROM of Duel Masters 3 (CRC32
  `D65E3E03`, any file name) in the repository root. No picture of Duel Masters 2 goes into the page.
- `newcards/ultimate_decks_nc.txt` – the sixth decks of the 20 Free Duel rivals, which use the new cards; `newcards/ult_nc.py`
  puts them into the ROM.
- `newcards/net_pics.json` – addresses of fan-made card pictures, and of booster pack covers, that the page loads from
  [DM API](https://github.com/SeanBrown156/dm-api) when the player asks for them (no picture is in this repository).
- `newcards/packs_nc.py`, `newcards/packs_nc.asm` – the booster packs DM-10 to DM-12 in the card shop.
- `tools/make_lang_data.py`, `tools/lang/` – several languages in one page.

Just want to play with the new cards? Use that patcher page; you don't need this repository.

This repository is self-contained: `tools/`, `script_en/` and `translation/` are a copy of the translation's build
pipeline from duel-masters-3-english. It contains **no ROM and no card artwork**, and the game's Japanese script is
not included (only the Japanese card names, as keys for the English ones). Everything else game-specific is read from
your own ROMs, and the cards get placeholder pictures unless you add your own.

## Setting up

You need:

- **Windows**, **Python 3.10+** with **Pillow** and **NumPy** (`pip install pillow numpy`)
- **armips v0.11** – download it from https://github.com/Kingcom/armips and put `armips.exe` into `tools/armips/`
- your own Japanese Duel Masters 3 ROM in the repository root as **`Duel Masters 3.gba`**
  (Rev 1: 8,388,608 bytes, CRC32 `D2B9CFB6`)
- optional: your own **`Duel Masters 2 - Kirifuda Shoubu Ver. (Japan).gba`** (CRC32 `4D6A5E1D`) in the repository
  root, for the original pictures of the old cards (sets 1-5)

First build the English ROM, from the `tools` folder:

```
python extract.py "../Duel Masters 3.gba" ../script_jp
python build.py ../script_en DM3_EN
```

Then start the editor: double-click `newcards/card_editor.pyw`, or

```
python newcards/card_editor.pyw
```

**Build ROM** in the editor (or `python newcards/build_new.py`) writes `build/private/DM3_NEW.gba`, a 32 MB ROM with
the new cards. In the game, the password `NEWCARDS` gives four of every new card (repeatable); `OLDCARDS` gives four of
every old and new card, once.

Close the emulator before you build again: some (for example mGBA 0.10) lock the ROM file, and the build then stops
with a message and leaves the old ROM as it was.

### With or without the Duel Masters 2 ROM

Duel Masters 3 has the data of the 360 old cards, but pictures for only 60 of them; the rest are in Duel Masters 2.

- **With** the Duel Masters 2 ROM in the repository root, the build uses its pictures for the old cards.
- **Without** it, the editor and the build work on the ROM without those pictures: each old card that has no
  picture gets a filler face (a frame of its civilization, its name, cost and power, and a "?" picture).
  If you add the ROM later, build the English ROM again (see "Setting up") before you build the new cards.

### Card pictures

No artwork is included. A card whose picture file is missing gets a placeholder in its civilization's colour. To use
your own pictures, put them into `newcards/wiki_art/` under the file name in the card's `art` field in
`cards_spec.json` (for example `Battery Cluster.img`; the file may be a JPG, PNG or WebP whatever its extension), or
pick a picture for a card in the editor. A whole card scan (735 x 1037) is cut to its picture window; any other
picture is cropped to the window's shape.

## What the editor saves

- `newcards/cards_spec.json` – the new cards (ids 697 and up, at most 1019; see "Limits")
- `newcards/old_edits.json` – changes to the game's own cards (name, numbers, text, picture; not what the card does)
- `newcards/custom_art/` – pictures you picked
- `newcards/work/` – the version of both card files before the last save that changed something

## Limits

- The 236 cards have the ids 697 to 932, so there is room for 87 cards of your own (up to id 1019).
- The in-game card file has one page of 18 rows per civilization, with 7 creatures and 2 spells in a row. Next to the
  236 cards there is room for 42 Light, 56 Water, 56 Darkness, 35 Fire and 35 Nature creatures and for 12 / 16 / 16 /
  10 / 10 spells of your own. A multicolored card counts for its first civilization. The build stops with a message
  when a page is full, or when a civilization has no new card at all.
- The card list draws names in pairs of letters, and its font has room for only a few more pairs. Many list names with
  digits, punctuation marks or unusual pairs of letters can stop the build. The message names the card; give it
  another list name.
- Tested on one Windows machine only. The placeholder pictures need the Arial Bold font (`arialbd.ttf`).
- Adjustable effects marked "not tried in a duel yet" in the editor are built from tested parts but were not
  played. A Silent Skill you give to a card of your own works for the player only; the computer uses only the
  Silent Skills of the cards listed in `newcards/share_readme.txt`.
- New effects that use random choices do nothing in a link duel, and six cards have no special ability there
  (see `newcards/share_readme.txt`).
- A ROM built without the Duel Masters 2 ROM cannot be given the original old-card pictures afterwards; rebuild
  with the ROM in place.
- A save of the English ROM works in the ROM with the new cards, but not the other way round: in the English ROM a deck
  with a new card breaks the deck screens, and saving there removes all new cards.

## Differences from the printed cards

The rules text shows the printed ability, and nearly all of the 236 cards now follow it when you play them. What
still differs:
the number or civilization a spell asks for is set by picking a card that shows it or by yes / no questions, some
choices are asked a moment later than on the card, and the computer's own choices are made by simple rules. The
full list is in `newcards/share_readme.txt` under "Differences from the printed cards".

## Notes

- Card names and rules text follow the official English Duel Masters cards. Not every card does all of its text (see
  "Differences from the printed cards").
- The list of picture addresses (`newcards/net_pics.json`) and the second races of the new cards come from DM API: card data from
  DM API by Duel Surfer (api.duelsurfer.com), based on the Duel Masters, Kaijudo and Duel Masters Play's wikis,
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). That list is under the same licence. The pictures
  themselves are not in this repository; they belong to their makers and the rights holders.
- This is a non-commercial fan project and is not affiliated with Takara Tomy, Shogakukan or Wizards of the Coast.
  Please don't share ROMs or patched ROMs.

## Licence

The tools and the translation text in this repository are under the MIT licence (see `LICENSE`). That does not cover
the games themselves or anything derived from them.
