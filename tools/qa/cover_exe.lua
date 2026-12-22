-- Log every string address drawn by ARM9 draw_string (0x020051c8) as "TEXT <hex>".
-- Run with --debugger so L.on_exec fires reliably under DeSmuME.
-- Optional CYCLE_LUT (Lua file returning { trigger = { [addr]=true, ... }, list = { addr1, addr2, ... } }):
-- whenever the game genuinely calls draw_string for a string in `trigger`, cycle r0 across `list`
-- so every entry of that table is rendered in its real box as the route flips pages/redraws.

local DRAW_STRING = 0x020051c8
local seen = {}
local lut = CYCLE_LUT and dofile(CYCLE_LUT) or nil
local cyc_idx = 1

L.on_exec(DRAW_STRING, function()
  local r0 = memory.getregister("arm9.r0")
  if lut and lut.trigger[r0] and cyc_idx <= #lut.list then
    r0 = lut.list[cyc_idx]
    memory.setregister("arm9.r0", r0)
    cyc_idx = cyc_idx + 1
  end
  if not seen[r0] then
    seen[r0] = true
    L.log(string.format("TEXT %08X", r0))
  end
end)

-- Optional periodic RAM pokes (REPEAT_AT = { start_frame, step_frames, count, { {addr, val}, ... } })
if REPEAT_AT then
  local start_f, step_f, count, writes = REPEAT_AT[1], REPEAT_AT[2], REPEAT_AT[3], REPEAT_AT[4]
  local done = 0
  L.on_frame(function(n)
    if done < count and n >= start_f and (n - start_f) % step_f == 0 then
      for _, w in ipairs(writes) do
        memory.writebyte(w[1], w[2])
      end
      done = done + 1
    end
  end)
end
