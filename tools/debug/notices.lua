-- Shows every picture of data/sp.bin 322..405 (Really! Zone banners, "New KeyWord", "New Memories") in the running game, one
-- after the other. Load it after warp.lua:
--   emu.py ROM --out DIR --script tools/debug/warp.lua --script tools/debug/notices.lua --var "SCENE='sc'" --var SC=2
--     --var FIRST=325 --var LAST=353 --frames 4500
-- Finds a command 0xffc1 <figure> in the loaded block, writes the picture's number into it and points the script at it.
-- Shots n<entry>_<frames after the jump>.png at the offsets in AT_FRAMES (default 90), PERIOD (default 100) frames each.
-- Block 2 has the command. (0xff2d, the command that really gives a memory, ends its scene, so it can't be repeated.)
local BASE, PC, STATE = 0x020a64ec, 0x020a64ec + 4, 0x020a64ec + 0x6e0
local OP, ZERO = 0xffc1, 0xbe8 - 325        -- figure number of sp[0]
local period, offsets = PERIOD or 100, AT_FRAMES or { 90 }
local at, start, number

L.on_frame(function(n)
  if not at then
    if n < 500 or memory.readword(0x0206556e) ~= 2 or memory.readbyte(STATE) ~= 7 then return end
    local base = memory.readdword(BASE)
    for a = base + 0x80, base + 0x1ffff, 2 do
      local v = memory.readword(a + 2) - ZERO
      if memory.readword(a) == OP and v >= 322 and v <= 405 then at = a break end
    end
    if not at then L.log("NOTICE no such command in this block") L.stop() return end
    L.log(string.format("NOTICE command at %08x", at))
    number, start = FIRST, n + 1
  end
  local t = n - start
  if t == 0 then
    memory.writeword(at + 2, ZERO + number)
    memory.writedword(PC, at)
    L.press("a", 4)
  end
  for _, o in ipairs(offsets) do
    if t == o then L.shot(string.format("n%03d_%03d.png", number, o)) end
  end
  if t == period then
    number, start = number + 1, n + 1
    if number > LAST then L.stop() end
  end
end)
