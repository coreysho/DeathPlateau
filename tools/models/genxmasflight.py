"""Santa's test flight as enums: content scripts/events/xmas/configs/xmas_flight.enum.

    python -I genxmasflight.py --content <content checkout>

The team in the air is three projectiles (genxmassleigh.py's xmas_team_a/b/c) sent one segment at a
time along a closed loop. What this has to respect, all of it the 377 client's:

  - A projectile's ends are tile centres, and it flies a straight line between them, turning to face
    the next segment the moment that one starts. So the loop is built from whole-tile steps that turn
    evenly (QUARTER: 27, 18, 18 and 27 degrees), not a rounded ellipse, whose rounding made some joins
    turn nothing and others 45 degrees.
  - Every segment lasts in proportion to its length (CYCLES_PER_TILE), so the speed never changes.
    A fixed time a segment made the team surge and stall.
  - A projectile's height is a byte x4 ABOVE THE GROUND under each end, so at most 1020 over the
    ground there. Over the valley that is below the plateau the sleigh starts on, so the loop goes
    round the summit to the west, where the ground is high enough to climb ~530 above the sleigh.
  - Between its ends a projectile flies in ABSOLUTE height, a parabola that starts at the slope
    `peak` gives (tan(peak x 1.40625 degrees), so a descent is a peak near 256). Each segment's
    peak is its own straight-line slope, so the path is a chain of straight lines.
  - The model pitches with that slope about its middle, and the team is ~10 tiles long, so a steep
    take-off digs the sleigh's tail into the ground: the two segments at each end are kept shallow,
    and every climb and dive under MAX_DEG.

The altitude is the highest smooth curve under every segment end's ceiling: a relaxed membrane,
a[k] = mean of its neighbours + BEND, clamped between clearance over the ground and the ceiling.
Ground heights come from the map squares' own `h` values, interpolated like the client does. The
check covers the team's nose, tail and both sides.

THE ANIMATION (staff feedback, 7 Dec 2026: "make stops, then changes directions"; "make it look like
an actual flight, where the reindeer and sleigh bounce up and down"). A projectile turns to face
each new segment the instant it starts, heading and pitch both, and the team was a still model, so
every join was a visible snap. Each segment now flies its own animation (xmas_team.seq, one per
segment, on all three pieces: genxmassleigh.py labels them the same way). The animation:
  - EASES THE JOIN. Frame 0 turns the model back to exactly how the last segment left it - the old
    heading and the old pitch, about the team's middle - and over EASE cycles it unwinds to nothing,
    so the team swings round onto the new line instead of snapping. The client applies the
    animation, then the projectile's pitch, then its heading, so the undo is three rotations: the
    old pitch, minus the turn, minus the new pitch (Model.method369 type 2, method371, and the yaw
    in Model's draw all rotate the same way, so they add).
  - BOBS THE TEAM, a wave from the front pair back to the sleigh. Each segment fits a whole number
    of bobs, so the bob is back where it began when the next segment's animation starts at frame 0.
It writes the anim set (models/anim_xmas_team.anim, its base inside), the seqs, the spotanims
(one per segment per piece) and an enum naming each segment's three, and appends their pack ids.
"""
import argparse
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from animconv474 import emit_377_base, build_377_anim, parse_377_anim, pack_append

P0 = (3005, 3470)        # the team's middle at rest; the sleigh's centre is 3005.5, 3475.0
# One quarter of the loop, heading south and turning west; the other three are it turned a quarter
# at a time (west, north, east), so the loop closes by itself. 10 x 10 tiles, west of the sleigh.
QUARTER = [(0, -2), (-1, -2), (-1, -1), (-2, -1)]
CYCLES_PER_TILE = 32     # client cycles (20ms) a tile: ~1.5 tiles a second
CRUISE = 900             # the most it may climb above the sleigh
BEND = 16                # membrane curvature per segment (units)
START = 130              # take-off and touchdown height over the ground (under the snow puff)
EDGE_DEG = 6             # steepest climb for the two segments at each end
MAX_DEG = 16             # steepest climb or dive anywhere else
CLEAR = 200              # least clearance over the ground at any segment end, mid-flight
FRONT, BACK, SIDE = 650, 670, 180   # the team's reach ahead, behind and to each side (genxmassleigh.py)
# the animation
STEP = 2                 # client cycles a frame
EASE = 26                # cycles a join takes to unwind (a segment is 45 to 72)
BOB = 22                 # cycles a bob, about: each segment fits a whole number of them
BOB_DEER, BOB_SLEIGH = 16, 7   # how far each rises, in model units (a reindeer is ~190 tall)
# labels (genxmassleigh.py): 1 the sleigh and Santa, 2-5 the pairs from the sleigh forwards. The
# front pair leads the wave and the sleigh comes last.
PHASE = {5: 0.0, 4: 0.14, 3: 0.28, 2: 0.42, 1: 0.6}
PIECES = 'abc'
YAW = 2048 / (2 * math.pi)        # client angle units a radian


def load_ground(maps):
    h = {}
    for mx in (46, 47):
        for mz in (53, 54):
            for line in open(os.path.join(maps, f'm{mx}_{mz}.jm2'), encoding='utf-8'):
                if line.startswith('===='):
                    if 'MAP' not in line:
                        break
                    continue
                m = re.match(r'0 (\d+) (\d+): (.*)', line)
                if m:
                    v = re.search(r'\bh(\d+)', m.group(3))
                    h[(mx * 64 + int(m.group(1)), mz * 64 + int(m.group(2)))] = int(v.group(1)) * 8 if v else 0
    def ground(fx, fz):  # up is positive; corners at whole tiles, as the client's levelHeightmap
        x0, z0 = math.floor(fx), math.floor(fz)
        tx, tz = fx - x0, fz - z0
        c = lambda x, z: h.get((x, z), 0)
        a = c(x0, z0) * (1 - tx) + c(x0 + 1, z0) * tx
        b = c(x0, z0 + 1) * (1 - tx) + c(x0 + 1, z0 + 1) * tx
        return a * (1 - tz) + b * tz
    return ground


def loop_points():
    steps = []
    for q in range(4):
        for x, z in QUARTER:
            for _ in range(q):
                x, z = z, -x   # a quarter turn: south -> west -> north -> east
            steps.append((x, z))
    pts = [P0]
    for x, z in steps:
        pts.append((pts[-1][0] + x, pts[-1][1] + z))
    assert pts[-1] == P0, pts
    return pts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    args = ap.parse_args()
    G = load_ground(os.path.join(args.content, 'maps'))
    gc = lambda p: G(p[0] + .5, p[1] + .5)

    pts = loop_points()
    N = len(pts) - 1
    dist = [math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]) * 128 for k in range(N)]

    gs = gc(P0)
    def under(k):  # the highest ground under the half-segments either side of point k
        best = -1e9
        for j in (k - 1, k):
            if 0 <= j < N:
                for s in range(11):
                    f = s / 10
                    best = max(best, G(pts[j][0] + .5 + (pts[j + 1][0] - pts[j][0]) * f, pts[j][1] + .5 + (pts[j + 1][1] - pts[j][1]) * f))
        return best
    hi = [min(gc(p) + 1020, gs + CRUISE) for p in pts]
    lo = [under(k) + CLEAR for k in range(N + 1)]
    t = math.tan(math.radians(EDGE_DEG))
    hi[1] = min(hi[1], gs + START + t * dist[0])
    hi[2] = min(hi[2], hi[1] + t * dist[1])
    hi[N - 1] = min(hi[N - 1], gs + START + t * dist[N - 1])
    hi[N - 2] = min(hi[N - 2], hi[N - 1] + t * dist[N - 2])
    lo[1], lo[2], lo[N - 2], lo[N - 1] = (min(lo[k], hi[k]) for k in (1, 2, N - 2, N - 1))
    a = [gs + START] + hi[1:N] + [gs + START]
    m = math.tan(math.radians(MAX_DEG))
    for _ in range(5000):
        a = [a[0]] + [min(max((a[k - 1] + a[k + 1]) / 2 + BEND, lo[k]), hi[k]) for k in range(1, N)] + [a[N]]
        for k in range(1, N):      # no segment steeper than MAX_DEG either way
            a[k] = min(a[k], a[k - 1] + m * dist[k - 1])
        for k in range(N - 1, 0, -1):
            a[k] = min(a[k], a[k + 1] + m * dist[k])

    heights = [round((a[k] - gc(pts[k])) / 4) for k in range(N + 1)]
    assert 0 <= min(heights) and max(heights) <= 255, heights
    alt = [gc(pts[k]) + heights[k] * 4 for k in range(N + 1)]   # what the client will really fly
    peaks = []
    worst, where = 1e9, None
    for k in range(N):
        th = math.atan2(alt[k + 1] - alt[k], dist[k])
        peaks.append(round(math.degrees(th) / 1.40625) % 256)
        dx, dz = pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]
        ux, uz = dx / math.hypot(dx, dz), dz / math.hypot(dx, dz)
        for s in range(11):
            if (k == 0 and s < 5) or (k == N - 1 and s > 5):
                continue   # the ends are under the snow puff
            f = s / 10
            fx, fz, y = pts[k][0] + .5 + dx * f, pts[k][1] + .5 + dz * f, alt[k] + (alt[k + 1] - alt[k]) * f
            for off in (0, FRONT, -BACK):
                for side in (-SIDE, 0, SIDE):
                    ox = fx + (ux * off * math.cos(th) + uz * side) / 128
                    oz = fz + (uz * off * math.cos(th) - ux * side) / 128
                    c = y + off * math.sin(th) - G(ox, oz)
                    if c < worst:
                        worst, where = c, (k, s, off, side)
    starts = [0]
    for d in dist:
        starts.append(starts[-1] + round(d / 128 * CYCLES_PER_TILE))
    print('points', pts)
    print('over the sleigh', [round(x - gs) for x in alt])
    print('heights', heights)
    print('peaks', peaks)
    print('starts (cycles)', starts)
    print('least clearance of nose, middle, tail and sides', round(worst), 'at segment, tenth, offset, side', where)
    assert worst > 0, 'the team goes through the ground'

    coord = lambda x, z: f'0_{x // 64}_{z // 64}_{x % 64}_{z % 64}'
    out = ['// Generated by LostCityServer tools/models/genxmasflight.py from the map\'s ground heights; rerun',
           '// it rather than editing. Point k is the middle of the team at the end of segment k-1 and the',
           '// start of segment k; heights are x4 units above the ground there; peak is segment k\'s slope;',
           '// start is the client cycle segment k starts on, counted from take-off (the last is touchdown).',
           '[xmas_flight_path]', 'inputtype=int', 'outputtype=coord']
    out += [f'val={k},{coord(*p)}' for k, p in enumerate(pts)]
    out += ['', '[xmas_flight_height]', 'inputtype=int', 'outputtype=int']
    out += [f'val={k},{h}' for k, h in enumerate(heights)]
    out += ['', '[xmas_flight_peak]', 'inputtype=int', 'outputtype=int']
    out += [f'val={k},{p}' for k, p in enumerate(peaks)]
    out += ['', '[xmas_flight_start]', 'inputtype=int', 'outputtype=int']
    out += [f'val={k},{s}' for k, s in enumerate(starts)]
    for piece in PIECES:
        out += ['', f'[xmas_flight_spot_{piece}]', 'inputtype=int', 'outputtype=spotanim', f'default=xmas_team_{piece}']
        out += [f'val={k},xmas_team_{piece}_{k}' for k in range(N)]
    path = os.path.join(args.content, 'scripts', 'events', 'xmas', 'configs', 'xmas_flight.enum')
    open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print('segments', N, 'wrote', path)

    # ---------------------------------------------------------------- the animation
    # what the client will fly: each segment's heading, and its pitch where it starts and ends
    yaw = [math.atan2(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]) * YAW for k in range(N)]
    signed = [p if p < 128 else p - 256 for p in peaks]
    s0 = [math.tan(math.radians(signed[k] * 1.40625)) for k in range(N)]           # up per across
    s1 = [2 * (alt[k + 1] - alt[k]) / dist[k] - s0[k] for k in range(N)]           # the parabola's end
    pitch0 = [-math.atan(v) * YAW for v in s0]       # the client's pitch: y is down, so a climb is negative
    pitch1 = [-math.atan(v) * YAW for v in s1]
    wrap = lambda a: (a + 1024) % 2048 - 1024

    def gsmart(v):
        v = int(v)
        assert -16384 <= v < 16384, v
        return bytes([v + 64]) if -64 <= v < 64 else (v + 49152).to_bytes(2, 'big')

    # origin at the team's middle; the old pitch, minus the turn, minus the new pitch; then the bob
    types = [0, 2, 2, 2, 1, 1, 1, 1, 1]
    labels = [[], [1, 2, 3, 4, 5], [1, 2, 3, 4, 5], [1, 2, 3, 4, 5], [1], [2], [3], [4], [5]]
    base = emit_377_base(len(types), types, [len(l) for l in labels], labels)

    frames, seqs = [], []
    for k in range(N):
        T = starts[k + 1] - starts[k]
        turn = wrap(yaw[k] - yaw[k - 1]) if k > 0 else 0
        before = pitch1[k - 1] if k > 0 else pitch0[k]
        bobs = max(1, round(T / BOB))
        times = list(range(0, T, STEP))
        seq = []
        for i, t in enumerate(times):
            u = min(1.0, t / EASE)
            e = 1 - u * u * (3 - 2 * u)                    # 1 at the join, easing to 0
            rot = [round(before * e / 8), round(-turn * e / 8), round(-pitch0[k] * e / 8)]
            flags, vals = bytearray(), bytearray()
            flags.append(0)                                # the origin: inserted by the client, at 0,0,0
            for g, v in enumerate(rot):
                axis = 1 if g != 1 else 2                  # pitch about x, the turn about y
                if v:
                    flags.append(axis); vals += gsmart(v)
                else:
                    flags.append(0)
            for lab in (1, 2, 3, 4, 5):
                amp = BOB_SLEIGH if lab == 1 else BOB_DEER
                ph = bobs * t / T - PHASE[lab]
                y = -round(amp * (1 - math.cos(2 * math.pi * ph)) / 2)
                if y:
                    flags.append(2); vals += gsmart(y)
                else:
                    flags.append(0)
            name = f'anim_xmas_team_{k}_{i}'
            # the last frame holds past the end, so the animation never wraps to frame 0's pose
            delay = STEP if i < len(times) - 1 else T - t + 4
            frames.append((name, len(types), bytes(flags), bytes(vals)))
            seq.append((name, delay))
        seqs.append(seq)

    C = args.content
    ids, _ = pack_append(os.path.join(C, 'pack', 'anim.pack'), [f[0] for f in frames])
    assert max(ids.values()) <= 65535
    pack_append(os.path.join(C, 'pack', 'animset.pack'), ['anim_xmas_team'])
    pack_append(os.path.join(C, 'pack', 'base.pack'), ['base_xmas_team'])
    tagged = [(ids[n], g, fl, vs) for n, g, fl, vs in frames]
    blob = build_377_anim(tagged, base)
    got, gotbase = parse_377_anim(blob)
    assert gotbase == base and [(a, b, c, d) for a, b, c, d, _ in got] == tagged, 'anim round trip'
    assert len(blob) < 60000, len(blob)
    open(os.path.join(C, 'models', 'anim_xmas_team.anim'), 'wb').write(blob)

    cfg = os.path.join(C, 'scripts', 'events', 'xmas', 'configs')
    head = ['// Generated by LostCityServer tools/models/genxmasflight.py; rerun it rather than editing.']
    seq_lines = head + ['// One per segment of the test flight: the join easing in, and the bob (see the generator).', '']
    for k, seq in enumerate(seqs):
        seq_lines.append(f'[xmas_team_seg{k}]')
        for i, (name, delay) in enumerate(seq, start=1):
            seq_lines += [f'frame{i}={name}', f'delay{i}={delay}']
        seq_lines.append('')
    open(os.path.join(cfg, 'xmas_team.seq'), 'w', encoding='utf-8', newline='\n').write('\n'.join(seq_lines))
    pack_append(os.path.join(C, 'pack', 'seq.pack'), [f'xmas_team_seg{k}' for k in range(N)])

    spot_lines = head + ['// The team in the air, one per segment per piece (xmas_flight_spot_[abc] in xmas_flight.enum).', '']
    names = []
    for k in range(N):
        for piece in PIECES:
            names.append(f'xmas_team_{piece}_{k}')
            spot_lines += [f'[xmas_team_{piece}_{k}]', f'model=xmas_team_{piece}', f'anim=xmas_team_seg{k}', '']
    open(os.path.join(cfg, 'xmas_team.spotanim'), 'w', encoding='utf-8', newline='\n').write('\n'.join(spot_lines))
    pack_append(os.path.join(C, 'pack', 'spotanim.pack'), names)
    print('animation', len(frames), 'frames,', len(blob), 'bytes; turns',
          [round(wrap(yaw[k] - yaw[k - 1]) * 360 / 2048, 1) for k in range(1, N)],
          'pitch jumps', [round((pitch0[k] - pitch1[k - 1]) * 360 / 2048, 1) for k in range(1, N)])


if __name__ == '__main__':
    main()
