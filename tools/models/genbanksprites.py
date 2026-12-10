#!/usr/bin/env python3
"""Build the bank's sprite sheets out of the OSRS cache: Old School's bank, interface 12.

    python tools/models/genbanksprites.py [--content DIR] [--cache DIR]

--content is the content checkout to write into (default: ../../content beside this tool, the main
checkout's). --cache is the OSRS cache (default caches/osrs-2746, the cache interface 12 and its
client scripts were decoded from - see "Claude outputs/osrs-bank-plan.md", phase 4).

Every sprite is lifted from the OSRS sprite index (idx8) on its full canvas, so the offsets the
cache gives it are kept, and pasted into a tile of its sheet. content/sprites/meta/<sheet>.opt
gives the packer (Engine-TS tools/pack/sprite/media.ts) the tile size it slices the strip back
into, so THE ORDER OF EACH SHEET BELOW IS THE SPRITE INDEX: content/tools/genbank*.py name tiles as
`sheet,index`, and those numbers have to match.

WHERE EACH SPRITE COMES FROM (interface 12 and the client scripts it runs, osrs-2746)
  - the frame: script 228 (Old School's "steelborder", called by the bank's onLoad, script 274).
    Backing 297 tiled 1px inside the window; corners 310..313 (25x30); edges 172 left, 315 right,
    314 top, 173 bottom, each a 36x36 tile whose six-pixel bar sits at rows/cols 15..20; and 2546,
    the rule under the title, the same shape. Close button 535, lit 536.
  - the tab row: script 506 and 508. A tab is 1077, 1078 under the mouse, 1079 when it is the one
    on show (no bottom edge, so it opens into the items). "All" is 1081 (infinity), the new-tab cell
    is 1082 (+), both 36x32.
  - the bottom bar: 170 / 179 (unlit / lit button), 2820 / 2821 (rearrange: swap / insert, script
    287), 2822 (withdraw as note), 1043 search, 1342 placeholders, 1041 / 1042 deposit inventory /
    worn. Search is 46 wide in interface 12 (component 42), so it gets a 46x36 cut of 170.
  - the side column: 7418, the incinerator (script 5300). The wrench at the top left is 4543
    (script 3276); 2521 is the tutorial's "?".
  - the settings menu: 8379 / 8380, the cross and the tick of its checkboxes (scripts 1431 and
    friends); its wide buttons are the 9-slice boxes 1141..1149 (grey) and 1150..1158 (red) that
    scripts 835 / 836 lay out, baked here to the sizes genbankextras.py draws.

Magenta (0xFF00FF) is the packer's transparent colour, so any source pixel that happens to be
exactly magenta is nudged to 0xFE00FE - invisible to the eye, and not a hole. A sheet past 255
colours is quantized here, not by the packer, so what is committed is what is drawn.

The sheets are committed, so a normal build never touches the OSRS cache. Run this only when a
sheet needs changing.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))          # the LostCityServer working copy
KEY = (255, 0, 255)

# ---- the sheets. name -> (tile w, tile h, [(source, what), ...]). A source is an OSRS sprite id,
# or a ('nine', first id, w, h) box baked from a 9-slice, or ('cut', id, w) - a sprite cut down the
# middle and spread to w wide.
SHEETS = {
    'bankbuttons': (36, 36, [
        (170, 'button background, unlit'),
        (179, 'button background, lit'),
        (2820, 'rearrange: swap'),
        (2821, 'rearrange: insert'),
        (2823, 'withdraw as: item - UNUSED, the withdraw-as button is one toggle showing the note'),
        (2822, 'withdraw as: note'),
        (1043, 'search'),
        (1041, 'deposit inventory'),
        (1042, 'deposit worn items'),
        (1342, 'placeholders: the padlock'),
        (7418, 'the incinerator'),
    ]),
    'bankframe': (36, 36, [
        (172, 'frame: left edge'),
        (315, 'frame: right edge'),
        (314, 'frame: top edge'),
        (173, 'frame: bottom edge'),
        (2546, 'frame: the rule under the title'),
    ]),
    'bankcorner': (25, 30, [
        (310, 'frame: top left'),
        (311, 'frame: top right'),
        (312, 'frame: bottom left'),
        (313, 'frame: bottom right'),
    ]),
    'bankbacking': (88, 60, [
        (297, 'the window backing, tiled'),
    ]),
    'bankclose': (26, 23, [
        (535, 'close'),
        (536, 'close, under the mouse'),
    ]),
    'banktab': (41, 40, [
        (1077, 'tab'),
        (1078, 'tab, under the mouse'),
        (1079, 'tab, on show'),
    ]),
    'banktabicon': (36, 32, [
        (1081, 'All: infinity'),
        (1082, 'the new-tab cell: +'),
    ]),
    'bankmenu': (21, 21, [
        (4543, 'settings: the wrench'),
        (2521, 'tutorial: ? - not drawn yet'),
    ]),
    'bankcheck': (17, 17, [
        (8379, 'checkbox: off'),
        (8380, 'checkbox: on'),
    ]),
    'banksearchbg': (46, 36, [
        (('cut', 170, 46), 'search button, unlit'),
        (('cut', 179, 46), 'search button, lit'),
    ]),
    'bankwide': (205, 36, [
        (('nine', 1141, 205, 36), 'settings button, grey'),
        (('nine', 1150, 205, 36), 'settings button, red'),
    ]),
    'bankfillbtn': (193, 30, [
        (('nine', 1141, 193, 30), 'Fill, grey'),
        (('nine', 1150, 193, 30), 'Fill, red'),
    ]),
    'bankoption': (112, 24, [
        (('nine', 1141, 112, 24), 'tab display option, grey'),
        (('nine', 1150, 112, 24), 'tab display option, red'),
    ]),
    # The quantity buttons of the furnace's jewellery windows (interfaces 446 and 6): script 2929 asks
    # script 2932 for one, which draws it with 198 (unselected: fill 897, border 921..928) or 208
    # (selected: fill 1040, border 929..936). Both are 37 x 37. content tools/genjewellery.py uses them.
    'makequantity': (37, 37, [
        (('box', 897, 921, 37, 37), 'quantity button'),
        (('box', 1040, 929, 37, 37), 'quantity button, selected'),
    ]),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', default=os.path.join(ROOT, 'content'))
    ap.add_argument('--cache', default=os.path.join(ROOT, 'caches', 'osrs-2746'))
    ap.add_argument('--only', default=None, help='comma-separated sheet names')
    a = ap.parse_args()

    sys.path.insert(0, HERE)
    from osrsif import Cache
    from PIL import Image

    cache = Cache(a.cache)

    def sprite(gid):
        return cache.sprite(gid)        # the full canvas, transparent as KEY

    def nine(first, w, h):
        """A w x h box from a 9-slice: tl, top, tr, left, centre, right, bl, bottom, br."""
        p = [sprite(first + i) for i in range(9)]
        cw, ch = p[0].width, p[0].height
        im = Image.new('RGB', (w, h), KEY)
        for y in range(ch, h - ch, p[4].height):
            for x in range(cw, w - cw, p[4].width):
                im.paste(p[4], (x, y))
        for x in range(cw, w - cw, p[1].width):
            im.paste(p[1], (x, 0))
            im.paste(p[7], (x, h - p[7].height))
        for y in range(ch, h - ch, p[3].height):
            im.paste(p[3], (0, y))
            im.paste(p[5], (w - p[5].width, y))
        im.paste(p[0], (0, 0))
        im.paste(p[2], (w - p[2].width, 0))
        im.paste(p[6], (0, h - p[6].height))
        im.paste(p[8], (w - p[8].width, h - p[8].height))
        return im

    def mask(im):
        """An L mask that is 255 wherever `im` is not the transparent colour."""
        m = Image.new('L', im.size, 0)
        px, mp = im.load(), m.load()
        for y in range(im.height):
            for x in range(im.width):
                if px[x, y] != KEY:
                    mp[x, y] = 255
        return m

    def box(fill, first, w, h):
        """A w x h button as scripts 198 and 208 draw it: `fill` tiled under everything, then a
        border of eight 9 x 9 pieces from `first`, in the scripts' order: tl, tr, bl, br, then the
        left, top, right and bottom edges."""
        f = sprite(fill)
        tl, tr, bl, br, left, top, right, bottom = [sprite(first + i) for i in range(8)]
        im = Image.new('RGB', (w, h), KEY)

        def put(piece, at):     # the pieces' own transparent pixels must not punch holes in the fill
            im.paste(piece, at, mask(piece))

        for y in range(0, h, f.height):
            for x in range(0, w, f.width):
                im.paste(f, (x, y))
        for x in range(9, w - 9, 9):
            n = min(9, w - 9 - x)
            put(top.crop((0, 0, n, 9)), (x, 0))
            put(bottom.crop((0, 0, n, 9)), (x, h - 9))
        for y in range(9, h - 9, 9):
            n = min(9, h - 9 - y)
            put(left.crop((0, 0, 9, n)), (0, y))
            put(right.crop((0, 0, 9, n)), (w - 9, y))
        put(tl, (0, 0))
        put(tr, (w - 9, 0))
        put(bl, (0, h - 9))
        put(br, (w - 9, h - 9))
        return im

    def cut(gid, w):
        """A button background spread to w wide: its left half, its right half, and its middle
        column repeated between them."""
        s = sprite(gid)
        half = s.width // 2
        im = Image.new('RGB', (w, s.height), KEY)
        for x in range(half, w - half):
            im.paste(s.crop((half, 0, half + 1, s.height)), (x, 0))
        im.paste(s.crop((0, 0, half, s.height)), (0, 0))
        im.paste(s.crop((s.width - half, 0, s.width, s.height)), (w - half, 0))
        return im

    only = set(a.only.split(',')) if a.only else None
    for name, (tw, th, tiles) in SHEETS.items():
        if only and name not in only:
            continue
        sheet = Image.new('RGB', (tw * len(tiles), th), KEY)
        for i, (src, what) in enumerate(tiles):
            if isinstance(src, tuple):
                im = {'nine': nine, 'box': box, 'cut': cut}[src[0]](*src[1:])
            else:
                im = sprite(src)
            if im.width > tw or im.height > th:
                sys.exit(f'{name}: {src} is {im.width}x{im.height}, too big for a {tw}x{th} tile')
            ox, oy = i * tw + (tw - im.width) // 2, (th - im.height) // 2
            px = im.load()
            for y in range(im.height):
                for x in range(im.width):
                    c = px[x, y]
                    if c == KEY:
                        continue
                    sheet.putpixel((ox + x, oy + y), c)
            print(f'{name:12} {i:2}  {str(src):24} {im.width}x{im.height:<4} {what}')
        sheet = fit_palette(sheet)
        out = os.path.join(a.content, 'sprites', name + '.png')
        sheet.save(out)
        with open(os.path.join(a.content, 'sprites', 'meta', name + '.opt'), 'w', newline='\n') as fh:
            fh.write(f'{tw}x{th}\n')
        print(f'  -> {out}  {sheet.width}x{sheet.height}, {len(tiles)} tiles, '
              f'{len(sheet.getcolors(1 << 20))} colours')


def fit_palette(sheet):
    """The packer holds a sheet to 255 colours, transparent magenta included, and quantizes past
    that with its own choice of palette. Do it here instead, keeping magenta exact, so the committed
    PNG is the drawn one."""
    from PIL import Image
    colours = {c for _, c in sheet.getcolors(1 << 20)} - {KEY}
    if len(colours) <= 254:
        return sheet
    # the transparent pixels are painted an opaque colour already in the sheet before quantizing,
    # so they cannot pull a pinkish entry into the palette that real pixels then snap to
    filler = next(iter(colours))
    nudged = sheet.copy()
    mask = set()
    for y in range(sheet.height):
        for x in range(sheet.width):
            if sheet.getpixel((x, y)) == KEY:
                mask.add((x, y))
                nudged.putpixel((x, y), filler)
    q = nudged.quantize(colors=254, method=Image.Quantize.MEDIANCUT).convert('RGB')
    for y in range(q.height):
        for x in range(q.width):
            if (x, y) in mask:
                q.putpixel((x, y), KEY)
            elif q.getpixel((x, y)) == KEY:
                q.putpixel((x, y), (254, 0, 254))
    return q


main()
