-- Names the story line on screen while a person plays (human QA): logs "TEXT <key>" with the sc.bin keys of
-- build/strings.tsv (0x10000000 | block << 12 | line). Read-only, polls once per frame, needs no debugger.
--   humanqa.py play build/rearea_en.nds --strings build/strings.tsv --hook tools/qa/human_text.lua
-- Not named: speakers, choices, menus and minigames (their text needs draw_string, see cover_exe.lua).

local APP_CUR  = 0x0206556e
local PARAM_SC = 0x02068774
local ADV_BASE = 0x020a64ec
local ADV_PC   = ADV_BASE + 0x04
local ADV_ST   = ADV_BASE + 0x6e0

local last_pc, last_base, key

local function line_at(base, pc)      -- index of the last line that starts at or before pc
  local hdr = base - 0x880
  local count, best, best_off = memory.readdword(hdr + 0x84), nil, -1
  if count > 4096 then return nil end
  for i = 0, count - 1 do
    local off = memory.readdword(hdr + 0x90 + 4 * i)
    if off <= pc - base and off > best_off then best, best_off = i, off end
  end
  return best
end

L.on_frame(function()
  if memory.readword(APP_CUR) ~= 2 or memory.readbyte(ADV_ST) ~= 7 then return end
  local base, pc = memory.readdword(ADV_BASE), memory.readdword(ADV_PC)
  if base <= 0x02000880 or base >= 0x023f0000 or pc < base then return end
  if pc ~= last_pc or base ~= last_base then
    last_pc, last_base = pc, base
    local line = line_at(base, pc)
    local new = line and 0x10000000 + memory.readword(PARAM_SC) * 4096 + line
    if new and new ~= key and not L.text then L.log(string.format("TEXT %08X", new)) end
    key = new
  end
  if key and L.text then L.text(key) end   -- humanqa: every frame, so the line on screen is the newest
end)
