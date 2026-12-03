from pathlib import Path
import json,os
import pytest
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import Glyph

BASE=Path('/root/.hermes/skills/creative/draw-your-font/assets/bengali/NotoSansBengali-Regular.ttf')
V1=Path('/root/Hermes Agent/Boichitro Notebook Hand/BoichitroNotebookHand-Regular.ttf')

def test_scope_includes_matras_digits_and_common_conjuncts_not_ASCII():
    from integrate import scope_names
    with TTFont(BASE) as f:
        ns=scope_names(f);cm=f.getBestCmap()
        assert all(cm[ord(c)] in ns for c in 'ঋঔঘছঝঞটঠডঢফৎ০১২৩৪৫৬৭৮৯৳।॥')
        assert {'kassabeng','janyabeng','ivowelsign1beng','rrabeng','katabeng'}<=ns
        assert '.notdef' not in ns and 'space' not in ns and 'zero.beng' not in ns

def test_raw_v1_reproduces_actual_issue():
    from integrate import effective
    with TTFont(V1) as v,TTFont(BASE) as b:
        for name in ('zerobeng','twobeng','kassabeng','janyabeng','ghabeng','ivowelsign1beng'):
            assert effective(v,name)==effective(b,name)
        for name in ('kabeng','ivowelsignbeng','sharabeng'):
            assert effective(v,name)!=effective(b,name)

def test_prior_traces_include_both_punctuation_controls():
    from integrate import original_names
    cv=V1.parent/'Working materials'/'coverage.json';ns=original_names(cv)
    assert len(ns)==55 and {'comma.beng','hyphen.beng'}<=ns
