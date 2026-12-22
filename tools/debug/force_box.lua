-- Force the script-driven boxes no short route reaches (use with warp.lua's SCENE, loaded first).
--   shots.py recipe script column: tools/debug/warp.lua+tools/debug/force_box.lua
-- Vars:
--   OPS   list of 16-bit words written into the script buffer at the current script PC on frame OPS_AT,
--         e.g. {0xff26,2,0,0,0} = voice prompt 2 (opcode 0xff26, 5 words)
--   OPS_AT  frame (default 640: the first line of sc_001_magic is waiting for A)
--   OWN_KEYWORDS  1 = own all 0x87 keywords in the running save (flags at 0x02068844) from frame 600
local ADV_PC   = 0x020a64ec + 0x04
local KEY_BITS = 0x02068844

L.on_frame(function(n)
  if OWN_KEYWORDS and n == 600 then
    for i = 0, 0x10 do memory.writebyte(KEY_BITS + i, i == 0x10 and 0x7f or 0xff) end
    L.log("OWN_KEYWORDS frame " .. n)
  end
  if OPS and n == (OPS_AT or 640) then
    local pc = memory.readdword(ADV_PC)
    local was = {}
    for i, w in ipairs(OPS) do
      was[i] = string.format("%04x", memory.readword(pc + 2 * (i - 1)))
      memory.writeword(pc + 2 * (i - 1), w)
    end
    L.log(string.format("OPS frame %d pc %08x was %s", n, pc, table.concat(was, " ")))
  end
end)
