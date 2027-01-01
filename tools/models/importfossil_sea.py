#!/usr/bin/env python3
"""
What is under the sea off Fossil Island: the mermaid's domain (the square east of the seaweed patches), what a chest,
a clam, a net and a pile of bowls look like in each of their states, the merfolk, the fish, the lobstrosities, and
the things that come out of the water.

The house importers do the work; this names things and says which sequence belongs to whom. Run once, on a branch that
has the island's own import (importfossilisland.py), which brought the square to the west; it stops if it has been run.

  python -I importfossil_sea.py --content ../../content --tmp <a scratch folder>
"""
import argparse, glob, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importosrsnpc, importosrs, importosrsmap as M, importosrslocs
import osrslocimport as LI
from animconvosrs import convert_seqs
from animconv474 import pack_append
from flatcache import Store
from importfossilisland import FLOORS, UNDERLAYS

DOMAIN = '59_160'
# The model numbers start here: the packer refuses a line in model.pack that is nobody's, so there is no pad to do it.
FIRST_MODEL = 50800

# locs of the western square that nothing used and that came in as osrsloc_<id>
RENAME = {30952: 'drift_net_none', 30967: 'fishbowl_pile_empty', 30970: 'fossil_clam', 30972: 'fossil_sea_chest',
          30783: 'fossil_current', 30956: 'fossil_bubbles', 30957: 'fossil_air_bubble', 30959: 'fossil_sea_tunnel',
          30960: 'plant_door_domain', 30961: 'plant_door_nets', 30962: 'fossil_sea_crack', 30964: 'fossil_sea_gap',
          30966: 'fossil_sea_hole', 31843: 'annette_loc', 31845: 'ceto_tunnel'}
# and those of the eastern one
NAME = {30766: 'fossil_ship_gap', 30767: 'fossil_ship_crack'}
STATES = {30953: 'drift_net_set', 30954: 'drift_net_catching', 30955: 'drift_net_full', 30968: 'fishbowl_pile_mine',
          30969: 'fossil_clam_open', 30971: 'fossil_sea_chest_open'}

NPCS = """
7510 annette ready=osrs:7647
7783 ceto ready=osrs:7647
7784 mairin ready=osrs:7669
8667 puffer_fish ready=osrs:7663 walk=osrs:7664
7781 puffer_fish_flat ready=osrs:7661 walk=osrs:7662
7782 fish_shoal ready=shoal_ready walk=shoal_walk
7757 farming_tools_leprechaun_sea ready=osrs:7649
7796 lobstrosity ready=osrs:6263 walk=osrs:6264 attack=osrs:6265 defend=osrs:6266 death=osrs:6267
"""
SEQS = {7701: 'human_inhale_pufferfish', 7739: 'human_fail_pufferfish', 7702: 'human_swim_cavewall', 7703: 'human_swim_fast',
        7704: 'human_swim_shipwall', 7705: 'human_swim_hole_enter', 7706: 'human_swim_hole_leave', 7707: 'human_swim_steal',
        7708: 'human_swim_steal_fail', 7709: 'human_swim_steal_success', 7710: 'human_swim_steal_fail_end',
        7660: 'puffer_fish_puff', 7661: 'puffer_fish_flat_ready', 7662: 'puffer_fish_flat_swim', 7663: 'puffer_fish_ready',
        7664: 'puffer_fish_swim', 7649: 'farming_tools_leprechaun_sea_ready', 7669: 'mairin_ready', 7673: 'fossil_clam_shut', 7674: 'fossil_clam_open',
        6263: 'lobstrosity_ready', 6264: 'lobstrosity_walk', 6265: 'lobstrosity_attack', 6266: 'lobstrosity_defend',
        6267: 'lobstrosity_death'}
ITEMS = {21649: 'merfolk_trident', 21652: 'drift_net', 21655: 'pufferfish', 21656: 'mermaids_tear', 21658: 'mermaids_tear_2',
         21659: 'mermaids_tear_3', 21660: 'mermaids_tear_4', 21661: 'mermaids_tear_5', 22207: 'glistening_tear',
         21693: 'bowl_of_fish'}

seqs = {}


# Every sequence is converted at the end, all together: two runs that share a creature's frames leave the first with holes.
def later(st, names, content):
    for i, n in names.items(): seqs[i] = SEQS.get(i) or n
    return ''


def run(mod, argv):
    if hasattr(mod, 'convert_seqs'): mod.convert_seqs = later
    sys.argv = [mod.__name__] + argv
    mod.main()


def tidy(path, renamed=()):
    if not os.path.exists(path): return
    s = open(path, encoding='latin-1', newline='').read().replace('\r\n', '\n')
    for a, b in renamed: s = re.sub(rf'\b{a}\b', b, s)
    open(path, 'w', encoding='latin-1', newline='').write(s)


# ---------------------------------------------------------------------------- music

SONGS = {503: 'lagoon', 507: 'lava is mine', 512: 'preservation', 513: 'preserved', 514: 'fossilised'}


def track_to_midi(b):
    """An Old School music track (index 6) as an ordinary type 1 midi. The packed form keeps every kind of byte in its own run,
    each as the difference from the one before; the runs are walked side by side here."""
    n, div = b[-3], struct.unpack('>H', b[-2:])[0]
    p = 0; cnt = [0]*7; tempos = 0
    for _ in range(n):
        while True:
            op = b[p]; p += 1
            if op == 7: break
            if op == 23: tempos += 1
            else: cnt[op & 15] += 1
    on, off, ctl, wheel, chan, key, prog = cnt
    def var(q):
        v = 0
        while True:
            c = b[q]; q += 1; v = v << 7 | c & 127
            if c < 128: return v, q
    delta = p
    for _ in range(n + tempos + sum(cnt)): _, p = var(p)
    ctls = p; p += ctl
    kinds = {}; c = 0; SW = (64, 65, 120, 121, 123)
    OWN = {1:'mod', 33:'modl', 7:'vol', 39:'voll', 10:'pan', 42:'panl', 99:'nrm', 98:'nrl', 101:'rm', 100:'rl'}
    kind = lambda c: 'bank' if c in (0, 32) else 'sw' if c in SW else OWN.get(c, 'other')
    for i in range(ctl):
        c = c + b[ctls+i] & 127; kinds[kind(c)] = kinds.get(kind(c), 0) + 1
    k = lambda x: kinds.get(x, 0)
    at = {}
    for name, size in (('sw',k('sw')),('key',key),('chan',chan),('wheel',wheel),('mod',k('mod')),('vol',k('vol')),('pan',k('pan')),
                       ('note',on+off+key),('onv',on),('other',k('other')),('offv',off),('modl',k('modl')),('voll',k('voll')),('panl',k('panl')),
                       ('bank',prog+k('bank')),('wheell',wheel),('nrm',k('nrm')),('nrl',k('nrl')),('rm',k('rm')),('rl',k('rl')),('tempo',tempos*3)):
        at[name] = p; p += size
    assert p == len(b) - 3, (p, len(b))
    def nxt(name):
        v = b[at[name]]; at[name] += 1; return v
    out = bytearray(b'MThd' + struct.pack('>IHHH', 6, 1 if n > 1 else 0, n, div))
    ops = 0; ch = note = onv = offv = wh = cha = keyv = c = 0; val = [0]*128; banks = set(); progs = set(); notes = []
    cur = [[0,0] for _ in range(16)]
    for _ in range(n):
        t = bytearray(); last = -1
        while True:
            q = delta; _, delta = var(delta); t += b[q:delta]
            op = b[ops]; ops += 1
            if op == 7: t += b'\xff\x2f\x00'; break
            if op == 23:
                t += b'\xff\x51\x03' + bytes(nxt('tempo') for _ in range(3)); continue
            ch ^= op >> 4; o = op & 15
            if o == 0: note += nxt('note'); onv += nxt('onv'); t += bytes((144+ch, note&127, onv&127)); notes.append(note&127)
            elif o == 1: note += nxt('note'); offv += nxt('offv'); t += bytes((128+ch, note&127, offv&127))
            elif o == 2:
                c = c + b[ctls] & 127; ctls += 1; val[c] += nxt(kind(c)); t += bytes((176+ch, c, val[c]&127))
                if c in (0, 32): cur[ch][0 if c == 0 else 1] = val[c]&127
            elif o == 3: wh += nxt('wheell'); wh += nxt('wheel') << 7; t += bytes((224+ch, wh&127, wh>>7&127))
            elif o == 4: cha += nxt('chan'); t += bytes((208+ch, cha&127))
            elif o == 5: note += nxt('note'); keyv += nxt('key'); t += bytes((160+ch, note&127, keyv&127))
            elif o == 6: pr = nxt('bank'); progs.add((ch, tuple(cur[ch]), pr)); t += bytes((192+ch, pr&127))
        out += b'MTrk' + struct.pack('>I', len(t)) + t
    return bytes(out)


# The client unpacks a file into 65,000 bytes and no more (OnDemand.data). Lava is Mine is 121,216, and is its first 88 bars and
# then the middle of them again before it goes round: it goes round at bar 88 instead.
CLIENT_ROOM = 65000
BARS = {507: 88}


def fit(mid, bars):
    """The song's first so many bars, written small: a note is let go by striking it at nothing, so that a run of notes needs its
    first byte only once. Nothing is left ringing at the end."""
    n, div = struct.unpack('>HH', mid[10:14]); end = bars * div * 4; p = 14; out = bytearray(mid[:14])
    def var(q):
        v = 0
        while True:
            c = mid[q]; q += 1; v = v << 7 | c & 127
            if c < 128: return v, q
    def put(v):
        s = [v & 127]
        while v > 127: v >>= 7; s.append(v & 127 | 128)
        return bytes(reversed(s))
    for _ in range(n):
        stop = p + 8 + struct.unpack('>I', mid[p+4:p+8])[0]; p += 8
        t = bytearray(); at = wrote = 0; status = running = -1; ringing = set()
        while p < stop:
            d, p = var(p); at += d
            if mid[p] & 128: status = mid[p]; p += 1
            if status == 255:
                size, q = var(p + 1); body = mid[p-1:q+size]; ty = mid[p]; p = q + size
                if ty == 47 or at >= end: continue
                t += put(at - wrote) + body; wrote = at; running = -1; continue
            size = 1 if status >> 4 in (12, 13) else 2; body = mid[p:p+size]; p += size
            if at >= end: continue
            st = status
            if st >> 4 == 8: st = 144 | st & 15; body = bytes((body[0], 0))
            if st >> 4 == 9: (ringing.add if body[1] else ringing.discard)((st, body[0]))
            t += put(at - wrote) + (b'' if st == running else bytes((st,))) + body; wrote = at; running = st
        for st, note in sorted(ringing):
            t += put(end - wrote) + bytes((st, note, 0)); wrote = end
        t += put(end - wrote if t else 0) + b'\xff\x2f\x00'
        out += b'MTrk' + struct.pack('>I', len(t)) + t
    return bytes(out)


def songs(cache, content):
    """The island's five songs into content/songs. pack/midi.pack, the music tab and the squares they play in are by hand."""
    st = Store(cache)
    for i, n in SONGS.items():
        mid = track_to_midi(st.read(6, i))
        if i in BARS: mid = fit(mid, BARS[i])
        assert len(mid) < CLIENT_ROOM, (n, len(mid))
        with open(os.path.join(content, 'songs', n + '.mid'), 'wb') as f: f.write(mid)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--tmp', required=True)
    ap.add_argument('--maps', default='C:/LostCityServer/caches/rev236 cache')
    ap.add_argument('--cache', default='C:/LostCityServer/caches/osrs-2746')
    ap.add_argument('--songs', action='store_true', help='only the music, which can be run again')
    a = ap.parse_args()
    C = a.content
    if a.songs: return songs(a.cache, C)
    d = os.path.join(C, 'scripts', 'areas', 'area_fossil_island', 'configs')
    out = lambda n: os.path.join(d, n)
    if os.path.exists(out('fossil_sea.npc')): raise SystemExit('already imported here; the configs are edited by hand since')
    pack = lambda n: os.path.join(C, 'pack', n + '.pack')
    with open(pack('model'), 'a', newline='') as f: f.write(f'{FIRST_MODEL - 1}=__pad_sea\n')

    tidy(pack('loc'), [(f'osrsloc_{i}', n) for i, n in RENAME.items()])
    # the config's own name and what is said of it; its model keeps the number it came with
    p = out('fossil_underwater_map.loc'); s = open(p, encoding='latin-1', newline='').read()
    for i, n in RENAME.items(): s = s.replace(f'[osrsloc_{i}]', f'[{n}]')
    open(p, 'w', encoding='latin-1', newline='').write(s)

    batch = os.path.join(a.tmp, 'fossil_sea_npcs.txt'); open(batch, 'w').write(NPCS)
    run(importosrsnpc, [a.cache, '--batch', batch, '--content', C, '--out', out('fossil_sea')])
    tidy(out('fossil_sea.npc'), [(f'osrs_seq_{i}', n) for i, n in SEQS.items()])

    argv = [a.cache, '--content', C, '--dir', os.path.dirname(d), '--out', out('fossil_sea.obj')]
    for i, n in ITEMS.items(): argv += ['--item', f'id:{i}={n}']
    run(importosrs, argv)
    tidy(out('fossil_sea.obj'))

    argv = [a.cache, '--content', C, '--out', out('fossil_sea_states')]
    for i, n in STATES.items(): argv += ['--loc', str(i), '--rename', f'{i}:{n}']
    run(importosrslocs, argv)
    tidy(out('fossil_sea_states.loc'))

    # a loc an earlier import brought in is used as it is
    ids = {l.strip().split('=', 1)[1]: int(l.split('=', 1)[0]) for l in open(pack('loc')) if '=' in l}
    theirs = set()
    for f in glob.glob(os.path.join(C, 'scripts', '**', '*.loc'), recursive=True):
        theirs.update(re.findall(r'^\[(osrsloc_\d+)\]', open(f, encoding='latin-1').read(), re.M))
    resolve = LI.resolve
    def ours(st, locs, c377, oid):
        if oid in RENAME: return ('reuse', ids[RENAME[oid]])
        r = resolve(st, locs, c377, oid)
        if r[0] == 'import' and f'osrsloc_{r[1]}' in theirs: return ('reuse', ids[f'osrsloc_{r[1]}'])
        return r
    LI.resolve = ours
    M.OVERLAY_REMAP.clear(); M.OVERLAY_REMAP.update({k: v for k, v in FLOORS.items() if isinstance(v, int)})
    argv = ['--maps', a.maps, '--cache', a.cache, '--content', C, '--out', out('fossil_domain_map'), '--region', DOMAIN]
    for i, n in NAME.items(): argv += ['--rename', f'{i}:{n}']
    for u, n in UNDERLAYS.items(): argv += ['--underlay', f'{u}={n}']
    run(M, argv)
    songs(a.cache, C)
    tidy(out('fossil_domain_map.loc'))

    have = set()
    for f in glob.glob(os.path.join(C, 'scripts', '**', '*.seq'), recursive=True):
        have |= set(re.findall(r'(?m)^\[(.+?)\]', open(f, encoding='utf-8', errors='replace').read()))
    seqs.update(SEQS)
    todo = {i: n for i, n in seqs.items() if n not in have}
    open(out('fossil_sea.seq'), 'w', newline='').write(convert_seqs(Store(a.cache), todo, C))
    tidy(out('fossil_sea.seq'))
    for f in glob.glob(out('fossil_*')):
        if not os.path.getsize(f): os.remove(f)
    tidy(pack('model'), [(rf'{FIRST_MODEL - 1}=__pad_sea\n', '')])
    s = open(pack('model'), newline='').read().replace(f'{FIRST_MODEL - 1}=__pad_sea\n', '')
    open(pack('model'), 'w', newline='').write(s)


if __name__ == '__main__':
    main()
