"""gfx.py: redraw the Japanese lettering of data/pt.bin in English, from gfx/*.tsv.

  python -X utf8 tools/gfx.py render [GROUP ..]   gfx/<group>.tsv -> work/gfx/en/*.png and work/gfx/cmp_<group>_N.png
                                                  (original above English, 3x), with every check the build makes
  python -X utf8 tools/gfx.py info 166.32 [..]    size, OBJs and the commonest colours of a cell or screen
  python -X utf8 tools/gfx.py styles              the named styles

gfx/<group>.tsv, one row per piece of text (tab-separated, `#` comments):
  target   ENTRY.CELL (sprite cell, 166.32), ENTRY.CELL-CELL (animation frames, see wave) or ENTRY (screen).
           338 or 762-788: cuts, pt[321..1188]. bk435: picture of data/bk.bin. sp325: notice of data/sp.bin (gfx_sp.py).
           ENTRY.CELL+TWIN+TWIN: cells that show the same tiles in other colours, so they change along (166.32+38)
  rect     x,y,w,h inside the picture; `*` = the whole picture
  style    a name from STYLES, optionally with changes: menu;size=10;align=left
  A line `%name<TAB>base;key=value;..` defines a style for the rest of the file.
  text     English; `|` starts a new line; `\\N` leaves the cleared rect empty

Style keys
  font   regular | bold | extra      size  pixels (em)        lead  line height
  fill, line, line2   text colour, its outline, a second outline outside that: RRGGBB
  w1, w2              outline widths in pixels (may be fractions)
  align  left | centre | right       valign  top | middle      dx, dy   shift in pixels      slant  shear (0.2 = italic)
  erase  how the Japanese goes away before drawing:
           clear      transparent (sprites whose text stands alone)
           rowX       every row of the rect takes the pixel of that row at column X (gradient plates);
                      rowX@C takes column X of the original cell C, when this cell has ink there
           cellC      copies the rect from the original cell C (a clean piece of a sister plate)
           tileWxH@X,Y   repeats the clean W x H pattern found at X,Y of the same picture
           fromE      copies the rect from screen E; fromspN from the original notice spN (nothing transparent in the rect)
           behindN    this bk picture is bkN with figures in front: takes bkN as its rows redraw it, the figures (pixels
                      that differ from the original bkN by more than tol) stay
           RRGGBB     flat colour
           ink=RRGGBB+RRGGBB..   only pixels near these colours (tolerance tol) are filled in from their neighbours
           none
  minx   narrowest horizontal squeeze allowed (default 0.62); a line that needs more is an error
  wave   for `ENTRY.a-b`: every OBJ holds one group of letters; the frames keep their bounce, and OBJs move sideways
         so the English spacing is right
  order  1+2+0: first put the cell's OBJs in this order from left to right (0 = leftmost in the original), for labels
         that share the end of their picture with other cells
  objs   0+1: draw only on these OBJs of the cell (numbers from `info`, 0 = front), for text that lies on a plate other
         cells share; rect then counts from the corner of those OBJs
  wide   give the text part this many pixels (a multiple of 8, also narrower or the same). objs= names the text OBJs of a
         label on a plate, and the plate grows along; without objs= the whole cell is text. The centre stays, shift moves
         it. Tiles shared with other cells are left alone, so this also frees a label from a shared piece.
         plate=keep: only the text grows, over a plate or picture that stays as it is
  hard   0.45: no smooth edges, a pixel covered more than this is solid (palettes without in-between colours)
  rot    turn the text by this many degrees, counter-clockwise
  box    WxH: draw in a box of this size centred on the ink that erase=ink= found (text that moves from frame to frame)
  on     RRGGBB: this sprite text always lies on a plate of this colour, so its edges are blended with it (without on=, a
         transparent pixel becomes solid or stays clear, and thin letters get uneven)
  use    wave: draw into the first N OBJs only and switch the others off (they show tiles another label owns)
The result only uses colours the picture's own palette has.
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import gfx_flat
import gfx_sp
import gfx_survey
import nitrocell
import nitrogfx
import nitromap
from gfx_styles import STYLES

ROOT = Path(__file__).resolve().parents[1]
PT = "data/pt.bin"
FONTS = {"regular": "MPLUSRounded1c-Medium-latin.ttf", "bold": "MPLUSRounded1c-Bold-latin.ttf",
         "extra": "MPLUSRounded1c-ExtraBold-latin.ttf"}
SS = 8  # supersampling
DEFAULTS = {"font": "bold", "size": 11, "lead": 0, "fill": "FFFFFF", "line": "", "line2": "", "w1": 1, "w2": 1,
            "align": "centre", "valign": "middle", "hard": 0, "dx": 0, "dy": 0, "slant": 0, "erase": "clear", "minx": 0.62, "tol": 60,
            "wave": 0, "track": 0, "use": 0, "order": "", "objs": "", "wide": 0, "shift": 0, "plate": "", "rot": 0, "box": "",
            "on": "", "fill_obj": ""}
BK, SP = 10000, 20000   # entry numbers of bk[0] and sp[0] here: data/bk.bin pictures are written bk435, data/sp.bin's sp325
FIRST = {None: 0, "bk": BK, "sp": SP}


@dataclass(frozen=True)
class Row:
    src: str
    entry: int
    cells: tuple[int, ...]      # () for a screen
    rect: tuple[int, int, int, int] | None
    style: dict
    text: str
    twins: tuple[int, ...] = ()     # cells that show the same tiles (a highlighted copy)


def parse_style(spec: str, styles: dict) -> dict:
    name, *changes = spec.split(";")
    out = DEFAULTS | styles[name]
    for c in changes:
        k, v = c.split("=", 1)
        if k not in DEFAULTS:
            raise ValueError(f"unknown style key {k!r}")
        out[k] = v if isinstance(DEFAULTS[k], str) else float(v)
    return out


def read_rows(path: Path) -> list[Row]:
    rows, styles = [], dict(STYLES)
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        src = f"{path.name}:{n}"
        try:
            if line.startswith("%"):
                name, spec = line[1:].split("\t")
                styles[name] = parse_style(spec, styles)
                continue
            target, rect, spec, text = line.split("\t")
            style = parse_style(spec, styles)
            r = None if rect == "*" else tuple(map(int, rect.split(",")))
            if m := re.fullmatch(r"(bk|sp)?(\d+)(?:-(\d+))?", target):
                for e in range(int(m[2]), int(m[3] or m[2]) + 1):
                    rows.append(Row(src, e + FIRST[m[1]], (), r, style, text))
                continue
            m = re.fullmatch(r"(\d+)\.(\d+)(?:-(\d+))?((?:\+\d+)*)", target)
            cells = tuple(range(int(m[2]), int(m[3] or m[2]) + 1))
            twins = tuple(int(c) for c in m[4].split("+") if c)
            rows.append(Row(src, int(m[1]), cells, r, style, text, twins))
        except (ValueError, KeyError, TypeError) as err:
            raise ValueError(f"{src}: {err!r}: {line!r}") from err
    return rows


@lru_cache(maxsize=64)
def font(name: str, size: float):
    return ImageFont.truetype(str(ROOT / "fonts" / FONTS[name]), round(size * SS))


def rgb(hexa: str) -> np.ndarray:
    return np.array([int(hexa[i:i + 2], 16) for i in (0, 2, 4)], float)


def line_mask(text: str, st: dict, max_w: float) -> np.ndarray:
    """Coverage of one line at SS times the size, squeezed to max_w pixels (glyphs only, no outline)."""
    f = font(st["font"], st["size"])
    track = st["track"] * SS
    width = sum(f.getlength(c) + track for c in text) - track if track else f.getlength(text)
    asc, desc = f.getmetrics()
    im = Image.new("L", (max(1, round(width)) + 2 * SS, asc + desc))
    d = ImageDraw.Draw(im)
    if track:
        x = SS
        for c in text:
            d.text((x, 0), c, font=f, fill=255)
            x += f.getlength(c) + track
    else:
        d.text((SS, 0), text, font=f, fill=255)
    if st["slant"]:
        k = st["slant"]
        im = im.transform((im.width + round(k * im.height), im.height), Image.AFFINE,
                          (1, k, -k * im.height * 0.8, 0, 1, 0), Image.BICUBIC)
    a = np.asarray(im)
    cols = np.flatnonzero(a.max(0))
    if len(cols):
        im = im.crop((cols[0], 0, cols[-1] + 1, im.height))
    room = max_w * SS
    if im.width > room:
        if room / im.width < st["minx"]:
            raise ValueError(f"{text!r} needs {im.width / SS:.0f} px, there are {max_w:.0f} (minx {st['minx']})")
        im = im.resize((int(room), im.height), Image.LANCZOS)
    return np.asarray(im)


def grow(mask: np.ndarray, r: float) -> np.ndarray:
    """Dilate a supersampled mask by r pixels (round pen)."""
    r = round(r * SS)
    if r <= 0:
        return mask
    out = np.zeros_like(mask)
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        # horizontal max filter of half width dx, through a running sum of the thresholded mask
        src = np.zeros(mask.shape, bool)
        if abs(dy) < len(mask):
            src[max(0, dy):len(mask) + min(0, dy)] = mask[max(0, -dy):len(mask) - max(0, dy)] > 127
        c = np.pad(np.cumsum(src, axis=1, dtype=np.int32), ((0, 0), (dx + 1, dx)), mode="edge")
        c[:, :dx + 1] = 0
        n = mask.shape[1]
        hit = c[:, 2 * dx + 1:2 * dx + 1 + n] - c[:, :n] > 0
        out |= np.where(hit, 255, 0).astype(out.dtype)
    return out


def down(mask: np.ndarray, w: int, h: int) -> np.ndarray:
    return mask.reshape(h, SS, w, SS).mean((1, 3)) / 255


def layers(text: str, st: dict, w: int, h: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """[(coverage 0..1, colour)] from the outside in."""
    if abs(st["rot"]) == 90:    # a banner read from top to bottom (-90) or bottom to top: laid out along its long side
        return [(np.rot90(cover, int(st["rot"]) // 90), colour) for cover, colour in layers(text, {**st, "rot": 0}, h, w)]
    pad = (st["w1"] if st["line"] else 0) + (st["w2"] if st["line2"] else 0)
    texts = text.split("|")
    lead = st["lead"] or st["size"] * 1.05
    f = font(st["font"], st["size"])
    asc, _ = f.getmetrics()
    cap = -f.getbbox("H", anchor="ls")[1]
    block = (len(texts) - 1) * lead * SS + cap
    top = round(pad * SS) if st["valign"] == "top" else round((h * SS - block) / 2)
    canvas = np.zeros((h * SS, w * SS), np.uint8)
    for i, t in enumerate(texts):
        if not t.strip():
            continue
        m = line_mask(t, st, w - 2 * pad)
        lw = m.shape[1]
        x = {"left": round(pad * SS), "right": w * SS - lw - round(pad * SS)}.get(st["align"], (w * SS - lw) // 2)
        # whole pixels keep the baseline of every label of a class sharp
        x += round(st["dx"] * SS)
        # (not round(): it sends .5 up and down in turn, which makes the gaps between lines uneven)
        y = int(np.floor((top + i * lead * SS) / SS + st["dy"] + 0.5)) * SS + cap - asc
        y0, x0 = max(0, y), max(0, x)
        y1, x1 = min(canvas.shape[0], y + m.shape[0]), min(canvas.shape[1], x + lw)
        part = m[y0 - y:y1 - y, x0 - x:x1 - x]
        if m.sum() > part.sum():
            raise ValueError(f"{t!r} runs out of its {w}x{h} rect")
        canvas[y0:y1, x0:x1] = np.maximum(canvas[y0:y1, x0:x1], part)
    if st["rot"]:
        canvas = np.asarray(Image.fromarray(canvas).rotate(st["rot"], Image.BICUBIC))
    out = []
    if st["line2"]:
        out.append((down(grow(canvas, st["w1"] + st["w2"]), w, h), rgb(st["line2"])))
    if st["line"]:
        out.append((down(grow(canvas, st["w1"]), w, h), rgb(st["line"])))
    out.append((down(canvas, w, h), rgb(st["fill"])))
    if st["hard"]:
        out = [((cover > st["hard"]).astype(cover.dtype), colour) for cover, colour in out]
    return out


class Picture:
    """A cell or screen as palette indices, with what is needed to draw on it."""

    def __init__(self, px: np.ndarray, pal: np.ndarray, sprite: bool, cell_px=None):
        self.px, self.sprite = px.copy(), sprite
        self.cell_px = cell_px          # cell number -> its original pixels
        self.ink_centre = None
        self.pal = pal.astype(float)
        first = 1 if sprite else 0
        self.allowed = np.arange(first, len(pal))

    def rgb(self) -> np.ndarray:
        return self.pal[self.px]

    def nearest(self, colours: np.ndarray) -> np.ndarray:
        flat = colours.reshape(-1, 3)
        uniq, back = np.unique(flat.round().astype(int), axis=0, return_inverse=True)
        d = ((uniq[:, None, :] - self.pal[self.allowed][None]) ** 2 * [0.30, 0.59, 0.11]).sum(2)
        return self.allowed[d.argmin(1)][back.reshape(-1)].reshape(colours.shape[:-1])

    def erase(self, rect, how: str, tol: float):
        x, y, w, h = rect
        at = np.s_[y:y + h, x:x + w]
        if how == "none":
            return
        if how == "clear":
            self.px[at] = 0
        elif m := re.fullmatch(r"row(\d+)(?:@(\d+))?", how):
            src = self.px if m[2] is None else self.cell_px(int(m[2]))
            self.px[at] = src[y:y + h, int(m[1])][:, None]
        elif m := re.fullmatch(r"cell(\d+)", how):
            self.px[at] = self.cell_px(int(m[1]))[at]
        elif m := re.fullmatch(r"tile(\d+)x(\d+)@(\d+),(\d+)", how):
            tw, th, tx, ty = map(int, m.groups())
            yy, xx = np.mgrid[y:y + h, x:x + w]
            self.px[at] = self.px[ty + (yy - ty) % th, tx + (xx - tx) % tw]
        elif m := re.fullmatch(r"fromsp(\d+)", how):
            self.px[at] = self.nearest(gfx_sp.canvas(load(SP + int(m[1])))[at].astype(float))
        elif m := re.fullmatch(r"from(\d+)", how):
            e = gfx_survey.entry(PT, int(m[1]))
            other = nitrogfx.palette(e[nitrogfx.sections(e)["RLCN"]:]).astype(float)
            self.px[at] = self.nearest(other[nitrogfx.Tiles(e).screen()[at]])
        elif how.startswith("ink="):
            cols = self.rgb()[at]
            ink = np.zeros((h, w), bool)
            for c in how[4:].split("+"):
                ink |= np.abs(cols - rgb(c)).max(2) <= tol
            if ink.any():
                yy, xx = np.nonzero(ink)
                self.ink_centre = (x + (xx.min() + xx.max() + 1) / 2, y + (yy.min() + yy.max() + 1) / 2)
                self.fill_from_neighbours(at, ink)
        else:
            self.px[at] = self.nearest(rgb(how)[None])[0]

    def fill_from_neighbours(self, at, ink):
        """Grow the clean pixels into the ink, averaging, then snap to the palette."""
        cols = self.rgb()[at]
        todo = ink.copy()
        while todo.any():
            total, n = np.zeros_like(cols), np.zeros(todo.shape)
            known = ~todo
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                k = np.zeros_like(known)
                c = np.zeros_like(cols)
                ys, yd = (slice(max(0, -dy), k.shape[0] - max(0, dy)), slice(max(0, dy), k.shape[0] - max(0, -dy)))
                xs, xd = (slice(max(0, -dx), k.shape[1] - max(0, dx)), slice(max(0, dx), k.shape[1] - max(0, -dx)))
                k[yd, xd], c[yd, xd] = known[ys, xs], cols[ys, xs]
                total += c * k[..., None]
                n += k
            edge = todo & (n > 0)
            if not edge.any():
                raise ValueError("nothing but ink in the rect: use another erase")
            cols[edge] = total[edge] / n[edge][:, None]
            todo &= ~edge
        new = self.nearest(cols)
        px = self.px[at]
        px[ink] = new[ink]
        self.px[at] = px

    def draw(self, rect, text: str, st: dict):
        if st["box"]:       # WxH box centred on the ink that was erased
            if self.ink_centre is None:
                raise ValueError("box= needs erase=ink=.. to find some ink")
            w, h = map(int, st["box"].split("x"))
            rect = (round(self.ink_centre[0] - w / 2), round(self.ink_centre[1] - h / 2), w, h)
            if rect[0] < 0 or rect[1] < 0 or rect[0] + w > self.px.shape[1] or rect[1] + h > self.px.shape[0]:
                raise ValueError(f"the box {rect} leaves the picture")
        x, y, w, h = rect
        at = np.s_[y:y + h, x:x + w]
        px = self.px[at]
        cols = self.pal[px]
        seen = px != 0 if self.sprite else np.ones(px.shape, bool)
        if st["on"]:
            cols = np.where(seen[..., None], cols, rgb(st["on"]))
            seen = np.ones(px.shape, bool)
        changed = np.zeros(px.shape, bool)
        for cover, colour in layers(text, st, w, h):
            solid = np.where(seen, cover, np.where(cover >= 0.5, 1.0, 0.0))  # a sprite edge is there or not
            hit = solid > (0.12 if st["on"] else 0.02)
            cols = np.where(hit[..., None], cols * (1 - solid[..., None]) + colour * solid[..., None], cols)
            seen |= hit
            changed |= hit
        new = self.nearest(cols)
        self.px[at] = np.where(changed, new, px)


def split_groups(text: str, n: int, st: dict) -> list[str]:
    """Letters shared out over n OBJs as evenly as their widths allow, spaces staying with the letter before."""
    f = font(st["font"], st["size"])
    parts = re.findall(r"\S\s*", text)
    if len(parts) < n:
        return parts + [""] * (n - len(parts))
    width = [f.getlength(p) for p in parts]
    best = {(0, 0): (0.0, None)}
    for i in range(1, len(parts) + 1):
        for k in range(1, min(i, n) + 1):
            best[i, k] = min(((max(best[j, k - 1][0], sum(width[j:i])), j) for j in range(k - 1, i) if (j, k - 1) in best),
                             key=lambda v: v[0], default=(1e9, 0))
    out, i = [], len(parts)
    for k in range(n, 0, -1):
        j = best[i, k][1]
        out.append("".join(parts[j:i]))
        i = j
    return out[::-1]


def palette_of(entry: int, data: bytes) -> np.ndarray:
    s = nitrogfx.sections(data)
    if "RLCN" in s:
        return nitrogfx.palette(data[s["RLCN"]:])
    return nitrogfx.palette(gfx_survey.entry(PT, gfx_survey.PALETTE_OF[entry]))


def draw_wave(t: nitrogfx.Tiles, frames, row: Row, pal: np.ndarray):
    """Bouncing headline: the OBJs of all frames share their tiles. OBJ k (left to right) gets letter group k."""
    st = row.style
    base = sorted(frames[0], key=lambda o: o.x)
    if not all(sorted(o.tile for o in f) == sorted(o.tile for o in base) for f in frames):
        raise ValueError(f"{row.src}: the frames don't share their tiles")
    middle = (min(o.x for o in base) + max(o.x + o.w for o in base)) / 2     # of the original label, also with use=
    if st["use"]:       # the rest of the OBJs show tiles that another label owns: switch them off
        spare = {o.tile for o in base[int(st["use"]):]}
        base = base[:int(st["use"])]
        for objs in frames:
            for o in objs:
                if o.tile in spare:
                    t.hide(o)
        frames = [[o for o in objs if o.tile not in spare] for objs in frames]
    groups = split_groups(row.text, len(base), st)
    f = font(st["font"], st["size"])
    pad = (st["w1"] if st["line"] else 0) + (st["w2"] if st["line2"] else 0)
    pen, where = 0.0, {}
    for o, g in zip(base, groups):
        pic = Picture(np.zeros((o.h, o.w), np.uint8), pal if t.bpp == 8 else pal[o.pal * 16:o.pal * 16 + 16], True)
        if g.strip():
            pic.draw((0, 0, o.w, o.h), g.strip(), st | {"align": "left"})
        t.write(o.tile * 128, pic.px)
        where[o.tile] = pen
        width = (f.getlength(g.strip()) / SS) or 1
        squeeze = min(1, (o.w - 2 * pad) / width)      # draw() narrows a group that is wider than its OBJ
        pen += f.getlength(g) / SS * squeeze + (st["track"] * len(g))
    left = middle - (pen + 2 * pad) / 2
    for objs in frames:
        for o in objs:
            t.move(o, round(left + where[o.tile]) if groups[[b.tile for b in base].index(o.tile)].strip() else o.x)


def picked(r: Row, count: int = 0) -> list[int]:
    """The OBJ numbers of objs=; without objs= all `count` of them."""
    return [int(k) for k in r.style["objs"].split("+")] if r.style["objs"] else list(range(count))


def part_of(objs, r: Row):
    """The OBJs a row draws on: all, or those of objs=. After wide= the text OBJs are the first ones of the cell."""
    if not r.style["objs"]:
        return objs
    if not r.style["wide"]:
        return [objs[k] for k in picked(r)]
    out, left = [], int(r.style["wide"])
    for o in objs:
        if left <= 0:
            break
        out.append(o)
        left -= o.w
    return out


def reorder(t: nitrogfx.Tiles, objs, order: list[int]):
    """Line the OBJs of a one-row label up in a new order (numbers count from the left in the original)."""
    base = sorted(objs, key=lambda o: o.x)
    x = base[0].x
    for k in order:
        t.move(base[k], x)
        x += base[k].w


def load(entry: int) -> bytes:
    if entry >= SP:
        return gfx_survey.entry("data/sp.bin", entry - SP)
    return gfx_survey.entry("data/bk.bin", entry - BK) if entry >= BK else gfx_survey.entry(PT, entry)


def is_flat(entry: int) -> bool:
    return entry >= gfx_flat.FIRST_CUT


def flat_picture(entry: int, data: bytes, rows=()) -> Picture:
    if entry >= BK:
        extra = [rgb(r.style[k]) for r in rows for k in ("fill", "line", "line2") if r.style[k]]
        if entry >= SP:
            return Picture(*gfx_sp.read(data, extra), True)
        px, pal = gfx_flat.read_bk(data, extra)
        return Picture(px, pal, False)
    px, pal = gfx_flat.read_cut(entry, data)
    return Picture(px, pal, tuple(pal[0]) == (0, 255, 0))


def redraw_behind(pic: Picture, rect, base: int, row: Row, errors: list[str]) -> None:
    """erase=behindN: pic is bkN with figures standing in front. Take bkN's redrawn pixels, except where a figure stands."""
    x, y, w, h = rect
    at = np.s_[y:y + h, x:x + w]
    data = load(base)
    rows = [r for r in read_rows(ROOT / "gfx" / row.src.split(":")[0]) if r.entry == base]
    was = flat_picture(base, data).rgb().astype(int)
    now = flat_picture(base, redraw_flat(base, data, rows, errors)).rgb().astype(int)
    figure = np.abs(pic.rgb().astype(int) - was).max(2) > row.style["tol"]
    figure = without_holes(figure)[at]
    put = (now != was).any(2)[at] & ~figure
    px = pic.px[at]
    px[put] = pic.nearest(now[at][put].astype(float)[None])[0]


def without_holes(mask: np.ndarray) -> np.ndarray:
    """mask with its holes filled in: what can't be reached from the top edge, going up, down, left and right."""
    out = np.zeros_like(mask)
    out[0] = ~mask[0]
    while True:
        grown = out.copy()
        grown[1:] |= out[:-1]
        grown[:-1] |= out[1:]
        grown[:, 1:] |= out[:, :-1]
        grown[:, :-1] |= out[:, 1:]
        grown &= ~mask
        if (grown == out).all():
            return ~out
        out = grown


def redraw_flat(entry: int, data: bytes, rows: list[Row], errors: list[str]) -> bytes:
    pic = flat_picture(entry, data, rows)
    old = pic.rgb().astype(int)
    for r in rows:
        try:
            rect = r.rect or (0, 0, pic.px.shape[1], pic.px.shape[0])
            pic.ink_centre = None
            if m := re.fullmatch(r"behind(\d+)", r.style["erase"]):
                redraw_behind(pic, rect, BK + int(m[1]), r, errors)
            else:
                pic.erase(rect, r.style["erase"], r.style["tol"])
            if r.text != "\\N":
                pic.draw(rect, r.text, r.style)
        except ValueError as err:
            errors.append(f"{r.src} ({name_of(entry)}): {err}")
    try:
        if entry >= SP:
            return gfx_sp.write(data, pic.rgb().astype(np.uint8))
        if entry >= BK:
            return gfx_flat.write_bk(data, old, pic.rgb().astype(int))
        return gfx_flat.write_cut(data, pic.px)
    except ValueError as err:
        errors.append(f"{name_of(entry)}: {err}")
        return data


def redraw_map(entry: int, rows: list[Row], out: dict[int, bytes], errors: list[str]) -> None:
    """A picture shown through a tile map: its entry and its tile sheet both go into out."""
    sheet = nitromap.SHEET_OF[entry]
    data = out.get(sheet, load(sheet))
    own = data if entry == sheet else out.get(entry, load(entry))
    pic = Picture(nitromap.read(own, data), palette_of(sheet, data), False)
    if nitrogfx.Tiles(data).bpp == 4:
        pic.allowed = np.arange(1, 16)      # one palette is all these maps use
    draw_rows(pic, rows, errors)
    others = [out.get(e, load(e)) for e in {sheet, *nitromap.SHEET_OF} - {entry}
              if nitromap.SHEET_OF.get(e, e) == sheet and nitromap.map_at(load(e))]
    try:
        out[entry], out[sheet] = nitromap.write(entry, own, data, others, pic.px)
    except ValueError as err:
        errors.append(str(err))


def draw_rows(pic: Picture, rows: list[Row], errors: list[str]) -> None:
    for r in rows:
        try:
            rect = r.rect or (0, 0, pic.px.shape[1], pic.px.shape[0])
            pic.erase(rect, r.style["erase"], r.style["tol"])
            if r.text != "\\N":
                pic.draw(rect, r.text, r.style)
        except ValueError as err:
            errors.append(f"{r.src}: {err}")


def name_of(entry: int) -> str:
    return f"sp{entry - SP}" if entry >= SP else f"bk{entry - BK}" if entry >= BK else str(entry)


def redraw(rows: list[Row]) -> dict[int, bytes]:
    """entry -> new decompressed bytes. Raises on anything that doesn't fit or changes a picture no row names."""
    by_entry = defaultdict(list)
    for r in rows:
        by_entry[r.entry].append(r)
    out, errors = {}, []
    for entry, rs in sorted(by_entry.items()):
        data = load(entry)
        if entry in nitromap.SHEET_OF:
            redraw_map(entry, rs, out, errors)
            continue
        if is_flat(entry):
            out[entry] = redraw_flat(entry, data, rs, errors)
            continue
        original = data
        for r in rs:
            if r.style["wide"]:
                try:
                    text = picked(r, len(nitrogfx.Tiles(data).cells()[r.cells[0]]))
                    data = nitrocell.widen(data, [*r.cells, *r.twins], text, int(r.style["wide"]), int(r.style["shift"]),
                                           r.style["plate"] == "keep")
                except ValueError as err:
                    errors.append(f"{r.src}: {err}")
            elif r.style["shift"] and r.cells:
                data = nitrocell.shift(data, [*r.cells, *r.twins], int(r.style["shift"]))
            if r.style["fill_obj"] and r.cells:
                fx, fy, fw, fh, fidx = map(int, r.style["fill_obj"].split(","))
                data = nitrocell.add_solid(data, [*r.cells, *r.twins], fx, fy, fw, fh, fidx)
        t, pal = nitrogfx.Tiles(data), palette_of(entry, data)
        if t.is_screen:
            pic = Picture(t.screen(), pal, False)
            draw_rows(pic, rs, errors)
            t.set_screen(pic.px)
        else:
            cells = t.cells()
            for r in rs:
                if r.style["order"]:
                    for c in r.cells + r.twins:
                        reorder(t, cells[c], [int(k) for k in r.style["order"].split("+")])
            cells = t.cells()
            named, want = set(), {}
            for r in rs:
                named.update(r.cells + r.twins)
                try:
                    if r.style["wave"]:
                        draw_wave(t, [cells[c] for c in r.cells], r, pal)
                        continue
                    for c in r.cells:
                        objs = part_of(cells[c], r)
                        px, bank, _, _ = t.cell(objs)
                        banks = {o.pal for o in objs}
                        if t.bpp == 4 and len(banks) > 1 and r.rect is None:
                            raise ValueError(f"cell {c} mixes palettes {banks}: give a rect")
                        b = 0
                        if t.bpp == 4:
                            x, y, w, h = r.rect or (0, 0, px.shape[1], px.shape[0])
                            used = Counter(bank[y:y + h, x:x + w][px[y:y + h, x:x + w] > 0].tolist())
                            b = used.most_common(1)[0][0] if used else objs[0].pal
                        pic = Picture(px, pal if t.bpp == 8 else pal[b * 16:b * 16 + 16], True,
                                      lambda n: nitrogfx.Tiles(data).cell(cells[n])[0])
                        rect = r.rect or (0, 0, px.shape[1], px.shape[0])
                        pic.erase(rect, r.style["erase"], r.style["tol"])
                        if r.text != "\\N":
                            pic.draw(rect, r.text, r.style)
                        t.set_cell(objs, pic.px, rect=rect)
                        want[c] = t.cell(cells[c])[0]
                except ValueError as err:
                    errors.append(f"{r.src}: {err}")
            after = nitrogfx.Tiles(bytes(t.entry))
            before = nitrogfx.Tiles(original)
            old_cells = before.cells()
            for c, objs in enumerate(cells):
                if not objs:
                    continue
                now = after.cell(objs)[0]
                if c in want and not np.array_equal(now, want[c]):
                    errors.append(f"{entry}.{c}: shares tiles with another redrawn cell")
                elif c not in named and not np.array_equal(now, before.cell(old_cells[c])[0]):
                    errors.append(f"{entry}.{c}: changed although no row names it (shared tiles)")
        out[entry] = bytes(t.entry)
    if errors:
        raise ValueError("\n".join(errors))
    return out


def all_rows(groups=None) -> list[Row]:
    files = [f for f in sorted((ROOT / "gfx").glob("*.tsv")) if f.stem != "credits"]    # tools/credits.py reads that one
    if groups:
        files = [f for f in files if f.stem in groups]
        if len(files) != len(groups):
            sys.exit(f"no such group in gfx/: {set(groups) - {f.stem for f in files}}")
    return [r for f in files for r in read_rows(f)]


def pictures(entry: int, data: bytes, new=None):
    """name -> RGB image of an entry, transparent pixels in green. new: redrawn entries, for a map's tile sheet."""
    if entry in nitromap.SHEET_OF:
        sheet = nitromap.SHEET_OF[entry]
        bank = (new or {}).get(sheet) or load(sheet)
        return {f"{entry}": gfx_survey.rgb(nitromap.read(data, bank)[:192], palette_of(sheet, bank))}
    if entry >= SP:
        return {name_of(entry): Image.fromarray(gfx_sp.canvas(data))}
    if entry >= BK:
        return {name_of(entry): Image.fromarray(gfx_survey.tex4x4(data))}
    if is_flat(entry):
        return {name_of(entry): Image.fromarray(flat_picture(entry, data).rgb().astype(np.uint8))}
    t, pal = nitrogfx.Tiles(data), palette_of(entry, data)
    if t.is_screen:
        return {f"{entry}": gfx_survey.rgb(t.screen(), pal)}
    out = {}
    for c, objs in enumerate(t.cells()):
        if objs:
            px, bank, _, _ = t.cell(objs)
            im = np.asarray(gfx_survey.rgb(px, pal, bank if t.bpp == 4 else None)).copy()
            im[px == 0] = (0, 150, 0)
            out[f"{entry}.{c}"] = Image.fromarray(im)
    return out


def compare(group: str, rows: list[Row], new: dict[int, bytes], zoom=2, width=1280, height=1500):
    """Original above English for every picture a row names."""
    names = []
    for r in rows:
        names += [f"{r.entry}.{c}" for c in (r.cells[:1] + r.cells[4:5] if r.style["wave"] else r.cells) + r.twins] or [
            name_of(r.entry)]
    names = list(dict.fromkeys(names))
    old_pics, new_pics = {}, {}
    for e in {r.entry for r in rows}:
        old_pics |= pictures(e, load(e))
        new_pics |= pictures(e, new[e], new)
    en = ROOT / "work/gfx/en"
    en.mkdir(parents=True, exist_ok=True)
    sheet, d, x, y, line, n = None, None, 0, 0, 0, 0

    def save():
        if sheet:
            path = ROOT / f"work/gfx/cmp_{group}_{n}.png"
            sheet.save(path)
            print(path.relative_to(ROOT).as_posix())

    for name in names:
        a, b = old_pics[name], new_pics[name]
        b.save(en / f"pt_{name}.png")
        w, h = max(a.width, b.width) * zoom, (a.height + b.height) * zoom + 14
        if sheet is not None and x + w > width:
            x, y, line = 0, y + line + 4, 0
        if sheet is None or y + h > height:
            save()
            n += sheet is not None
            sheet = Image.new("RGB", (width, height), (90, 0, 90))
            d = ImageDraw.Draw(sheet)
            x = y = line = 0
        d.text((x, y), name, fill=(255, 255, 0))
        sheet.paste(a.resize((a.width * zoom, a.height * zoom), Image.NEAREST), (x, y + 11))
        sheet.paste(b.resize((b.width * zoom, b.height * zoom), Image.NEAREST), (x, y + 13 + a.height * zoom))
        x, line = x + w + 6, max(line, h)
    save()


def info(target: str):
    entry, _, cell = target.partition(".")
    kind = entry[:2] if entry[:2] in FIRST else None
    if kind or is_flat(int(entry)):
        n = int(entry[2:] if kind else entry) + FIRST[kind]
        pic = flat_picture(n, load(n))
        print(target, "flat", pic.px.shape[::-1], "transparent colour 0" if pic.sprite else "")
        for i, k in Counter(pic.px.reshape(-1).tolist()).most_common(14):
            print(f"  {''.join('%02X' % int(v) for v in pic.pal[i])} x{k}")
        return
    data = gfx_survey.entry(PT, int(entry))
    t, pal = nitrogfx.Tiles(data), palette_of(int(entry), data)
    if t.is_screen:
        q = t.screen()
        print(target, "screen", q.shape[::-1])
    else:
        objs = t.cells()[int(cell)]
        px, bank, x, y = t.cell(objs)
        q = px + bank.astype(int) * 16 * (t.bpp == 4) if t.bpp == 4 else px.astype(int)
        print(target, "cell", px.shape[::-1], "at", (x, y), f"{t.bpp}bpp", "objs",
              [(o.x - x, o.y - y, o.w, o.h, o.tile, o.pal) for o in objs])
        q = q[px > 0]
    for i, n in Counter(q.reshape(-1).tolist()).most_common(14):
        print(f"  {i:3d} {''.join('%02X' % v for v in pal[i])} x{n}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cmd, *args = sys.argv[1:] or ["-h"]
    if cmd == "render":
        for g in args or [f.stem for f in sorted((ROOT / "gfx").glob("*.tsv"))]:
            rows = all_rows([g])
            try:
                compare(g, rows, redraw(rows))
            except ValueError as err:
                sys.exit(f"{g}:\n{err}")
    elif cmd == "info" and args:
        for a in args:
            info(a)
    elif cmd == "styles":
        for name, st in STYLES.items():
            print(name, st)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
