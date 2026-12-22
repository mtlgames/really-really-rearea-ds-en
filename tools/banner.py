"""banner.py: the title the DS menu and flash carts show for the game.

Icon and title block, version 1 (2112 bytes): u16 version, u16 CRC-16 of 0x20..0x840, icon and palette at 0x20, then six
titles of 128 UTF-16 characters at 0x240 (Japanese, English, French, German, Italian, Spanish). The dump has the same
Japanese title in all six: "really?really!\\nリアリアDS\\n(c)KADOKAWA".
"""
TITLES, SIZE, COUNT, END = 0x240, 0x100, 6, 0x840
TITLE = "Really? Really!\nReaRea DS\n(c)KADOKAWA"


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = crc >> 1 ^ (0xA001 if crc & 1 else 0)
    return crc


def titles(banner: bytes) -> list[str]:
    return [banner[at:at + SIZE].decode("utf-16-le").rstrip("\0") for at in range(TITLES, TITLES + COUNT * SIZE, SIZE)]


def english(banner: bytes) -> bytes:
    if len(banner) != END or banner[:2] != b"\1\0" or crc16(banner[0x20:END]) != int.from_bytes(banner[2:4], "little"):
        raise ValueError("not the banner this was written for")
    out = bytearray(banner)
    out[TITLES:] = TITLE.encode("utf-16-le").ljust(SIZE, b"\0") * COUNT
    out[2:4] = crc16(out[0x20:END]).to_bytes(2, "little")
    return bytes(out)
