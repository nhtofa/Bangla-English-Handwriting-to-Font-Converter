"""Calibrate from ink outlines; retouch a donor's ductus without changing layout.

Coordinates, distances and orientation bins are in font space (positive y up).
Contours stay separate; this is not a bitmap trace or a global affine filter.
"""
import math
import zlib
import cv2
import numpy as np
from fontTools.pens.basePen import BasePen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates


class _Sampler(BasePen):
    def __init__(self):
        super().__init__(None); self.loops=[]

    def _moveTo(self,p):
        self.line=[p]

    def _lineTo(self,p):
        self.line.append(p)

    def _qCurveToOne(self,b,c):
        a=np.asarray(self.line[-1]); b=np.asarray(b); c=np.asarray(c)
        length=np.linalg.norm(b-a)+np.linalg.norm(c-b)
        t=np.arange(1,max(2,math.ceil(length/11))+1)[:,None]/max(2,math.ceil(length/11))
        self.line.extend((1-t)**2*a+2*t*(1-t)*b+t*t*c)

    def _closePath(self):
        a=np.array(self.line,dtype=float); d=np.roll(a,-1,0)-a
        h=np.hypot(*d.T); ok=h>0.001; a,d,h=a[ok],d[ok],h[ok]
        if not len(h): return
        s=np.r_[0,np.cumsum(h)]; u=np.arange(max(8,math.ceil(s[-1]/7)))*s[-1]/max(8,math.ceil(s[-1]/7)); i=np.searchsorted(s[1:],u)
        self.loops.append(a[i]+d[i]*((u-s[i])/h[i])[:,None])


def _paths(g,table):
    if g.isComposite():
        from fontTools.ttLib.tables._g_l_y_f import Glyph
        coords,ends,flags=g.getCoordinates(table); g=Glyph();g.coordinates=coords;g.endPtsOfContours=ends;g.flags=flags;g.numberOfContours=len(ends)
    pen=_Sampler(); g.draw(pen,table); return pen.loops


def _mask(paths,g,scale):
    origin=np.array([g.xMin,g.yMin])-12/scale
    shape=np.ceil((np.array([g.xMax,g.yMax])-origin)*scale+14).astype(int)
    m=np.zeros(tuple(shape[::-1]),np.uint8)
    cv2.fillPoly(m,[np.round((p-origin)*scale*16).astype(np.int32) for p in paths],255,shift=4)
    return m,origin


def _topology(m):
    contours,h=cv2.findContours(m,cv2.RETR_TREE,cv2.CHAIN_APPROX_SIMPLE)
    if h is None: return ()
    # OpenCV reports isolated pinholes at acute rasterized corners as
    # tiny diamond contours. Ignore these sampling artefacts in the raster
    # check; the separate vector contours (even tiny dots) are all retained.
    visible=[cv2.contourArea(c)>8 for c in contours]
    def tree(i): return tuple(sorted(tree(j) for j,row in enumerate(h[0]) if row[3]==i and visible[j]))
    return tree(-1)


def _medial(mask):
    # Orientation from a neighbourhood of ink boundaries, not chain-code
    # angles of a staircase skeleton. Tensors ignore edge polarity.
    sk=cv2.ximgproc.thinning(mask)>0
    dt=cv2.distanceTransform(mask,cv2.DIST_L2,5)
    f=cv2.GaussianBlur(mask.astype(np.float32)/255,(0,0),1.3)
    gx=cv2.Sobel(f,-1,1,0); gy=cv2.Sobel(f,-1,0,1)
    blur=lambda a: cv2.GaussianBlur(a,(0,0),5.2)
    ang=(0.5*np.arctan2(blur(2*gx*gy),blur(gx*gx-gy*gy))+np.pi/2)%np.pi
    return sk,dt,ang


def _measure(font,names):
    bins=[[] for _ in range(6)]; headline=[]; cv=[]; wobble=[];scale=0.19
    for n in names:
        g=font['glyf'][n]; m,origin=_mask(_paths(g,font['glyf']),g,scale); sk,dt,ang=_medial(m)
        yy,xx=np.nonzero(sk & (dt>1.5)); a=ang[yy,xx]; w=(2*dt[yy,xx]-0.8)/scale
        if len(w)<5: continue
        for k in range(6):
            wk=w[(np.floor(a*6/np.pi+.5).astype(int)%6)==k]
            if len(wk)>=4: bins[k].append(float(np.median(wk)))
        cv.append(float((np.percentile(w,80)-np.percentile(w,20))/np.median(w)))
        y=origin[1]+yy/scale; near=(np.abs(y-585)<75)&(np.abs(np.cos(a))>.92)
        if near.sum()>12:
            headline.append(float(np.median(w[near])))
            wobble.append(float(np.percentile(y[near],85)-np.percentile(y[near],15)))
    fallback=float(np.median([v for b in bins for v in b])); med=lambda b,d: round(float(np.median(b)) if b else d,3)
    return {'widths':[med(b,fallback) for b in bins], 'bin_glyph_counts':[len(b) for b in bins], 'headline_width':med(headline,fallback),'headline_y_spread':med(wobble,0),'width_spread_ratio':med(cv,0)}


def learn(donor,v1,direct_names):
    names=sorted(direct_names)
    if not names: raise ValueError('need directly traced glyphs for calibration')
    return {'model':'medial-pressure-1','source_glyphs':names,'stroke_angles_deg':[0,30,60,90,120,150], 'units':'font units (y up); equal vote per glyph per bin', 'donor':_measure(donor,names),'traced':_measure(v1,names)}


def _smooth(p,passes):
    for _ in range(passes): p=(np.roll(p,1,0)+2*p+np.roll(p,-1,0))/4
    return p


def _emit(paths,g,table):
    pen=TTGlyphPen(None)
    for p in paths:
        # Quadratic periodic splines; retain more controls at tight turns.
        q=cv2.approxPolyDP(p.astype(np.float32)[:,None,:],0.85,True)[:,0,:]
        if len(q)<4: q=p
        a=np.roll(q,1,0); mid=(q+a)/2
        pen.moveTo(tuple(mid[0]));
        for i in range(len(q)): pen.qCurveTo(tuple(q[i]),tuple(mid[(i+1)%len(q)]))
        pen.closePath()
    out=pen.glyph(); co=np.array(out.coordinates,dtype=float); lo=co.min(0); span=co.max(0)-lo
    target=np.array([g.xMax-g.xMin,g.yMax-g.yMin]); co=np.rint((co-lo)/np.maximum(span,1)*target+[g.xMin,g.yMin])
    out.coordinates=GlyphCoordinates(co.astype(int).tolist()); out.recalcBounds(table);return out


def make_glyph(donor,glyph_name,profile):
    table=donor['glyf']; g=table[glyph_name]
    if g.numberOfContours<=0: raise ValueError('requires a non-empty simple glyph: '+glyph_name)
    paths=_paths(g,table); scale=.22;mask,origin=_mask(paths,g,scale);sk,dt,angle=_medial(mask)
    tips=sk & (cv2.filter2D(sk.astype(np.uint8),cv2.CV_16S,np.ones((3,3),np.uint8))==2)
    tip_distance=cv2.distanceTransform((~tips).astype(np.uint8),cv2.DIST_L2,5)/scale if tips.any() else None
    sy,sx=np.nonzero(sk); _,labels=cv2.distanceTransformWithLabels((~sk).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    # Map label IDs explicitly: OpenCV does not guarantee row-major IDs.
    ix=np.empty(int(labels.max())+1,int); ix[labels[sy,sx]]=np.arange(len(sy))
    d,t=profile['donor'],profile['traced']; widths=np.array(t['widths']); printed=np.array(d['widths']); delta=[]
    phase=(zlib.crc32(glyph_name.encode())%4096)*np.pi/2048
    # y-spread is an 85th–15th percentile distance *within* the narrow
    # headline sample. Body strokes have room to travel further than that.
    swing=np.clip(t['headline_y_spread']*1.95,10,42); spread=np.clip(t['width_spread_ratio']*.91,.12,.45)
    for p in paths:
        pix=np.rint((p-origin)*scale).astype(int); x,y=p.T; idx=ix[labels[pix[:,1],pix[:,0]]]; j,k=sy[idx],sx[idx]
        a=angle[j,k]; center=origin+np.column_stack((k,j))/scale; radius=np.maximum(2,(dt[j,k]-.4)/scale)
        # Interpolate the observed cross-section for this pen travel angle.
        w=np.interp(a,np.arange(6)*np.pi/6,widths,period=np.pi); base=np.interp(a,np.arange(6)*np.pi/6,printed,period=np.pi)
        head=np.exp(-((center[:,1]-586)/55)**2)*np.cos(a)**6
        w=w*(1-head)+head*t['headline_width']; base=base*(1-head)+head*d['headline_width']
        # Pull donor contrast toward notebook ink, but preserve very thin joins
        # and the mass of the larger junctions. Apply pressure on a continuous
        # glyph-space field so nearby segments do not get unrelated jitters.
        wave=np.sin(x/96+y/161+phase)*.66+np.cos(y/92-x/210-phase)*.34
        target=.65*(w/2)+.35*radius*w/np.maximum(base,1)
        # End a stroke by lifting pressure over roughly one nib-width;
        # using medial tips avoids tapering the inside of a closed bowl.
        lift=1 if tip_distance is None else 1-.8*spread*np.exp(-(tip_distance[j,k]/np.maximum(w,1))**2)
        factor=np.clip(target*(1+spread*wave)*lift/radius,.32,1.49)
        move=_smooth((p-center)*(factor-1)[:,None],6)
        extent=min(1,(g.yMax-g.yMin)/260,(g.xMax-g.xMin)/240)
        bend=extent*swing*np.column_stack((.95*np.sin(y/153+phase)+.46*np.sin(x/135+y/210), .80*np.sin(x/143+phase)+.43*np.sin(y/147-x/239)))
        # Keep the rail at compatible heights where adjacent glyphs join.
        edge=np.minimum(x-g.xMin,g.xMax-x); lock=np.exp(-(edge/74)**2)*np.exp(-((y-586)/72)**4)
        bend[:,1]*=1-lock
        # Ease square stroke endings, but don't convert pointed hooks to blobs.
        delta.append(move+bend+(_smooth(p,7)-p)*.85)
    topo=_topology(mask); fine=.4; fine_topo=_topology(_mask(paths,g,fine)[0])
    for strength in (1,.78,.55,.32,.12):
        out=_emit([p+strength*d for p,d in zip(paths,delta)],g,table)
        loops=_paths(out,table)
        if (_topology(_mask(loops,g,scale)[0])==topo and
                _topology(_mask(loops,g,fine)[0])==fine_topo):return out
    # Rare subpixel slit/overlap: preserve the donor's exact segmentation
    # and use a small smooth, invertible bend of its existing control net.
    from copy import deepcopy
    out=deepcopy(g);co=np.asarray(out.coordinates,dtype=float);lo=co.min(0);s=np.maximum(co.max(0)-lo,1);u=(co-lo)/s
    field=s*np.sin(np.pi*u)*np.column_stack((np.cos(np.pi*u[:,1]+phase),np.sin(np.pi*u[:,0]+phase)))
    local=[np.maximum(0,1-np.sum(((u-[cx,cy])/.64)**2,axis=1))[:,None]**2 for cx,cy in ((.25,.25),(.75,.75),(.25,.75),(.75,.25),(.5,.5))]
    for amount,window in [(a,1) for a in (.045,-.045,.03,-.03,.015,-.015)]+[(a,w) for w in local for a in (.085,-.085,.035)]:
        updated=np.rint(co+amount*field*window).astype(int)
        if np.array_equal(updated,co):continue
        out.coordinates=GlyphCoordinates(updated.tolist());out.removeHinting();out.recalcBounds(table)
        loops=_paths(out,table)
        if (_topology(_mask(loops,g,scale)[0])==topo and
                _topology(_mask(loops,g,fine)[0])==fine_topo):return out
    raise ValueError('cannot retain drawable topology: '+glyph_name)
