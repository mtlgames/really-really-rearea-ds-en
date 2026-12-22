"""gfx_survey.py: every picture of pt.bin, pr.bin and bk.bin as PNG, to find Japanese drawn as graphics.

  python -X utf8 tools/gfx_survey.py pt     work/gfx/jp/pt_NNN.png (screens), pt_NNN_cCC.png (sprite cells)
  python -X utf8 tools/gfx_survey.py cuts   work/gfx/jp/cut_NNNN.png (pt[321..1188]: palette + 8bpp rows)
  python -X utf8 tools/gfx_survey.py bk     work/gfx/jp/bk_NNN.png
  python -X utf8 tools/gfx_survey.py sp     work/gfx/jp/sp_NNN.png (characters without faces; from 318 on the notices)
  python -X utf8 tools/gfx_survey.py sheets NAME GLOB [--cell WxH]   contact sheets work/gfx/sheets/NAME_N.png

Sprite palettes live in separate entries that code picks; --pal N draws every sprite with pt[N] (default 1189).
"""
import argparse
from functools import lru_cache
from pathlib import Path

import ndspy.rom
import numpy as np
from PIL import Image, ImageDraw

import archive
import nitrogfx

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom" / "Really Really! - ReaRea DS (Japan).nds"
OUT = ROOT / "work/gfx/jp"
# Sprite bank -> palette entry. Banks and palettes are stored in the same order; found by which palette makes each bank
# coherent, then checked by eye for the banks with text.
PALETTE_OF = {
    153: 1189, 154: 1190, 155: 1191, 156: 1192, **{157 + k: 1193 + k for k in range(8)}, 165: 1201, 166: 1203, 167: 1204,
    168: 1205, 169: 1206, 170: 1207, 171: 1208, 172: 1209, 173: 1210, 174: 1211, 175: 1212, 176: 1213, 177: 1214,
    178: 1215, 179: 1216, 180: 1217, 181: 1218, 182: 1218, 183: 1218, 223: 1237, 224: 1238, 225: 1239, 226: 1240,
    227: 1241, 228: 1242, 229: 1242, 231: 1243, 232: 1244, 233: 1245, 234: 1246, 235: 1247, 236: 1247, 237: 1248,
    238: 1249, 239: 1250, **{240 + k: 1251 + k for k in range(20)}, 268: 1271, 269: 1272,
    **{270 + k: 1273 + k for k in range(25)}, 295: 1298, 296: 1298, 297: 1298, 298: 1299, 299: 1300, 300: 1301,
    301: 1302, 302: 1303, 303: 1304, 304: 1305, 305: 1306, 306: 1307, 307: 1308, 308: 1309, 309: 1310, 310: 1311,
    311: 1312, 312: 1313, 313: 1313,
}


@lru_cache(maxsize=1)
def rom():
    r = ndspy.rom.NintendoDSRom(ROM.read_bytes())
    return r, bytes(r.loadArm9().sections[0].data)


@lru_cache(maxsize=8)
def raw_entries(name: str) -> list[bytes]:
    r, arm9 = rom()
    return archive.unpack_archive(arm9, bytes(r.getFileByName(name)), archive.ARCHIVES[name])


@lru_cache(maxsize=64)
def entry(name: str, i: int) -> bytes:
    raw = raw_entries(name)[i]
    return archive.lz10_decompress(raw) if raw[0] == 0x10 else raw


def rgb(px: np.ndarray, pal: np.ndarray, bank=None) -> Image.Image:
    idx = px.astype(int) if bank is None else px + bank.astype(int) * 16
    full = np.zeros((max(256, idx.max() + 1), 3), np.uint8)
    full[:len(pal)] = pal[:len(full)]
    return Image.fromarray(full[idx], "RGB")


def dump_pt(pal_entry: int | None):
    for i in range(321):
        ext = nitrogfx.palette(entry("data/pt.bin", pal_entry or PALETTE_OF.get(i, 1189)))
        e = entry("data/pt.bin", i)
        s = nitrogfx.sections(e)
        if "RGCN" not in s:
            continue
        t = nitrogfx.Tiles(e)
        pal = nitrogfx.palette(e[s["RLCN"]:]) if "RLCN" in s else ext
        if t.is_screen:
            rgb(t.screen(), pal).save(OUT / f"pt_{i:03d}.png")
        elif "RECN" in s:
            for c, objs in enumerate(t.cells()):
                if objs:
                    px, bank, _, _ = t.cell(objs)
                    rgb(px, pal, bank if t.bpp == 4 else None).save(OUT / f"pt_{i:03d}_c{c:02d}.png")


def dump_cuts():
    for i in range(321, 1189):
        e = entry("data/pt.bin", i)
        raw = np.frombuffer(e, "<u2", 256).astype(int)
        pal = (np.stack([raw & 31, raw >> 5 & 31, raw >> 10 & 31], 1) * 255 // 31).astype(np.uint8)
        body = np.frombuffer(e, np.uint8, offset=512)
        w = 128
        rgb(body[:len(body) // w * w].reshape(-1, w), pal).save(OUT / f"cut_{i:04d}.png")


def tex4x4(e: bytes, w: int = 256, h: int = 192, clear=(0, 0, 0)) -> np.ndarray:
    """RGB of a bk.bin entry. At 0x400: u32 count, then the offsets (from 0x400) of the colours, of one u16 per 4x4 block
    (mode, colour offset) and of the 2-bit pixels."""
    n = w * h // 16
    _, at, cut = (int(v) for v in np.frombuffer(e, "<u4", 3, 0x400))
    cut += 0x400
    raw = np.frombuffer(e, "<u2", (cut - 0x400 - at) // 2, 0x400 + at).astype(int)
    pal = np.stack([raw & 31, raw >> 5 & 31, raw >> 10 & 31], 1) * 255 // 31
    pal = np.concatenate([pal, np.zeros((8, 3), int)])
    info = np.frombuffer(e, "<u2", n, cut).astype(int)
    bits = np.frombuffer(e, "<u4", n, cut + n * 2).astype(np.int64)
    base = np.minimum((info & 0x3FFF) * 2, len(pal) - 4)
    c = np.stack([pal[base + k] for k in range(4)], 1)
    mode = info >> 14
    c[mode == 1, 2] = (c[mode == 1, 0] + c[mode == 1, 1]) // 2
    c[mode == 1, 3] = clear
    c[mode == 0, 3] = clear
    a, b = c[mode == 3, 0].copy(), c[mode == 3, 1].copy()
    c[mode == 3, 2], c[mode == 3, 3] = (a * 5 + b * 3) // 8, (a * 3 + b * 5) // 8
    px = np.stack([c[np.arange(n), bits >> 2 * k & 3] for k in range(16)], 1).reshape(h // 4, w // 4, 4, 4, 3)
    return px.transpose(0, 2, 1, 3, 4).reshape(h, w, 3).astype(np.uint8)


def dump_bk():
    for i in range(len(raw_entries("data/bk.bin"))):
        Image.fromarray(tex4x4(entry("data/bk.bin", i))).save(OUT / f"bk_{i:03d}.png")


def dump_sp():
    """Characters without their faces (the second piece list), and the notices behind them."""
    import gfx_sp       # it imports this module
    for i in range(len(raw_entries("data/sp.bin"))):
        Image.fromarray(gfx_sp.canvas(entry("data/sp.bin", i), faces=True)).save(OUT / f"sp_{i:03d}.png")


def sheets(name: str, glob: str, cell: str):
    cw, ch = map(int, cell.split("x"))
    files = sorted(OUT.glob(glob))
    cols, rows = 1280 // (cw + 4), 1200 // (ch + 14)
    out = ROOT / "work/gfx/sheets"
    out.mkdir(parents=True, exist_ok=True)
    for n in range(0, len(files), cols * rows):
        sheet = Image.new("RGB", (cols * (cw + 4), rows * (ch + 14)), (90, 0, 90))
        d = ImageDraw.Draw(sheet)
        for k, f in enumerate(files[n:n + cols * rows]):
            y, x = divmod(k, cols)
            im = Image.open(f)
            im.thumbnail((cw, ch), Image.LANCZOS)
            sheet.paste(im, (x * (cw + 4), y * (ch + 14) + 12))
            d.text((x * (cw + 4) + 1, y * (ch + 14)), f.stem, fill=(255, 255, 0))
        path = out / f"{name}_{n // (cols * rows)}.png"
        sheet.save(path)
        print(path.relative_to(ROOT).as_posix(), len(files[n:n + cols * rows]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["pt", "cuts", "bk", "sp", "sheets"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--pal", type=int)
    ap.add_argument("--cell", default="256x192")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.what == "pt":
        dump_pt(a.pal)
    elif a.what == "cuts":
        dump_cuts()
    elif a.what == "bk":
        dump_bk()
    elif a.what == "sp":
        dump_sp()
    else:
        sheets(*a.args, a.cell)


if __name__ == "__main__":
    main()
