-- Logs every archive entry the game reads: "LOAD <frame> r0 r1 r2 r3 caller". The loader is 0x0200c74c (docs/re/rom-and-archives.md);
-- archives by number: 0 bk, 1 and 4 sp, 2 pr, 3 pt, 5 sc. Load it next to warp.lua, also from frame LOG_FROM on.
local now = 0
L.on_frame(function(n) now = n end)
L.on_exec(0x0200c74c, function()
  if now < (LOG_FROM or 0) then return end
  local r = memory.getregister
  L.log(string.format("LOAD %d %x %x %x %x from %08x", now, r("arm9.r0") % 2 ^ 32, r("arm9.r1") % 2 ^ 32, r("arm9.r2") % 2 ^ 32,
    r("arm9.r3") % 2 ^ 32, r("arm9.r14") - 4))
end)
