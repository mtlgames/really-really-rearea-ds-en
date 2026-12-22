-- Debug warp for Really? Really! ReaRea DS (BRRJ), based on assets/warp.lua.template.
-- From a cold boot, wait until AppTitle (0x0206556e == 1, frame >= 200), write the scene's
-- RAM parameters and trigger the app switch via APP_NEXT (0x0206556c).
--
--   emu.py build/rearea_en.nds --out work/qa/warp --script tools/debug/warp.lua \
--     --var "SCENE='sc_001_magic'" --frames 600 --sheet
--
-- Options (--var NAME=1):
--   FAST   set message speed to fastest (instant text)
--   UNLOCK set system unlock bitfields (0x02068a40..0x0206933f) and clear flag
--   GOD    unused (no HP/combat in this VN; reserved for template compatibility)
--   NOENC  unused
--   AT     list of {frame, address, byte}: RAM writes at those frames (jump a minigame to a state)
--
-- scene_states.py regen also passes SCENE_FLAG / SCENE_VAL: this logs
-- "SCENE_OK <scene>" / "SCENE_FAIL <scene>" whenever that check flips.
-- Lua 5.1 safe (DeSmuME).

local function peek(a)
  if SYSTEM == "snes" then return emu.read(a, emu.memType.snesMemory) end
  if SYSTEM == "gba" then return emu.read(a, emu.memType.gbaMemory) end
  if SYSTEM == "nds" then return memory.readbyte(a) end
  return PCSX.getMemPtr()[a % 0x200000]
end
local function poke(a, v)
  if SYSTEM == "snes" then return emu.write(a, v, emu.memType.snesMemory) end
  if SYSTEM == "gba" then return emu.write(a, v, emu.memType.gbaMemory) end
  if SYSTEM == "nds" then return memory.writebyte(a, v) end
  PCSX.getMemPtr()[a % 0x200000] = v
end
local function poke16(a, v)
  memory.writeword(a, v)
end

-- Key verified ARM9 addresses (docs/re/rom-and-archives.md, tools/debug/save_layout.md)
local APP_MGR    = 0x02065568
local APP_NEXT   = 0x0206556c -- s16 requested app id
local APP_CUR    = 0x0206556e -- s16 current app id
local APP_RET    = 0x02065568 + 0x1f
local PARAMS     = 0x02068770
local PARAM_SC   = 0x02068774 -- u16 sc.bin block id (0..239)
local SAVE_RUN   = 0x020687fc
local SYS_SAVE   = 0x02068a40
local PROC_MODE  = 0x02068600
local PROC_FIRST = 0x02011f68   -- `mov r1, #10` in AppProceed's init: its first state in mode 1
local ADV_ST     = 0x020a64ec + 0x6e0

-- PROJECT 1: RAM byte that equals SAFE_VAL once AppTitle is initialized and ready for switches.
local SAFE_ADDR, SAFE_VAL = APP_CUR, 0x01

-- Helper: unlock all CGs, memories, keywords, and clear flag in system save RAM.
local function unlock_system()
  for i = 0, 0x8ff do
    poke(SYS_SAVE + i, 0xff)
  end
  poke(SYS_SAVE + 0x965, 1)
end

-- Helper: build RAM writes for launching AppAdventure with a specific sc.bin block id.
local function adv(sc_id, extra)
  local t = {
    app = 2,
    ret = 1,
    sc = sc_id,
    bytes = {
      [PARAMS + 0x13] = 0,
      [PARAMS + 0x7c] = 0,
      [SAVE_RUN + 0x36] = 1,
    },
  }
  if extra then
    for k, v in pairs(extra) do t[k] = v end
  end
  return t
end

-- PROJECT 2: per scene, the app switch, RAM writes, and optional post-warp input.
local SCENES = {
  title         = { app = 1, unlock = true },
  proceed       = { app = 12, ret = 1, dwords = { [PROC_MODE] = 0 } },
  -- the cards and maps between two script blocks; --var STATE (2 memory card, 3 map), MODE (3 = credits),
  -- PLACE (row of the map table 0x02046834), DOME (memory, 0..4)
  between       = {
    app = 12, ret = 1, dwords = { [PROC_MODE] = MODE or 1 },
    bytes = { [SAVE_RUN + 0x35] = PLACE or 0, [SAVE_RUN + 0x12] = DOME or 0, [PROC_FIRST] = STATE or 10 },
  },
  sc_000_recap  = adv(0),
  sc_001_magic  = adv(1),
  sc_003_choice = adv(3),
  sc_053_mid    = adv(53),
  sc_103_mid2   = adv(103),
  sc_153_late   = adv(153),
  sc_205_end    = adv(205),
  sc_238_last   = adv(238),
  sc            = adv(SC or 0),
  pause_menu    = adv(1, { press = "start", press_delay = 280 }),
  backlog       = adv(1, { press = "x", press_delay = 280 }),
  options       = { app = 5, ret = 1, bytes = { [PARAMS + 0x3d] = 0 } },
  save_menu     = { app = 3, ret = 1 },
  load_menu     = { app = 4, ret = 1 },
  omake         = { app = 10, ret = 1, unlock = true },
  memories      = { app = 14, ret = 10, unlock = true, bytes = { [PARAMS + 0x7a] = 1, [PARAMS + 0x12] = 1 } },
  minigame      = {
    app = 13, ret = 1, unlock = true,
    bytes = { [PARAMS + 0x80] = 0xff, [PARAMS + 0x81] = 0xff },
    words = { [PARAMS + 0x82] = 0xffff, [PARAMS + 0x84] = 0xffff },
  },
  minigame_raw  = {
    app = 13, ret = 1,
    bytes = { [PARAMS + 0x80] = 0xff, [PARAMS + 0x81] = 0xff },
    words = { [PARAMS + 0x82] = 0xffff, [PARAMS + 0x84] = 0xffff },
  },
  credits       = { app = 11, ret = 1, bytes = { [SYS_SAVE + 0x965] = 1 } },
}

-- PROJECT 3: trigger app transition via APP_NEXT (0x0206556c).
local function trigger(def)
  if def.unlock then unlock_system() end
  if def.sc ~= nil then poke16(PARAM_SC, def.sc) end
  if def.bytes then
    for a, v in pairs(def.bytes) do poke(a, v) end
  end
  if def.words then
    for a, v in pairs(def.words) do poke16(a, v) end
  end
  if def.dwords then
    for a, v in pairs(def.dwords) do memory.writedword(a, v) end
  end
  if def.ret ~= nil then poke(APP_RET, def.ret) end
  if def.app == 1 then
    -- Bounce cleanly through AppOption or let AppTitle re-read unlocked SYS_SAVE:
    -- setting APP_CUR to 0xffff crashes the app table lookup; use APP_NEXT=5 then 1.
    return
  end
  poke16(APP_NEXT, def.app)
end

-- PROJECT 4: opt-in cheats, applied every frame.
local function cheats()
  if UNLOCK then unlock_system() end
  if FAST then
    -- Message speed byte inside PARAMS (0x02068770+0x16); 0 = fastest.
    poke(PARAMS + 0x16, 0)
  end
end

local warped = SCENE == nil or SCENE == ""  -- no SCENE: only cheats and the flag check (scene_states.py --sav-cases)
if not warped and not SCENES[SCENE] then error("warp.lua: no scene " .. tostring(SCENE)) end
local warp_frame = nil
local last
local pressed_done = false
local title_bounce = false

L.on_frame(function(n)
  cheats()
  if not warped and n >= 220 and peek(SAFE_ADDR) == SAFE_VAL then
    local def = SCENES[SCENE]
    trigger(def)
    warped = true
    warp_frame = n
    L.log("WARP " .. SCENE .. " frame " .. n)
  end
  if warped and warp_frame and SCENE and SCENES[SCENE] and SCENES[SCENE].press then
    local def = SCENES[SCENE]
    local delay = def.press_delay or 260
    if not pressed_done and n - warp_frame >= delay then
      L.press(def.press, 10)
      L.log("PRESS " .. def.press .. " frame " .. n)
      pressed_done = true
    end
  end
  if AT then
    for _, e in ipairs(AT) do
      if e[1] == n then
        poke(e[2], e[3])
        L.log(string.format("AT %d: %08x = %02x", n, e[2], e[3]))
      end
    end
  end
  if SCENE_FLAG then
    local ok = warped and peek(SCENE_FLAG) == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
end)
