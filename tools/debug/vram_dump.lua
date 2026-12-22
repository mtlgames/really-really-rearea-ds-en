-- Writes memory to files at frame DUMP_AT: DUMP_TO .. "_<name>.bin" for main RAM, the sprite tiles, sprite list and palettes of
-- both screens, and the background tiles. To find which picture the screen really shows. Load it next to warp.lua.
local AREAS = {
  ram = { 0x02000000, 0x400000 }, obj_main = { 0x06400000, 0x40000 }, obj_sub = { 0x06600000, 0x20000 },
  bg_main = { 0x06000000, 0x80000 }, bg_sub = { 0x06200000, 0x20000 }, oam = { 0x07000000, 0x800 }, pal = { 0x05000000, 0x800 },
}
L.on_frame(function(n)
  if n ~= DUMP_AT then return end
  for name, a in pairs(DUMP_ONLY and { [DUMP_ONLY] = AREAS[DUMP_ONLY] } or AREAS) do  -- one area when all are too slow
    local f = assert(io.open(ROOT .. DUMP_TO .."_" .. name .. ".bin", "wb"))
    for at = a[1], a[1] + a[2] - 1, 0x1000 do
      local size = math.min(0x1000, a[1] + a[2] - at)
      local t = memory.readbyterange(at, size)
      local s = {}
      for i = 1, size do s[i] = string.char(t[i]) end
      f:write(table.concat(s))
    end
    f:close()
  end
  L.log("DUMPED frame " .. n)
end)
