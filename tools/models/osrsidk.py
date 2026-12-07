#!/usr/bin/env python3
"""Decode identity kits (config group 3) from an OSRS cache.

    python -I tools/models/osrsidk.py "caches/osrs-2746"

OSRS KitDefinition opcodes: 1 body part, 2 models, 3 not selectable, 40 recolours,
41 retextures, 60-69 chathead models; caches from 2026 write 5 (models) and 70-79 (heads) with
int ids instead of 2 and 60-69. The 377 IdkType reads the same body-part numbering
(0-6 male, 7-13 female) and the same model/head layout, so a kit maps across 1:1 apart from
the recolours, which 377 spells as ten fixed slots (40-49 source, 50-59 dest).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from objconfig474 import open_cache
from reftable import split_group

PARTS = ['man_hair', 'man_jaw', 'man_torso', 'man_arms', 'man_hands', 'man_legs', 'man_feet',
         'woman_hair', 'woman_jaw', 'woman_torso', 'woman_arms', 'woman_hands', 'woman_legs',
         'woman_feet']


def decode(b):
    k = {'part': -1, 'models': [], 'heads': [], 'recol': [], 'retex': [], 'disable': False}
    p = 0
    def g1():
        nonlocal p; v = b[p]; p += 1; return v
    def g2():
        nonlocal p; v = (b[p] << 8) | b[p + 1]; p += 2; return v
    def g4():
        nonlocal p; v = int.from_bytes(b[p:p + 4], 'big'); p += 4; return v
    heads = [-1] * 10
    while True:
        op = g1()
        if op == 0: break
        if op == 1: k['part'] = g1()
        elif op == 2:
            k['models'] = [g2() for _ in range(g1())]
        elif op == 3: k['disable'] = True
        elif op == 40:
            k['recol'] = [(g2(), g2()) for _ in range(g1())]
        elif op == 41:
            k['retex'] = [(g2(), g2()) for _ in range(g1())]
        elif 60 <= op < 70: heads[op - 60] = g2()
        # 2026 caches: model ids outgrew a short, so 5 and 70-79 restate 2 and 60-69 as ints
        elif op == 5: k['models'] = [g4() for _ in range(g1())]
        elif 70 <= op < 80: heads[op - 70] = g4()
        else:
            raise ValueError(f'unknown idk opcode {op} at {p - 1}')
    k['heads'] = [h for h in heads if h != -1]
    return k


def load_all(cache_dir):
    st, rt = open_cache(cache_dir)
    files = split_group(st.read(2, 3), rt.file_counts[3])
    out = {}
    for fid, blob in zip(rt.file_ids[3], files):
        if blob: out[fid] = decode(blob)
    return st, out


if __name__ == '__main__':
    _, kits = load_all(sys.argv[1])
    for i, k in sorted(kits.items()):
        part = PARTS[k['part']] if 0 <= k['part'] < len(PARTS) else k['part']
        print(f'{i:<4} {str(part):<12} {"   " if not k["disable"] else "OFF"} '
              f'models={k["models"]} heads={k["heads"]} recol={k["recol"]} retex={k["retex"]}')
