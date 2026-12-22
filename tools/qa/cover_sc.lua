-- Step through a list of sc.bin blocks (BLOCKS={...}) in AppAdventure at instant text speed,
-- displaying every line in the real dialogue box, logging TEXT <hex> for every line, speaker,
-- and choice. Exits 0 immediately once all blocks finish.
--
-- Vars:
--   BLOCKS   Lua array of sc.bin block ids (e.g. {0,1,2})
--   SPK_LUT  path to Lua file returning { ["hexwords"] = spk_idx, ... }
--   HOLD     frames per line (default 5)

local APP_NEXT = 0x0206556c
local APP_CUR  = 0x0206556e
local APP_RET  = 0x02065568 + 0x1f
local PARAMS   = 0x02068770
local PARAM_SC = 0x02068774
local SAVE_RUN = 0x020687fc
local ADV_BASE = 0x020a64ec
local ADV_PC   = 0x020a64ec + 0x04
local ADV_ST   = 0x020a64ec + 0x6e0
local ADV_HDR  = 0x020a64ec + 0x704

local blocks = BLOCKS or {238}
local hold   = HOLD or 5
local spk_lut = SPK_LUT and dofile(SPK_LUT) or {}
local title_state = TITLE_STATE or (OUT_DIR and (OUT_DIR .. "/title.dst")) or "title.dst"

local b_pos = 1
local phase = "wait_title"  -- wait_title -> load_block -> wait_adv -> step -> reload_title
local saved_title = false
local wait_until = 0
local base = 0
local hdr = 0
local lc = 0
local cur_line = 0
local seen_spk = {}
local tick = 0

local function read_speaker_key(addr)
  local parts = {}
  local p = addr + 4
  for k = 1, 32 do
    local w = memory.readword(p)
    if w == 0xffff then break end
    parts[k] = string.format("%04X", w)
    p = p + 2
  end
  if #parts == 0 then return nil end
  return table.concat(parts)
end

local function log_choices(bi, h, b)
  local sub_off = memory.readdword(h + 0x88)
  local ns = memory.readdword(h + 0x8c)
  for si = 0, ns - 1 do
    local rec = h + 0x80 + sub_off + si * 0x20
    for c = 0, 6 do
      local off = memory.readdword(rec + 4 * (c + 1))
      if off == 0 then break end
      -- verify choice string bytes are present in loaded block RAM
      local first_w = memory.readword(b + off)
      if first_w ~= 0xffff then
        local tag = 0x20000000 + bi * 4096 + si * 16 + c
        L.log(string.format("TEXT %08X choice sc%03d sub%d c%d", tag, bi, si, c))
      end
    end
  end
end

L.on_frame(function(n)
  tick = tick + 1
  -- Instant text speed every frame
  memory.writebyte(PARAMS + 0x16, 0)
  local cur_app = memory.readword(APP_CUR)

  if phase == "wait_title" then
    if cur_app == 1 and n >= 200 then
      if not saved_title then
        L.save_state(title_state)
        saved_title = true
      end
      phase = "load_block"
    end
    return
  end

  if phase == "reload_title" then
    L.load_state(title_state)
    phase = "load_block"
    return
  end

  if phase == "load_block" then
    if b_pos > #blocks then
      L.log("COVER_SC_DONE blocks=" .. #blocks .. " tick=" .. tick)
      os.exit(0)
      return
    end
    local bi = blocks[b_pos]
    memory.writeword(PARAM_SC, bi)
    memory.writebyte(PARAMS + 0x13, 0)
    memory.writebyte(PARAMS + 0x7c, 0)
    memory.writebyte(APP_RET, 1)
    memory.writebyte(SAVE_RUN + 0x36, 1)
    memory.writeword(APP_NEXT, 2)
    phase = "wait_adv"
    wait_until = tick + 30
    return
  end

  if phase == "wait_adv" then
    if cur_app == 2 and tick >= wait_until and memory.readbyte(ADV_ST) == 7 then
      local b = memory.readdword(ADV_BASE)
      if b > 0x02000880 and b < 0x023f0000 then
        base = b
        hdr = b - 0x880
        lc = memory.readdword(hdr + 0x84)
        cur_line = 0
        wait_until = tick + 12
        phase = "step"
      end
    end
    return
  end

  if phase == "step" then
    if tick < wait_until then return end
    local bi = blocks[b_pos]
    if cur_line >= lc then
      log_choices(bi, hdr, base)
      b_pos = b_pos + 1
      if b_pos > #blocks then
        L.log("COVER_SC_DONE blocks=" .. #blocks .. " tick=" .. tick)
        os.exit(0)
      else
        phase = "reload_title"
      end
      return
    end
    local off = memory.readdword(hdr + 0x90 + 4 * cur_line)
    local target = base + off
    memory.writedword(ADV_PC, target)
    L.press("a", 2)
    local tag = 0x10000000 + bi * 4096 + cur_line
    L.log(string.format("TEXT %08X", tag))
    local sk = read_speaker_key(target)
    if sk and not seen_spk[sk] then
      local sis = spk_lut[sk]
      if sis ~= nil then
        seen_spk[sk] = true
        for _, si in ipairs(sis) do
          L.log(string.format("TEXT %08X", 0x30000000 + si))
        end
      end
    end
    cur_line = cur_line + 1
    wait_until = tick + hold
  end
end)
