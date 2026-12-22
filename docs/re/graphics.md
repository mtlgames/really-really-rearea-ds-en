# Graphics-text survey

Per D5, translate all graphics text (titles, menus, banners, cards); the original Japanese logo stays only if it has no official English version (note: *Really? Really!* PC has an English MangaGamer logo; check in Phase 6).

## Verified Archives
- **`data/pt.bin`** (1,315 entries):
  - `[0..152]`: `NCB:000101` — 149 full 256×192 8bpp `RGCN` + `RLCN` screens (4 empty `NCB:000000`: 96, 97, 113, 114). **All 149 visually inspected** via `work/recon/pt_screens/sheet_{0,1}.png`.
  - `[153..313]`: `NCB:110100` / `NCB:000100` — animated OAM sprite banks (`RECN`+`RNAN`+`RGCN`, external `RLCN` palette).
  - `[314..320]`: `NCB:110011` — 7 sprite/BG bundles with internal palettes.
  - `[321..1188]`: 868 raw `512 B pal + linear 8bpp` cut-ins/portraits (e.g., `pt[542]` = 128×96 arrow cut-in, verified).
  - `[1189..1314]`: 126 `RLCN` palettes (1,024 B each).
- **`data/pr.bin`** (14 entries): 7 `NCB`, 1 raw LZ10, 6 `RLCN` UI frame/icon assets (`pr[0..3]` inspected — no Japanese text seen).
- **`data/bk.bin`** (445 entries): VN backgrounds (`nsec=3`, `s1=0x1800`, `s2=0x3000`). Not yet fully swept for cards.
- **`data/sp.bin`** (406 entries): character standing sprites (`MAP\x00`).
- **`data/*.mods`** (3 Mobiclip FMVs): `op.mods` (opening), `st0.mods` (interlude), `ed_0.mods` (ending/credits). Check for baked JP titles/credits & voiced speech in Phase 6.

## Identified Japanese Graphics Text Elements
| Asset / Location | Format | Japanese text seen | Action | State |
|---|---|---|---|---|
| `pt[1]` | NCB 256×192 8bpp | Title logo (`Really? Really! リアリアDS`) | Redraw / English logo | **verified** |
| `pt[5..12]` | NCB 256×192 8bpp | Keyword stat screens (8 char names + labels; `Keyword`/`Total` already EN) | Redraw JP names/labels | **verified** |
| `pt[14]` | NCB 256×192 8bpp | Profile header (`プロフィール`) | Redraw | **verified** |
| `pt[16]`, `pt[17]`, `pt[19]` | NCB 256×192 8bpp | Mobiclip, CRIWARE, Navel logos | Already English (keep) | **verified** |
| `pt[18]` | NCB 256×192 8bpp | Kadokawa Shoten logo (`角川書店`) | Company logo (decide keep/translate per D5) | **verified** |
| `pt[23]` | NCB 256×192 8bpp | Keyword header (`Keyword`) | Verify zoomed for small JP | **verified** |
| `pt[24]`, `pt[25]` | NCB 256×192 8bpp | Save/Load list slot screens (small JP labels) | Redraw | **verified** |
| `pt[26]`, `pt[27]` | NCB 256×192 8bpp | `Save File` / `Load File` + JP field labels | Redraw JP labels | **verified** |
| `pt[29]` | NCB 256×192 8bpp | Memories header (`思い出`) | Redraw | **verified** |
| `pt[34]` | NCB 256×192 8bpp | `NowLoading...` | Already English (keep) | **verified** |
| `pt[35]` | NCB 256×192 8bpp | Race bar (`START`, `GOAL`) | Already English (keep) | **verified** |
| `pt[36]` | NCB 256×192 8bpp | Race header (`リアリアレース`) | Redraw | **verified** |
| `pt[37]` | NCB 256×192 8bpp | Race/char select header & labels | Redraw | **verified** |
| `pt[38]` | NCB 256×192 8bpp | Gallery/CG header & labels | Redraw | **verified** |
| `pt[39]` | NCB 256×192 8bpp | Cooking header (`クッキング`) | Redraw | **verified** |
| `pt[42]`, `pt[43]` | NCB 256×192 8bpp | Sub-screen headers (small JP text at top) | Verify zoomed & redraw | **verified** |
| `pt[44]` | NCB 256×192 8bpp | Stage select (`ステージセレクト` + buttons) | Redraw | **verified** |
| `pt[45]` | NCB 256×192 8bpp | Really! Zone cut-in (JP text top-left + `Really!`) | Redraw JP text | **verified** |
| `pt[65]` | NCB 256×192 8bpp | Sepia title logo (`Really? Really! リアリアDS`) | Redraw | **verified** |
| `pt[66]` | NCB 256×192 8bpp | Album/grid screen header | Verify zoomed & redraw | **verified** |
| `pt[92..94]` | NCB 256×192 8bpp | Minigame result screens (`結果発表`, stage names, `ハイスコア`, etc.) | Redraw | **verified** |
| `pt[98]` | NCB 256×192 8bpp | Sub-screen header | Verify zoomed & redraw | **verified** |
| `pt[100]` | NCB 256×192 8bpp | Sub-screen header | Verify zoomed & redraw | **verified** |
| `pt[101]` | NCB 256×192 8bpp | `Game Over` | Already English (keep) | **verified** |
| `pt[103..109]` | NCB 256×192 8bpp | 7 Map location banners (`マップ ～...～`) | Redraw | **verified** |
| `pt[110]` | NCB 256×192 8bpp | Stage select header (`ステージセレクト`) | Redraw | **verified** |
| `pt[111]` | NCB 256×192 8bpp | Slot / gallery header (`スロット`?) | Verify zoomed & redraw | **verified** |
| `pt[112]` | NCB 256×192 8bpp | ReaRea Slot cabinet (small JP labels) | Verify zoomed & redraw | **verified** |
| `pt[123..128]` | NCB 256×192 8bpp | 6 character intro overlays | Verify zoomed for JP text | **verified** |
| `pt[137..142]`, `144`, `147` | NCB 256×192 8bpp | `リアリアSLOT` logos | Redraw | **verified** |
| `pt[149..151]` | NCB 256×192 8bpp | Slot strategy guide pages (`超攻略王 必勝ガイド リアリア` + full guide text) | Redraw | **verified** |
| `pt[152]` | NCB 256×192 8bpp | Saving banner tiles (`セーブしています しばらくお待ち下さい`) | Redraw | **verified** |
| `pt[153]` | NCB sprite (53 banks) | Title menu animated buttons: `シナリオで遊ぶ`, `オプションを設定`, `おまけを見る`, `ミニゲームで遊ぶ` | Redraw (keep animation) | **verified** |
| `pt[156]` | NCB sprite (21 banks) | Hiragana/kana sprite tiles (seen in raw dump) | Decode RECN & redraw | **verified** (raw tiles seen; purpose **guess**) |
| Pause menu buttons (`recon_tour/final.png`) | Sprite / NCB (likely in `pt[154..320]`) | `セーブ`, `ロード`, `オプション`, `キーワード`, `タイトル`, `閉じる` | Locate exact `pt[idx]` with `vramfind` / RECN dump & redraw | **verified on screen**, source **guess** |
| Bottom 5 icon buttons (`msg.png`) | Sprite / BG | Icons only (Play, Next, FF, Back, Menu) | No text (keep) | **verified** |
| `pt[154..320]` remaining | NCB sprites | Needs full cell-sheet sweep + OCR in Phase 5/6 | Sweep & add any hits here | pending |
| `bk[0..444]` | Custom 3-sec LZ10 | Needs quick sweep for any chapter/title/ending cards | Sweep in Phase 5/6 | pending |
| `op.mods`, `st0.mods`, `ed_0.mods` | Mobiclip video | Opening, interlude, ending/credits | Inspect frames & audio in Phase 6 | pending |
