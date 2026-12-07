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
"""
import argparse
import math
import os
import re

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
    path = os.path.join(args.content, 'scripts', 'events', 'xmas', 'configs', 'xmas_flight.enum')
    open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print('segments', N, 'wrote', path)


if __name__ == '__main__':
    main()
