-- Logs every sprite bank the game loads: "SPR <frame> caller archive entry vram-offset", and the scratch buffer's heap block.
-- Load it next to warp.lua. The game's loader is 0x02003c48(obj, archive, entry, vram offset or -1).
local seen = {}
L.on_exec(0x02003c48, function()
  local r = memory.getregister
  local line = string.format("%08x arch %d entry %d at %x", r("arm9.r14") - 4, r("arm9.r1"), r("arm9.r2"), r("arm9.r3") % 2 ^ 32)
  if not seen[line] then
    seen[line] = true
    L.log("SPR " .. line)
  end
end)
local logged = false
L.on_frame(function(n)
  if n >= 300 and not logged then
    logged = true
    local p = memory.readdword(0x02068760)
    L.log(string.format("SCRATCH %08x header %08x %08x %08x %08x", p, memory.readdword(p - 16), memory.readdword(p - 12),
      memory.readdword(p - 8), memory.readdword(p - 4)))
  end
end)
