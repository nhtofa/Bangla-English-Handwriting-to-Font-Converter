import json
from pathlib import Path
from audit_v2 import SCHOOL
from integrate import OLD,BASE


def test_passage_reproduces_print_in_v1_and_distinguishes_evidence():
    from passage import check_words
    prior=OLD/'BoichitroNotebookHand-Regular.ttf'
    orig=json.loads((OLD/'Working materials/coverage.json').read_text())
    direct={r['glyph'] for r in orig['changed']}
    statuses={n:'v1-photo' for n in direct}
    report=check_words(BASE,prior,prior,statuses)
    assert not report['passed'] and len(report['original_print_forms'])==16
    assert {'chabeng','rvocalicvowelsignbeng','samabeng','ivowelsign2beng'}<=set(report['original_print_forms'])
    assert all(not r['changed_pixels_64px'] for r in report['words'])


def test_examples_include_words_for_all_nine_new_direct_traces():
    from passage import WORDS
    assert {'হয়েছে','পৃথক','মূল','অপরূপ','সমন্বয়ের','স্রোত','বিশ্বের','অঞ্চল','ইঙ্গিত'}<=set(WORDS)
