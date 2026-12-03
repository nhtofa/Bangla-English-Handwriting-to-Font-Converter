import os
from pathlib import Path

from fontTools.ttLib import TTFont
import pytest

from audit_v2 import audit, canonical_contour


def test_contour_ignores_start_but_not_curves_or_winding():
    a, b, c = (0, 0, 1), (2, 0, 0), (1, 2, 1)
    assert canonical_contour([a,b,c]) == canonical_contour([b,c,a])
    assert canonical_contour([a,b,c]) != canonical_contour([a,c,b])
    assert canonical_contour([a,b,c]) != canonical_contour([a,(2,0,1),c])


def test_unrevised_v1_fails_even_if_manifest_claims_style_matching():
    base = Path(__file__).resolve().parent
    v1 = next((p / 'BoichitroNotebookHand-Regular.ttf' for p in (base,*base.parents) if (p / 'BoichitroNotebookHand-Regular.ttf').is_file()),None)
    donor = Path(os.environ.get('BN_DONOR', '/root/.hermes/skills/creative/draw-your-font/assets/bengali/NotoSansBengali-Regular.ttf'))
    if not v1 or not donor.exists():
        pytest.skip('baseline assets unavailable')
    with TTFont(v1) as f:
        manifest = {'glyphs':[{'glyph':n,'status':'style-matched'} for n in f.getGlyphOrder()]}
    result = audit(v1,donor,v1,manifest)
    assert not result['passed']
    assert 'ghabeng' in result['unchanged_donor'] and 'zerobeng' in result['unchanged_donor']
    assert len(result['v1_direct']) == 55
    assert 'comma.beng' in result['v1_direct']
    assert not result['shape_failures']
    assert result['shaping']['two_consonant_cases'] > 1000
    assert all(row['changed_pixels'] == 0 for row in result['renders'])
    assert not result['structural_failures']
