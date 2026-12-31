#!/usr/bin/env python3
"""
Fossil Island's Tar Swamp and Mushroom Forest, out of the Old School cache: the three hardwood tree patches and the
squirrels that mind them, the sulliusceps, the mushroom pit, the empty ash pile, Charles Charlington, and what is carried.

  python -I importfossil_swamp.py --content <content>

Run it once, on a content that importfossilisland.py has been over. Pack ids are taken at the end of each pack.

  * The trees keep Old School's textures 8 (leafytree) and 41 (plant), which 2006 has under the same numbers and draws
    its own farmed trees with: without them every leaf is one flat colour and a diseased tree looks like a healthy one.
  * One model used by many states is written once. The soil under a tree is 2006's own calquat_tree_seedlingi2.
  * The patches, the sulliusceps and the pit are placed as multilocs whose states are a table here (HARDWOOD and so on).
"""
import argparse, hashlib, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import osrs2ob2 as O
import osrslocimport as LI
import importosrsnpc
from importosrs import hsl16_to_rgb15
from animconv474 import pack_append
from flatcache import Store
from objconfig474 import load_all
from osrsloc import load_osrs_locs

TEXTURES = O.SHARED_TEXTURES | {8, 41}
SOIL = 7768                     # under every tree
GUIDE = ['op2=Inspect', 'op4=Guide']

LOCS = {}                       # id -> (name, examine)
for wood, w, grow, first, check, sick, dead in (('Teak', 'teak', 7, 30437, 30444, 30447, 30453), ('Mahogany', 'mahogany', 8, 30406, 30416, 30419, 30428)):
    sapling = 'Teak tree sapling' if w == 'teak' else 'Mahogany sapling'
    for k in range(grow):
        LOCS[first + k] = (f'farmed_{w}_{k + 1}', f'A {wood} tree is growing in this tree patch.' if k else f'A {sapling} has been planted in this tree patch.')
    LOCS[check] = (f'farmed_{w}_check', f'A fully grown {wood} tree.')
    LOCS[check + 1] = (f'farmed_{w}_grown', f'A fully grown {wood} tree.')
    LOCS[check + 2] = (f'farmed_{w}_stump', 'You can uproot this stump with a spade.' if w == 'teak' else 'You can uproot this tree stump with a spade.')
    for k in range(grow - 1):
        LOCS[sick + k] = (f'farmed_{w}_diseased_{k + 1}', 'To remove all signs of disease, prune the tree with secateurs.')
        LOCS[dead + k] = (f'farmed_{w}_dead_{k + 1}', f'This {wood} tree has become diseased and died.')
for k in range(9): LOCS[30460 + k] = (f'farmed_mahogany_top_{k + 1}', None)
LOCS[30602] = ('sulliuscep', 'Looks edible, sort of.')
LOCS[30604] = ('fossil_mud_pit_empty', 'A pit.')
LOCS[30986] = ('fossil_ash_pile_empty', 'No more ash here.')

# what a patch is drawn as at each of its states; the rest are weeds
HARDWOOD = {0: 'hardwood_patch_weeds_3', 1: 'hardwood_patch_weeds_2', 2: 'hardwood_patch_weeds_1', 3: 'tree_patch_weeded',
            **{8 + k: f'farmed_teak_{k + 1}' for k in range(7)}, 15: 'farmed_teak_check', 16: 'farmed_teak_grown', 17: 'farmed_teak_stump',
            **{18 + k: f'farmed_teak_diseased_{k + 1}' for k in range(6)}, **{24 + k: f'farmed_teak_dead_{k + 1}' for k in range(6)},
            **{30 + k: f'farmed_mahogany_{k + 1}' for k in range(8)}, 38: 'farmed_mahogany_check', 39: 'farmed_mahogany_grown', 40: 'farmed_mahogany_stump',
            **{41 + k: f'farmed_mahogany_diseased_{k + 1}' for k in range(7)}, **{48 + k: f'farmed_mahogany_dead_{k + 1}' for k in range(7)}}
TOPS = {34: 1, 35: 2, 36: 3, 37: 4, 38: 5, 39: 5, 44: 6, 45: 7, 46: 8, 47: 9}
PATCHES = [(1, 49, 3707, 3832), (2, 50, 3701, 3836), (3, 51, 3714, 3834)]          # number, farming patch, x, z
# the order the sulliusceps grow in
SULLIUSCEPS = [(3683, 3758), (3678, 3733), (3683, 3775), (3663, 3781), (3663, 3802), (3678, 3806)]
PIT = (3686, 3755)

NPCS = {7756: ('squirrel_brown', 'Looking after trees as if they were home.', (3705, 3838)), 7755: ('squirrel_black', 'Likes nuts.', (3708, 3836)),
        7754: ('squirrel_grey', 'Bushy tail!', (3715, 3832)), 9298: ('maz', 'Looking after trees as if they were home.', (3703, 3852)),
        7788: ('charles_charlington', "An archaeologist succumbing to the swamp's corruption.", (3655, 3745))}
# the wiki's; the tool leprechaun is 377's own
LEPRECHAUN = (3712, 3839)
READY = {7754: 'squirrel_ready', 7788: 'osrs:7697'}

SEED = dict(d2=(1380, 556, 2036, 0, 3), cost=48, weight=0, stack=True, desc='Plant this in a plantpot of soil to grow a sapling.')
POT = dict(d2=(1210, 104, 2012, 0, 0), cost=1, weight=907, untrade=True)
SAPLING = dict(model=7280, d2=(1910, 64, 1824, 0, -11), cost=1, weight=907)
PIE = dict(d2=(950, 192, 104, 0, -9))
# local name -> model, 2d (zoom, xan, yan, xof, yof), and what the wiki says of it
OBJS = [
    ('teak_seed', dict(SEED, name='Teak seed', model=33208, piles=(21492, 21493, 21494, 21495))),
    ('mahogany_seed', dict(SEED, name='Mahogany seed', model=33214, d2=(1764, 196, 126, -1, 3), piles=(21496, 21497, 21498, 21499))),
    ('plantpot_teak_seed', dict(POT, name='Teak seedling', model=7278, recol=[(6930, 7054)], desc='A teak tree seed has been sown in this plant pot.')),
    ('plantpot_mahogany_seed', dict(POT, name='Mahogany seedling', model=7278, recol=[(6930, 7054)], desc='A mahogany tree seed has been sown in this plant pot.')),
    ('plantpot_teak_seed_watered', dict(POT, name='Teak seedling (w)', model=36598, recol=[(6930, 7054)], desc='A teak tree seed has been sown and watered in this plant pot.')),
    ('plantpot_mahogany_seed_watered', dict(POT, name='Mahogany seedling (w)', model=36598, recol=[(6930, 7054)], desc='A mahogany tree seed has been sown and watered in this plant pot.')),
    ('plantpot_teak_sapling', dict(SAPLING, name='Teak sapling', desc='This sapling is ready to be replanted in a hardwood tree patch.')),
    ('plantpot_mahogany_sapling', dict(SAPLING, name='Mahogany sapling', desc='This sapling is ready to be replanted in a tree patch.')),
    ('bucket_ultracompost', dict(name='Ultracompost', model=7177, d2=(1020, 204, 1660, 0, -18), cost=85, weight=3000, note=True, iop4='Empty', desc='Ultra-good for the smallest or largest of plants.')),
    ('sulliuscep_cap', dict(name='Sulliuscep cap', model=34020, d2=(1032, None, 1724, -3, -2), cost=3, weight=907, note=True, desc='A Sulliuscep mushroom cap. Edible? Probably...')),
    ('uncooked_mushroom_pie', dict(PIE, name='Uncooked mushroom pie', model=34018, cost=16, weight=500, note=True, desc='This would be much tastier cooked.')),
    ('mushroom_pie', dict(PIE, name='Mushroom pie', model=34024, cost=30, weight=450, note=True, iop1='Eat', desc='Mmm mushroom pie.')),
    ('half_mushroom_pie', dict(PIE, name='Half a mushroom pie', model=34021, cost=15, weight=225, note=True, iop1='Eat', desc='Mmm half a mushroom pie.')),
    ('charles_diary', dict(name="Archaeologist's diary", model=2633, recol=[(5018, 26264), (10351, 10710)], d2=(865, 276, 120, 1, 22), weight=510, untrade=True, iop1='Read',
                           desc="It's in pretty bad condition, covered in swamp stuff.")),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--cache', default='C:/LostCityServer/caches/osrs-2746')
    a = ap.parse_args()
    C = a.content
    if 'farmed_teak_1\n' in open(os.path.join(C, 'pack', 'loc.pack')).read(): raise SystemExit('already run on this content')
    st = Store(a.cache)
    out = os.path.join(C, 'scripts', 'areas', 'area_fossil_island', 'configs')
    trees(st, C, out); npcs(a.cache, C, out); objs(st, C, out); maps(C)


def save(path, lines):
    open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines).rstrip('\n') + '\n')

def pack(C, name, names): return pack_append(os.path.join(C, 'pack', name + '.pack'), names)[0]

def models(C, kind, files):
    pack(C, 'model', list(files))
    d = os.path.join(C, 'models', kind); os.makedirs(d, exist_ok=True)
    for n, b in files.items(): open(os.path.join(d, n + '.ob2'), 'wb').write(b)


def trees(st, C, out):
    locs, _ = load_osrs_locs(st)
    LI.decode_osrs_model = lambda raw: O.decode(raw, TEXTURES)
    lines, files, first = [], {}, {}
    for oid, (name, desc) in LOCS.items():
        L, new = [], {}
        soil = any(m == SOIL for m, _ in locs[oid]['models'])
        locs[oid]['models'] = [(m, t) for m, t in locs[oid]['models'] if m != SOIL]
        LI.import_loc(st, locs, oid, C, TEXTURES, {}, L, new, {oid: name})
        same = hashlib.sha1(b''.join(new[k] for k in sorted(new))).hexdigest()
        if same in first: L = [f'model={first[same]}' if l == f'model={name}' else l for l in L]
        else: first[same] = name; files.update(new)
        at = next(i for i, l in enumerate(L) if l.startswith('model='))
        if soil: L.insert(at + 1, 'model2=calquat_tree_seedlingi2')
        if desc: L.insert(at, f'desc={desc}')
        lines += [l for l in L if not l.startswith('mapscene=0')]
    models(C, 'loc', files)
    weeds = []
    for n in (3, 2, 1):
        weeds += [f'[hardwood_patch_weeds_{n}]', 'name=Tree patch', 'desc=You can grow trees in this Farming patch.', f'model=calquat_patch_weeds{n}', 'model2=calquat_tree_seedlingi2',
                  'width=3', 'length=3', 'ambient=25', 'op1=Rake', *GUIDE, '']
    parents = []
    for k, patch, _, _ in PATCHES:
        parents += [f'[farming_hardwood_patch_{k}]', 'width=3', 'length=3', 'active=yes', 'hillskew=yes', f'multivar=farming_hardwood_patch_{k}',
                    *[f'multiloc={s},{HARDWOOD.get(s, "hardwood_patch_weeds_3")}' for s in range(max(HARDWOOD) + 1)], f'param=farming_patch,{patch}', 'op3=hidden', 'category=farming_patch', '']
    for k, *_ in PATCHES:
        parents += [f'[farming_hardwood_top_{k}]', 'width=7', 'length=7', 'blockwalk=no', f'multivar=farming_hardwood_patch_{k}', *[f'multiloc={s},farmed_mahogany_top_{n}' for s, n in TOPS.items()], '']
    order = [n for n, _ in LOCS.values()] + [l[1:-1] for l in weeds + parents if l.startswith('[')]
    swamp = []
    for k in range(len(SULLIUSCEPS)):
        swamp += [f'[fossil_sulliuscep_{k + 1}]', 'width=2', 'length=2', 'active=yes', 'blockrange=no', 'multivar=fossil_sulliuscep',
                  *[f'multiloc={s},{"sulliuscep" if s == k else "osrsloc_30603"}' for s in range(len(SULLIUSCEPS))], 'op3=hidden', 'category=fossil_sulliuscep', '']
    swamp += ['[fossil_mud_pit]', 'width=3', 'length=3', 'active=yes', 'blockrange=no', 'multivar=fossil_pit_filled', 'multiloc=0,fossil_mud_pit_empty', 'multiloc=1,osrsloc_30605', '']
    order += [l[1:-1] for l in swamp if l.startswith('[')]
    pack(C, 'loc', order)
    save(os.path.join(out, 'fossil_swamp_states.loc'), [
        '// What the hardwood patches, the sulliusceps, the pit and the ash piles look like, and the patches themselves, which',
        '// show each player their own. Written by tools/models/importfossil_swamp.py.', '', *lines, *weeds, *parents, *swamp])


def npcs(cache, C, out):
    tmp = tempfile.mkdtemp()
    b = os.path.join(tmp, 'batch.txt')
    open(b, 'w').write('\n'.join(f'{i} {n} ready={READY.get(i, "squirrel_ready2")} walk={READY[i] if i == 7788 else "squirrel_walk"}' for i, (n, _, _) in NPCS.items()))
    argv, sys.argv = sys.argv, ['x', cache, '--batch', b, '--content', C, '--out', os.path.join(tmp, 'n')]
    stdout, sys.stdout = sys.stdout, open(os.devnull, 'w')
    try: importosrsnpc.main()
    finally: sys.argv, sys.stdout = argv, stdout
    s = open(os.path.join(tmp, 'n.npc'), newline='').read().replace('\r\n', '\n')
    for n, desc, _ in NPCS.values(): s = re.sub(rf'(?m)^\[{n}\]\n(//.*\n)(name=.*\n)', lambda m: f'[{n}]\n{m[1]}{m[2]}desc={desc}\n', s)
    save(os.path.join(out, 'fossil_swamp.npc'), s.split('\n'))
    q = os.path.join(tmp, 'n.seq')
    if os.path.exists(q): save(os.path.join(out, 'fossil_swamp.seq'), open(q, newline='').read().replace('\r\n', '\n').split('\n'))


def objs(st, C, out):
    cache = load_all(st.folder)
    files, L, names = {}, ['// What grows on Fossil Island and is made of it. Names, examines, costs and weights are Old School\'s.', '// Models by tools/models/importfossil_swamp.py.', ''], []
    def model(mid, name, recol=()):
        m = O.decode(st.read(7, mid)); b = O.encode(m); ok, why = O.roundtrip(b, m)
        if not ok: raise SystemExit(f'{name}: {why}')
        for k, v in files.items():
            if v == b: return k
        files[name] = b; return name
    for n, o in OBJS:
        z, xan, yan, xof, yof = o['d2']
        two = [f'{k}={v}' for k, v in (('2dzoom', z), ('2dxan', xan), ('2dyan', yan), ('2dxof', xof), ('2dyof', yof)) if v]
        names.append(n)
        L += [f'[{n}]', f"name={o['name']}"] + ([f"desc={o['desc']}"] if o['desc'] else []) + [f"model={model(o['model'], 'obj_' + n)}", *two]
        for k, (s, d) in enumerate(o.get('recol', ()), 1): L += [f'recol{k}s={hsl16_to_rgb15(s)[0]}', f'recol{k}d={hsl16_to_rgb15(d)[0]}']
        if o.get('cost'): L.append(f"cost={o['cost']}")
        L += [f"weight={o['weight']}g", 'members=yes'] if o['weight'] else ['members=yes']
        if o.get('stack'): L.append('stackable=yes')
        if o.get('untrade'): L.append('tradeable=no')
        for k in ('iop1', 'iop4'):
            if k in o: L.append(f'{k}={o[k]}')
        piles = [f'{n}_{k}' for k in (2, 3, 4, 5)] if 'piles' in o else []
        L += [f'count{k}={p},{k + 1}' for k, p in enumerate(piles, 1)] + ['']
        if piles:
            have = pile_models(cache, o['piles'])
            for p, (mid, d) in zip(piles, have):
                names.append(p); L += [f'[{p}]', f'model={model(mid, "obj_" + p)}', *d, 'members=yes', 'stackable=yes', '']
        if o.get('note'): names.append('cert_' + n); L += [f'[cert_{n}]', f'certlink={n}', 'certtemplate=template_for_cert', '']
    models(C, 'obj', files)
    pack(C, 'obj', names)
    save(os.path.join(out, 'fossil_swamp.obj'), L)

def pile_models(all_, ids):
    for i in ids:
        o = all_[i]
        yield o['model'], [f'{k}={o[v]}' for k, v in (('2dzoom', 'zoom2d'), ('2dxan', 'xan2d'), ('2dyan', 'yan2d'), ('2dxof', 'xof2d'), ('2dyof', 'yof2d')) if o.get(v)]


def maps(C):
    def ids(p): return {l.strip().split('=', 1)[1]: int(l.split('=', 1)[0]) for l in open(os.path.join(C, 'pack', p + '.pack')) if '=' in l}
    loc, npc = ids('loc'), ids('npc')
    swap = {}                   # (x, z) -> (old loc, new loc)
    for k, _, x, z in PATCHES: swap[x, z] = ('osrsloc_30476', f'farming_hardwood_patch_{k}')
    for k, p in enumerate(SULLIUSCEPS, 1): swap[p] = ('osrsloc_30603', f'fossil_sulliuscep_{k}')
    swap[PIT] = ('osrsloc_30605', 'fossil_mud_pit')
    # the spreading top of a mahogany is a loc of its own, seven squares across and a floor up
    tops = [(x - 2, z - 2, f'farming_hardwood_top_{k}') for k, _, x, z in PATCHES]
    stand = [(n, at) for n, _, at in NPCS.values()] + [('farming_tools_leprechaun', LEPRECHAUN)]
    left = dict(swap)
    for f in ('57_58', '57_59', '58_59', '57_60'):
        q = os.path.join(C, 'maps', f'm{f}.jm2')
        if not os.path.exists(q): continue
        a, b = map(int, f.split('_'))
        s = open(q, newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'; s = s.replace('\r\n', '\n')
        for (x, z), (old, new) in swap.items():
            if (x >> 6, z >> 6) != (a, b): continue
            s, n = re.subn(rf'(?m)^0 {x & 63} {z & 63}: {loc[old]}(?= |$)', f'0 {x & 63} {z & 63}: {loc[new]}', s)
            if n != 1: raise SystemExit(f'{old} at {x},{z}: found {n}')
            left.pop((x, z))
        add = [(1, x & 63, z & 63, loc[n]) for x, z, n in tops if (x >> 6, z >> 6) == (a, b)]
        s = insert(s, 'LOC', add)
        s = insert(s, 'NPC', [(0, x & 63, z & 63, npc[n]) for n, (x, z) in stand if (x >> 6, z >> 6) == (a, b)])
        open(q, 'w', newline='').write(s.replace('\n', nl))
    if left: raise SystemExit(f'not on the map: {left}')

def insert(s, part, rows):
    if not rows: return s
    head, tail = s.split(f'==== {part} ====\n', 1)
    body, sep, rest = tail.partition('\n====')
    have = [l for l in body.split('\n') if l.strip()] + ['%d %d %d: %d' % r for r in rows]
    have.sort(key=lambda l: [int(v) for v in re.split(r'[ :]+', l.strip())][:3])
    return head + f'==== {part} ====\n' + '\n'.join(have) + '\n' + sep + rest


if __name__ == '__main__':
    main()
