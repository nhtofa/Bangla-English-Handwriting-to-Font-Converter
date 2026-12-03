"""Transfer measured pen paths, never a generic 'similar-looking letter'.

The small stamp table fences non-affine recipes to the actual reference designs
we inspected. Other donor revisions may still qualify via exact geometry.
No font objects or source sets are retained between calls.
"""
from copy import deepcopy
from hashlib import sha256
import re
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.misc.roundTools import otRound
from fontTools.pens.pointInsidePen import PointInsidePen

_STAMPS = {
    'aubeng':'b6b0f7f29eb4713a', 'aibeng':'fcb70bdbc2302069', 'obeng':'1e2c015c45a70991',
    'ivowelsignbeng':'6ddcf31d857bac29', 'iivowelsignbeng':'3b9e4b9f6669c238',
    'uvowelsignbeng':'22eb19a583a000f6', 'uuvowelsignbeng':'e958ca81a2a8c248',
    'evowelsignbeng':'ca3f630046befaa0', 'aivowelsignbeng':'a353ec7e9b5f3410',
    'evowelsigninibeng':'d71d4f130d4d1adf', 'aivowelsigninibeng':'65484c5e314a124a',
    'ivowelsignshortbeng':'925c71961be732d0', 'ivowelsign1beng':'48bb8a5dddc03f42',
    'ivowelsign2beng':'e90489787eee5fa4', 'ivowelsign3beng':'dc12ffbbe3c19757',
    'ivowelsign4beng':'a53cacfafa432146', 'iivowelsignshortbeng':'3359cf0a37fd210e',
    'uvowelsignlowerbeng':'1f3ee94acad122a3', 'uuvowelsignlowerbeng':'aade5027122339c1',
    'uvowelsignlongbeng':'96facdfe2f17cdea', 'uuvowelsignlongbeng':'ac65572e50f7e705',
    'uvowelsigntallbeng':'c5bf2dd770b21c9c', 'uuvowelsigntallbeng':'74bd53ddcf0e8802',
}

def _reviewed(table, name):
    g=table[name]
    if g.numberOfContours<=0: return False
    data=list(g.coordinates),list(g.endPtsOfContours),list(g.flags)
    return sha256(repr(data).encode()).hexdigest()[:16]==_STAMPS.get(name)

def _ramp(v): return min(1,max(0,v))

def _box(g): return (g.xMin,g.yMin,g.xMax,g.yMax)

def _map(g, func):
    out=deepcopy(g)
    out.coordinates=GlyphCoordinates([(otRound(X),otRound(Y)) for x,y in g.coordinates for X,Y in [func(x,y)]])
    out.program=Program(); out.program.fromBytecode(b'')  # Hint point indices need not match the donor.
    out.recalcBounds(None)
    return out

def _fit(g,t):
    return _map(g,lambda x,y:(t.xMin+(x-g.xMin)*(t.xMax-t.xMin)/(g.xMax-g.xMin),
                               t.yMin+(y-g.yMin)*(t.yMax-t.yMin)/(g.yMax-g.yMin)))

def _same_topology(a,b):
    return a.numberOfContours==b.numberOfContours and a.endPtsOfContours==b.endPtsOfContours and a.flags==b.flags

def _affine(a,b):
    if not _same_topology(a,b) or len(a.coordinates)<6: return False
    aw,ah=a.xMax-a.xMin,a.yMax-a.yMin; bw,bh=b.xMax-b.xMin,b.yMax-b.yMin
    return all((x-a.xMin)*bw==(X-b.xMin)*aw and (y-a.yMin)*bh==(Y-b.yMin)*ah
               for (x,y),(X,Y) in zip(a.coordinates,b.coordinates))

def _join(initial, arm, t, glyf):
    """Keep the initial sign; graft the left tip of the traced i headline.

    Clip at existing on-curve points either side of the tip. Extend the
    two cut edges into actual ink at their own heights. Same-winding overlap
    gives one joined stroke without Boolean-flattening the original curves.
    """
    if arm.numberOfContours!=1: return None
    coords=arm.coordinates; tip=min(range(len(coords)),key=lambda i:coords[i][0]); cut=arm.xMin+(arm.xMax-arm.xMin)*.08
    if not 535<=coords[tip][1]<=615: return None
    def edge(direction):
        for k in range(1,len(coords)):
            j=(tip+direction*k)%len(coords)
            if arm.flags[j]&1 and coords[j][0]>=cut: return j
    a,b=edge(-1),edge(1)
    if a is None or b is None: return None
    ids=[(a+i)%len(coords) for i in range((b-a)%len(coords)+1)]
    seg=[(coords[i][0]+(-10-arm.xMin),coords[i][1]) for i in ids]
    if any(not 510<=y<=622 for _,y in seg): return None
    def inside_end(p):
        x,y=p; hits=[]
        for X in range(max(x+1,initial.xMin),initial.xMax+1,3):
            pen=PointInsidePen(None,(X,y)); initial.draw(pen,glyf)
            if pen.getResult(): hits.append(X)
            elif hits: break
        return (hits[len(hits)//2],y) if hits else None
    first,last=inside_end(seg[0]),inside_end(seg[-1]);
    if not first or not last or seg[0][1]>=seg[-1][1]: return None
    out=deepcopy(initial);out.coordinates.extend([first,*seg,last]);out.flags.extend([1,*[arm.flags[i] for i in ids],1]);out.flags[0]|=0x40
    out.endPtsOfContours.append(len(out.coordinates)-1);out.numberOfContours+=1;out.recalcBounds(None)
    return out if _box(out)==_box(t) else None

def borrow(donor:TTFont,current:TTFont,name:str,photo_names:set[str]):
    """Return (new simple glyph, actual source names, description), or None."""
    d,c=donor['glyf'],current['glyf']
    if name=='dbldandadeva' and name not in photo_names and 'dandadeva' in photo_names:
        # The two original bars must each be an exact translated copy of
        # the reference single danda. The traced stroke is never synthesized.
        s='dandadeva'; single, pair, ink=d[s],d[name],c[s]
        if single.numberOfContours!=1 or pair.numberOfContours!=2 or ink.numberOfContours<=0: return None
        offset=pair.xMax-single.xMax; template=list(single.coordinates)
        if (offset<=0 or list(pair.coordinates)!=[(x+offset,y) for x,y in template]+template
                or list(pair.flags)!=list(single.flags)*2 or _box(single)!=_box(ink)): return None
        g=deepcopy(ink); n=len(ink.coordinates)
        g.coordinates.extend([(x+offset,y) for x,y in ink.coordinates]);g.flags.extend(ink.flags)
        g.endPtsOfContours.extend(n+e for e in ink.endPtsOfContours);g.numberOfContours*=2
        g.removeHinting();g.recalcBounds(None)
        if _box(g)==_box(pair): return g,[s],'Two copies of the photographed single danda, at the double-danda reference spacing.'
        return None
    if name in photo_names or not name.endswith('beng') or name not in d: return None
    t=d[name]
    if t.numberOfContours<=0 or t.xMax<=t.xMin or t.yMax<=t.yMin: return None
    def available(n):
        if n not in photo_names or n not in d or n not in c: return False
        a,g=d[n],c[n]
        return all(o.numberOfContours>0 and o.xMax>o.xMin and o.yMax>o.yMin for o in (a,g))
    def ready(n): return available(n) and _reviewed(d,n) and _reviewed(d,name)
    def result(g,s,note): return (g,[s],note) if _box(g)==_box(t) else None
    if name=='aubeng' and ready('obeng') and ready('aibeng'):
        from vowel_parts import compose
        return compose(donor,current)
    m=re.fullmatch(r'(ii?vowelsign)(short|[1-4])beng',name)
    if m and ready(s:=m[1]+'beng'):
        a=d[s]; ink=_fit(c[s],a)
        if m[1]=='ivowelsign':
            # Protect the stem, headline and last 60 units of the nib. Only
            # the free arch travels; ease in above the donor headline.
            g=_map(ink,lambda x,y:(x+(t.xMax-a.xMax)*_ramp((x-200)/(a.xMax-60-200))*_ramp((y-622)/55),y))
        else:
            # The inward return crosses below the headline: use the axis of
            # the stem rather than y to isolate this leftward arch.
            g=_map(ink,lambda x,y:(x+(t.xMin-a.xMin)*_ramp(-x/(-a.xMin-55)),y))
        return result(g,s,'Adjusted only the free arch of the traced vowel sign; retained stem and nib.')
    m=re.fullmatch(r'(uu?vowelsign)(long|lower|tall)beng',name)
    if m and ready(s:=m[1]+'beng'):
        a=d[s]; ink=_fit(c[s],a); dy=t.yMin-a.yMin; stretch=t.yMax-a.yMax-dy
        g=_map(ink,lambda x,y:(x,y+dy+stretch*_ramp((y+75)/(a.yMax+75))))
        return result(g,s,'Translated the traced lower bowl intact; adjusted only its upper attachment zone.')
    if name in ('evowelsignbeng','aivowelsignbeng'):
        s=name[:-4]+'inibeng'; arm='ivowelsignbeng'
        if ready(s) and available(arm) and _reviewed(d,arm):
            g=_join(_fit(c[s],d[s]),_fit(c[arm],d[arm]),t,c)
            if g: return g,[s,arm],'Initial sign with the left nib of the traced i-sign joined at the headline.'
    if name.endswith('squishbeng') and available(s:=name.replace('squishbeng','beng')):
        a=d[s]
        # Require the same reference point sequence, flags, headline and
        # width, and only small local displacements (not a redesigned stack).
        if _same_topology(a,t) and (a.xMin,a.xMax,a.yMax)==(t.xMin,t.xMax,t.yMax) and a.yMin<551 and max(max(abs(x-X),abs(y-Y)) for (x,y),(X,Y) in zip(a.coordinates,t.coordinates))<=32:
            g=_map(_fit(c[s],a),lambda x,y:(x,y+(t.yMin-a.yMin)*_ramp((551-y)/(551-a.yMin))))
            return result(g,s,'Height-adjusted the same traced conjunct below the fixed headline.')
    for s in sorted(photo_names):
        if s.endswith('beng') and available(s) and _affine(d[s],t):
            return result(_fit(c[s],t),s,'The reference point sequence, contours and flags match exactly after translation or box scaling.')
    return None
