#!/usr/bin/env python3
"""
Fossil Island: the twenty squares of the island, the one under the sea with the seaweed patches, and the
canal at the Digsite that the barge to the island lies in.

importosrsmap.py does the work. This only decides what the island needs decided:

  * a loc a script works with gets a name (NAME) instead of osrsloc_<id>;
  * a loc that changes for the player - bird houses, seaweed, herbiboar tracks - is placed as OUR multiloc
    (MULTI), whose config content writes by hand, rather than as whichever child Old School shows first;
  * the ores go in as our own rocks (ROCKS), so they are mined, prospected and respawn like every other;
  * EVERYTHING ELSE LOSES ITS OPTIONS. Most of what can be clicked on the island belongs to fossil cleaning,
    the volcanic mine, the wyvern caves, sulliusceps, drift nets and Mairin's course, none of which are here,
    and an option that says "Nothing interesting happens." is worse than none.

  python -I importfossilisland.py --content ../../content
"""
import argparse, glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importosrsmap as M
import graftosrsmap as G
import osrslocimport as LI
from animconv474 import pack_append

ISLAND = [f'{x}_{z}' for x in range(56, 60) for z in range(57, 62)]
UNDERWATER = ['58_160']

NAME = {
    30681: 'fossil_hill_stairs_up', 30682: 'fossil_hill_stairs_down',
    30725: 'fossil_hill_trapdoor', 30727: 'fossil_hill_ladder',
    30938: 'fossil_camp_ladder_up_1', 30939: 'fossil_camp_ladder_down_1',
    30940: 'fossil_camp_ladder_up_2', 30941: 'fossil_camp_ladder_down_2',
    30914: 'fossil_rowboat_camp', 30915: 'fossil_rowboat_north', 30919: 'fossil_rowboat_sea',
    30916: 'fossil_anchor_up', 30917: 'fossil_anchor_down',
    30920: 'fossil_mushtree_hill', 30924: 'fossil_mushtree',
    30944: 'fossil_strange_machine', 30948: 'fossil_sea_rope',
    30796: 'fossil_bank_chest_sea', 30989: 'fossil_bank_chest_volcano', 30926: 'fossil_bank_chest_camp',
    30932: 'fossil_cooking_pot', 30934: 'fossil_spinning_wheel', 30936: 'fossil_loom', 30930: 'fossil_well',
    11763: 'fossil_camp_door', 31846: 'fossil_notice_board',
    30644: 'fossil_vines', 30645: 'fossil_tendrils', 30646: 'fossil_thick_vine', 30648: 'fossil_thick_vines',
    30852: 'fossil_burnt_tree', 30854: 'fossil_burnt_tree_large', 18137: 'fossil_windswept_tree',
    30519: 'herbiboar_start_1', 30520: 'herbiboar_start_2', 30521: 'herbiboar_start_3',
    30522: 'herbiboar_start_4', 30523: 'herbiboar_start_5', 30532: 'herbiboar_tunnel',
}
NAME.update({i: f'herbiboar_spot_{i}' for i in list(range(30533, 30552)) + [31479, 31480, 31481, 31482] if i not in (30538, 30548)})

MULTI = {30565: 'birdhouse_meadow_north', 30566: 'birdhouse_meadow_south',
         30567: 'birdhouse_valley_north', 30568: 'birdhouse_valley_south',
         30500: 'farming_seaweed_patch_1', 30501: 'farming_seaweed_patch_2'}
MULTI.update({i: f'herbiboar_tracks_{i}' for i in range(31303, 31375)})

ROCKS = {11364: 'ironrock1', 11365: 'ironrock2', 11366: 'coalrock1', 11367: 'coalrock2', 11372: 'mithrilrock1',
         11374: 'adamantiterock1', 11376: 'runiterock1', 11377: 'runiterock2'}

# what a building site or a growing thing looks like when nobody can build or grow it here
# the camp is built: Old School asks each player to build its bank, pot, wheel, loom and well
CHILD = {31427: 30926, 31428: 30928, 31429: 30930, 31430: 30932, 31431: 30934, 31432: 30936,
         30480: 30476, 30481: 30476, 30482: 30476, 31426: 30605,
         **{i: 30603 for i in range(31420, 31426)}}
# no poll booth, no dungeon marker with no icon here, no rowboat to build at the wyvern cave, no tree tops over the bare tree patches
DROP = {8720, 14108, 29916, 31300, 31301, 31302}

# Overlays, by the value a tile stores (the floor id plus one). The sea is six depths of a newer water texture
# here, and one water in 2006. The next lot are drawn by nothing at all in Old School, where the ground shows a
# colour only on the minimap: they take our own floor that is not drawn. 52 is the camp hut's planks.
WATER = 6; UNDRAWN = 42
FLOORS = {**{i: WATER for i in (520, 523, 526, 529, 532)},
          **{i: UNDRAWN for i in (51, 53, 55, 59, 61, 92, 136, 138, 152, 521)}, 52: 5, 95: 'fossil_pool'}
# An underlay is written as its number + 81 in one byte, so it has to be a floor below 174 and a new one cannot be: the
# seabed's 0x604040 is our mountain, 0x5c5444, and the beach's 0xb09058 our desert1, 0xb19a3d.
UNDERLAYS = {5: 'mountain', 26: 'desert1'}
FLO = {'fossil_pool': ('0x00c890', True)}

# The canal comes off the Salve's branch east of the Digsite and is dug through 2006's trees; the barge is on it.
CANAL = ['52_53', '53_53', '52_54']
CANAL_BOX = '3342,3445,3397,3460'
CANAL_FLOORS = {266: 'mountain_dark', 267: 'invisible_occ', 136: 'invisible_occ', 52: 'woodenfloor', 42: 'invisible'}

# WHAT THE SCRIPTS NEED of a loc and the cache does not say. An op line replaces the cache's; anything else is added.
def hacks():
    tree = lambda stump: ['op3=hidden', 'category=tree', f'param=next_loc_stage,{stump}']
    return {
        30852: tree('treestump2'), 30854: tree('treestump2'), 18137: tree('treestump2'), 1289: tree('treestump2'),
        30932: ['category=cooking_oven'], 30930: ['category=watersource'],
        11763: ['category=door_closed', 'param=next_loc_stage,fossil_camp_door_open'],
        30940: ['category=fossil_ladder_up'], 30938: ['category=fossil_ladder_up'],
        30941: ['category=fossil_ladder_down'], 30939: ['category=fossil_ladder_down'],
        **{i: ['category=fossil_bank_chest'] for i in (30796, 30989, 30926)},
        **{i: ['category=fossil_overgrowth'] for i in (30644, 30645, 30646, 30648)},
        **{i: ['category=herbiboar_start'] for i in range(30519, 30524)},
        **{i: ['category=herbiboar_spot'] for i in NAME if NAME[i].startswith('herbiboar_spot')},
    }

# who stands where, from the Old School wiki's own maps; the guard is on the bank, our barge having no deck to walk on
CRABS = [(3800,3752),(3802,3756),(3806,3755),(3817,3760),(3656,3878),(3657,3872),(3658,3875),(3707,3898),(3714,3881),
         (3714,3887),(3714,3898),(3715,3845),(3715,3870),(3716,3849),(3716,3862),(3718,3843),(3718,3878),(3718,3892),
         (3720,3868),(3722,3845),(3723,3897),(3726,3889),(3731,3844),(3732,3848),(3735,3888),(3736,3845),(3746,3848),
         (3751,3853)]
SPAWNS = [('ammonite_crab_inactive', x, z, 0) for x, z in CRABS] + [
    ('mattimeo', 3761, 3826, 0), ('barge_guard', 3361, 3446, 0), ('mernia', 3735, 10271, 1),
    ('farming_tools_leprechaun', 3730, 10271, 1)]

# imported locs that keep their options because something answers them
KEEP = set(NAME) | {1282, 1284, 1289, 2091, 2092}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--spawns', action='store_true', help='only stand the npcs in the maps; run once their own import has named them')
    ap.add_argument('--maps', default='C:/LostCityServer/caches/rev236 cache')
    ap.add_argument('--cache', default='C:/LostCityServer/caches/osrs-2746')
    a = ap.parse_args()
    if a.spawns: dropseqs(a.content); return spawn(a.content)
    ids = {}
    path = os.path.join(a.content, 'pack', 'loc.pack')
    def read_ids():
        ids.clear()
        for l in open(path):
            if '=' in l:
                i, n = l.strip().split('=', 1); ids[n] = int(i)
    pack_append(path, sorted(set(MULTI.values()), key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', n)]))
    read_ids()

    d = os.path.join(a.content, 'scripts', 'areas', 'area_fossil_island', 'configs')
    os.makedirs(d, exist_ok=True)
    flo, _ = pack_append(os.path.join(a.content, 'pack', 'flo.pack'), list(FLO))
    with open(os.path.join(d, 'fossil_island.flo'), 'w', newline='\n') as f:
        f.write('// The one Old School floor with no floor of the same colour in 2006 (importfossilisland.py).\n')
        for n, (c, over) in FLO.items():
            f.write(f'\n[{n}]\n' + ('overlay=yes\n' if over else '') + f'colour={c}\n')
    M.OVERLAY_REMAP.clear()
    M.OVERLAY_REMAP.update({k: flo[v] + 1 if isinstance(v, str) else v for k, v in FLOORS.items()})

    # a loc an earlier import brought in is defined where that import put it, and is used as it is
    theirs = set()
    def read_theirs(writing):
        theirs.clear()
        for f in glob.glob(os.path.join(a.content, 'scripts', '**', '*.loc'), recursive=True):
            if os.path.basename(f)[:-4] not in writing:
                theirs.update(re.findall(r'^\[(osrsloc_\d+)\]', open(f, encoding='latin-1').read(), re.M))

    resolve = LI.resolve
    def ours(st, locs, c377, oid):
        if oid in DROP: return ('drop', 'not here')
        if oid in MULTI: return ('reuse', ids[MULTI[oid]])
        if oid == 1276: return ('reuse', ids['tree'])
        if oid == 3263: return ('reuse', ids['swampbubbles'])  # the same bubbles, without the Underground Pass's "Cross"
        if oid in ROCKS: return ('reuse', ids[ROCKS[oid]])
        if oid in CHILD: return resolve(st, locs, c377, CHILD[oid])
        r = resolve(st, locs, c377, oid)
        # a loc this build already has, by a name a script knows, is not one to take the options off
        if r[0] == 'reuse' and oid in NAME: return ('import', oid)
        if r[0] == 'import' and f'osrsloc_{r[1]}' in theirs: return ('reuse', ids[f'osrsloc_{r[1]}'])
        return r
    LI.resolve = ours

    imp = LI.import_loc
    def strip(st, locs, oid, C, texnames, anim_names, lines, model_files, rename=None):
        name = imp(st, locs, oid, C, texnames, anim_names, lines, model_files, rename)
        if oid not in KEEP:
            at = max(i for i, l in enumerate(lines) if l == f'[{name}]')
            had = any(re.match(r'op\d=', l) for l in lines[at:])
            if had:
                lines[at:] = [l for l in lines[at:] if not re.match(r'op\d=|active=', l)]
                lines.insert(len(lines) - 1, 'active=no')
        if oid in CHILD.values():
            # which side it is used from is the placed loc's to say, and not one of these says anything: the built wheel's
            # own side is a tile nobody can stand on
            at = max(i for i, l in enumerate(lines) if l == f'[{name}]')
            lines[at:] = [l for l in lines[at:] if not l.startswith('forceapproach=')]
        for more in HACKS.get(oid, []):
            at = max(i for i, l in enumerate(lines) if l == f'[{name}]')
            if re.match(r'op\d=', more):
                lines[at:] = [l for l in lines[at:] if not l.startswith(more[:4])]
            lines.insert(len(lines) - (lines[-1] == ''), more)
        return name
    LI.import_loc = strip
    HACKS = hacks()

    maps = [(ISLAND, 'fossil_island_map'), (UNDERWATER, 'fossil_underwater_map')]
    for n, (regions, out) in enumerate(maps):
        read_theirs({o for _, o in maps[n:]}); read_ids()
        sys.argv = ['importosrsmap.py', '--maps', a.maps, '--cache', a.cache, '--content', a.content, '--out', os.path.join(d, out)]
        for r in regions: sys.argv += ['--region', r]
        for i, n in NAME.items(): sys.argv += ['--rename', f'{i}:{n}']
        for u, n in UNDERLAYS.items(): sys.argv += ['--underlay', f'{u}={n}']
        M.main()
        tidy(os.path.join(d, out))

    # the canal, last: it is a graft into squares that are 2006's
    read_theirs({'digsite_canal'}); read_ids()
    sys.argv = ['graftosrsmap.py', '--maps', a.maps, '--cache', a.cache, '--content', a.content, '--levels', '0,1,2',
                '--box', CANAL_BOX, '--out', os.path.join(d, 'digsite_canal')]
    for r in CANAL: sys.argv += ['--region', r]
    for o, n in CANAL_FLOORS.items(): sys.argv += ['--overlay', f'{o}={n}']
    G.main()
    tidy(os.path.join(d, 'digsite_canal'))


def dropseqs(content):
    """An animation another import already brought in stays where it is: ours goes."""
    mine = os.path.join(content, 'scripts', 'areas', 'area_fossil_island')
    have = set()
    for r, _, fs in os.walk(os.path.join(content, 'scripts')):
        if r.startswith(mine): continue
        for f in fs:
            if f.endswith('.seq'): have |= set(re.findall(r'(?m)^\[(.+?)\]', open(os.path.join(r, f), encoding='utf-8', errors='replace').read()))
    for f in os.listdir(os.path.join(mine, 'configs')):
        if not f.endswith('.seq'): continue
        q = os.path.join(mine, 'configs', f); s = open(q, encoding='utf-8', newline='').read()
        out = re.sub(r'(?m)^\[(.+?)\]\r?\n(?:(?!\[).*\r?\n?)*', lambda m: '' if m[1] in have else m[0], s)
        if out != s: open(q, 'w', encoding='utf-8', newline='').write(out)


def spawn(content):
    npc = {l.strip().split('=', 1)[1]: int(l.split('=', 1)[0]) for l in open(os.path.join(content, 'pack', 'npc.pack')) if '=' in l}
    by = {}
    for n, x, z, lv in SPAWNS: by.setdefault((x >> 6, z >> 6), []).append((lv, x & 63, z & 63, npc[n]))
    for (a, b), rows in by.items():
        f = os.path.join(content, 'maps', f'm{a}_{b}.jm2')
        raw = open(f, newline='').read(); nl = '\r\n' if '\r\n' in raw else '\n'
        head, tail = raw.replace('\r\n', '\n').split('==== NPC ====\n', 1)
        body, sep, rest = tail.partition('\n====') if '\n====' in tail else tail.partition('====')
        have = [l for l in body.split('\n') if l.strip()]
        for lv, x, z, i in rows:
            l = f'{lv} {x} {z}: {i}'
            if l not in have: have.append(l)
        have.sort(key=lambda l: [int(v) for v in re.split(r'[ :]+', l.strip())])
        out = head + '==== NPC ====\n' + '\n'.join(have) + '\n' + ('\n====' if sep else '') + rest
        open(f, 'w', newline='').write(out.replace('\n', nl))


# the importers write whatever line ending the machine likes
def tidy(out):
    for e in ('.loc', '.seq'):
        if os.path.exists(out + e):
            b = open(out + e, 'rb').read().replace(b'\r\n', b'\n')
            open(out + e, 'wb').write(b)


if __name__ == '__main__':
    main()
