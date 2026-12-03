"""Reconstruct ঔ from the photographed ও and the upper-right stroke of ঐ.

The reference ঔ and ঐ have nearly identical upper-right strokes at the same
coordinates; the rest of reference ঔ matches ও. This combines the notebook's
actual parts, not the printed design or a new drawn path. The whole ঔ is unseen.
"""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import cv2
import numpy as np
from PIL import Image
from penstyle import _paths


def field(glyph,table):
    """Common 0.5-pixel/font-unit coordinate grid, y grows upwards."""
    ink=np.zeros((525,480),np.uint8)
    loops=[np.rint((p+[36,72])*8).astype(np.int32) for p in _paths(glyph,table)]
    cv2.fillPoly(ink,loops,255,shift=4)
    return ink


def compose(donor,current):
    d,c=donor['glyf'],current['glyf']; body=field(c['obeng'],c); mark=field(c['aibeng'],c)
    yy,xx=np.indices(mark.shape);x=2*xx-36;y=2*yy-72
    section=(mark>0)&(x>=646)&(y>=290)
    nc,cc=cv2.connectedComponents(section.astype(np.uint8));
    if nc<2:return None
    top=np.unravel_index(np.flatnonzero(section)[-1],mark.shape);crest=cc==cc[top]
    if np.count_nonzero(crest&(body>0))<30:return None
    union=(body>0)|crest
    # The join must not introduce new disconnected pieces or close a pen bowl.
    def topology(mask):
        _,hier=cv2.findContours(np.uint8(mask),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
        return (sum(r[3]<0 for r in hier[0]),sum(r[3]>=0 for r in hier[0]))
    if topology(union)!=topology(body):return None
    helper=Path.home()/'.hermes/skills/creative/draw-your-font/scripts/bn_build.py'
    spec=importlib.util.spec_from_file_location('dyf_bengali_trace',helper)
    if spec is None or spec.loader is None:raise ImportError(f'Cannot load the local tracer: {helper}')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/'union.png';Image.fromarray(255-255*np.flipud(union.astype('uint8'))).save(p)
        glyph=mod.trace(p,d['aubeng'],smooth=1.15,weight=0)
    return glyph,['obeng','aibeng'],'Reconstructed ঔ: the photographed ও body joined to the rising right-hand stroke from photographed ঐ; not a direct ঔ sample.'
