"""The ::home teleport's own effect: content's spot_home_effect model, its animation set, its two seqs
and its two spotanims, all from here.

    python -I genhomeeffect.py --content <content checkout>

In the colours of the server's sigil, torn red and stone grey. LEAVING (home_effect_leave, 90 client
cycles, the three ticks of the cast): a torn ring lights at the player's feet, eight blades of stone
rise round it one after another, they close on a shaft of red light and it narrows to nothing as the
player goes. ARRIVING (home_effect_arrive, 36 cycles): the light drops away and the ring is thrown
outward. One model for both; what is not wanted is scaled to a point.

The player's own half is human_castteleport, as for any normal teleport. It shrinks the body from
cycle 68, which is why the shaft is at full width from 58: played by content's
misc/scripts/home_teleport.rs2, both at the same moment.

Authored standing on y = 0, so it is played at height 0 (see teleport.rs2 on zaros_teleport). It
must stay under the client's 1500 depth buckets and its winding is checked by eye: Mesh.out turns
each face to point away from a centre, because the client draws one side only.
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from animconv474 import emit_377_base, build_377_anim, parse_377_anim, pack_append
from osrs2ob2 import encode

hsl = lambda h, s, l: h << 10 | s << 7 | l
RED, DEEP, HOT, EMBER = hsl(0,7,38), hsl(0,7,22), hsl(1,7,54), hsl(2,7,60)
STONE, STONE2, DARK = hsl(0,0,58), hsl(0,0,42), hsl(0,0,26)

class Mesh:
    def __init__(s): s.v=[]; s.vl=[]; s.f=[]
    def p(s,x,y,z,l): s.v.append((round(x),round(y),round(z))); s.vl.append(l); return len(s.v)-1
    def t(s,a,b,c,col,fl,al=0,pri=10): s.f.append((a,b,c,col,fl,al,pri))
    def out(s,a,b,c,centre,col,fl,al=0,pri=10):
        """a face wound so its normal points away from centre"""
        A,B,C=s.v[a],s.v[b],s.v[c]
        u=[B[i]-A[i] for i in range(3)]; w=[C[i]-A[i] for i in range(3)]
        n=(u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0])
        m=[(A[i]+B[i]+C[i])/3-centre[i] for i in range(3)]
        if (sum(n[i]*m[i] for i in range(3))<0): b,c=c,b
        s.t(a,b,c,col,fl,al,pri)
    def ob2(s):
        return encode(dict(vcount=len(s.v),fcount=len(s.f),vx=[q[0] for q in s.v],vy=[q[1] for q in s.v],vz=[q[2] for q in s.v],
            fa=[f[0] for f in s.f],fb=[f[1] for f in s.f],fc=[f[2] for f in s.f],colour=[f[3] for f in s.f],
            alpha=[f[5] for f in s.f],pri=[f[6] for f in s.f],flab=[f[4] for f in s.f],vlab=s.vl))

m=Mesh(); below=(0,400,0); pol=lambda r,a:(r*math.sin(a),r*math.cos(a)); T=2*math.pi
# label 1: the outer ring, its outer edge torn like the logo's. label 2: a thin inner one with ticks.
N=24; spike=[13,3,8,1,15,4,6,2]
ri=[];ro=[]
for i in range(N):
    a=T*i/N; x,z=pol(80,a); ri.append(m.p(x,-3,z,1)); x,z=pol(90+spike[i%8],a); ro.append(m.p(x,-3,z,1))
for i in range(N):
    j=(i+1)%N; c=RED if i%3 else HOT
    m.out(ri[i],ro[i],ro[j],below,c,1,0,0); m.out(ri[i],ro[j],ri[j],below,c,1,0,0)
ri=[];ro=[]; N=16
for i in range(N):
    a=T*i/N; x,z=pol(50,a); ri.append(m.p(x,-3,z,2)); x,z=pol(56,a); ro.append(m.p(x,-3,z,2))
for i in range(N):
    j=(i+1)%N; m.out(ri[i],ro[i],ro[j],below,EMBER,1,0,0); m.out(ri[i],ro[j],ri[j],below,EMBER,1,0,0)
for i in range(8):
    a=T*(i+.5)/8; p=[]
    for r,d in ((57,-.05),(57,.05),(76,0)):
        x,z=pol(r,a+d); p.append(m.p(x,-3,z,2))
    m.out(*p,below,RED,1,0,0)
# labels 3-10: the blades. Four-sided, broad low down, the outer edge hot; alternate ones shorter.
for k in range(8):
    a=T*k/8; l=3+k; H=175 if k%2==0 else 128; sx,cx=math.sin(a),math.cos(a)
    at=lambda r,s,y:m.p(r*sx+s*cx,y,r*cx-s*sx,l)
    base=[at(66,-9,0),at(74,0,0),at(66,9,0),at(60,0,0)]
    mid=[at(66,-12,-H*.3),at(77,0,-H*.3),at(66,12,-H*.3),at(58,0,-H*.3)]
    tip=at(60,0,-H); ctr=(66*sx,-H*.35,66*cx)
    cols=[STONE,STONE2,RED,HOT]          # outer two faces stone, the inner two lit by the fire
    for i in range(4):
        j=(i+1)%4
        m.out(base[i],base[j],mid[j],ctr,cols[i],2); m.out(base[i],mid[j],mid[i],ctr,cols[i],2)
        m.out(mid[i],mid[j],tip,ctr,cols[i] if i<2 else [RED,HOT][i-2],2)
# label 11: the light, a six-sided shaft you can see the player through
N=8; lo=[];hi=[]
for i in range(N):
    x,z=pol(34,T*i/N); lo.append(m.p(x,-2,z,11)); x,z=pol(26,T*i/N); hi.append(m.p(x,-270,z,11))
for i in range(N):
    j=(i+1)%N; c=HOT if i%2 else RED
    m.out(lo[i],lo[j],hi[j],(0,-135,0),c,3,150); m.out(lo[i],hi[j],hi[i],(0,-135,0),c,3,150)

# ---- the animation
def gs(v):
    v=int(round(v)); return bytes([v+64]) if -64<=v<64 else (v+49152).to_bytes(2,'big')
types=[0,2,2,2]+[3]*11+[5,5,5]
labels=[[],[1],[2],list(range(3,11))]+[[i] for i in range(1,12)]+[[1],[2],[3]]
base=emit_377_base(len(types),types,[len(l) for l in labels],labels)
sm=lambda t,a,b:(lambda u:u*u*(3-2*u))(min(1,max(0,(t-a)/(b-a))))
def back(u):                                   # a rise that overshoots a little and settles
    return 0 if u<=0 else 1 if u>=1 else 1+2.2*(u-1)**3+1.2*(u-1)**2
def pose(t):
    """blades/rings leaving, t in client cycles 0..90"""
    shut=sm(t,68,86); s=[]
    ring=sm(t,0,14)*(1-shut); s+=[(ring,1,ring),(sm(t,5,20)*(1-shut),1,sm(t,5,20)*(1-shut))]
    close=1-.42*sm(t,50,68)-.5*shut
    for k in range(8):
        up=max(.0,back((t-12-3.2*k)/13))*(1-shut); w=close if up>.02 else 0     # down is shut to a point, not a stub
        s.append((w,up*(1+.12*math.sin(t*.35+k)*sm(t,40,50)),w))
    w=sm(t,42,58)*(1-.93*sm(t,70,88)); s.append((w,sm(t,42,60)*(1+.5*sm(t,68,88)),w))
    return dict(rot=(t*.9,-t*1.6,18*sm(t,40,86)),s=s,al=(round(20*(1-sm(t,0,8))),0,round(10*sm(t,80,90))))
def pose_in(t):
    """arriving: the light lifts off and the ring is thrown outward, 0..40"""
    o=.35+1.05*sm(t,0,26); s=[(o,1,o),(o*.8,1,o*.8)]+[(0,0,0)]*8
    w=.8*(1-sm(t,0,16)); s.append((w,1-.6*sm(t,4,18),w))
    return dict(rot=(t*1.5,-t*2,0),s=s,al=(round(31*sm(t,12,34)),0,round(12*sm(t,4,16))))


STEP = 2                                       # client cycles a frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--content', required=True)
    C = ap.parse_args().content
    pack = lambda n: os.path.join(C, 'pack', n + '.pack')

    open(os.path.join(C, 'models', 'spot', 'spot_home_effect.ob2'), 'wb').write(m.ob2())
    pack_append(pack('model'), ['spot_home_effect'])

    frames, seqs = [], {}
    for name, fn, length in (('home_effect_leave', pose, 90), ('home_effect_arrive', pose_in, 36)):
        for i, t in enumerate(range(0, length, STEP)):
            q = fn(t); fl = bytearray([0]); vs = bytearray()   # the pivot: 0, 0, 0
            for r in q['rot']:
                v = round(r) % 256; v = v - 256 if v > 127 else v
                fl.append(2 if v else 0); vs += gs(v) if v else b''
            for x, y, z in q['s']:
                fl.append(7); vs += gs(x * 128) + gs(y * 128) + gs(z * 128)
            for v in q['al']:
                fl.append(1 if v else 0); vs += gs(v) if v else b''
            frames.append((f'anim_{name}_{i}', len(types), bytes(fl), bytes(vs)))
            seqs.setdefault(name, []).append(frames[-1][0])
    ids, _ = pack_append(pack('anim'), [f[0] for f in frames])
    assert max(ids.values()) <= 65535
    pack_append(pack('animset'), ['anim_home_effect'])
    pack_append(pack('base'), ['base_home_effect'])
    tagged = [(ids[n], g, f, v) for n, g, f, v in frames]
    blob = build_377_anim(tagged, base)
    got, gotbase = parse_377_anim(blob)
    assert gotbase == base and [x[:4] for x in got] == tagged, 'anim round trip'
    open(os.path.join(C, 'models', 'anim_home_effect.anim'), 'wb').write(blob)

    cfg = os.path.join(C, 'scripts', 'misc', 'configs')
    top = ['// Generated by LostCityServer tools/models/genhomeeffect.py; rerun it rather than editing.',
           "// The ::home teleport's own effect (misc/scripts/home_teleport.rs2): leaving, then arriving.", '']
    out = list(top)
    for name, fr in seqs.items():
        out.append(f'[{name}]')
        for i, f in enumerate(fr, start=1):
            out += [f'frame{i}={f}', f'delay{i}={STEP}']
        out.append('')
    open(os.path.join(cfg, 'home_teleport.seq'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
    out = list(top)
    for name in seqs:
        out += [f'[{name}]', 'model=spot_home_effect', f'anim={name}', 'ambient=50', '']
    open(os.path.join(cfg, 'home_teleport.spotanim'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
    pack_append(pack('seq'), list(seqs)); pack_append(pack('spotanim'), list(seqs))
    print(len(m.v), 'vertices', len(m.f), 'faces;', len(frames), 'frames', len(blob), 'bytes')


if __name__ == '__main__':
    main()
