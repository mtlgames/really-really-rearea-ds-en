# Glossary - Really? Really! ReaRea DS

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.
`tools/batches.py check` enforces the tables: a line whose Japanese holds the JP form needs one of the EN forms (`/`
separates equal choices), and none of the Avoid forms.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (-san, -kun, -chan, -senpai, -sensei, -sama, -dono). Name order: Western, given name first.
- Romanisation source: official English names where they exist, else an earlier fan patch, else Hepburn without macrons.
- Credits: English.
- Abbreviations: none. Full names and terms everywhere, prefer engine changes over shortening.
- Faithful translation (D13, replacing D9): translate all dialogue, comedy gags, and character profiles faithfully to the Japanese DS script without censorship or rewriting.

## Style rules
- Punctuation map: 「」 -> "...", 『』 -> '...' inside speech (a bare "..." in narration), ・・・ and …… -> ..., ！？ -> !?,
  ― and ── -> — (em dash, no spaces), 〜 -> stretched letters or nothing, ♪ ♥ ☆ ★ stay. Straight quotes and apostrophes.
- Numbers: years and classes as "second year", "Class 2-C"; fullwidth letters and digits become ASCII.
- American spelling. "Mom", "Dad". School words: first year, second year, home ec room, student guidance room, infirmary.
- Family words Rin uses for the two kings and for Mikio (おじさん) become the name or title: "the King of Gods", "Mikio-san";
  in address "sir" or nothing, whatever English would say.

## Characters
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 稟 | Rin | | Rin Tsuchimi, protagonist, male | |
| 土見 | Tsuchimi | | official MangaGamer/Funimation name | Tsutimi |
| 楓 | Kaede / maple | | Kaede Fuyou, heroine | |
| 芙蓉 | Fuyou | | official | Fuyo |
| 桜 | Sakura / cherry | | Sakura Yae, childhood friend; 桜 is also the cherry tree | |
| 八重 | Yae | | | |
| 亜沙 | Asa | | Asa Shigure, one year above, female, says ボク | |
| 時雨 | Shigure | | | |
| 亜麻 | Ama | | Asa's mother, looks like a girl, says ボク | |
| プリムラ | Primula | | | |
| リム | Rim | | Rim-chan, Primula's nickname | Rimu, Limu |
| 麻弓 | Mayumi | | half devil, one red and one blue eye | |
| タイム | Thyme / time | | Mayumi Thyme | |
| リシアンサス | Lisianthus | | daughter of the King of Gods | |
| シア | Sia | | Lisianthus' everyday name | Shia |
| ネリネ | Nerine | | daughter of the King of Devils | |
| リン | Lin | | Lin-chan = Nerine's nickname; Rin-chan is always 稟ちゃん | |
| カレハ | Kareha | | Asa's best friend | |
| ツボミ | Tsubomi | | Kareha's younger sister | |
| 樹 | Itsuki / tree | | Itsuki Midoriba, male, says 俺様 | |
| 緑葉 | Midoriba | | | |
| 撫子 | Nadeshiko | | Nadeshiko Benibara, homeroom teacher, adult | |
| 紅薔薇 | Benibara / rose | | | |
| 紅女史 | Ms. Beni | | what the students call Nadeshiko | Madam Beni, Ms. Crimson |
| 幹夫 | Mikio | | Kaede's father | |
| 紅葉 | Momiji / leaves / maple | | Kaede's late mother; the "Momiji" of the memory world is Kaede | |
| 神王様 / 神王さま / 神王 | King of Gods | | Eustoma, Sia's father | God King |
| 魔王様 / 魔王さま / 魔王 | King of Devils | | Forbesii, Nerine's father | Demon King, Devil King |
| ユーストマ | Eustoma | | | |
| フォーベシイ | Forbesii | | | |
| セージ | Sage | | King of Devils' wife, Nerine's mother | |
| ライラック | Lilac | | wife of the King of Gods | |
| ライラ | Lila | | Lilac's nickname | Lyla |
| アイリス | Iris | | wife of the King of Gods | |
| サイネリア | Cineraria | | wife of the King of Gods, Sia's birth mother, sister of the King of Devils | |
| リア | Ria | | Cineraria's nickname | |
| リコリス | Lycoris | | artificial life form No. 2, like a sister to Primula | |
| 鉢康 / 鉢廉 | Hachiyasu | | Rin's late father; 鉢廉 is a typo in the original | |
| 花菖蒲 | Hanashoubu | | classics teacher | |
| 菊川 | Kikukawa | | school nurse | |
| 真聡 / まさと | Masato | | | |

## Nicknames
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| つっちー | Tsucchi | | Nadeshiko to Rin | |
| なっちゃん | Nacchan | | Mayumi to Nadeshiko | Nat-chan |
| さっちゃん | Sacchan | | Mayumi, Ama to Sakura | |
| りっちゃん | Ricchan | | Ama to Rin | |
| あーちゃん / あ〜ちゃん | Aa-chan | | Ama to Asa | |
| カエちゃん / かえちゃん | Kae-chan | | Sia, Ama to Kaede | |
| 神ちゃん | Shin-chan | | King of Devils to King of Gods | Kami-chan |
| まー坊 | Maa-bou | | King of Gods to King of Devils | Maa-boy |
| りんくん | Rin-kun | | child Kaede to Rin; also the plush cat Rin-kun | |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| バーベナ | Verbena | | Verbena Academy, the high school | |
| 光陽 | Koyo | | Koyo Academy (middle school), Koyo Town, Koyo Park | Kouyou, Kouyo |
| 光陽祭 / 光陽際 | Koyo Festival | | Verbena's school festival; 際 is a typo | |
| ストレリチア | Strelitzia | | Strelitzia Girls' Academy, Sakura's school | |
| 縁公園 | Yukari Park | | childhood park, lobby of the memory world | Enishi |
| 木漏れ日通り | Komorebi Street | | shopping street | |
| 光ヶ浜 | Hikarigahama | | beach | |
| 人間界 / 人界 | Human Realm | | | Human World |
| 神界 | Realm of Gods | | | God World |
| 魔界 | Realm of Devils | | | Demon World |
| 三世界 | three realms | | | |
| いなりや / いなりやさん | Inariya | | supermarket | |
| 光陽町駅 | Koyo Town Station | | "Koyo Station" on the drawn map label | |
| ゲームセンター | arcade | | | game center |

光陽学園付属 is Koyo Academy's attached elementary school: "Koyo Academy Elementary" on the map, "~ Koyo Elementary Days ~"
on the memory banners. Drawn place labels (gfx/places.tsv): Side Street, Cafe Flora, Fuyou House, Shigure House, King of Gods'
House, King of Devils' House, Grounds, Roof, Main Gate, Guidance Room, Infirmary, Home Ec Room, 1st-Year Class, Block A-D.

## Terms
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 神族 | god / gods | | the race | |
| 魔族 | devil / devils | | the race | demon, demons |
| 開門 | Opening of the Gates / Gates opened / Gates were opened | | ten years ago the realms were joined | |
| 人工生命体 | artificial life form | | Primula, Lycoris | |
| 記憶世界 | memory world / Memory World | | the world of Kaede's memories; capitals only in titles | |
| 精神世界 | mental world / inner world | | | |
| キーワード | keyword | | what corrects a false memory | key word |
| 親衛隊 | fan club | | | guard, bodyguards |
| Ｋ３ | K3 | | Kaede's fan club; never spell out other K words | |
| きっときっと楓ちゃん | Kitto Kitto Kaede-chan | | K3's full name | |
| Ｒ３ | R3 | | Rin's fan club | |
| ＫＭＫ | KMK | | Kareha's would-be fan club | |
| 完璧超人 | perfect superhuman | | Kaede | |
| 料理クラブ / 料理部 | Cooking Club | | | |
| 家庭科室 | home ec room | | | |
| 生徒指導室 | student guidance room / guidance room | | | |
| なめこ汁 | nameko soup | | mushroom miso soup, Rin's favourite | |
| 白玉 | Shiratama | | white plush cat | Shirotama |
| 黒玉 | Kurotama | | black plush cat | |
| 虎玉 | Toratama | | tabby plush cat | |
| 俺様 | the great / yours truly / I / me / my | | Itsuki's pronoun: let the vanity show in the line | |
| 愚問だね | foolish question | | "What a foolish question." every time | |
| 釘バット | nail bat / nail-studded bat | | running gag: Kaede always has one | |
| ミスバーベナ | Miss Verbena | | the contest: "Let's Pick Miss Verbena Contest" | |
| ＫＭＫ団 | KMK Brigade | | | |
| 文化祭 | culture festival / school festival | | | |
| 後夜祭 | closing party | | | |
| 防御結界 | barrier | | | |
| 膝枕 | lap pillow / lap | | | |
| 魔法ハウス | Magic House | | | |
| 登校日 | attendance day / School Day | | | |
| 後輩 | | | "underclassman"; 先輩 stays "senpai" | kouhai |
| 甘酒 | amazake | | | |
| クレーンゲーム | crane game / crane machine | | | UFO catcher |
| ラジオ体操 | Radio Calisthenics | | No. 1, No. 2, No. 3 | |
| サンダーキック | Thunder Kick | | also "Spinning Thunder Kick" | |
| カレハショック | Kareha Shock | | | |
| 保健室 | infirmary | | | |
| 潜入工作同好会 | Infiltration Club | | | |
| ラジカルモミジ / ラジカル紅葉 | Radical Momiji | | "Magical Girl Radical Momiji" | |
| 楓お姉さま | Kaede-oneesama | | | |
| 楓お姉さん | Kaede-oneesan | | Tsubomi to Kaede | |
| クラス委員長 | class representative | | | |
| 日本野獣の会 | Wild Beast Society of Japan | | | |

Keyword titles (quoted in the script, drawn in the menu): 『二人きり』 "Alone Together"; 『決意』 "Resolve"; 『二人の過去』 "The Past the Two
Share"; 『丁寧対応』 "Courteous to Everyone"; 『文化祭衣装』 "Festival Costumes"; 『家事』 "Housework"; 『魔族の王女』 "The Devil Princess";
『恩師』 "Beloved Teacher"; 『親衛隊』 "Fan Club"; 『猫』 "Cats"; 『恥ずかしい親達』 "Embarrassing Parents"; 『待ち合わせ』 "Meeting Up";
『特製ケーキレシピ』 "Special Cake Recipe"; 『初デート』 "First Date"; 『告白』 "Confession"; 『買い物』 "Shopping"; 『ぬいぐるみ』
"Plush Toys"; 『パーティ』 "Party"; 『花火』 "Fireworks"; 『名前』 "Name"; 『贖罪』 "Atonement"; 『感情』 "Emotions"; 『恋人』 "Lovers".

Memory titles too long for the drawn domes have a short form there (the list has the full title): Passing Each Other By ->
Passing By, To Gods and to Devils -> Gods and Devils (dome only), The Homework Front -> Homework Front (dome only), The Koyo
Festival Begins -> Festival Begins, A Wish and a New Grade -> Wish, New Grade (dome only), Koyo Academy Graduation -> Koyo
Graduation (dome only), A New Member of the Family -> A New Family. Dish names: `gfx/dishes.tsv`.
| 魔族の王女 | Devil Princess | | keyword title "The Devil Princess" | |
| パパラッチ | paparazzo | | Mayumi | |
| 日直 | class duty / Class Monitor | | | |
| 紅葉おばさん | Momiji-san | | child Rin to Kaede's mother | |
| おにーさん | Rin-oniisan | | Tsubomi to Rin | |
| ヤンデレ | yandere | | | |

Fan club names: S3 = Suki Suki Sia-chan; P3 = Pretty Pretty Primula; Nerine's R3 (らんらんリンちゃん) = Ran Ran Lin-chan; Rin's false R3
(りんりんらんらん稟くん) = Rin-Rin Ran-Ran Rin-kun.

## Fixed cries and refrains (word for word every time)
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| まままあ♪ / まままぁ♪ | My, my, my♪ | | Kareha lost in a daydream | |
| きゃきゃきゃあ♪ | Eek, eek, eek♪ | | Tsubomi, the same | |
| は〜ろ〜 | Hel-looo | | Asa's greeting | |
| リアリー | Really | | shout at a false memory, the title word | |

- ボクは、ガマンは得意だから -> "I'm good at putting up with things." (125, 126)
- 私を好きにならないで下さい -> "Please don't fall in love with me." (121 and its title)
- ずっと一緒 -> "together forever" (the childhood promise)
- まあ、樹だから -> "Well, it's Itsuki."
- ＳＡＴＵＧＡＩせよ -> "SLAUGHTER HIM"
- りんなんか、死んじゃえばいいんだ -> "Rin, you should just die!!" (000, 126; wherever child Kaede's line is quoted)
- ただ見ていただけ -> "You only watched" (127)
- 俺様の胸の中にようこそ -> "Welcome to the great Itsuki's embrace♪"; 無念の海に沈め -> "Go sink into the sea of disgrace." (001-005; the
  胸/無念 pun is embrace/disgrace)
- その胸は俺達の誇りだー / その胸があるかぎり、俺たちはあんたについていくぜー (106, to Asa, then to Nadeshiko) -> "Those breasts are our pride!!" /
  "As long as you have those breasts, we'll follow you anywhere!!"
- Kaede's slip at the contest (106) -> "I'm R-Rin-kun's property!", corrected to "I've g-given everything to Rin-kun!"
- 隙あり -> "Caught you off guard."
- 身も心も稟くんに捧げましたからっ -> "I-I've already given Rin-kun my heart and soul!!" (010, quoted in 018; 身も心も = heart and soul)
- 似合ってるよな、制服 -> "That uniform suits you." (009, 212, voice prompt)
- 修正完了 -> "that's one correction done" (008), "that's another correction done" (012)
- 俺達は他人 -> "We are strangers." (029, 033)

## Menus and minigames (text and graphics)
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| リアリア猛レース | ReaRea Mad Dash | | running minigame | |
| 間違い探し | Spot the Difference | | | |
| ハイスコア | high score / High Score | | | |
| ミニゲーム | minigame / Minigames | | | mini-game |
| リアリア | ReaRea | | | |
- クッキング Cooking; スロット Slots; ステージセレクト Stage Select; キャラクターセレクト Character Select; 食材選択 Choose
  Ingredients; 結果発表 Results; 思い出 Memories; プロフィール Profiles; セーブ Save; ロード Load; オプション Options; キーワード Keywords; タイトル
  Title; 閉じる Close; おまけ Extras.
- Drawn captions (the same wherever they appear): 声に出して読もう！ Read aloud!; この画像を覚えてね！ Memorize this picture!;
  間違いをタッチしてね！ Touch the differences!; その調子♪ Keep it up♪; もっと早く！ Faster!; もっとゆっくり！ Slower!; 応援しよう！ Cheer her on!;
  Reallyアタック！ Really Attack!; ゾーン離脱 Leave Zone; 記憶世界脱出 Leave the Memory World; プロローグ Prologue; N日目 Day N; 失敗 / 大成功 under the
  English word: leave the ribbon plain.
