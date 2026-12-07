#!/usr/bin/env python3
"""
Santa's sleigh for the Christmas 2026 event (content scripts/events/xmas): the wreck, the sleigh with
Santa aboard, and the whole team in flight.

  python3 genxmassleigh.py --content <content checkout>

Everything is built out of models the build already has - the Troll Romance toboggan that stands in
for the sleigh, the Old School stag that stands in for a reindeer, and Santa's own nine body parts -
so nothing here needs a cache. It writes:

  models/loc/xmas_sleigh_wreck_8.ob2   THE WRECK. The whole toboggan nose-down and leaning a little,
                                       its back seat board torn off and lying beside it with a split
                                       runner. Built in the toboggan's own units and colours: the loc
                                       config scales it and recolours it to Santa's red and gold.
  models/loc/xmas_sleigh_ready_8.ob2   THE SLEIGH WITH SANTA ABOARD, for the moment before take-off.
                                       Baked: scaled and coloured here, the loc config adds nothing.
  models/spot/xmas_team_[abc].ob2      THE TEAM IN FLIGHT: the sleigh, Santa, eight reindeer in four
                                       pairs, the pole, the yokes and the reins - flown as three
                                       projectiles on the same path (see below).
  models/npc/npc_xmas_nothing.ob2      ONE TINY TRIANGLE UNDER THE GROUND. What a hidden npc wears:
                                       the client cannot draw an npc type with no model at all.

WHY THE TEAM IS THREE MODELS. dash3d/Model.java projects into fixed tables: 4096 vertices and faces
a model, and 1500 depth buckets across it. Eight reindeer are 3608 vertices and 7248 faces on their
own. So the team is cut into three, every piece built round the SAME origin, and the script flies
three projectiles with identical paths and timings: they turn about that one point together and
read as one sleigh. The origin is the middle of the team, not the sleigh - a projectile's model
turns about its origin, and from the sleigh the front pair would be ~1200 units out, past the depth
table (Model.field1220 is the reach above plus the reach below the origin, and must stay < 1500).

THE TEAM IS LABELLED, so genxmasflight.py's animation can move it: label 1 is the sleigh and Santa,
labels 2-5 the four pairs of reindeer from the sleigh forwards, each pair's yoke with it. A rein or
the pole runs between two of those, so each end of it goes with what that end is tied to and the
beam stretches between them. The labels are the same numbers in all three pieces, which is what
lets one animation play on each.

Units: 128 a tile, y negative is up, -z is FORWARD for every part (the toboggan's nose, the stag's
head and Santa's toes all point that way). A projectile moving south is drawn unturned, so the
team flies nose first.
"""
import argparse, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from osrs2ob2 import parse_ob2, encode, roundtrip

SLED = 'obj/obj_trollromance_toboggon'
REINDEER = 'npc/npc_xmas_reindeer_1'          # _2 is its ground shadow: no use in the air
SANTA = ['idk/idk_man_hair_cropped', 'obj/obj_santa_hat_manwear', 'npc/npc_ardougnian_male1',
         'npc/npc_chemisti3', 'npc/npc_chemisti4', 'obj/obj_viking_top_darkbrown_manwear',
         'npc/npc_1552', 'npc/npc_1552i2', 'npc/npc_1552i3']

# Colours, as the model holds them (HSL16). The configs give theirs in RGB15 and the pack converts
# (ColorConversion.rgb15toHsl16); these are those conversions, worked out once.
SLED_FIXED = [(5559, 823), (5799, 8898), (6594, 8898)]             # xmas_sleigh_fixed's recol1..3
SANTA_RECOL = [(6798, 86), (8078, 10351), (8741, 933), (25238, 933), (6587, 10351), (5400, 0)]
WOOD, TRIM, RUNNER = 5559, 5799, 6594                               # the toboggan's own, pre-recolour
LEATHER = (6 << 10) | (4 << 7) | 28
GOLD = 8898

SLED_SCALE = 300 / 128                         # the loc configs' resize=300
DEER_SCALE = 100 / 128                         # xmas_reindeer's resizeh/resizev=100

# The team. Pairs at x = +-48, rows 240 apart, the first row's centre 352 ahead of the sleigh's. The
# ground formation is two-tile rows (the reindeer are size 2), so it is near enough that the puff of
# snow at take-off covers the difference.
PAIR_X = 48
ROWS = [-352, -592, -832, -1072]
SANTA_Z = 40
ORIGIN_Z = -520                                # the middle of the team: every flying piece is built round it


def load(root, name):
    m = parse_ob2(open(os.path.join(root, 'models', name + '.ob2'), 'rb').read())
    m.setdefault('alpha', None)
    return m


def copy(m):
    out = dict(m)
    for k in ('vx', 'vy', 'vz', 'fa', 'fb', 'fc', 'colour'):
        out[k] = list(m[k])
    for k in ('alpha', 'pri', 'finfo', 'vlab'):
        if m.get(k) is not None:
            out[k] = list(m[k])
    return out


def recolour(m, pairs):
    table = dict(pairs)
    m['colour'] = [table.get(c, c) for c in m['colour']]
    return m


def move(m, scale=1.0, dx=0, dy=0, dz=0):
    m['vx'] = [int(round(v * scale)) + dx for v in m['vx']]
    m['vy'] = [int(round(v * scale)) + dy for v in m['vy']]
    m['vz'] = [int(round(v * scale)) + dz for v in m['vz']]
    return m


def rotate(m, axis, degrees, about=(0, 0, 0)):
    """Turn about an axis through `about`. 'x' pitches the nose (y-z), 'z' rolls (x-y), 'y' turns (x-z)."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    ax, ay, az = about
    for i in range(len(m['vx'])):
        x, y, z = m['vx'][i] - ax, m['vy'][i] - ay, m['vz'][i] - az
        if axis == 'x':
            y, z = y * c - z * s, y * s + z * c
        elif axis == 'z':
            x, y = x * c - y * s, x * s + y * c
        else:
            x, z = x * c - z * s, x * s + z * c
        m['vx'][i], m['vy'][i], m['vz'][i] = int(round(x + ax)), int(round(y + ay)), int(round(z + az))
    return m


def blank():
    return dict(ver=2, vcount=0, fcount=0, vx=[], vy=[], vz=[], fa=[], fb=[], fc=[], colour=[],
                alpha=None, textured=0, priority=0, pri=None, tris=[], vlab=None, flab=None, finfo=None)


def quads(points, faces, colour):
    """A solid from its corners and its quads. Each quad is written BOTH ways round: which winding
    the client keeps is easy to get wrong (memory: client-face-winding), and planks, poles and reins
    are thin enough that drawing the far side costs nothing."""
    m = blank()
    for x, y, z in points:
        m['vx'].append(int(round(x))); m['vy'].append(int(round(y))); m['vz'].append(int(round(z)))
    for a, b, c, d in faces:
        for tri in ((a, b, c), (a, c, d), (c, b, a), (d, c, a)):
            m['fa'].append(tri[0]); m['fb'].append(tri[1]); m['fc'].append(tri[2])
            m['colour'].append(colour)
    m['vcount'], m['fcount'] = len(m['vx']), len(m['fa'])
    return m


BOX_FACES = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def plank(cx, cz, length, width, height, yaw, colour, lift=0):
    """A board lying on the ground (y 0 up to -height), its length along z before the yaw."""
    hl, hw = length / 2, width / 2
    pts = []
    for y in (-lift, -lift - height):
        for x, z in ((-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl)):
            pts.append((x, y, z))
    m = quads(pts, BOX_FACES, colour)
    rotate(m, 'y', yaw)
    return move(m, dx=int(cx), dz=int(cz))


def beam(p, q, thick, colour):
    """A square bar from p to q - a pole, a yoke, a rein."""
    px, py, pz = p
    dx, dy, dz = q[0] - px, q[1] - py, q[2] - pz
    n = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    d = (dx / n, dy / n, dz / n)
    up = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
    u = (d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0])
    un = math.sqrt(sum(c * c for c in u)) or 1.0
    u = tuple(c / un * thick / 2 for c in u)
    v = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
    vn = math.sqrt(sum(c * c for c in v)) or 1.0
    v = tuple(c / vn * thick / 2 for c in v)
    pts = []
    for base in (p, q):
        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            pts.append(tuple(base[i] + su * u[i] + sv * v[i] for i in range(3)))
    return quads(pts, BOX_FACES, colour)


def merge(parts):
    out = blank()
    alpha, any_alpha = [], any(p.get('alpha') for p in parts)
    labelled = any(p.get('vlab') for p in parts)
    vlab = []
    for p in parts:
        vlab += p['vlab'] if p.get('vlab') else [0] * p['vcount']
        vo = out['vcount']
        out['vx'] += p['vx']; out['vy'] += p['vy']; out['vz'] += p['vz']
        out['fa'] += [a + vo for a in p['fa']]
        out['fb'] += [b + vo for b in p['fb']]
        out['fc'] += [c + vo for c in p['fc']]
        out['colour'] += p['colour']
        alpha += p['alpha'] if p.get('alpha') else [0] * p['fcount']
        out['vcount'] += p['vcount']; out['fcount'] += p['fcount']
    if any_alpha:
        out['alpha'] = alpha
    if labelled:
        out['vlab'] = vlab
    out['pri'] = [0] * out['fcount']           # one priority: a depth sort, and no priority tables
    return out


def keep_faces(m, keep):
    """The faces `keep` says yes to, and only the vertices they use."""
    idx = [f for f in range(m['fcount']) if keep(f)]
    used = sorted({v for f in idx for v in (m['fa'][f], m['fb'][f], m['fc'][f])})
    remap = {v: i for i, v in enumerate(used)}
    out = blank()
    out['vx'] = [m['vx'][v] for v in used]; out['vy'] = [m['vy'][v] for v in used]; out['vz'] = [m['vz'][v] for v in used]
    out['fa'] = [remap[m['fa'][f]] for f in idx]; out['fb'] = [remap[m['fb'][f]] for f in idx]; out['fc'] = [remap[m['fc'][f]] for f in idx]
    out['colour'] = [m['colour'][f] for f in idx]
    if m.get('alpha'):
        out['alpha'] = [m['alpha'][f] for f in idx]
    out['vcount'], out['fcount'] = len(used), len(idx)
    return out


def centroid(m, f):
    vs = (m['fa'][f], m['fb'][f], m['fc'][f])
    return tuple(sum(m[k][v] for v in vs) / 3 for k in ('vx', 'vy', 'vz'))


# The team's labels (see the note at the top): genxmasflight.py's animation moves them.
LABEL_SLEIGH = 1
LABEL_ROW = {z: 2 + i for i, z in enumerate(ROWS)}


def label(m, n):
    m['vlab'] = [n] * m['vcount']
    return m


def label_ends(m, back, front, split_z):
    """A beam between two labelled things: the vertices behind split_z go with `back`, the rest `front`."""
    m['vlab'] = [back if m['vz'][i] > split_z else front for i in range(m['vcount'])]
    return m


def rest_on_ground(m, sink=0):
    low = max(m['vy'])
    return move(m, dy=-low + sink)


# ---------------------------------------------------------------- the wreck
def wreck(root):
    # The sleigh in one piece, nose-down with a slight lean, the back seat board torn off and lying
    # beside it with a split runner and a strip of trim. It used to be cut up - a back corner snapped
    # off and stood on end, the body rolled 17 then 8 degrees - and in the client that read as a heap
    # of ribs and fins, not a sleigh (staff feedback, 7 Dec 2026). So the damage is what is missing
    # from it and what lies round it.
    sled = load(root, SLED)
    # the seat is two flat boards side by side on top (y -47), each from mid-deck to the back; this is
    # the right-hand one, and only its top - the rails under it stay
    seat = lambda f: sled['colour'][f] == WOOD and centroid(sled, f)[1] < -46 and centroid(sled, f)[0] > 0 and centroid(sled, f)[2] > 0
    body = keep_faces(sled, lambda f: not seat(f))
    board = keep_faces(sled, seat)
    rotate(body, 'x', -7, about=(0, 0, -62))         # nose down
    rotate(body, 'z', -4)                            # leaning on its left runner
    rest_on_ground(body, sink=4)
    # the board lies flat on the snow off the right side, askew
    cx = sum(board['vx']) / board['vcount']; cz = sum(board['vz']) / board['vcount']
    move(board, dx=-int(cx), dz=-int(cz))
    rotate(board, 'y', 32)
    rotate(board, 'z', 6)
    rest_on_ground(board, sink=-1)                  # a hair above the snow, so the ground never shows through
    move(board, dx=60, dz=22)
    debris = [
        plank(-50, 26, 52, 4, 4, -14, RUNNER),        # a length of runner, split off
        plank(44, -34, 28, 6, 3, 72, TRIM),
    ]
    return merge([body, board] + debris)


# ---------------------------------------------------------------- the sleigh, Santa and the team
def sleigh(root):
    s = recolour(load(root, SLED), SLED_FIXED)
    return move(s, SLED_SCALE)


def santa(root, sled):
    parts = [recolour(load(root, n), SANTA_RECOL) for n in SANTA]
    for p in parts:
        p['vlab'] = None
    body = merge(parts)
    # standing on the sled's back half: his feet at the board's top surface there
    deck = min(sled['vy'][i] for i in range(sled['vcount']) if sled['vz'][i] > SANTA_Z - 30 and abs(sled['vx'][i]) < 40)
    return move(body, dy=deck, dz=SANTA_Z)


def reindeer(root, x, z):
    m = load(root, REINDEER)
    m['vlab'] = None
    return move(m, DEER_SCALE, dx=x, dz=z)


CHEST_Y = -118
HAND_Y = -100


def harness():
    """The pole down the middle, a yoke across each pair, and the reins from Santa's hands."""
    nose = -int(62 * SLED_SCALE)
    pole = [beam((0, -34, nose), (0, CHEST_Y, ROWS[-1] - 40), 6, LEATHER)]
    yokes = [beam((-PAIR_X - 30, CHEST_Y, z - 40), (PAIR_X + 30, CHEST_Y, z - 40), 7, GOLD) for z in ROWS]
    reins = [beam((side * 14, HAND_Y, SANTA_Z - 18), (side * PAIR_X, CHEST_Y - 30, ROWS[0] - 60), 3, LEATHER)
             for side in (-1, 1)]
    return pole, yokes, reins


def reach(m):
    r = max(math.sqrt(m['vx'][i] ** 2 + m['vz'][i] ** 2) for i in range(m['vcount']))
    up, down = max(0, -min(m['vy'])), max(0, max(m['vy']))
    return int(math.sqrt(up * up + r * r) + 0.99) + int(math.sqrt(down * down + r * r) + 0.99)


def check(name, m, limit=1450):
    if m['vcount'] > 4096 or m['fcount'] > 4096:
        raise SystemExit(f'{name}: {m["vcount"]} vertices / {m["fcount"]} faces is over the client\'s 4096')
    depth = reach(m)
    if depth >= limit:
        raise SystemExit(f'{name}: reaches {depth} across its origin, past the depth table (< {limit})')
    ob2 = encode(m)
    ok, why = roundtrip(ob2, m)
    if not ok:
        raise SystemExit(f'{name}: does not survive a round trip: {why}')
    print(f'  {name}: {m["vcount"]} vertices, {m["fcount"]} faces, depth {depth}')
    return ob2


def nothing():
    # a one-unit triangle a little under the ground: never seen, and never a zero-length normal
    return quads([(0, 6, 0), (1, 6, 0), (1, 6, 1), (0, 6, 1)], [(0, 1, 2, 3)], 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    a = ap.parse_args()
    root = a.content

    sled = sleigh(root)
    rider = santa(root, sled)
    pole, yokes, reins = harness()
    deer = {z: [reindeer(root, side * PAIR_X, z) for side in (-1, 1)] for z in ROWS}

    # labels, for the flight's animation
    label(sled, LABEL_SLEIGH); label(rider, LABEL_SLEIGH)
    for z, pair in deer.items():
        for d in pair:
            label(d, LABEL_ROW[z])
    for z, y in zip(ROWS, yokes):
        label(y, LABEL_ROW[z])
    for r in reins:
        label_ends(r, LABEL_SLEIGH, LABEL_ROW[ROWS[0]], (SANTA_Z + ROWS[0]) // 2)
    for p in pole:
        label_ends(p, LABEL_SLEIGH, LABEL_ROW[ROWS[-1]], (ROWS[-2] + ROWS[-1]) // 2)
    team = {
        'a': [sled, rider] + reins + deer[ROWS[0]],
        'b': deer[ROWS[1]] + deer[ROWS[2]],
        'c': deer[ROWS[3]] + pole + yokes,
    }
    ready = [copy(sled), copy(rider)]
    for m in ready:
        m['vlab'] = None                       # the loc on the ground has no animation
    out = {
        'loc/xmas_sleigh_wreck_8': wreck(root),
        'loc/xmas_sleigh_ready_8': merge(ready),
        'npc/npc_xmas_nothing': nothing(),
    }
    for k, parts in team.items():
        out['spot/xmas_team_' + k] = move(merge([copy(p) for p in parts]), dz=-ORIGIN_Z)

    for name, m in out.items():
        ob2 = check(name, m)
        path = os.path.join(root, 'models', name + '.ob2')
        with open(path, 'wb') as f:
            f.write(ob2)


if __name__ == '__main__':
    main()
