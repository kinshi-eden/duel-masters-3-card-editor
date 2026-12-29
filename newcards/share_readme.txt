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

Changes since the version of 28 December 2026
  Saves keep working.
  - No more freeze with Core-Crash Lizard, Gajirabute and Ularus: the game stopped when the shield you chose was a
    creature.
  - Six cards have their ability now: Meloppe, Bluum Erkis, Glais Mejicula, Evil Incarnate, Tropic Crawler and Ikaz.
  - The computer picks far fewer targets that a spell can't have (the power limits of the game's own spells are
    checked now), and its picks leave the cards under an evolution creature alone.
  - More complete now: Miraculous Rebirth (deck search), Zero Nemesis (any of your attackers), Dolmarks (your
    opponent's mana card), Agira (draw for a block), Nemonex (mana card), Comet Eye (untap at the end of your turn),
    Ryudmila (into the deck instead of destroyed), Techno Totem (power attacker +1500 for the others while tapped).
  - Terradragon Cusdalf and Warped Lunatron now also hold the computer's cards.
  - A creature put into the battle zone by Soulswap, Rapid Reincarnation, Transmogrify, Live and Breathe,
    Rollicking Totem or Miraculous Rebirth gets its "when you put this creature into the battle zone" ability.
  - Rapid Reincarnation: you choose the creature from your hand yourself. Soulswap: you choose the creature from
    that mana zone yourself. Rollicking Totem: you choose the Dragon in your mana zone yourself.
  - Vortex evolutions (Cruel Naga, Death Phoenix, Aura Pegasus, Wise Starnoid, Soul Phoenix) now need a creature of
    each of their two races and go on both, and their "leaves the battle zone" abilities work (see below).
  - The computer now does the second step of its two-step cards and uses most Silent Skills (see below).
  - Warped Lunatron: you can now pay (tap 2 mana cards) to untap one of your creatures at the start of your turn,
    as often as you like; the game asks you. The computer does it too.
  - You now choose yourself, where the game used to choose for you: the spell Pharzi returns, the creature Turtle
    Horn takes from your deck, the creature Spinal Parasite forces to attack, the creature you keep untapped when
    the computer casts Static Warp, the mana card and the shield you lose to Slash and Burn, the shields you give
    up to Miraculous Meltdown, the 2 mana cards of your own Miraculous Plague (and, when the computer casts it,
    which of your creatures and mana cards returns to your hand), the mana card Gigandura returns, and the cards
    Zaltan discards and the creatures it returns (R Button ends the discard choice early).
  - Mechadragon's Breath, Roulette of Ruin and Miraculous Truce: you now set the number or civilization by picking
    a card that shows it, or by answering questions for any other number or civilization (see below). Vortex
    evolutions: you choose the second creature yourself when more than one fits. Dolzark and Bubble Scarab now
    ask you during the attack.
  - Warped Lunatron: you choose the 2 mana cards you tap. Gigandura: you see your opponent's hand and choose the
    card that goes to his mana zone. Cosmic Darts: you are shown the shield and asked whether to cast the spell,
    spells that need a target included; the computer's Cosmic Darts now works too (you choose its shield).
    Miraculous Meltdown: shields that go to a hand can be used as shield triggers. The computer now uses Charge
    Whipper and Squawking Lunatron.
  - Cards that now follow their text when you play them (the computer's side: see "Differences"):
    Agira, Funky Wizard and Live and Breathe ask you (Funky Wizard asks each player for himself). Comet Eye lets
    you choose which creatures untap. Nemonex and Dolmarks: you choose your mana card. Punch Trooper Bronks: you
    choose in a tie. Wily Carpenter: you discard 2 cards (a second question if you stopped early). Deklowaz shows you your opponent's hand. Time Scout
    shows only the top card of the deck. Ryudmila is shuffled into the deck. Jagraveen is destroyed only after it
    blocked. Royal Durian puts only the top card of an evolution creature into the mana zone. Ularus turns the
    shields face up, yours or your opponent's. You can cast Miraculous Meltdown only if your opponent has more
    shields than you. Soderlight's Silent Skill is a real Silent Skill now. Rise and Shine: of the 4 cards, the
    first one you pick that has "blocker" goes to your hand (before, no card went to your hand at all). Pinpoint
    Lunatron can return a mana card: answer "Don't use" to its Silent Skill and it asks for a mana card instead.
    Techno Totem's text is complete.
  - Miraculous Rebirth can take an evolution creature from your deck if one of your creatures can carry it; with
    2 or more such creatures you choose. The computer takes its strongest fitting creature.
  - Dolzark can also take a tapped creature and the creature that is being attacked (the attack then ends).
  - Bodacious Giant: while it is tapped and has not been attacked this turn, an attack of its opponent's creature
    goes to it, whatever target was chosen.
  - Ulex is no longer tapped by "tap all" effects such as Holy Awe.
  - Bombazar put into the battle zone in your opponent's turn: your next turn is the extra turn.
  - Dolzark counts as an Earth Dragon too (evolutions for Earth Dragons go on it).
  - The card screen shows the set of a new card (DM-09 to DM-12) instead of "PROMO".
  - Fixed after a second review: Bodacious Giant forgot that it had been attacked as soon as any effect ran;
    Gigavrand could count the wrong player's draws; a question to you could take over the target rules of the
    card that carried it (then no card could be chosen); two Soderlights of the computer destroyed only one
    creature; Soul Phoenix accepted Dolzark with another Earth Dragon; Live and Breathe and the computer's
    Miraculous Rebirth did not shuffle the deck; an evolution creature from Miraculous Rebirth could use its
    "enters" ability before it was on its creature; Agira and Funky Wizard did not offer you the last card of
    your deck; with a Meloppe out, Ularus let you choose your opponent's shields yourself; a question still
    waiting when a duel ended could show up in the next duel.
  - A question that comes up in your attack step leaves you in the attack step.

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
  The rules text shows the printed ability. What is still different:
  - The choices listed above as "you now choose yourself" or "ask you" are asked a moment later than on the
    printed card: at your next free moment in your main step, or in the computer's main step before it attacks.
    In a link duel they are still made by the game.
  - The computer chooses for its own cards by fixed rules, and where the printed card lets you choose for a card
    of the computer, the game chooses: Rapid Reincarnation, Soulswap, Rollicking Totem, Pharzi, Turtle Horn,
    Zaltan, Gigandura, Dolzark (never the attacked creature), Bubble Scarab, its numbers and civilizations, the
    hand card its Gigandura moves, and the creatures and mana cards of yours that its Miraculous Plague takes.
    In the second step of its two-step cards (Emergency Typhoon, Siren Concerto, Wily Carpenter, Dolmarks and the
    others) it discards or gives up its cheapest cards and takes its most expensive ones. Its Estol does not look
    at your shield. Its Agira always draws, all of its Comet Eye creatures untap, its Nemonex and your Dolmarks
    take its cheapest mana card, and it never takes an evolution creature with Miraculous Rebirth. It casts the
    spell of its Cosmic Darts whenever it can, and it may cast Miraculous Meltdown although it has no effect.
    Warped Lunatron: it pays only while it has 6 or more untapped mana cards.
  - The shield of your Cosmic Darts is picked at random (on the card your opponent picks it).
  - Vortex evolutions (Cruel Naga, Death Phoenix, Aura Pegasus, Wise Starnoid, Soul Phoenix): you pick one of the
    two creatures when you summon it and then, if more than one creature of the other race is there, the second
    one (the computer's second one is its weakest). When Soul Phoenix leaves, the two creatures under it come
    back; the upper one keeps the tapped state.
  - The computer uses these Silent Skills, and then every turn: Hustle Berry, Milporo, Kaemira, Bulgluf,
    Gigamente, Erengi, Gazer Eyes (you discard your most expensive card), Brad (your strongest blocker), Flohdani
    (your 2 strongest untapped creatures), Minelord Skyterror and Vorg's Engine (only if you lose more creatures
    than it does), Pinpoint Lunatron (your most expensive creature), Soderlight (you choose your creature),
    Rollicking Totem, Baraid, Gankloak, Venom Capsule and Kejila (the shield breaks happen at the start of its
    attack step, with your shield triggers), Charge Whipper (only to turn a hand card it cannot pay for soon into
    a shield; it takes a random shield) and Squawking Lunatron (only with an empty hand and more than 5 mana
    cards).
  - A number or civilization is chosen by picking a card: Mechadragon's Breath - a creature in the battle zone
    with power 6000 or less (all creatures with its power are destroyed); Roulette of Ruin - a card in your
    opponent's mana zone or, if you answer "Don't use", a card in your hand (its cost is the number); Miraculous
    Truce - a card in your opponent's mana zone or a creature in the battle zone (its first civilization). If you
    answer "Don't use" to all of them, Roulette of Ruin asks "is the number 1?", then 2, up to 10, and Miraculous
    Truce asks for Light, Water, Darkness, Fire and Nature in turn: "Use" takes that one. If you decline them
    all, the game chooses. Mechadragon's Breath has no such questions (a power that no creature has would destroy
    nothing).
  - Bubble Scarab asks once per Bubble Scarab you have. Spinal Parasite asks you only if 2 or more of your
    creatures can attack. Miraculous Plague cast by the computer: of your mana cards you may return any that costs
    at least as much as its second pick.
  - Miraculous Meltdown: the shield triggers of the shields that went to a hand are offered one after the other
    once the spell is over (the computer always uses its own).
  - Rise and Shine: you see all 4 cards and put them back in an order you pick; the first "blocker" card in that
    order is the one you take, the others go to the bottom of your deck.
  - Bodacious Giant: the game does not stop you from choosing another target, it changes the target to the
    Giant. It does not check whether the attacker is allowed to attack creatures.
  - Miraculous Rebirth: if you point at a creature the evolution creature cannot go on, it goes on the first one
    that fits. Ularus: the help text with START still names 3 shields of your opponent. With a Meloppe in the
    battle zone the computer's Ularus turns up only its own shields.
  - Cosmic Darts, Miraculous Meltdown and Slash and Burn do nothing in link duels.
  - In link duels Meloppe, Bluum Erkis, Glais Mejicula, Evil Incarnate, Tropic Crawler and Ikaz have no special
    ability (Bluum Erkis is a plain double breaker), Zero Nemesis works only when it is the attacker, Ryudmila is
    destroyed normally and creatures put into the battle zone by a card get no "when put into the battle zone"
    ability.
