-- Plays the story by pressing A. After tools/debug/warp.lua put the game in a block (load it after warp.lua), or from the
-- title with a --route-str and FROM.
--   --var LAST=6      stop once the story has moved past this script block
--   --var ONCE=1      stop when the game goes back to the title (the end of a block that was warped to)
--   --var EVERY=8     frames between presses (default 8)
--   --var STALL=3600  give up after this many frames without the script moving on (default 3600)
--   --var FROM=1350   keep out until this frame: a --route-str plays the title menu (without warp.lua's SCENE)
--   --var QUICK=1     text at once (the same as warp.lua's FAST, for a run without a warp)
--   --var SEED=1      on the map between scenes it wanders: random directions, now and then A; this picks the walk
-- Really! Zones (command ff2e) and minigames (ff27) can't be won by pressing A:
--   --var SKIP=1      take the commands out of the script
--   --var SOLVE=1     solve the zones (the command holds the answer), count the minigames as won. Needs the keyword to be
--                     owned, so for a natural run: a zone or game taken out counts as lost, and the story waits for a win
--   --var PARTS=1     run on into the next part of the block where the game would go to the map (with SKIP or STATE_AT_GAME):
--                     half the blocks have parts, and a warp can't choose a place on the map
--   --var KEEP=1      save b<block>.dst at every new block; to go on from one, --state-in it with FROM=2
--   --var STATE_AT_START=1 save start.dst when the block's first line is up, then stop
--   --var STATE_AT_GAME=1    save game.dst at the last line before the first Really! Zone or minigame, then stop
--                            (both hand the player every keyword: a warp starts without any)
-- Logs BLOCK <id> / APP <id> with the frame of each change, then DONE, or STALL with where it stood.
-- Lua 5.1 safe (DeSmuME).
local PARAM_SC, APP_CUR, SCRIPT_PC = 0x02068774, 0x0206556e, 0x020a64ec + 4
local every, stall, seed = EVERY or 8, STALL or 3600, SEED or 1
local KEYWORDS, STATE = 0x02068844, 0x020a64ec + 0x6e0      -- bit per keyword owned; 7 = the script is running
local GAMES = { [0xff2e] = 7, [0xff27] = 5 }    -- start a Really! Zone, start a minigame: length of the command in words
local WAIT = 0xfffc                             -- does nothing where it is put here
local GOTO = 0xff7f                             -- goes to the label that follows
local word = memory.readword
local block, app, pc, moved, started, over, entered, zone
local known, idle, leave = {}, 0, false         -- blocks played; maps seen since the last new one; button to tap first
local CARDS = 0x020695b0                        -- memories screen: +2 first row shown, +3 column, +4 row on the screen
local HAVE, VIEWED, LAST_CARD = 0x1d, 0x37, 24  -- memory n is owned when flag HAVE + n is set, viewed when VIEWED + n is
-- The next scene can wait on another page of the map or in another memory: the buttons at the bottom of the map, the last one
-- "Leave the Memory World" (then a dome is chosen)
local BUTTONS = { [0] = "t205,183", "t122,183", "t40,183" }
local seen = 0          -- where look_ahead last looked from: it sees 0x1000 bytes

local function finish(what, n)
  L.log(string.format("%s app %d block %d pc %08x frame %d", what, app, block or -1, pc or 0, n))
  over = true
  L.stop()
end

local function wipe(at, words)
  for k = 0, words - 1 do memory.writeword(at + 2 * k, WAIT) end
end

local function owned(k)
  return math.floor(memory.readbyte(KEYWORDS + math.floor(k / 8)) / 2 ^ (k % 8)) % 2 == 1
end

-- Next button on the memories screen: to the first memory that hasn't been viewed (it may be rows below the ones shown);
-- b leaves only when there is none.
local function memory_key()
  for k = 0, LAST_CARD do
    if owned(HAVE + k) and not owned(VIEWED + k) then
      local row = memory.readbyte(CARDS + 2) + memory.readbyte(CARDS + 4)
      local col = memory.readbyte(CARDS + 3)
      local to_row, to_col = math.floor(k / 4), k % 4
      if row ~= to_row then return row < to_row and "down" or "up" end
      if col ~= to_col then return col < to_col and "right" or "left" end
      return "a"
    end
  end
  return "b"
end

-- true when the run ends here
local function look_ahead(p, n)
  local given = {}       -- keywords the script hands out before the zone
  for at = p, p + 0xffe, 2 do
    local op = word(at)
    if op == 0xff73 then given[word(at + 2)] = true end
    if PARTS and op == 0xff70 and word(at + 4) == WAIT and word(at + 6) == 0xffff and word(at + 8) == WAIT then
      wipe(at, 4)
      L.log(string.format("PART %08x frame %d", at, n))
    end
    local words = GAMES[op] or (SOLVE and op == 0xff26 and 5)      -- ff26: a voice prompt, some repeat until the microphone hears it
    if words and word(at + 2 * words) == WAIT and word(at + 2) < 35 then
      if STATE_AT_GAME then
        local lines = 0
        for back = p, at - 2, 2 do if word(back) == 0xfffb then lines = lines + 1 end end
        if lines <= 1 then L.save_state("game.dst") finish("DONE", n) return true end
      elseif not (SOLVE and op == 0xff2e) then
        local won = word(at + 6)              -- ff27 and ff26: game, level or time, won, lost (labels)
        wipe(at, words)
        if SOLVE then memory.writeword(at, GOTO) memory.writeword(at + 2, won) end
        L.log(string.format("SKIP %08x frame %d", at, n))
      elseif not (owned(word(at + 6)) or given[word(at + 6)]) then    -- its keyword is found in another memory: back to the map, as "Leave Zone" does
        local lost = word(at + 12)
        L.log(string.format("LEAVE zone %d, keyword %d not found yet, frame %d", word(at + 2), word(at + 6), n))
        wipe(at, words)
        memory.writeword(at, GOTO)
        memory.writeword(at + 2, lost)
      end
    end
  end
end

-- Presses for the zone the script stands on, by frames since it was reached: turn to the false statement, tap
-- "Really Attack!", go along the owned keywords to the right one, choose it.
local function plan(at, n, tries)
  local turns, keyword, before = word(at + 4) - 1, word(at + 6), 0
  for k = 0, keyword - 1 do
    if owned(k) then before = before + 1 end
  end
  local keys, t = {}, 420
  for _ = 1, turns do keys[t] = "right" t = t + 60 end
  t = t + 60
  keys[t] = "t195,170"
  t = t + 150
  for _ = 1, before do keys[t] = "right" t = t + 30 end
  t = t + 60
  keys[t] = "a"
  L.log(string.format("ZONE %d try %d statement %d keyword %d (%d before it) frame %d", word(at + 2), tries, turns + 1, keyword, before, n))
  return { at = at, from = n, keys = keys, last = t + 900, tries = tries }
end

L.on_frame(function(n)
  if over or n < (FROM or 0) then return end
  local a, b = word(APP_CUR), word(PARAM_SC)
  if a ~= app then
    if ONCE and started and a == 1 then return finish("DONE", n) end
    app, moved, entered, seen = a, n, n, 0
    L.log("APP " .. a .. " frame " .. n)
    if a == 12 then
      idle = idle + 1
      seed = (seed * 25173 + 13849) % 65536
      leave = idle > 1 and BUTTONS[math.floor(seed / 4096) % 4]
    end
  end
  if not started then
    if (a ~= 2 and a ~= 12) or n < 260 then return end
    started = true
  end
  if QUICK then memory.writebyte(PARAM_SC + 0x12, 0) end
  if b ~= block and b ~= 0xffff then
    block, moved, seen = b, n, 0
    if not known[b] then
      known[b], idle = true, 0
      if KEEP then L.save_state(string.format("b%03d.dst", b)) end
    end
    L.log("BLOCK " .. b .. " frame " .. n)
    if STATE_AT_START or STATE_AT_GAME then
      for i = 0, 0x10 do memory.writebyte(KEYWORDS + i, i == 0x10 and 0x7f or 0xff) end
    end
  end
  if STATE_AT_START and a == 2 and memory.readbyte(STATE) == 7 and n - moved > 90 then
    L.save_state("start.dst")
    return finish("DONE", n)
  end
  local p = memory.readdword(SCRIPT_PC)
  if p ~= pc then
    pc, moved = p, n
    if (SKIP or SOLVE or STATE_AT_GAME) and a == 2 and p > 0x02200000 and p < 0x023f0000
        and (STATE_AT_GAME or p < seen or p > seen + 0x800) then
      seen = p
      if look_ahead(p, n) then return end
    end
  end
  if LAST and block and block > LAST then return finish("DONE", n) end
  if n - moved > stall then return finish("STALL", n) end
  if a == 12 then
    if (n - entered) % 24 ~= 0 then return end
    if leave then
      if n - entered == 96 then L.press(leave, 6) end
      if n - entered > 280 then leave = false end
      return
    end
    seed = (seed * 25173 + 13849) % 65536
    L.press(math.floor(seed / 4096) % 4 == 0 and "a" or ({ "up", "down", "left", "right" })[math.floor(seed / 1024) % 4 + 1], 3)
    return
  end
  if a == 14 then
    if n > entered and (n - entered) % 40 == 0 then L.press(memory_key(), 3) end
    return
  end
  if STATE_AT_START and a == 2 and memory.readbyte(STATE) == 7 then return end
  if SOLVE and a == 2 and p > 0x02200000 and p < 0x023f0000 and word(p) == 0xff2e then
    if not zone or zone.at ~= p then zone = plan(p, n, 1) end
    if n > zone.from + zone.last then zone = plan(p, n - 360, zone.tries + 1) end
    local key = zone.keys[n - zone.from]
    if key then L.press(key, 6) end
    return
  end
  if zone then L.log("ZONE left frame " .. n) zone = nil end
  if n % every == 0 then L.press("a", 3) end
end)
