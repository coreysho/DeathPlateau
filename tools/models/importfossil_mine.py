#!/usr/bin/env python3
"""
Fossil Island's Volcanic Mine: its two map squares, the boulders in all their sizes, Petrified Pete, the lava beasts,
what flies and falls in there, and the minigame's items.

The house importers do the work; this names things and says which sequences and graphics belong to whom. Run once, on
a branch that has the island's own import; it stops if it has been run there before.

  python -I importfossil_mine.py --content ../../content --tmp <a scratch folder>
"""
import argparse, glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importosrsnpc, importosrsspot, importosrs, importosrsmap as M
from animconvosrs import convert_seqs
from flatcache import Store

NPCS = """
7776 petrified_pete ready=osrs:6393 walk=osrs:6395
7817 lava_beast ready=osrs:7677 attack=osrs:7678 defend=osrs:7679 death=osrs:7676
7807 vmine_break_1 ready=osrs:7713
7808 vmine_float_2 ready=osrs:7712 walk=osrs:7712
7809 vmine_break_2 ready=osrs:7714
7810 vmine_float_3 ready=osrs:7712 walk=osrs:7712
7811 vmine_break_3 ready=osrs:7715
7812 vmine_float_4 ready=osrs:7712 walk=osrs:7712
7813 vmine_break_4 ready=osrs:7716
7814 vmine_float_5 ready=osrs:7712 walk=osrs:7712
7815 vmine_break_5 ready=osrs:7717
7816 vmine_float_6 ready=osrs:7712 walk=osrs:7712
"""
SEQS = {6393: 'petrified_pete_ready', 6395: 'petrified_pete_walk', 7675: 'lava_beast_rise', 7676: 'lava_beast_sink', 7677: 'lava_beast_ready', 7678: 'lava_beast_attack', 7679: 'lava_beast_block',
        7712: 'vmine_boulder_float', 7713: 'vmine_boulder_break_1', 7714: 'vmine_boulder_break_2', 7715: 'vmine_boulder_break_3',
        7716: 'vmine_boulder_break_4', 7717: 'vmine_boulder_break_5', 7738: 'human_fling_water', 7741: 'human_volcano_teleport',
        7743: 'vmine_gas_geyser', 7747: 'human_volcano_land', 7681: 'vmine_heat', 7720: 'vmine_whirlpool', 7722: 'vmine_chamber_blocked',
        7723: 'vmine_chamber', 7742: 'vmine_gas'}
SPOTS = {1403: 'lava_beast_bomb', 1406: 'vmine_stalactite', 1407: 'vmine_gas_jump', 1409: 'vmine_tablet', 659: 'vmine_meteor_blast', 660: 'vmine_meteor'}
ITEMS = {21532: 'iron_ore_fragment', 21533: 'silver_ore_fragment', 21534: 'coal_fragment', 21535: 'gold_ore_fragment',
         21536: 'mithril_ore_fragment', 21537: 'adamantite_ore_fragment', 21538: 'runite_ore_fragment', 21539: 'heatproof_vessel',
         21540: 'vmine_large_rock', 21541: 'volcanic_mine_teleport', 21697: 'ash_covered_tome', 25615: 'large_water_container',
         27693: 'vmine_ore_pack', 27695: 'dragon_pickaxe_broken'}

REGIONS = ['59_158', '59_159']
LOCS = {30997: 'vmine_lava', 30998: 'vmine_platform_1', 30999: 'vmine_platform_2', 31000: 'vmine_platform_3',
        31029: 'vmine_stairs_down', 31030: 'vmine_stairs_up', 31032: 'vmine_rope',
        31034: 'vmine_boulder_1', 31035: 'vmine_boulder_2', 31036: 'vmine_boulder_3', 31037: 'vmine_boulder_4', 31038: 'vmine_boulder_5',
        31039: 'vmine_whirlpool', 31040: 'vmine_vent', 31041: 'vmine_vent_below', 31042: 'vmine_heat', 31043: 'vmine_chamber', 31044: 'vmine_chamber_blocked',
        31045: 'vmine_rock', 31046: 'vmine_rock_gone', 31047: 'vmine_gas_1', 31048: 'vmine_gas_2', 31049: 'vmine_gas_3',
        31050: 'vmine_gas_4', 31051: 'vmine_gas_5', 31052: 'vmine_gas_6',
        # the wyvern caves are cut from this rock as well (importfossil_combat.py), on a branch of their own
        **{25325 + i: f'vmine_crag_{i}' for i in range(1, 6)}}
# No map shows these: a script puts them there.
UNPLACED = [30998, 30999, 31000, 31034, 31035, 31036, 31037, 31038, 31043, 31046]
MODEL_FIRST = 52000

seqs = {}


# EVERY SEQUENCE IS CONVERTED AT THE END, ALL TOGETHER, as in importfossil_combat.py: a frame group is written with only
# the frames its run asked for.
def later(st, names, content):
    for i, n in names.items(): seqs[i] = SEQS.get(i) or n
    return ''


def run(mod, argv):
    if hasattr(mod, 'convert_seqs'): mod.convert_seqs = later
    sys.argv = [mod.__name__] + argv
    mod.main()


def text(path, f):
    s = open(path, encoding='utf8', newline='').read()
    open(path, 'w', encoding='utf8', newline='').write(f(s.replace('\r\n', '\n')))


# The lava beast moves as the tar monster does, and importfossil_combat.py brings that in on a branch of its own. So these
# frames get names of their own, or the two would be one file with two owners when the branches meet.
def own_frames(content, before):
    new = [p for p in glob.glob(os.path.join(content, 'models', 'anim_osrs_*.anim')) if p not in before]
    for p in new: os.rename(p, p.replace('anim_osrs_', 'anim_vmine_'))
    names = {os.path.basename(p)[:-5] for p in new}
    swap = lambda s: re.sub(r'(anim|base)_osrs_(\d+)', lambda m: m.group(1) + '_vmine_' + m.group(2) if 'anim_osrs_' + m.group(2) in names else m.group(0), s)
    for n in ('anim', 'animset', 'base'): text(os.path.join(content, 'pack', n + '.pack'), swap)
    return swap


# Rock and rubble that some other place brought in already keeps its config there.
def once(content, path):
    have = set()
    for p in glob.glob(os.path.join(content, 'scripts', '**', '*.loc'), recursive=True):
        if os.path.normcase(os.path.abspath(p)) != os.path.normcase(os.path.abspath(path)):
            have |= set(re.findall(r'(?m)^\[(\w+)\]', open(p, encoding='utf8', errors='replace').read()))
    text(path, lambda s: re.sub(r'(?ms)^\[(\w+)\]\n.*?(?=^\[|\Z)', lambda m: '' if m.group(1) in have else m.group(0), s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--tmp', required=True, help='a folder for the npc batch file')
    ap.add_argument('--maps', default='C:/LostCityServer/caches/rev236 cache')
    ap.add_argument('--cache', default='C:/LostCityServer/caches/osrs-2746')
    a = ap.parse_args()
    d = os.path.join(a.content, 'scripts', 'areas', 'area_fossil_island', 'configs')
    out = lambda n: os.path.join(d, n)
    if os.path.exists(out('volcanic_mine.npc')): raise SystemExit('already imported here; the configs are edited by hand since')
    pack = os.path.join(a.content, 'pack', 'model.pack')
    pad = f'{MODEL_FIRST - 1}=__pad_mine\n'
    text(pack, lambda s: s + pad)
    batch = os.path.join(a.tmp, 'volcanic_mine_npcs.txt')
    open(batch, 'w').write(NPCS)
    run(importosrsnpc, [a.cache, '--batch', batch, '--content', a.content, '--out', out('volcanic_mine')])
    argv = [a.cache, '--content', a.content, '--out', out('volcanic_mine_spots')]
    for i, n in SPOTS.items(): argv += ['--spot', f'{i}:{n}']
    for i, n in SEQS.items(): argv += ['--seq', f'{i}:{n}']
    run(importosrsspot, argv)
    argv = [a.cache, '--content', a.content, '--dir', os.path.dirname(d), '--out', out('volcanic_mine.obj')]
    for i, n in ITEMS.items(): argv += ['--item', f'id:{i}={n}']
    run(importosrs, argv)
    argv = ['--maps', a.maps, '--cache', a.cache, '--content', a.content, '--out', out('volcanic_mine_map')]
    for r in REGIONS: argv += ['--region', r]
    for i in UNPLACED: argv += ['--extra-loc', str(i)]
    for i, n in LOCS.items(): argv += ['--rename', f'{i}:{n}']
    run(M, argv)
    text(pack, lambda s: s.replace(pad, ''))
    before = set(glob.glob(os.path.join(a.content, 'models', 'anim_osrs_*.anim')))
    seqtext = convert_seqs(Store(a.cache), seqs, a.content)
    swap = own_frames(a.content, before)
    open(out('volcanic_mine.seq'), 'w', newline='').write(swap(seqtext.replace('\r\n', '\n')))
    named = lambda s: re.sub(r'osrs(?:loc_anim|_seq)_(\d+)', lambda m: seqs.get(int(m.group(1)), m.group(0)), s)
    for n in ('volcanic_mine.npc', 'volcanic_mine_spots.spotanim', 'volcanic_mine.obj', 'volcanic_mine_map.loc'): text(out(n), named)
    once(a.content, out('volcanic_mine_map.loc'))
    for n in ('volcanic_mine_spots.seq', 'volcanic_mine_map.seq'):
        if os.path.exists(out(n)) and not os.path.getsize(out(n)): os.remove(out(n))


if __name__ == '__main__':
    main()
