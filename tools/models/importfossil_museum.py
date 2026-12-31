#!/usr/bin/env python3
"""
Fossil Island part two, `museum`: the Varrock Museum's two basements, the cleaned fossils and what is done with them.

importosrsmap.py, importosrs.py and importosrsnpc.py do the work. This only decides what these squares need decided:

  * a fossil display is a multiloc in Old School and stays one here (fossil_display_<n>, its varbit fossil_display_<n>),
    with its six states imported as fossil_display_<n>_<state>;
  * the same glass case is in most of those states, so a model that comes out the same twice is written once;
  * everything else loses its options but the stairs, the storage crate, the viewers and the plaques: the natural
    history quiz is not here.

What it writes is the start of it and not the end: the content's own fossils.obj, map configs and npcs were gone over by
hand afterwards (options, categories, costs), so running it again over them would lose that.

  python -I importfossil_museum.py --content ../../work/museum/content
"""
import argparse, hashlib, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importosrsmap as M
import osrslocimport as LI
from animconv474 import pack_append
from osrsloc import load_osrs_locs
from flatcache import Store

SQUARES = ['25_77', '27_77']
DISPLAYS = list(range(31438, 31479))
# what else is placed by hand: the specimen table and its tools for the fossil floor, and the pool's other states
EXTRA = [24556, 24535, 30974, 30977]
NAME = {24427: 'museum_stairs_up', 24428: 'museum_stairs_down', 31299: 'museum_viewer', 24556: 'museum_specimen_table',
        24535: 'museum_tools', **{i: f'museum_plaque_{i - 24604}' for i in range(24605, 24619)}}
KEEP = set(NAME)
PIECES = {'small': 21570, 'medium': 21580, 'large': 21600}
ITEMS = [f'id:{b + 2 * k}={s}_fossilised_{p}' for s, b in PIECES.items() for k, p in enumerate(('limbs', 'spine', 'ribs', 'pelvis', 'skull'))]
ITEMS += [f'id:{21590 + 2 * k}=fossilised_{p}' for k, p in enumerate(('roots', 'stump', 'branch', 'leaf', 'mushroom'))]
ITEMS += [f'id:{21610 + 2 * k}=rare_fossilised_{p}' for k, p in enumerate(('limbs', 'spine', 'ribs', 'pelvis', 'skull', 'tusk'))]
ITEMS += [f'id:{21547 + 2 * k}={s}_enriched_bone' for k, s in enumerate(('small', 'medium', 'large', 'rare'))]
ITEMS += ['id:21640=fossil_lamp_small', 'id:21641=fossil_lamp_medium', 'id:21642=fossil_lamp_large', 'id:21631=ancient_diary', 'id:21662=fossil_notebook']
ITEMS += [f'id:{21664 + 2 * k}=fossil_note_{k + 1}' for k in range(10)]

NPCS = ['7770 fossil_collector ready=human_ready walk=human_walk_f', '7771 fossil_collector_dog ready=osrs:2268', '7778 irene ready=human_ready walk=human_walk_f',
        '7779 bobbing_fossil ready=osrs:7728', '7818 museum_david ready=human_ready walk=human_walk_f']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--maps', default='C:/LostCityServer/caches/rev236 cache')
    ap.add_argument('--cache', default='C:/LostCityServer/caches/osrs-2746')
    ap.add_argument('--only', default='maps,items,npcs')
    a = ap.parse_args()
    cfg = os.path.join(a.content, 'scripts', 'areas', 'area_fossil_island', 'configs')
    if 'maps' in a.only: maps(a, cfg)
    if 'items' in a.only:
        batch = os.path.join(a.content, '..', 'museum_items.txt'); open(batch, 'w').write('\n'.join(ITEMS))
        subprocess.run([sys.executable, '-I', os.path.join(HERE, 'importosrs.py'), a.cache, '--batch', batch, '--dir', os.path.dirname(cfg),
                        '--content', a.content, '--out', os.path.join(cfg, 'fossils.obj')], check=True)
    if 'npcs' in a.only:
        batch = os.path.join(a.content, '..', 'museum_npcs.txt'); open(batch, 'w').write('\n'.join(NPCS))
        subprocess.run([sys.executable, '-I', os.path.join(HERE, 'importosrsnpc.py'), a.cache, '--batch', batch, '--content', a.content,
                        '--out', os.path.join(cfg, 'fossil_museum_npcs')], check=True)
    for f in os.listdir(cfg):
        if re.match(r'(fossils|fossil_museum)', f): lf(os.path.join(cfg, f))


def maps(a, cfg):
    locs, _ = load_osrs_locs(Store(a.cache))
    # the parents, by hand: rows of (name, varbit, [states])
    # a display is numbered in the order it comes; one varbit is one display, whatever number of locs draw it
    parents = {}; names = {}; number = {}
    for d in DISPLAYS:
        m = locs[d]['multi']; n = number.setdefault(m['varbit'], len(number) + 1)
        name = f'fossil_display_{n}' if any(1 in locs[c]['ops'] for c in m['children']) else f'fossil_leviathan_{n}'
        if name in [p[0] for p in parents.values()]: name += '_b'
        parents[d] = (name, n, m['children'])
        for k, c in enumerate(m['children']): names[c] = f'{name}_{k}'
    assert len(number) == 36
    pack = os.path.join(a.content, 'pack', 'loc.pack')
    ids, _ = pack_append(pack, [p[0] for p in parents.values()])
    out = ['// The fossil displays of the Varrock Museum. A display is one varbit, the number of pieces in it; the loc on the map', '// has what a player can do to it and the six it may look like are in fossil_museum_map.loc.', '']
    for d, (name, n, kids) in parents.items():
        o = locs[d]; first = locs[kids[0]]
        out += [f'[{name}]', f'// OSRS loc {d}: {locs[kids[5]]["name"]}', f'name={first["name"]}', f'width={o.get("width", 1)}', f'length={o.get("length", 1)}', 'active=yes']
        if first['ops']: out += ['op1=Add to', 'category=fossil_display']
        out += [f'multivar=fossil_display_{n}'] + [f'multiloc={k},{names[c]}' for k, c in enumerate(kids)] + ['']
    open(os.path.join(cfg, 'fossil_museum_displays.loc'), 'w', newline='\n').write('\n'.join(out))

    resolve = LI.resolve
    theirs = {}
    for r, _, fs in os.walk(os.path.join(a.content, 'scripts')):
        for f in fs:
            if f.endswith('.loc') and not f.startswith('fossil_museum'):
                for m in re.findall(r'(?m)^\[(osrsloc_\d+)\]', open(os.path.join(r, f), encoding='latin-1').read()): theirs[int(m[8:])] = m
    packed = {l.strip().split('=', 1)[1]: int(l.split('=', 1)[0]) for l in open(pack) if '=' in l}
    def ours(st, L, c377, oid):
        if oid in parents: return ('reuse', packed[parents[oid][0]])
        r = resolve(st, L, c377, oid)
        if r[0] == 'reuse' and oid in NAME: return ('import', oid)
        if r[0] == 'import' and r[1] in theirs: return ('reuse', packed[theirs[r[1]]])
        return r
    LI.resolve = ours
    seen = {}
    imp = LI.import_loc
    def one(st, L, oid, C, tex, anims, lines, files, rename=None):
        at = len(lines); mine = {}
        name = imp(st, L, oid, C, tex, anims, lines, mine, rename)
        same = {}
        for f, b in mine.items():
            shape = f[-2:]; h = (hashlib.sha1(b).hexdigest(), shape)
            if h in seen: same[f[:-2]] = seen[h]
            else: seen[h] = f[:-2]; files[f] = b
        # one that comes in several shapes keeps its own models
        if len({f[:-2] for f in mine}) == len(mine):
            lines[at:] = [re.sub(r'^(model\d*)=(.*)$', lambda m: f'{m[1]}={same.get(m[2], m[2])}', l) for l in lines[at:]]
        else: files.update(mine)
        if oid not in KEEP:
            had = any(re.match(r'op\d=', l) for l in lines[at:])
            if had: lines[at:] = [l for l in lines[at:] if not re.match(r'op\d=|active=', l)]
        return name
    LI.import_loc = one
    sys.argv = ['importosrsmap.py', '--maps', a.maps, '--cache', a.cache, '--content', a.content, '--out', os.path.join(cfg, 'fossil_museum_map')]
    for r in SQUARES: sys.argv += ['--region', r]
    for i, n in {**NAME, **names}.items(): sys.argv += ['--rename', f'{i}:{n}']
    for i in EXTRA + list(names): sys.argv += ['--extra-loc', str(i)]
    M.main()
    # an animation the island's own import already brought is left to that
    p = os.path.join(cfg, 'fossil_museum_map.seq'); had = set()
    for f in os.listdir(cfg):
        if f.endswith('.seq') and not f.startswith('fossil_museum'): had |= set(re.findall(r'(?m)^\[(\w+)\]', open(os.path.join(cfg, f)).read()))
    parts = re.split(r'(?m)^(?=\[)', open(p).read())
    open(p, 'w', newline='\n').write(''.join(x for x in parts if not (x.startswith('[') and x[1:x.index(']')] in had)))


def lf(p):
    b = open(p, 'rb').read().replace(b'\r\n', b'\n'); open(p, 'wb').write(b.rstrip(b'\n') + b'\n')


if __name__ == '__main__':
    main()
