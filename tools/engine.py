"""engine.py: code patches for proportional English text (docs/re/font-and-renderer.md, "English text engine").

The game stores text as 16-bit words. Words below 0x2000 are Japanese glyphs, 0xff00 and up are control codes. An
English word holds two letter bytes, low byte first (0x20..0x91 each), so it lies in 0x2020..0x9191.

ARM9: both glyph blitters, the glyph routine and the string routine (0x02004fbc..0x020053a0) are replaced in place by
smaller ones that draw at any x and advance by each letter's own width. The dialogue cursor counts pixels, not columns.
OV9_0: the script reader copies that cursor instead of counting; name plates and choices use pixel widths.
"""
from __future__ import annotations

import struct

import keystone

import font

ARM9_BASE = 0x02000000
OV0_BASE = 0x02073300

REGION = (0x02004FBC, 0x020053A0)       # both blitters, draw_glyph, draw_string and its literal
VT_GLYPH, VT_STRING = 0x020459A0, 0x020459A4
CENTER_X = 0x0200D90C                   # original column maths: x offset (r3=0) or advance (r3=1)
MAX_X = 0xF0                            # dialogue cursor limit in pixels; the build never writes a wider line
SCRIPT_BUFFER = 0xC000                  # was 0x8800; the longest Japanese block fills 0x82c2 of it

ENGINE_ASM = f"""
@ r0 = text word, r1 = font, r2 = ctx, r3 = colour -> r0 = pixels to advance. ctx.x is left as it was.
draw_glyph:
    push {{r4, r5, r6, r7, r8, lr}}
    mov r4, r0
    mov r5, r1
    mov r6, r2
    cmp r3, #5
    movge r3, #1
    add r7, r3, r3, lsl #1
    cmp r4, #0x2000
    bhs draw_pair
    mov r0, r4
    ldr r1, max_glyphs
    cmp r0, r1
    bhs glyph_done
    bl blit
glyph_done:
    ldrb r0, [r6, #0x10]
    pop {{r4, r5, r6, r7, r8, pc}}
draw_pair:
    ldrh r8, [r6, #0x0c]
    and r0, r4, #0xff
    bl draw_letter
    mov r0, r4, lsr #8
    bl draw_letter
    ldrh r1, [r6, #0x0c]
    sub r0, r1, r8
    strh r8, [r6, #0x0c]
    pop {{r4, r5, r6, r7, r8, pc}}

@ r0 = letter byte; r5 = font, r6 = ctx, r7 = colour base. Draws it and moves ctx.x on.
draw_letter:
    push {{r4, lr}}
    bl letter_width
    mov r4, r0
    cmp r4, #1
    bls letter_done
    add r0, r1, #{font.GLYPH0 & 0xFF:#x}
    add r0, r0, #{font.GLYPH0 & 0xF00:#x}
    bl blit
letter_done:
    ldrh r1, [r6, #0x0c]
    add r1, r1, r4
    strh r1, [r6, #0x0c]
    pop {{r4, pc}}

@ r0 = letter byte -> r0 = width, r1 = letter index. Touches r2.
letter_width:
    sub r1, r0, #{font.FIRST:#x}
    cmp r1, #{font.NSLOTS}
    movhs r0, #0
    adrlo r2, widths
    ldrblo r0, [r2, r1]
    bx lr

@ r0 = string, r1 = advance of a Japanese glyph -> r0 = width in pixels
str_width:
    push {{r4, r5, r6, r7, lr}}
    mov r4, r0
    mov r5, r1
    mov r6, #0
width_loop:
    ldrh r7, [r4], #2
    cmp r7, #0xff00
    bhs width_ctrl
    cmp r7, #0x2000
    addlo r6, r6, r5
    blo width_loop
    and r0, r7, #0xff
    bl letter_width
    add r6, r6, r0
    mov r0, r7, lsr #8
    bl letter_width
    add r6, r6, r0
    b width_loop
width_ctrl:
    add r0, r7, #1
    cmp r0, #0x10000
    bne width_loop
    mov r0, r6
    pop {{r4, r5, r6, r7, pc}}

@ Called from 0x0200dab4 (name plate): r0 = align mode, r1 = plate width in cells, r5 = advance, sb = string.
center_x:
    cmp r0, #1
    bne center_old
    push {{r4, lr}}
    mov r4, r1, lsl #4
    mov r0, sb
    mov r1, r5
    bl str_width
    subs r0, r4, r0
    movmi r0, #0
    mov r0, r0, asr #1
    pop {{r4, pc}}
center_old:
    ldr pc, center_ptr

@ r0 = glyph slot, r5 = font, r6 = ctx, r7 = colour base (pixel 1 becomes base + 1)
blit:
    push {{r4, r8, r9, r10, fp, lr}}
    ldrh r1, [r6, #0x16]
    mla r8, r0, r1, r5
    ldrb r9, [r6, #0x13]
    ldrsh r10, [r6, #0x0e]
blit_row:
    subs r9, r9, #1
    poplt {{r4, r8, r9, r10, fp, pc}}
    ldrb fp, [r8], #1
    ldrb r1, [r8], #1
    orr fp, fp, r1, lsl #8
    ldrb r1, [r8], #1
    orr fp, fp, r1, lsl #16
    ldrb r0, [r6, #0x12]
    cmp r0, #12
    ldrbhi r1, [r8], #1
    orrhi fp, fp, r1, lsl #24
    ldrh r1, [r6, #6]
    cmp r10, r1
    movhs fp, #0
    ldrh r4, [r6, #0x0c]
blit_px:
    cmp fp, #0
    addeq r10, r10, #1
    beq blit_row
    ands r2, fp, #3
    beq blit_next
    add r2, r2, r7
    ldrh r1, [r6, #4]
    cmp r4, r1
    bhs blit_next
    ldr r0, [r6, #8]
    cmp r0, #0
    blt blit_linear
    mov r3, r10, lsr #3
    mul r0, r3, r1
    and r3, r10, #7
    add r0, r3, r0
    mov r0, r0, lsl #2
    mov r3, r4, lsr #3
    add r0, r0, r3, lsl #5
    and r3, r4, #7
    add r0, r0, r3, lsr #1
    b blit_put
blit_linear:
    mov r1, r1, lsr #1
    mul r0, r10, r1
    add r0, r0, r4, lsr #1
blit_put:
    ldr r1, [r6]
    ldrb r3, [r1, r0]!
    tst r4, #1
    orreq r3, r3, r2
    orrne r3, r3, r2, lsl #4
    strb r3, [r1]
blit_next:
    mov fp, fp, lsr #2
    add r4, r4, #1
    b blit_px

@ r0 = string, r1 = font, r2 = ctx, r3 = colour, [sp] = keep the start x on a new line -> r0 = number of lines
draw_string:
    push {{r3, r4, r5, r6, r7, r8, sb, sl, fp, lr}}
    mov sl, r0
    mov sb, r1
    mov r8, r2
    mov fp, r3
    mov r5, #1
    ldr r7, [sp, #0x28]
    ldrh r6, [r8, #0x0c]
    ldrh r4, [r8, #0x0e]
string_loop:
    ldrh r0, [sl], #2
    add r1, r0, #1
    cmp r1, #0x10000
    beq string_end
    add r1, r1, #1
    cmp r1, #0x10000
    beq string_newline
    mov r1, sb
    mov r2, r8
    mov r3, fp
    bl draw_glyph
    ldrh r1, [r8, #0x0c]
    add r1, r1, r0
    strh r1, [r8, #0x0c]
    b string_loop
string_newline:
    cmp r7, #0
    movne r0, r6
    moveq r0, #0
    strh r0, [r8, #0x0c]
    ldrb r0, [r8, #0x11]
    ldrh r1, [r8, #0x0e]
    add r1, r1, r0
    strh r1, [r8, #0x0e]
    add r5, r5, #1
    b string_loop
string_end:
    strh r6, [r8, #0x0c]
    strh r4, [r8, #0x0e]
    mov r0, r5
    pop {{r3, r4, r5, r6, r7, r8, sb, sl, fp, pc}}

max_glyphs: .word 0xdd8
center_ptr: .word {CENTER_X:#x}
widths:
"""


def _assemble(asm: str, addr: int) -> tuple[bytes, dict[str, int]]:
    """Assemble and return the code with the address of every label (labels are found by assembling prefixes' sizes)."""
    ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_ARM)
    src = "\n".join(line.split("@")[0] for line in asm.splitlines())
    code = bytes(ks.asm(src, addr)[0])
    labels: dict[str, int] = {}
    stmts: list[tuple[int, str]] = []
    pc = addr
    for line in src.splitlines():
        s = line.strip()
        while ":" in s:
            name, s = s.split(":", 1)
            labels[name.strip()] = pc
            s = s.strip()
        if s:
            stmts.append((pc, s))
            pc += 4         # every statement here is one ARM instruction or one .word
    if pc - addr != len(code):
        raise ValueError("a statement did not assemble to 4 bytes")
    # Keystone 0.9.2 points a conditional `bl label` at itself, so every branch is read back.
    for at, s in stmts:
        op, _, target = s.partition(" ")
        target = target.strip()
        if op.startswith("b") and op not in ("bx", "bic") and (target in labels or target.startswith("#") or target.startswith("0x")):
            w = struct.unpack_from("<I", code, at - addr)[0]
            off = (w & 0xFFFFFF) - (0x1000000 if w & 0x800000 else 0)
            want = labels[target] if target in labels else int(target.lstrip("#"), 16)
            if at + 8 + 4 * off != want:
                raise ValueError(f"{at:#x}: {s!r} assembled to a branch to {at + 8 + 4 * off:#x}")
    return bytes(code), labels


def build_engine() -> tuple[bytes, dict[str, int]]:
    code, labels = _assemble(ENGINE_ASM, REGION[0])
    blob = code + font.widths()
    room = REGION[1] - REGION[0]
    if len(blob) > room:
        raise ValueError(f"text engine is {len(blob)} bytes, the region holds {room}")
    return blob.ljust(room, b"\0"), labels


class Image:
    """A decompressed code image patched by address, each write checked against the bytes it replaces."""

    def __init__(self, data: bytes, base: int):
        self.data, self.base = bytearray(data), base
        self.writes: list[tuple[int, int]] = []

    def u32(self, va: int) -> int:
        return struct.unpack_from("<I", self.data, va - self.base)[0]

    def put(self, va: int, new: bytes, old: bytes | None = None) -> None:
        off = va - self.base
        if off < 0 or off + len(new) > len(self.data):
            raise ValueError(f"{va:#x}: outside the image")
        if old is not None and bytes(self.data[off: off + len(old)]) != old:
            raise ValueError(f"{va:#x}: found {self.data[off: off + len(old)].hex()}, expected {old.hex()}")
        self.data[off: off + len(new)] = new
        self.writes.append((va, va + len(new)))

    def word(self, va: int, new: int, old: int) -> None:
        self.put(va, struct.pack("<I", new), struct.pack("<I", old))

    def asm(self, va: int, new: str, old: str) -> None:
        """Replace the instructions `old` with `new` (same count)."""
        a, _ = _assemble(new, va)
        b, _ = _assemble(old, va)
        if len(a) != len(b):
            raise ValueError(f"{va:#x}: {len(a)} bytes replace {len(b)}")
        self.put(va, a, b)


def patch_arm9(img: Image) -> dict[str, int]:
    blob, sym = build_engine()
    img.put(REGION[0], blob)
    img.word(VT_GLYPH, sym["draw_glyph"], 0x02005280)
    img.word(VT_STRING, sym["draw_string"], 0x020052E0)

    # Name plate: centre on the pixel width; the local copy of the name holds 20 words (40 letters), was 8.
    img.asm(0x0200DB18, f"bl {sym['center_x']:#x}", f"bl {CENTER_X:#x}")
    img.asm(0x0200DBA0, "sub sp, sp, #0x2c", "sub sp, sp, #0x14")
    for va in (0x0200DBD0, 0x0200DBF0, 0x0200DC2C):
        img.asm(va, "add sp, sp, #0x2c", "add sp, sp, #0x14")
    img.asm(0x0200DC04, "mov r2, #0x14", "mov r2, #8")

    # Dialogue cursor: the column byte is an x in pixels.
    img.asm(0x0200DD94, "add r8, r7, r4", "mla r8, r7, r5, r4")
    img.asm(0x0200DDCC,
            "strh r4, [r6, #0xc]\n strh r5, [r6, #0xe]\n ldr r1, [pc, #0x28]\n ldrb r2, [r1, #4]\n"
            " add r0, r0, r2\n strb r0, [r1, #4]",
            "strh r4, [r6, #0xc]\n ldr r1, [pc, #0x2c]\n strh r5, [r6, #0xe]\n ldrb r0, [r1, #4]\n"
            " add r0, r0, #1\n strb r0, [r1, #4]")
    return sym


# Tile bytes the game has room for, per sprite bank that grew (docs/re/graphics.md, "Room in video memory"). A bank at a
# fixed place ends where the next one starts, or at 0x20000 (the 128 KB of an engine); the build checks every bank it adds.
_SUB = 0x20000 - 0x1480
BANK_ROOM = {168: _SUB, 170: 0x20000 - 0x1B400, 176: 0x20000 - 0x10780, 296: 0xED00 - 0x4000, 297: 0x20000 - 0xED00,
             299: _SUB, 300: _SUB, 301: _SUB, 302: _SUB, 303: _SUB, 304: _SUB, 305: _SUB, 306: _SUB,
             307: 0x20000 - 0x8D80, 309: 0x20000 - 0x8D80, 310: 0x20000 - 0x8D80, 312: 0x20000 - 0x10000,
             319: 0x3280, 320: 0xFF00}


def patch_ov3(img: Image) -> None:
    """Profiles: texture memory for the name plates (bank 319)."""
    img.asm(0x020772C0, f"mov r1, #{BANK_ROOM[319]:#x}", "mov r1, #0x2700")


def patch_ov4(img: Image) -> None:
    """Dish names: 297 is loaded behind the longer 296. Slot machine: texture memory for its quiz (bank 320)."""
    img.asm(0x0207D094, "mov r3, #0xed00", "mov r3, #0xd500")
    img.asm(0x02094D20, f"mov r1, #{BANK_ROOM[320]:#x}", "mov r1, #0x8200")


def patch_ov0(img: Image) -> None:
    img.asm(0x020734A4, f"mov r2, #{SCRIPT_BUFFER:#x}", "mov r2, #0x8800")
    # Cursor limit of the live page, of an instantly drawn page and of the backlog.
    for va in (0x02075860, 0x02078AB4, 0x0207F620):
        img.asm(va, f"mov r2, #{MAX_X:#x}", "mov r2, #0xd")
    # After each word the script reader takes over the cursor the ARM9 routine left at 0x020684a8/a9.
    img.word(0x02078A68, 0x020684A4, 0x020A6BD4)
    img.asm(0x02078A18,
            "ldr r0, [pc, #0x48]\n ldrb r1, [r0, #4]\n ldrb r2, [r0, #5]\n strb r1, [r3, #0x6e8]\n"
            " strb r2, [r3, #0x6e9]\n nop\n nop\n nop",
            "ldr r0, [pc, #0x48]\n ldrb r2, [r3, #0x6e8]\n ldr r1, [pc, #0x44]\n add r2, r2, #1\n"
            " strb r2, [r3, #0x6e8]\n ldrb r2, [r3, #0x6ea]\n ldrb r3, [r3, #0x6eb]\n bl #0x200dc94")
    # Choices: advance by what was drawn; at most 32 words (64 letters), was 13.
    img.asm(0x0207B974,
            "ldrh r1, [sl, #0x70]\n add r0, r1, r0\n strh r0, [sl, #0x70]\n add r6, r6, #1\n and r6, r6, #0xff\n"
            " cmp r6, #0x20\n nop",
            "add r0, r6, #1\n and r6, r0, #0xff\n ldrh r1, [sl, #0x70]\n ldrb r0, [sl, #0x74]\n cmp r6, #0xd\n"
            " add r0, r1, r0\n strh r0, [sl, #0x70]")
