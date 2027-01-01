#!/usr/bin/env python3
"""
Cuts the rocks that stand in the sea off at the waterline.

Old School's sea rocks (locs 60436 to 60444) go on for about 450 units under the water, where its client never shows
them. Ours draws the water as a flat floor with nothing below it, so what is under it came out as long grey sheets
hanging off the rock and over whatever was nearer. All of them stand on level sea, so nothing is left in the air.

  python -I waterline.py --content ../../content           writes models/loc/osrsloc_604xx_8.ob2 again
  python -I waterline.py --content ../../content --check   says whether any reaches under, and writes nothing
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flatcache import Store
from osrs2ob2 import decode, encode, roundtrip, parse_ob2
from osrslocimport import bake
from osrsloc import load_osrs_locs

ROCKS = range(60436, 60445)
PER_FACE = ('colour', 'alpha', 'pri', 'textured', 'flab', 'finfo', 'texids')


def cut(m):
    """The part of a model with y <= 0, which is up. A face across the line is cut, and keeps its winding and its colour."""
    vx, vy, vz = (list(m[k]) for k in ('vx', 'vy', 'vz'))
    vlab = list(m['vlab']) if m.get('vlab') else None
    edge = {}

    def crossing(a, b):
        key = (min(a, b), max(a, b))
        if key not in edge:
            a, b = key
            t = vy[a] / (vy[a] - vy[b])
            vx.append(round(vx[a] + t * (vx[b] - vx[a]))); vy.append(0); vz.append(round(vz[a] + t * (vz[b] - vz[a])))
            if vlab: vlab.append(vlab[a])
            edge[key] = len(vx) - 1
        return edge[key]

    faces = []
    for i, f in enumerate(zip(m['fa'], m['fb'], m['fc'])):
        out = []
        for a, b in zip(f, f[1:] + f[:1]):
            if vy[a] <= 0: out.append(a)
            if (vy[a] < 0 < vy[b]) or (vy[b] < 0 < vy[a]): out.append(crossing(a, b))
        if len(out) < 3 or all(vy[v] == 0 for v in out): continue
        for k in range(1, len(out) - 1):
            tri = (out[0], out[k], out[k + 1])
            if len({(vx[v], vy[v], vz[v]) for v in tri}) == 3: faces.append((i, tri))

    keep = sorted({v for _, t in faces for v in t})
    at = {v: n for n, v in enumerate(keep)}
    r = dict(m)
    for k, vs in (('vx', vx), ('vy', vy), ('vz', vz)): r[k] = [vs[v] for v in keep]
    if vlab: r['vlab'] = [vlab[v] for v in keep]
    for n, k in enumerate(('fa', 'fb', 'fc')): r[k] = [at[t[n]] for _, t in faces]
    for k in PER_FACE:
        if isinstance(m.get(k), (list, tuple)) and len(m[k]) == m['fcount']: r[k] = [m[k][i] for i, _ in faces]
    r['vcount'], r['fcount'] = len(keep), len(faces)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    ap.add_argument('--cache', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'caches', 'osrs-2746'))
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    path = lambda i: os.path.join(a.content, 'models', 'loc', f'osrsloc_{i}_8.ob2')
    if a.check:
        deep = {i: d for i in ROCKS if (d := max(parse_ob2(open(path(i), 'rb').read())['vy'])) > 0}
        print('reach under the water: ' + str(deep) if deep else 'none of them reaches under the water')
        raise SystemExit(1 if deep else 0)
    st = Store(a.cache); locs, _ = load_osrs_locs(st)
    for i in ROCKS:
        (mid, shape), = locs[i]['models']
        whole = decode(st.read(7, mid))
        bake(whole, locs[i].get('recol'), locs[i].get('retex'), frozenset())
        if any(whole.get('textured') or ()) or whole.get('tris'): raise SystemExit(f'{i} is textured, and this cannot cut that')
        m = cut(whole); ob2 = encode(m); ok, why = roundtrip(ob2, m)
        if not ok: raise SystemExit(f'{i}: {why}')
        open(path(i), 'wb').write(ob2)
        print(f"{i}: {whole['vcount']} points and {whole['fcount']} faces, now {m['vcount']} and {m['fcount']}; lowest {max(whole['vy'])}, now {max(m['vy'])}")


if __name__ == '__main__': main()
