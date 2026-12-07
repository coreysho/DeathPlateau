#!/usr/bin/env python3
"""Import every Old School identity kit (hair, beard, torso, arms, hands, legs, feet) that the
377 build lacks.

    python -I importosrsidk.py "../../caches/osrs-2746" --content ../../content --dry-run

WHAT COUNTS AS MISSING. Old School keeps the 377 kit numbering, so kit N there is kit N here for
every N the 377 cache defines - with one exception: six of the 377 "demon" placeholders (9, 32, 41,
55, 66 and 78, all disable=yes here) are real, selectable kits in Old School. Those six, and every
kit numbered 84 or above, are imported under NEW ids; the 377 kits keep their ids and models.
Duplicates (Old School carries a handful of kits with identical models: 142 and 152 repeat 141,
153 repeats 117) are skipped.

THE FEMALE CHIN. Old School cut the chin out of every female hairstyle and made it a jaw kit of its
own (296: a body model, no chathead) so that female characters can wear beards. Our 377 female
hairstyles still carry their chin, and a 377 female has no jaw kit at all (the engine accepts -1
for it). So the chin-only kit is NOT imported; instead it is added as a second body model to every
imported female hairstyle, which keeps them consistent with the 377 ones. The female beards ARE
imported; the client offers "no beard" (-1) as the first choice for a woman's jaw.

THE SECOND HAIR COLOUR. Old School recolours two colours per design slot: the 377 pair (6798
hair, 8741 torso, ...) and a second one, 55232 for hair and 9104 for a top, each given a shade of
the player's chosen colour. The 377 client knows only the first, so a face in the second is drawn
in its raw source colour - and 55232 is a bright magenta: 181 of the imported models had magenta
streaks through the hair and beard. Those faces are folded into the first colour of their slot
(SECONDARY below), so they take the player's colour as everything else does. --models-only
rewrites the models of an import already in content, for a fix like this one.

IDS. Kit ids go on from the end of idk.pack, skipping 255, which the old one-byte encodings use for
"none". The 377 protocol and save format held kit ids in one byte; ids above 254 need the engine and
client that send them as two (the engine's save version 9 and IDK_SAVEDESIGN2). Model ids start at
--model-base so they cannot collide with a parallel content round appending models at the end.

Also writes scripts/player/configs/kit_browse.enum: one enum per body part listing every
selectable kit, 377 and imported, in id order - the list the hairdresser's and Thessalia's style
browser walks.
"""
import argparse, glob, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osrsidk import load_all, PARTS
from osrs2ob2 import decode, encode, roundtrip, SHARED_TEXTURES
from importosrs import hsl16_to_rgb15

# Old School's second recolour of each design slot -> the one the 377 client recolours (see above)
SECONDARY = {55232: 6798, 9104: 8741}


def convert_kit_model(b):
    """osrs2ob2.convert_checked, with the second hair and top colours folded into the first."""
    m = decode(b, SHARED_TEXTURES)
    if m is None:
        return None, 'layout does not reconcile'
    m['colour'] = [SECONDARY.get(c, c) for c in m['colour']]
    ob2 = encode(m)
    ok, why = roundtrip(ob2, m)
    return (ob2, 'ok') if ok else (None, why)


# the 377 config spells hair "head" in kit names (man_head_bald); keep that
NAME_PREFIX = {p: p.replace('_hair', '_head') for p in PARTS}


def read_lines(path):
    return open(path, newline='').read().replace('\r\n', '\n').rstrip('\n').split('\n')


def write_lines(path, lines, crlf):
    out = '\n'.join(lines) + '\n'
    open(path, 'w', newline='').write(out.replace('\n', '\r\n') if crlf else out)


def pack_assign(path, names, base=None, skip=()):
    """Append names to a name-map pack from max(base, end) on, skipping ids in skip."""
    raw = open(path, newline='').read()
    crlf = '\r\n' in raw
    lines = read_lines(path)
    have = {l.split('=', 1)[1]: int(l.split('=', 1)[0]) for l in lines if '=' in l}
    nxt = max(have.values()) + 1
    if base is not None:
        nxt = max(nxt, base)
    out = {}
    for nm in names:
        if nm in have:
            out[nm] = have[nm]
            continue
        while nxt in skip:
            nxt += 1
        out[nm] = nxt
        lines.append(f'{nxt}={nm}')
        nxt += 1
    return out, lines, crlf


def local_kits(content):
    """{id: {'name','type','disable'}} from every .idk under scripts and pack/idk.pack."""
    ids = {l.split('=', 1)[1]: int(l.split('=', 1)[0])
           for l in read_lines(os.path.join(content, 'pack', 'idk.pack')) if '=' in l}
    kits = {}
    for f in glob.glob(os.path.join(content, 'scripts', '**', '*.idk'), recursive=True):
        cur = None
        for line in read_lines(f):
            m = re.match(r'^\[(.+)\]$', line.strip())
            if m:
                cur = {'name': m.group(1), 'type': None, 'disable': False, 'file': f}
                if cur['name'] in ids:
                    kits[ids[cur['name']]] = cur
                continue
            if cur is None:
                continue
            if line.startswith('type='):
                cur['type'] = line[5:].strip()
            elif line.startswith('disable=') and line[8:].strip() in ('yes', 'true'):
                cur['disable'] = True
    return kits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cache')
    ap.add_argument('--content', default='../../content')
    ap.add_argument('--model-base', type=int, default=34000,
                    help='first model.pack id for the new models (default 34000)')
    ap.add_argument('--out', default=None,
                    help='.idk to write (default scripts/player/configs/osrs_kits.idk)')
    ap.add_argument('--enum-only', action='store_true',
                    help='only rewrite kit_browse.enum from the kits already in content')
    ap.add_argument('--models-only', action='store_true',
                    help='only rewrite the models of the kits already in content')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    out = a.out or os.path.join(a.content, 'scripts', 'player', 'configs', 'osrs_kits.idk')
    enum_out = os.path.join(a.content, 'scripts', 'player', 'configs', 'kit_browse.enum')
    if a.enum_only:
        write_enums(a.content, enum_out, a.dry_run)
        return
    if a.models_only:
        st, _ = load_all(a.cache)
        mids = sorted({int(x) for x in re.findall(r'=idk_osrs_(\d+)', open(out).read())})
        for mid in mids:
            ob2, why = convert_kit_model(st.read(7, mid))
            if ob2 is None:
                raise SystemExit(f'model {mid}: {why}')
            if not a.dry_run:
                open(os.path.join(a.content, 'models', 'idk', f'idk_osrs_{mid}.ob2'), 'wb').write(ob2)
        print(f'{"checked" if a.dry_run else "rewrote"} {len(mids)} models')
        return
    if os.path.exists(out) and not a.dry_run:
        raise SystemExit(f'{out} already exists - delete it (and its pack lines) to re-import.')

    st, osrs = load_all(a.cache)
    ours = local_kits(a.content)

    chin = None
    seen = set()
    picked = []
    for k in sorted(osrs):
        d = osrs[k]
        part = PARTS[d['part']] if 0 <= d['part'] < len(PARTS) else None
        if part is None or d['disable'] or not d['models']:
            continue
        if part == 'woman_jaw' and not d['heads']:
            chin = d['models']          # the bare chin: baked into the female hair below
            continue
        key = (d['part'], tuple(d['models']), tuple(d['heads']))
        dup = key in seen
        seen.add(key)
        if dup:
            print(f'  skip {k:<4} {part:<12} duplicate of an earlier kit')
            continue
        if k in ours and not ours[k]['disable']:
            continue                    # the 377 kit of the same number
        picked.append((k, part, d))
    if chin is None:
        raise SystemExit('no chin-only woman_jaw kit found - the cache is not the shape this expects')

    to_write = {}                       # model name -> ob2
    def model(mid):
        name = f'idk_osrs_{mid}'
        if name not in to_write:
            ob2, why = convert_kit_model(st.read(7, mid))
            if ob2 is None:
                raise SystemExit(f'model {mid}: {why}')
            to_write[name] = ob2
        return name

    lines = ['// Old School identity kits, imported by tools/models/importosrsidk.py from the',
             f'// cache in {os.path.basename(os.path.normpath(a.cache))}. The comment on each is its Old School kit id.',
             '// Female hairstyles carry the chin Old School split out into a jaw kit (see the',
             '// importer), so that they match the 377 ones.', '']
    names = []
    for k, part, d in picked:
        nm = f'{NAME_PREFIX[part]}_osrs{k}'
        names.append(nm)
        lines.append(f'[{nm}]')
        lines.append(f'// osrs kit {k}')
        lines.append(f'type={part}')
        models = list(d['models'])
        if part == 'woman_hair':
            models += [m for m in chin if m not in models]
        for i, mid in enumerate(models, 1):
            lines.append(f'model{i}={model(mid)}')
        for i, mid in enumerate(d['heads'], 1):
            lines.append(f'head{i}={model(mid)}')
        for i, (s, t) in enumerate(d['recol'], 1):
            lines.append(f'recol{i}s={hsl16_to_rgb15(s)[0]}')
            lines.append(f'recol{i}d={hsl16_to_rgb15(t)[0]}')
        if d['retex']:
            lines.append(f'// Old School retextures {d["retex"]} - the 377 client has no retexture')
        lines.append('')

    from collections import Counter
    print(f'{len(picked)} kits, {len(to_write)} models')
    for p, n in sorted(Counter(p for _, p, _ in picked).items()):
        print(f'  {p:<12} {n}')

    model_ids, model_lines, mcrlf = pack_assign(os.path.join(a.content, 'pack', 'model.pack'),
                                                sorted(to_write), base=a.model_base)
    idk_ids, idk_lines, icrlf = pack_assign(os.path.join(a.content, 'pack', 'idk.pack'), names,
                                            skip={255})
    print(f'  idk.pack   {min(idk_ids.values())}-{max(idk_ids.values())} (255 skipped)')
    print(f'  model.pack {min(model_ids.values())}-{max(model_ids.values())}')
    if a.dry_run:
        print('\n'.join(lines[:40]))
        print('# dry run - nothing written')
        return

    mdir = os.path.join(a.content, 'models', 'idk')
    for nm, ob2 in to_write.items():
        open(os.path.join(mdir, f'{nm}.ob2'), 'wb').write(ob2)
    write_lines(os.path.join(a.content, 'pack', 'model.pack'), model_lines, mcrlf)
    write_lines(os.path.join(a.content, 'pack', 'idk.pack'), idk_lines, icrlf)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', newline='').write('\r\n'.join(lines))
    print(f'#   wrote {out}')
    write_enums(a.content, enum_out, False)


def write_enums(content, path, dry):
    kits = local_kits(content)
    lines = ['// Every selectable identity kit of each body part, in kit id order: the list the',
             "// hairdresser's and Thessalia's style browser walks (player/scripts/kit_browse.rs2).",
             '// Generated by tools/models/importosrsidk.py - rerun it with --enum-only after',
             '// adding or disabling a kit rather than editing this by hand.', '']
    for part in PARTS:
        ids = [i for i in sorted(kits) if kits[i]['type'] == part and not kits[i]['disable']]
        if not ids:
            continue
        lines += [f'[kit_browse_{part}]', 'inputtype=int', 'outputtype=idkit']
        lines += [f'val={n},{kits[i]["name"]}' for n, i in enumerate(ids)]
        lines.append('')
        print(f'  kit_browse_{part:<12} {len(ids)}')
    if dry:
        return
    open(path, 'w', newline='').write('\r\n'.join(lines))
    print(f'#   wrote {path}')


if __name__ == '__main__':
    main()
