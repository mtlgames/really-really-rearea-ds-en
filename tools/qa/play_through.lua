-- Plays the story by pressing A, after tools/debug/warp.lua put the game in a block. Load it after warp.lua.
--   --var LAST=6      stop once the story has moved past this script block
--   --var ONCE=1      stop when the game goes back to the title (the end of a block that was warped to)
--   --var EVERY=8     frames between presses (default 8)
--   --var STALL=3600  give up after this many frames without the script moving on (default 3600)
--   --var FROM=1350   keep out until this frame: a --route-str plays the title menu (without warp.lua's SCENE)
--   --var PICK=2     on the map between scenes: press down this many times before A (default 0)
--   --var SKIP=1      take out the commands that start a Really! Zone or a minigame: pressing A can't win those
--   --var STATE_AT_START=1   save start.dst when the block's first line is up, then stop
--   --var STATE_AT_GAME=1    save game.dst at the last line before the first Really! Zone or minigame, then stop
--                            (both hand the player every keyword: a warp starts without any)
-- Logs BLOCK <id> / APP <id> with the frame of each change, then DONE, or STALL with where it stood.
-- Lua 5.1 safe (DeSmuME).
local PARAM_SC, APP_CUR, SCRIPT_PC = 0x02068774, 0x0206556e, 0x020a64ec + 4
local every, stall, pick = EVERY or 8, STALL or 3600, PICK or 0
local KEYWORDS, STATE = 0x02068844, 0x020a64ec + 0x6e0      -- bit per keyword owned; 7 = the script is running
local GAMES = { [0xff2e] = 7, [0xff27] = 5 }    -- start a Really! Zone, start a minigame: length of the command in words
local block, app, pc, moved, started, over, entered

local function finish(what, n)
  L.log(string.format("%s app %d block %d pc %08x frame %d", what, app, block or -1, pc or 0, n))
  over = true
  L.stop()
end

L.on_frame(function(n)
  if over or n < (FROM or 0) then return end
  local a, b = memory.readword(APP_CUR), memory.readword(PARAM_SC)
  if a ~= app then
    if ONCE and started and a == 1 then return finish("DONE", n) end
    app, moved, entered = a, n, n
    L.log("APP " .. a .. " frame " .. n)
  end
  if not started then
    if (a ~= 2 and a ~= 12) or n < 260 then return end
    started = true
  end
  if b ~= block then
    block, moved = b, n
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
    if (SKIP or STATE_AT_GAME) and a == 2 and p > 0x02200000 and p < 0x023f0000 then
      for at = p, p + 0xffe, 2 do
        local words = GAMES[memory.readword(at)]
        if words and memory.readword(at + 2 * words) == 0xfffc and memory.readword(at + 2) < 35 then
          if STATE_AT_GAME then
            local lines = 0
            for back = p, at - 2, 2 do if memory.readword(back) == 0xfffb then lines = lines + 1 end end
            if lines <= 1 then L.save_state("game.dst") return finish("DONE", n) end
          else
            for k = 0, words - 1 do memory.writeword(at + 2 * k, 0xfffc) end
            L.log(string.format("SKIP %08x frame %d", at, n))
          end
        end
      end
    end
  end
  if LAST and block > LAST then return finish("DONE", n) end
  if n - moved > stall then return finish("STALL", n) end
  if a == 12 and pick > 0 then
    local t = n - entered - 120
    if t < 0 then return end
    if t % 30 == 0 and t / 30 < pick then L.press("down", 3) return end
    if t / 30 < pick then return end
  end
  if n % every == 0 then L.press("a", 3) end
end)
