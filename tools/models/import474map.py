#!/usr/bin/env python3
"""
Import map squares from the rev 474 (Oct 2007) cache into Lost City .jm2 - first user: the
Construction room templates m29_79 / m30_79, which the 377 content never had.

Why 474 and not OSRS: OSRS rev236 has no m29_79 at all, and 474's terrain and models are already
377-format (claude/cache-import-474.md), so nothing needs re-encoding - only matching and copying.

  * terrain  - 474 m-files are the 377 byte format (opcode 0 end, 1 height, 2-49 overlay+shape,
               50-81 flags, 82+ underlay). Decoded here and written as jm2 MAP lines. The decode must
               consume the file exactly or the square is refused.
  * locs     - 474 l-files are XTEA-encrypted; keys come from the OpenRS2 keys JSON sitting in the
               cache folder (keys-*.json). Each 474 loc id is resolved:
                 REUSE  377 loc with the same id whose display name, size, recolours and model BYTES
                        all match (ids drift between 2006 and 2007, so the id alone proves nothing);
                 REUSE  any other 377 loc with that exact name/size/recolours/model bytes;
                 IMPORT new `loc474_<id>`: 474 model bytes copied (377-format already), recolours
                        baked into the model when RGB15 cannot express them, a .loc config, and
                        loc.pack / model.pack entries.
Multi-locs (varbit transforms) take their default child, as the OSRS importer does.

    python3 tools/models/import474map.py "caches/474 cache" --region 29_79 --region 30_79 \
        --content content --out content/scripts/skill_construction/configs/poh_templates [--dry-run]
"""
import argparse, glob, hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dat2 import Store
from reftable import RefTable, split_group
from importosrsmap import container
import osrsmap, jm2
from osrsloc import decode_osrs_loc
from osrslocimport import Content377, SUFFIX, default_child
from importosrs import hsl16_to_rgb15
from osrs2ob2 import parse_ob2, encode as encode_ob2, roundtrip, convert_checked
from animconv474 import pack_append

def jh(n):
    h = 0
    for c in n: h = (h * 31 + ord(c)) & 0xFFFFFFFF
    return h

def decode_terrain_377(b):
    """-> {(level, x, z): jm2 tile dict}; raises unless every byte is consumed."""
    p = 0; land = {}
    for lv in range(4):
        for x in range(64):
            for z in range(64):
                d = dict(jm2.EMPTY)
                while True:
                    op = b[p]; p += 1
                    if op == 0: break
                    if op == 1:
                        d['h'] = b[p]; p += 1; break
                    if op <= 49:
                        d['ov'] = b[p]; p += 1; d['shape'] = (op - 2) >> 2; d['rot'] = (op - 2) & 3
                    elif op <= 81: d['flags'] = op - 49
                    else: d['un'] = op - 81
                land[(lv, x, z)] = d
    if p != len(b): raise ValueError(f'terrain walk {p} != {len(b)}')
    return land

class Cache474:
    def __init__(s, path):
        s.st = Store(path)
        rt = RefTable(s.st.read(255, 5), strict=False)
        s.maps = {nh: g for g, nh in rt.group_names.items()}
        kf = [f for f in os.listdir(path) if f.startswith('keys') and f.endswith('.json')]
        if not kf: raise SystemExit(f'no keys-*.json in {path} (OpenRS2 XTEA keys for this cache)')
        s.keys = {r['name']: r for r in json.load(open(os.path.join(path, kf[0])))}
        rt2 = RefTable(s.st.read(255, 2), strict=False)
        ids = rt2.file_ids[6]
        s.locs = {}
        for i, f in zip(ids, split_group(s.st.read(2, 6), len(ids))):
            if not f: continue
            try: s.locs[i] = decode_osrs_loc(f, rev474=True)
            except Exception: pass
    def terrain(s, reg):
        g = s.maps.get(jh('m' + reg))
        if g is None: raise SystemExit(f'no m{reg} in the 474 cache')
        return decode_terrain_377(s.st.read(5, g))
    def locs_of(s, reg, keyless_empty=False):
        k = s.keys.get('l' + reg)
        if k is None:
            # OpenRS2 has no key for a loc file that holds nothing - the open sea around an island.
            # Only the caller can say it expects that, so it is an error unless asked for.
            if keyless_empty: return []
            raise SystemExit(f'no XTEA key for l{reg}')
        return osrsmap.decode_locs(container(s.st.raw(5, k['group']), k['key']))
    def model(s, mid):
        return s.st.read(7, mid)

def model_key(files):
    return tuple(sorted(hashlib.sha1(b).hexdigest() for b in files))

class Resolver:
    def __init__(s, c474, c377):
        s.c, s.c3 = c474, c377
        s.by_sig = {}                                  # (name, w, l, recols, model hashes) -> 377 id
        for lid, name in c377.ids.items():
            sig = s.sig377(lid)
            if sig: s.by_sig.setdefault(sig, lid)
    def files377(s, lid):
        name = s.c3.ids.get(lid)
        if name is None or name not in s.c3.cfg: return None
        out = []
        for k, v in s.c3.cfg[name]:
            if not k.startswith('model'): continue
            for sfx in SUFFIX.values():
                p = s.c3.modelfiles.get(v + sfx)
                if p: out.append(open(p, 'rb').read())
            if not any(s.c3.modelfiles.get(v + sfx) for sfx in SUFFIX.values()) and s.c3.modelfiles.get(v):
                out.append(open(s.c3.modelfiles[v], 'rb').read())
        return out
    def sig377(s, lid):
        f = s.files377(lid)
        if not f: return None
        n = s.c3.value(lid, 'name')
        w = int(s.c3.value(lid, 'width') or 1); l = int(s.c3.value(lid, 'length') or 1)
        return (n or None, w, l, tuple(sorted(s.c3.recols(lid))), model_key(f))
    def sig474(s, d):
        f = [s.c.model(m) for m, _ in d.get('models', [])]
        if not f or any(x is None for x in f): return None
        n = d.get('name'); n = None if n in (None, 'null') else n
        return (n, d.get('width', 1), d.get('length', 1), tuple(sorted(d.get('recol') or [])), model_key(f))
    def resolve(s, oid):
        d = s.c.locs.get(oid)
        if d is None: return ('drop', 'no such 474 loc')
        ch = default_child(d, s.c.locs)
        if ch == -1: return ('drop', 'transformer with no default')
        if ch is not None: return s.resolve(ch)
        # A map icon (a quest start, a dungeon entrance) has no model in 474 and the icon is all it
        # is. import_loc writes no mapfunction, so importing one gave an invisible loc with no icon:
        # use the 377 loc that draws the same icon - its own id where that matches, as it does for
        # every icon 377 had.
        if not d.get('models') and 'mapfunction' in d:
            mf = str(d['mapfunction'])
            if (s.c3.value(oid, 'mapfunction') or None) == mf: return ('reuse', oid)
            for lid in sorted(s.c3.ids):
                if (s.c3.value(lid, 'mapfunction') or None) == mf: return ('reuse', lid)
        if not d.get('models'): return ('import', oid)
        if d.get('retex'): return ('import', oid)
        sig = s.sig474(d)
        if sig is None: return ('import', oid)
        if s.sig377(oid) == sig: return ('reuse', oid)
        # A loc with an area sound or a map icon is not just its model: the signature below matches
        # on looks alone, and every invisible 474 sound loc looks exactly like minigame_start_icon -
        # so Lunar Isle and two charter piers came in as 38 and 5 minigame icons, with no sound. Such
        # a loc is only reused under its own id; otherwise it comes in as itself, and
        # importlocsounds474.py gives it its sound.
        if sig in s.by_sig and not ('bgsound' in d or 'randomsound' in d or 'mapfunction' in d):
            return ('reuse', s.by_sig[sig])
        if s.same_object(oid, d): return ('reuse', oid)
        return ('import', oid)
    def same_object(s, oid, d):
        """Same id, same name/size/recolours/shape set, and at least one model byte-identical: the
        object 377 already has, with a model Jagex touched up in 2007 (desertwall, brickwall and
        yanille_poh_wall all differ by one or two shapes). Keep 377's own art rather than import a
        near-duplicate of a wall that is used all over the world."""
        name = s.c3.ids.get(oid)
        if name is None or name not in s.c3.cfg: return False
        n4 = d.get('name'); n4 = None if n4 in (None, 'null') else n4
        if (s.c3.value(oid, 'name') or None) != n4: return False
        if (int(s.c3.value(oid, 'width') or 1), int(s.c3.value(oid, 'length') or 1)) != (d.get('width', 1), d.get('length', 1)): return False
        if sorted(s.c3.recols(oid)) != sorted(d.get('recol') or []): return False
        base = [v for k, v in s.c3.cfg[name] if k == 'model']
        if len(base) != 1: return False
        same = 0
        for mid, t in d['models']:
            p = s.c3.modelfiles.get(base[0] + SUFFIX[t]) or (s.c3.modelfiles.get(base[0]) if t == 10 else None)
            if p is None: return False
            same += open(p, 'rb').read() == s.c.model(mid)
        return same > 0

def import_loc(c, oid, lines, model_files, notes, rename=None):
    d = c.locs[oid]
    # loc474_<id> unless the caller named it. 474 gives most scenery a name, but names repeat -
    # a God Wars boss door and the one next to it are both 'Big door' - so the id is the identity
    # and --rename is how a loc that content has to NAME gets a name content can read.
    name = (rename or {}).get(oid) or f'loc474_{oid}'
    slots = {}
    for mid, t in d.get('models', []):
        k = 0
        while t in slots.get(k, {}): k += 1
        slots.setdefault(k, {})[t] = mid
    L = [f'[{name}]', f'// rev 474 loc {oid} (import474map.py)']
    if d.get('name') and d['name'] != 'null': L.append(f"name={d['name']}")
    # Construction hotspots ("Chair space", "Door hotspot"...) all carry op5 Build. Tagged so a house can
    # hide them outside build mode (instance_loccategory) - otherwise door hotspots wall off every doorway.
    if 'Build' in d.get('ops', {}).values(): L.append('category=poh_hotspot')
    recol_cfg = []; bake = []
    for a, b in d.get('recol') or []:
        ra, oka = hsl16_to_rgb15(a); rb, okb = hsl16_to_rgb15(b)
        if oka and okb: recol_cfg.append((ra, rb))
        else: bake.append((a, b))
    for k in sorted(slots):
        base = name if k == 0 else f'{name}_{k + 1}'
        L.append(('model' if k == 0 else f'model{k + 1}') + f'={base}')
        for t, mid in slots[k].items():
            raw = c.model(mid)
            if raw is None: raise SystemExit(f'loc {oid}: 474 model {mid} missing')
            # 474 ships TWO model formats and this used to refuse the newer one outright, which
            # dropped every loc built on it - the five that flank the God Wars doors among them.
            # osrsmodel._layout1 reads it now, so it is converted to the 377 format the same way an
            # OSRS model is, and still refused when the decoder cannot account for the whole body.
            if raw[-2:] == b'\xff\xff':
                ob2, m, why = convert_checked(raw)
                if ob2 is None: raise SystemExit(f'loc {oid}: model {mid} ({why})')
                raw = ob2
            else:
                m = parse_ob2(raw)
            if bake:
                for i in range(m['fcount']):
                    if m['finfo'] and m['finfo'][i] & 2: continue
                    for a, b in bake:
                        if m['colour'][i] == a: m['colour'][i] = b; break
                raw = encode_ob2(m)
                ok, why = roundtrip(raw, m)
                if not ok: raise SystemExit(f'loc {oid} model {mid}: {why}')
            if m['finfo'] and any(f & 2 and m['colour'][i] >= 50 for i, f in enumerate(m['finfo'])):
                notes.append(f'{name}: model {mid} uses a texture id >= 50')
            model_files[base + SUFFIX[t]] = raw
    for i, (a, b) in enumerate(recol_cfg, 1):
        L.append(f'recol{i}s={a}'); L.append(f'recol{i}d={b}')
    for k in ('width', 'length'):
        if d.get(k, 1) != 1: L.append(f'{k}={d[k]}')
    if d.get('blockwalk') is False: L.append('blockwalk=no')
    if d.get('blockrange') is False: L.append('blockrange=no')
    if 'active' in d: L.append('active=' + ('yes' if d['active'] else 'no'))
    for k in ('hillskew', 'sharelight', 'occlude', 'mirror', 'forcedecor', 'breakroutefinding'):
        if d.get(k): L.append(f'{k}=yes')
    if d.get('shadow') is False: L.append('shadow=no')
    for k in ('wallwidth', 'mapscene', 'resizex', 'resizey', 'resizez', 'offsetx', 'offsety', 'offsetz'):
        if k in d: L.append(f'{k}={d[k]}')
    if 'ambient' in d: L.append(f"ambient={d['ambient'] & 0xFF}")
    if 'contrast' in d: L.append(f"contrast={d['contrast'] & 0xFF}")     # 474 lights like 377 (x5)
    if 'raiseobject' in d: L.append('raiseobject=' + ('yes' if d['raiseobject'] else 'no'))
    fa = {0b1110: 'north', 0b1101: 'east', 0b1011: 'south', 0b0111: 'west'}.get((d.get('forceapproach') or 0) & 0xF)
    if fa: L.append(f'forceapproach={fa}')
    for i, t in sorted(d['ops'].items()): L.append(f'op{i}={t}')
    if d.get('anim') is not None: notes.append(f'{name}: 474 anim {d["anim"]} not converted (loc left static)')
    lines.extend(L + [''])
    return name

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cache'); ap.add_argument('--region', action='append', required=True)
    ap.add_argument('--content', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--rename', action='append', default=[], metavar='ID:NAME',
                    help='name an imported loc, repeatable (e.g. 26425:gwd_door_bandos). Without one a loc'
                         ' is loc474_<id>, which is fine for scenery and unreadable for anything a script'
                         ' has to reference.')
    ap.add_argument('--skip-loc', action='append', type=int, default=[],
                    help='474 loc id to leave out of the map, repeatable. The import REFUSES a model it'
                         ' cannot carry rather than dropping it quietly; naming the id here is how you say'
                         ' you looked at it and it can go.')
    ap.add_argument('--header', action='append', default=[],
                    help="a comment line for the top of the .loc (repeatable); without one the file says only where it came from")
    ap.add_argument('--only-loc', action='append', type=int, default=[], metavar='ID',
                    help='import ONLY these 474 loc ids, repeatable. With --merge this is how locs an'
                         ' earlier import dropped are added to a map that already exists.')
    ap.add_argument('--dest-region', action='append', default=[], metavar='SRC:DEST',
                    help='write the square read from SRC as m<DEST>.jm2 instead of m<SRC>.jm2,'
                         ' repeatable. For a 2007 dungeon whose own square this build has'
                         ' already given to something else: 474 keeps the Slug Menace temple in'
                         ' m36_79, which here is Zulrah. Local coordinates are untouched - a'
                         ' square name is only a container - so the room arrives whole at a'
                         ' different absolute coord, which is the coord the scripts then use.')
    ap.add_argument('--merge', action='store_true',
                    help='add the placements to the existing m<region>.jm2 instead of writing a new one,'
                         ' and APPEND the configs to --out.loc instead of replacing it. The terrain is'
                         ' left exactly as it is: only LOC lines are added, and a placement already in'
                         ' the file is not duplicated. Without --only-loc this would re-add the whole'
                         ' square, so the two go together.')
    ap.add_argument('--keyless-empty', action='append', default=[], metavar='REGION',
                    help='a --region whose loc file has no XTEA key in the keys JSON, to import as'
                         ' terrain alone (open sea: OpenRS2 has no key for an empty loc file).'
                         ' Without it a missing key is an error, so a real square is never'
                         ' silently imported bare.')
    a = ap.parse_args()
    C = a.content
    c = Cache474(a.cache); c3 = Content377(C); R = Resolver(c, c3)
    skip = set(a.skip_loc)
    only = set(a.only_loc)
    if a.merge and not only:
        raise SystemExit('--merge without --only-loc would re-add every loc on the square; name the ids')
    rename = {}
    for spec in a.rename:
        i, _, n = spec.partition(':')
        if not n: raise SystemExit(f'--rename {spec}: expected ID:NAME')
        rename[int(i)] = n
    dest = {}
    for spec in a.dest_region:
        s, _, d = spec.partition(':')
        if not d: raise SystemExit(f'--dest-region {spec}: expected SRC:DEST')
        if s not in a.region: raise SystemExit(f'--dest-region {spec}: {s} is not a --region')
        dest[s] = d
    regions = {}
    dropped = {}
    for r in a.region:
        land, ls = c.terrain(r), c.locs_of(r, keyless_empty=r in a.keyless_empty)
        if only:
            ls = [l for l in ls if l[0] in only]
        if skip:
            for l in ls:
                if l[0] in skip: dropped[l[0]] = dropped.get(l[0], 0) + 1
            ls = [l for l in ls if l[0] not in skip]
        regions[r] = (land, ls)
    for oid, n in sorted(dropped.items()):
        print(f'# skipped loc {oid}: {n} placement(s) left out of the map')
    for oid in sorted(skip - set(dropped)):
        print(f'# --skip-loc {oid} matched nothing in these regions')
    used = sorted({l[0] for _, (_, ls) in regions.items() for l in ls})
    plan = {oid: R.resolve(oid) for oid in used}
    # A loc an earlier import already brought in as loc474_<id> (or its --rename) is that import's:
    # use it. Without this a model-less loc - every ambient sound loc - always resolves to 'import'
    # (there are no model bytes to match on) and a second [loc474_<id>] config is written, which
    # the build refuses as a duplicate.
    by_name = {n: i for i, n in c3.ids.items()}
    for oid, (k, v) in list(plan.items()):
        nm = (rename.get(v) or f'loc474_{v}') if k == 'import' else None
        if nm and nm in c3.cfg and nm in by_name:
            plan[oid] = ('reuse', by_name[nm])
    kinds = {}
    for v in plan.values(): kinds[v[0]] = kinds.get(v[0], 0) + 1
    print(f'{len(used)} distinct 474 locs: {kinds}')
    # Merging appends to a .loc that already says where it came from, so only the --header lines go
    # in - the provenance line would just be the same sentence twice in one file.
    lines = [] if a.merge else ['// Imported from the rev 474 cache by tools/models/import474map.py: '
                                + ', '.join('m' + r for r in a.region) + '.']
    lines += ['// ' + h for h in a.header] + ['']
    model_files = {}; notes = []; newname = {}
    for oid, (k, v) in sorted(plan.items()):
        if k == 'import' and v not in newname:
            newname[v] = import_loc(c, v, lines, model_files, notes, rename)
    for n in notes: print('  note:', n)
    print(f'import {len(newname)} locs, {len(model_files)} models; drop {sum(1 for v in plan.values() if v[0] == "drop")}')
    if a.dry_run: return
    locids, _ = pack_append(os.path.join(C, 'pack', 'loc.pack'), [newname[k] for k in sorted(newname)])
    pack_append(os.path.join(C, 'pack', 'model.pack'), sorted(model_files))
    os.makedirs(os.path.join(C, 'models', 'loc'), exist_ok=True)
    for n, b in model_files.items():
        open(os.path.join(C, 'models', 'loc', n + '.ob2'), 'wb').write(b)
    mode = 'a' if a.merge else 'w'
    with open(a.out + '.loc', mode, newline='') as f:
        f.write(('\r\n' if a.merge else '') + '\r\n'.join(lines))
    idmap = {}
    for oid, (k, v) in plan.items():
        if k == 'reuse': idmap[oid] = v
        elif k == 'import': idmap[oid] = locids[newname[v]]
    for reg, (land, ls) in regions.items():
        locs = [(idmap[l[0]], l[1], l[2], l[3], l[4], l[5]) for l in ls if l[0] in idmap]
        out = dest.get(reg, reg)
        path = os.path.join(C, 'maps', f'm{out}.jm2')
        if not a.merge:
            if os.path.exists(path): raise SystemExit(f'{path} already exists - refusing to overwrite')
            jm2.write(path, land, locs, [], [], nl='\r\n')
            # A NEW SQUARE IS NOWHERE UNTIL map.pack NAMES IT. The packer walks MapPack, not
            # the maps folder, so this path used to leave the .jm2 on disk and the square out
            # of the game, with no error anywhere to say so.
            ids, _ = pack_append(os.path.join(C, 'pack', 'map.pack'), [f'm{out}', f'l{out}'])
            src = '' if out == reg else f' (read from m{reg})'
            print(f'wrote m{out}.jm2{src}: {len(locs)} locs'
                  f' ({len(ls) - len(locs)} dropped); map.pack {ids}')
            continue
        # MERGE: the square's terrain, npcs and objs are whatever the file already says, and only
        # LOC lines are added. Re-running is safe - a placement already there is left alone - so a
        # half-finished merge can simply be run again.
        if not os.path.exists(path): raise SystemExit(f'{path} does not exist - drop --merge to write it')
        added = jm2.add_locs(path, locs)
        print(f'm{out}: {added} placement(s) added, {len(locs) - added} already there,'
              f' every other line left byte for byte as it was')
        # a map square the build has never had needs its m/l names in the tracked map.pack, or the
        # map packer never looks at the .jm2 (it walks MapPack, not the maps folder)
        ids, _ = pack_append(os.path.join(C, 'pack', 'map.pack'), [f'm{out}', f'l{out}'])
        print(f'm{out}: map.pack {ids}')

if __name__ == '__main__':
    main()
