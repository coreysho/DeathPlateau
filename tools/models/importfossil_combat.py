#!/usr/bin/env python3
"""
What fights on Fossil Island: the two Wyvern Caves, the wyverns, the ancient zygomite, the tar swamp's monsters
and its deranged archaeologist, and what they drop.

The house importers do the work; this names things and says which sequences and graphics belong to whom. Run once, on
a branch that has the island's own import; it stops if it has been run there before.

  python -I importfossil_combat.py --content ../../content --tmp <a scratch folder>
"""
import argparse, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importosrsnpc, importosrsspot, importosrs, importosrsmap as M
from animconvosrs import convert_seqs
from animconv474 import pack_append
from flatcache import Store

NPCS = """
7792 longtailed_wyvern ready=osrs:7650 walk=osrs:7650
7793 taloned_wyvern ready=osrs:7650 walk=osrs:7650
7794 spitting_wyvern ready=osrs:7650 walk=osrs:7650
7795 ancient_wyvern ready=osrs:7650 walk=osrs:7650
7777 weve ready=gnome_ready walk=gnome_ready
7797 ancient_zygomite ready=zygomite_ready walk=zygomite_adult_walk
8690 ancient_zygomite_fungi ready=zygomite_wiggle walk=zygomite_wiggle
7801 tar_bubbles ready=swampbubs walk=swampbubs
7804 tar_monster ready=osrs:7677 attack=osrs:7678 defend=osrs:7679 death=osrs:7676
7805 tar_monster_passive ready=osrs:7677
7802 hoop_snake ready=osrs:7682 walk=osrs:7683 attack=osrs:7685 defend=osrs:7686
7803 hoop_snake_stunned ready=osrs:7682 walk=osrs:7683
7806 deranged_archaeologist ready=book_chuck_ready walk=human_walk_f attack=book_chuck
"""
# What each is was read off a render of it: Old School names none of them. (7658, a crouch, has no use here.)
SEQS = {7650: 'fossil_wyvern_fly', 7651: 'fossil_wyvern_talons', 7652: 'fossil_wyvern_death', 7653: 'fossil_wyvern_breathe',
        7654: 'fossil_wyvern_tail', 7657: 'fossil_wyvern_spit', 7659: 'fossil_wyvern_block',
        7675: 'tar_monster_rise', 7676: 'tar_monster_sink', 7677: 'tar_monster_ready', 7678: 'tar_monster_attack',
        7679: 'tar_monster_block', 7680: 'tar_monster_ball', 7698: 'tar_monster_splash',
        7682: 'hoop_snake_ready', 7683: 'hoop_snake_walk', 7684: 'hoop_snake_roll', 7685: 'hoop_snake_attack', 7686: 'hoop_snake_block'}
SPOTS = {1259: 'archaeologist_book', 1260: 'archaeologist_book_special', 1392: 'ancient_zygomite_spore',
         1390: 'ancient_zygomite_jump', 1393: 'fossil_wyvern_breath', 1394: 'fossil_wyvern_ball',
         1404: 'tar_monster_ball', 1405: 'tar_monster_splash', 1408: 'hoop_snake_roll'}
ITEMS = {21637: 'wyvern_visage', 21634: 'ancient_wyvern_shield_uncharged', 21633: 'ancient_wyvern_shield',
         21643: 'granite_boots', 21624: 'hoop_snake', 30895: 'steel_ring'}

CAVES = ['56_159', '56_160']
CAVE_NAMES = {30878: 'fossil_wyvern_cave_exit', 30844: 'fossil_wyvern_hole_up', 29061: 'fossil_wyvern_step_down',
              31485: 'fossil_wyvern_step_up', 30847: 'fossil_wyvern_stairs_up', 30849: 'fossil_wyvern_stairs_down'}


# Two floors Old School has and 2006 has not, by the value a tile stores (the floor id plus one). An underlay cannot be new,
# so the hill's teal ground is the fairy ring's dark one and its grey the Wilderness's.
FLO = {'fossil_wyvern_hill': '0x003838', 'fossil_wyvern_cave': '0x587070'}
OVERLAYS = {63: 'fossil_wyvern_hill', 96: 'fossil_wyvern_cave'}
UNDERLAYS = {17: 'fairy_grass_dark', 1: 'wilderness4'}

seqs = {}


# EVERY SEQUENCE IS CONVERTED AT THE END, ALL TOGETHER. A frame group is written with only the frames its run asked for, so
# two runs that share a creature's group would leave the first with holes.
def later(st, names, content):
    for i, n in names.items(): seqs[i] = SEQS.get(i) or n
    return ''


def run(mod, argv):
    if hasattr(mod, 'convert_seqs'): mod.convert_seqs = later
    sys.argv = [mod.__name__] + argv
    mod.main()


def tidy(path):
    if os.path.exists(path):
        b = open(path, 'rb').read().replace(b'\r\n', b'\n')
        open(path, 'wb').write(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--tmp', required=True, help='a folder for the npc batch file')
    ap.add_argument('--maps', default='C:/LostCityServer/caches/rev236 cache')
    ap.add_argument('--cache', default='C:/LostCityServer/caches/osrs-2746')
    a = ap.parse_args()
    d = os.path.join(a.content, 'scripts', 'areas', 'area_fossil_island', 'configs')
    out = lambda n: os.path.join(d, n)
    if os.path.exists(out('fossil_combat.npc')): raise SystemExit('already imported here; the configs are edited by hand since')
    batch = os.path.join(a.tmp, 'fossil_combat_npcs.txt')
    open(batch, 'w').write(NPCS)
    run(importosrsnpc, [a.cache, '--batch', batch, '--content', a.content, '--out', out('fossil_combat')])
    t = open(out('fossil_combat.npc'), encoding='utf8', newline='').read()
    for i, n in SEQS.items(): t = t.replace(f'osrs_seq_{i}', n)
    open(out('fossil_combat.npc'), 'w', encoding='utf8', newline='').write(t)
    argv = [a.cache, '--content', a.content, '--out', out('fossil_combat_spots')]
    for i, n in SPOTS.items(): argv += ['--spot', f'{i}:{n}']
    for i, n in SEQS.items(): argv += ['--seq', f'{i}:{n}']
    run(importosrsspot, argv)
    argv = [a.cache, '--content', a.content, '--dir', os.path.dirname(d), '--out', out('fossil_combat.obj')]
    for i, n in ITEMS.items(): argv += ['--item', f'id:{i}={n}']
    run(importosrs, argv)
    tidy(out('fossil_combat.obj'))
    flo, _ = pack_append(os.path.join(a.content, 'pack', 'flo.pack'), list(FLO))
    with open(out('fossil_combat.flo'), 'w', newline='\n') as f:
        f.write('// The Wyvern Caves\' two floors, which 2006 has no overlay of the same colour for (importfossil_combat.py).\n')
        for n, c in FLO.items(): f.write(f'\n[{n}]\noverlay=yes\ncolour={c}\n')
    M.OVERLAY_REMAP.update({k: flo[v] + 1 for k, v in OVERLAYS.items()})
    argv = ['--maps', a.maps, '--cache', a.cache, '--content', a.content, '--out', out('fossil_wyvern_caves')]
    for r in CAVES: argv += ['--region', r]
    for i, n in CAVE_NAMES.items(): argv += ['--rename', f'{i}:{n}']
    for u, n in UNDERLAYS.items(): argv += ['--underlay', f'{u}={n}']
    run(M, argv)
    open(out('fossil_combat.seq'), 'w', newline='').write(convert_seqs(Store(a.cache), seqs, a.content))
    for n in ('fossil_combat.npc', 'fossil_combat_spots.spotanim', 'fossil_combat.obj', 'fossil_wyvern_caves.loc', 'fossil_combat.seq'):
        tidy(out(n))
    for n in ('fossil_combat_spots.seq', 'fossil_wyvern_caves.seq'):
        if os.path.exists(out(n)) and not os.path.getsize(out(n)): os.remove(out(n))


if __name__ == '__main__':
    main()
