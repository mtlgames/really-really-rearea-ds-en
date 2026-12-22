-- String viewer for Really? Really! ReaRea DS (BRRJ).
-- Boots cold, warps to AppAdventure with SC_BLOCK (default 1), lets the scene fade in,
-- then steps through START_LINE..END_LINE by writing AppAdventure's script PC
-- (0x020a64ec + 4) directly to each 0xfff0 line marker and pressing A to render it
-- inside the game's real dialogue box. Runs at full JIT speed (no --debugger needed).
--
-- Usage:
--   emu.py build/rearea_en.nds --out work/qa/sv \
--     --script tools/debug/string_viewer.lua \
--     --var "SC_BLOCK=1" --var "START_LINE=2" --var "END_LINE=5" --frames 950 --sheet
--
-- Vars:
--   SC_BLOCK   sc.bin block id 0..239 (default 1)
--   START_LINE first 0xfff0 line index within block (default 0)
--   END_LINE   last 0xfff0 line index inclusive (default START_LINE)
--   HOLD       frames between line jumps (default 120)
--   SETTLE     frames to wait after warp before first jump (default 180)
--   MAX_SCAN   bytes to scan for 0xfff0 markers (default 0x20000)

local APP_NEXT = 0x0206556c
local APP_CUR  = 0x0206556e
local APP_RET  = 0x02065568 + 0x1f
local PARAM_SC = 0x02068774
local PARAMS   = 0x02068770
local SAVE_RUN = 0x020687fc
local ADV_BASE = 0x020a64ec
local ADV_PC   = 0x020a64ec + 0x04
local ADV_ST   = 0x020a64ec + 0x6e0

local sc_block   = SC_BLOCK or 1
local start_line = START_LINE or 0
local end_line   = END_LINE or start_line
local hold       = HOLD or 120
local settle     = SETTLE or 180
local max_scan   = MAX_SCAN or 0x20000

local warped = false
local lines = nil
local idx = start_line
local adv_start = nil
local next_jump_frame = nil
local press_until = -1
local shown = 0

local function scan_lines(base)
  local out = {}
  local addr = base
  local limit = base + max_scan
  while addr < limit and addr < 0x023ffff0 do
    local w = memory.readword(addr)
    if w == 0xfff0 then
      table.insert(out, addr)
    elseif w == 0xffff and memory.readword(addr + 2) == 0xffff and addr > base + 0x100 then
      -- keep scanning; 0xffff can appear in padding/strings
    end
    addr = addr + 2
  end
  return out
end

local function do_jump(n)
  if idx > end_line or not lines or idx >= #lines then
    L.log(string.format("STRVIEW done sc=%d shown=%d total_lines=%d", sc_block, shown, lines and #lines or 0))
    next_jump_frame = nil
    return
  end
  local target = lines[idx + 1]
  local line_id = memory.readword(target + 2)
  memory.writedword(ADV_PC, target)
  L.press("a", 6)
  shown = shown + 1
  L.log(string.format("TEXT sc%03d_l%04d id=%d addr=%08x frame=%d", sc_block, idx, line_id, target, n))
  idx = idx + 1
  next_jump_frame = n + hold
end

L.on_frame(function(n)
  if FAST then memory.writebyte(PARAMS + 0x16, 0) end
  local cur_app = memory.readword(APP_CUR)

  if not warped and cur_app == 1 and n >= 200 then
    memory.writeword(PARAM_SC, sc_block)
    memory.writebyte(PARAMS + 0x13, 0)
    memory.writebyte(PARAMS + 0x7c, 0)
    memory.writebyte(APP_RET, 1)
    memory.writebyte(SAVE_RUN + 0x36, 1)
    memory.writeword(APP_NEXT, 2)
    warped = true
    L.log(string.format("STRVIEW warp frame=%d sc=%d lines=%d..%d", n, sc_block, start_line, end_line))
  end

  if warped and cur_app == 2 then
    local st = memory.readbyte(ADV_ST)
    if st == 7 and not adv_start then
      adv_start = n
      next_jump_frame = n + settle
    end
    if adv_start and not lines and n >= adv_start + settle - 1 then
      local base = memory.readdword(ADV_BASE)
      if base > 0x02000000 and base < 0x023f0000 then
        lines = scan_lines(base)
        L.log(string.format("STRVIEW scanned sc=%d base=%08x lines=%d", sc_block, base, #lines))
      end
    end
    if next_jump_frame and n >= next_jump_frame then
      do_jump(n)
    end
  end
end)
