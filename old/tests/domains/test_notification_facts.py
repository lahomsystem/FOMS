"""알림 사실 칸(make_facts · read_facts) 검사 시험."""
from types import SimpleNamespace

import pytest

from foms.services.notifications.facts import FACT_KINDS, make_facts, read_facts


def test_allowed_values_pass():
    out = make_facts(
        'construction_date', date_from='2026-12-16', date_to='2026-12-18', sheets=[1, 2],
        count=0, fields=['치수', '시공일'], owner_name='홍길동', actor_name='김철수',
        minutes=15, source_type='URGENT_MENTION', date='2026-12-17',
    )
    assert out['kind'] == 'construction_date'
    assert out['sheets'] == [1, 2] and out['minutes'] == 15 and out['count'] == 0


def test_none_values_are_dropped():
    assert make_facts('escalated', owner_name=None, minutes=3) == {'kind': 'escalated', 'minutes': 3}


def test_every_kind_accepted():
    for kind in FACT_KINDS:
        assert make_facts(kind) == {'kind': kind}


def test_free_text_field_rejected():
    with pytest.raises(ValueError):
        make_facts('drawing_hotfix', memo='주소')


@pytest.mark.parametrize('bad', ['2026/12/16', '2026-13-01', '12-16', 20261216, ''])
def test_bad_date_rejected(bad):
    with pytest.raises(ValueError):
        make_facts('construction_date', date_from=bad)


def test_unknown_kind_rejected():
    with pytest.raises(ValueError):
        make_facts('nope')


def test_name_truncated_to_20():
    assert len(make_facts('escalated', actor_name='가' * 30)['actor_name']) == 20


@pytest.mark.parametrize('field,bad', [
    ('sheets', [0]), ('sheets', [1.5]), ('sheets', list(range(1, 22))), ('sheets', 'a'),
    ('count', -1), ('count', True), ('minutes', '3'),
    ('fields', ['주소']), ('source_type', 'urgent'), ('source_type', 'A' * 41),
    ('draft_key', 'new.a b'), ('draft_key', 'new/../x'), ('draft_key', 'k' * 65), ('draft_key', 7),
    ('step', 0), ('step', 11), ('step', True), ('link_id', 0), ('link_id', '12'), ('link_id', False),
])
def test_bad_shapes_rejected(field, bad):
    with pytest.raises(ValueError):
        make_facts('escalated', **{field: bad})


def test_read_facts_empty_cases():
    assert read_facts(SimpleNamespace(facts=None)) == {}
    assert read_facts(SimpleNamespace(facts=['x'])) == {}
    assert read_facts(SimpleNamespace()) == {}
    assert read_facts(SimpleNamespace(facts={'kind': 'escalated'})) == {'kind': 'escalated'}


def test_pointer_fields_for_draft_and_naver():
    """초안 열쇠 · 단계 · 네이버 링크 번호 — 누를 곳을 짚는 칸만 받는다."""
    assert make_facts('draft_not_registered', draft_key='new.0123abcd', step=3) == {
        'kind': 'draft_not_registered', 'draft_key': 'new.0123abcd', 'step': 3}
    assert make_facts('naver_order_claimed', link_id=77) == {'kind': 'naver_order_claimed', 'link_id': 77}
    assert make_facts('naver_auto_dispatch', date='2026-12-18')['date'] == '2026-12-18'
