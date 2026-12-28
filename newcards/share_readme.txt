Duel Masters 3 - the 236 new cards (fan patch)
==============================================

The new cards are now part of the normal patcher page. There is no separate page for them any more. You find it one
folder up:

  Duel Masters 3 English Patcher.html
  (github.com/kinshi-eden/duel-masters-3-english, folder "release")

It makes the English Duel Masters 3 and, if you tick a box, adds 236 newer cards (sets DM-09 to DM-12) with their
English names and abilities.

How to patch
  1. Open the page in your browser (on GitHub: click the file, then "Download raw file", and open the downloaded file).
     It works offline; nothing is uploaded.
  2. Follow the steps on the page:
     Step 1: your Japanese Duel Masters 3 ROM (either release).
     Step 2 (optional): your Duel Masters 2 ROM (Duel Masters 2 - Kirifuda Shoubu Ver. (Japan), CRC32 4D6A5E1D).
             With it the old cards (sets 1-5) get their original pictures. Without it 300 of them show a "?" like
             the new cards. With the new cards, the old booster packs and the ultimate decks are in the game either
             way.
     Step 3: tick "Add the 236 new cards". If you like, choose your own pictures of them (see below).
     Step 4: click "Create English ROM". The page saves "Duel Masters 3 (English) (New Cards).gba".
  An English ROM that you made with this version of the page can be chosen in step 1 instead of the Japanese one.
  Android: open the page with Chrome or Firefox, not with "HTML Viewer". iPhone / iPad: the Files preview cannot run
  it; use a computer, or an app that runs local web pages (for example Documents by Readdle).

The ROM with the new cards has CRC32 __NC__ (32 MB) when made with the Duel Masters 2 ROM and __NCF__ when made
without it. With your own pictures the CRC differs.
A ROM made without the Duel Masters 2 ROM cannot be given the original old-card pictures later: start again from
your Japanese ROM and choose both ROMs.

The new cards' pictures
  This patch contains no card artwork. Every new card shows a placeholder: its civilization's colour and a "?".
  If you have pictures of these cards yourself, choose them in step 3 (open "Use your own card pictures"), one file
  per card, named after the card's English name (for example "__EXAMPLE__.png"; case, spaces and punctuation do not
  matter, "(DM-09)" and the like at the end are ignored). A whole card scan is cut to its picture window; any other
  picture is cut to the shape of that window (about 6:5). JPG, PNG and WebP work. The page tells you how many cards it
  matched; the list of names is on the page.
  On a phone choose the pictures from Files / Downloads, not from the photo gallery (it can hide the file names).

  You can also put pictures on later: choose the ROM with the new cards (CRC32 __NC__ or __NCF__) in step 1, then the
  pictures in step 3.

Save files
  A save of the regular English ROM works in the ROM with the new cards. Give the save file the same name as the new
  ROM, for example "Duel Masters 3 (English) (New Cards).sav", and keep a copy of the old one.
  Not the other way round: in the regular ROM a deck with a new card breaks the deck screens, and once you save there
  all your new cards are gone (the password NEWCARDS gives four of each again). If you want to go back, take the new
  cards out of your decks first and keep a copy of the save file.
  Use the save file (.sav), not a quick save (save state) of the emulator. A quick save of another ROM can lose all
  your cards. Save inside the game before you change the ROM.
  Trade new cards only with someone who also plays the ROM with the new cards.

Get the new cards in the game
  In the game go to DM Center > Password, press the R button twice until the ABC tab (capital letters) is lit, and enter NEWCARDS:
  you get four of every new card. You can enter it again for more (up to 9 of each card).
  The password OLDCARDS gives four of every old and new card, but only once. If you already used it in an earlier
  version, use NEWCARDS.
  The card file has five more pages for the new cards.

Changes since the version of 25 December 2026
  Saves keep working.
  - Bombazar, Dragon of Destiny now gives its extra turn, and you lose the game at the end of that turn.

Changes since the version of 15 December 2026
  Saves keep working. The changes of the regular English patch are in here too.
  - One patcher page instead of two: the new cards are a box to tick in the normal page. The page has a new design,
    and it names the password NEWCARDS.
  - Emergency Typhoon and Siren Concerto work when several shield triggers come up at once. Gett's Sling and Cannabis
    work with the new cards. Abilities for "when you put this creature into the battle zone" no longer run again when
    the creature attacks.
  - New cards can be traded in Link Trade.
  - Corrected cards: the power attacker values of Uzesol, Peppi Pepper and Hysteria Lizard, the double breaker of
    Extreme Crawler and Earth Ripper; Miraculous Rebirth is no shield trigger.
  - Messages in duels and the help with START now belong to the card you play. Missing rules texts are added.
  - Card pictures: spell pictures fill their window, the marks for evolutions, abilities and "+" are right, and there
    is no coloured box behind the power.
  - New short names: M. Skyterror, T. Skyterror, S. Lunatron and P. Lunatron.

Differences from the printed cards
  The rules text shows the printed ability, but some new cards do less in this game or choose for you:
  - Without their special ability: Meloppe, Bluum Erkis (a plain double breaker), Glais Mejicula, Evil Incarnate,
    and Tropic Crawler and Ikaz (nothing happens when they block).
  - Partly missing: Miraculous Rebirth (no search), Zero Nemesis (only
    when it is the attacker), Dolmarks (your opponent keeps their mana card), Agira (no card for a block), Nemonex (no
    mana cards), Comet Eye (nothing untaps), Ryudmila (not shuffled into the deck), Techno Totem (no power attacker for
    the others; its text leaves this out), Warped Lunatron (no paying to untap; its text leaves this out; the computer's
    creatures untap normally), Cusdalf (the computer's mana untaps normally).
  - Slightly different: Funky Wizard (your choice counts for both players), Punch Trooper Bronks (in a tie your
    opponent's creature goes), Wily Carpenter (you may stop after discarding 1 card), Royal Durian (the whole evolution
    creature goes to the mana zone), Time Scout (also shows your opponent's hand), Jagraveen (destroyed after any battle
    in your opponent's turn), Deklowaz (you do not see your opponent's hand), Ularus (you look at the shields, they are
    not turned up), Live and Breathe (always takes the creature), Miraculous Meltdown (you can always cast it, but it
    does nothing unless your opponent has more shields), Bombazar (no extra turn if it enters in your opponent's
    turn).
  - The computer's Emergency Typhoon, Siren Concerto, Dolmarks and other cards with two steps do only the first step.
  - Vortex evolutions (Cruel Naga, Death Phoenix, Aura Pegasus, Wise Starnoid, Soul Phoenix) go on one creature of
    either race. Nothing happens when they leave the battle zone.
  - Silent Skills work only for you, not for the computer. Soderlight's Silent Skill is a tap ability.
  - Chosen by the game, not by you or your opponent: the number of Mechadragon's Breath and Roulette of Ruin, the
    civilization of Miraculous Truce, the spell of Pharzi, the creature that Rapid Reincarnation, Soulswap, Rollicking
    Totem, Turtle Horn, Spinal Parasite and Static Warp take or keep, everything Miraculous Plague and Gigandura move,
    the cards and creatures of Zaltan, Bubble Scarab and Dolzark, the shields of Miraculous Meltdown, Slash and Burn
    and Cosmic Darts.
  - Creatures that Soulswap, Rapid Reincarnation, Transmogrify, Live and Breathe and Rollicking Totem put into the
    battle zone do not get their "when you put this creature into the battle zone" ability.
  - Pinpoint Lunatron returns creatures only, no mana cards. Rise and Shine takes any one of the 4 cards. "Tap all"
    effects still tap Ulex. Bodacious Giant makes the opponent's creatures attack, but not always itself.
  - Cosmic Darts, Miraculous Meltdown and Slash and Burn do nothing in link duels, and the computer's Cosmic Darts never
    does anything.
  - A card with two races counts only as the first one.
  - The card screen shows "PROMO" as the set of all new cards; the card file groups them under DM-09 to DM-12.
