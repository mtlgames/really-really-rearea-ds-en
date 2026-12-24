# Playtest findings

Phase 9: agent playtesters played every chapter on the release candidate. One line per finding, ticked when fixed or ruled.
`fixed` = changed in the build; `ruled` = stays, with the reason. The step names were folders in `work/playtest/`, deleted after release 1.0.

## Chapters 3 to 6
- [x] A/ch03 0009, keywords menu: pale pink title on a pink check - ruled: the original's own colours; its palette for these plates has nothing darker, and we already use its darkest pink as the outline
- [x] A/zone004 0003, Really! Zone: "Really Attack!" and "Leave Zone" read across as one line - fixed: moved apart and to different heights, on the lit leaves too (`gfx/places.tsv` 28, 175.6-7)
- [x] A/ch04 0005, `sc002_0043`: the scolding seems to be for Sia - fixed: names Midoriba-kun
- [x] A/ch04 0009, `sc002`: "springs from that way" hard to parse - fixed
- [x] A/ch04 0010, Mayumi's keyword text: "is no idle boast" stumbles - fixed, both copies

## Chapters 7 to 10
- [x] B/zone022 0002 and J/spot 0001, "Memorize this picture!": the first i of "picture" lost its stem - fixed: one size smaller (`gfx/minigames.tsv` 237)
- [x] B/ch09b22 0003 and B/ch08b21 0003, "New KeyWord" texts worded differently from the keywords menu - fixed: all 29 texts compared, 18 pairs aligned; `profiles_bio_018` differs in Japanese too
- [x] B/ch09b22 0004, help says "SKIP", the button "Skip" - fixed: `sc_022`
- [x] B/zone022 0008, results: "Clear!" covers the "Wrong touches" label at the end - ruled: the stamp is the original's picture at the original's position (neither is changed), and the label is readable for two seconds before it

## Chapters 11 to 14
- [x] C/ch12 0001, `sc044_0010`, `sc049_0017`: "ladykiller" in the text, "Ladies' Man" on the plate - fixed: ladies' man everywhere
- [x] C/ch12 0001, name plates "Papa × 2", "Girl × 2" - fixed: plural
- [x] C/z050 0006, `sc051_0016`: subject changes from they to we - fixed
- [x] C/z063 0002, Really! Zone: the left page arrow reaches the first letter of line 4 at its widest swing - ruled: the text starts where the Japanese does and stays readable
- [x] C/map19, map label "2nd-Year Class" fills its plate - ruled: it stays inside the plate and is readable
- [x] C/z063 0006, `sc063_0197`: "all of Nerine" - fixed: every Nerine

## Chapters 15 to 18
- [x] D/z71 0002, `sc071_0085`: "ask me" gives no hint at the keyword First Date - fixed: ask me out
- [x] D/b77 0003, cooking help: the icon says MUSHR - ruled: the original's own icon; "mushroom" doesn't fit its 24 pixels

## Chapters 19 to 23
- [x] E/b099 0001, festival gate: 光陽祭 and 文化祭 in the picture - fixed: arch, poster and sign redrawn (`gfx/extras.tsv` bk265)
- [x] E/ch19 0006, festival corridor: Japanese signs - fixed: the large banner (bk289, bk290); the small posters stay, they are a few pixels high
- [x] E/b106 0002, `sc106_0058`: "a smile served deviled" - fixed: a smile cooked up from some devil's recipe
- [x] E/ch19 0004, `sc094`, `sc095`: "sensei" in small letters, "Sensei" everywhere else - fixed, 7 lines
- [x] E/zone111 0006, keyword "Party" worded differently from its notice - fixed with the others, see chapters 7 to 10
- [x] E/zone115 0003, "school festival" for the culture festival - fixed in the keyword and in `chapters_desc_013`; `sc_211` keeps it, the Japanese has another word there too
- [x] E/zone115 0001, the page arrow touches the first letter of line 4 - ruled: see C/z063
- [x] E/b107 0001, `sc107_0035`: Kaede says "a boy our age" to her father - fixed: a boy, after all
- [x] E/b117 0001, `sc117_0020`: Mikio calls his late wife "Mother" - fixed: Momiji

## Chapters 24 to 28
- [x] F/b145 0002, name tag "All of Us" for two people - fixed: Both of Us
- [x] F/b154 0001, `sc154_0022`: tense changes within the page - fixed
- [x] F/b148 0001, keyword title "Atonement." with a full stop - fixed; the other 28 titles have none
- [x] F/b131, b134, b148: notices worded differently from the keywords menu - fixed with the others, see chapters 7 to 10

## Chapters 29 to 32
- [x] G/z161 0002, keyword "Emotions" called "it" - fixed: them
- [x] G/z164 0004, `sc165`: the line breaks between "Ms." and "Beni" - fixed: a title stays with its name wherever that needs no extra line
- [x] G/z177 0003-0005, `sc178`, `sc179`: narration jumps between past and present - fixed: present throughout, `sc181` too (24 lines)

## Chapters 33 to 37
- [x] H/ch34-209 0002, `sc209_0024`: the reply opens with "No," right after the answer - fixed
- [x] H/ch37-237 0002, New Memories notice: "From Now On, and Until Now" touches the leaves - fixed: narrower, "A New Member of the Family" too
- [x] H/ch35 0001, `sc212_0038`: "You're... ready..." reads as a statement - fixed: a question
- [x] H/ch34-211 0003, the vow "Chikaimasu" is asked for again until the microphone hears a voice - ruled: the original does the same; README says so
- [x] H/ch34-211 0002, `sc211_0049`: "Big brother, please escort Big Sister Kaede" - ruled: capitals only where a name follows, as in the rest of the game
- [x] H/ch33-207 0002, "Rin...-kun..." looks like a typo - fixed here and in `sc_075`, `sc_175`

## Menus and minigames
- [x] J/menus 0004, "Return to the title screen." touches the frame - fixed: shorter
- [x] J/menus 0014, memory text of Kaede Fuyou does not parse - fixed
- [x] J/menus 0018, red-haired Nerine's name plate in another style - fixed: redrawn like the others (`gfx/names.tsv` 319.23)
- [x] J/menus 0022, "Nadeshiko Benibara" fills its plate - fixed: narrower
- [x] J/menus 0013, last two words of a text go to the next line although they fit - ruled: on purpose, so that no line holds a single word
- [x] J/spot 0003, results: units touch the numbers - fixed: 3 px further right
- [x] J/spot 0004, saving notice: letters smoothed with the frame's orange - fixed: solid letters
- [x] J/spot 0004, "New high score!" in quotation marks - fixed
- [x] J/cook 0004, "Keep it up♪": the note is tiny - fixed: exclamation mark
- [x] J/cook 0005, "Read aloud!" in wrong colours - fixed: our tool took the wrong palette for sprite sets 233 to 235; all other redrawn sets checked
- [x] J/dash 0004, race results: "High score" for a time, "sec" after minutes:seconds - fixed: Best time, no unit
- [x] J/dash 0005, character select: Nuigurumi, Oshitoyaka, RINkun Love - fixed: Plushies, Graceful, Loves Rin-kun
- [x] J/puzzle 0002 and J/spot 0009, "Congratulation!" - ruled: the original's own English lettering, one of a set with Very Good!, Clear! and Miss!
- [x] J/prize 0002, prize exchange: "Play" for a picture, "SOLD OUT" for a prize you own - ruled: both are the original game's own English
- [x] J/prize 0006, slot guide: uneven line gaps, "Specs and data" touches its bar - fixed: rounding in `tools/gfx.py`, narrower title
- [x] J/slots 0009, "Bonus Confirmed" is cut off on both sides by the machine's screen - fixed: same margins as the original
- [x] J/slots 0011, after a BIG bonus a sign shows only "Re" - ruled: the Japanese game shows the same piece of its own "Really Time!" band (both ROMs compared with mode byte `0x020A0254` = 3)

## Found while building the release candidate
- [x] The DS menu showed the game's title in Japanese - fixed: `tools/banner.py`
- [x] The dots of the "New KeyWord" button were broken after erasing - fixed: `gfx/notices.tsv` sp323
- [x] The meat icon of the cooking game says MEET (the original's own mistake) - fixed: MEAT

## Two automatic plays of the whole story
From a new game to the title after the last chapter, with different choices and walks on the map (`tools/qa/play_through.lua`): no
freeze, no dead end, 233 of the 238 blocks played. Not met: 26 and 180 (empty), 208 (the bad ending), 236 and 237 (the last two
memories). All five are covered by warps.
- [x] The walk circled between the opened memories on the second day - ruled: not the game. A memory still closed was in a row below
  the screen, and B leaves only when every memory found has been watched. The walker now looks for it.
- [x] The walk circled in block 177 - ruled: not the game. The keyword of the last Really! Zone is handed over just before the Zone;
  the walker looked too early.
- [x] No credits after the last chapter - ruled: the original does the same, frame for frame (`docs/re/movies.md`).
