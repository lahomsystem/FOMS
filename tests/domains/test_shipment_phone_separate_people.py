"""폰 출고 이름판에 '별도 시공' 이름이 sep 표식과 함께 실리는지(2026-12-08 핫픽스 — 폰에서 별도 시공을 못 고름).

PC · 태블릿(dashboard.py)은 별도 상자 이름을 build_tablet_day_sheet 에 넘겼지만 폰(phone_view.py)은 빠뜨려,
폰 세부 창 이름판에 별도 묶음이 없었다.
"""
from tests.support.ship_board_paths import _day_part, _settings_people

WORKERS = [{'name': '강민수', 'capacity': 10}, {'name': '고동일', 'capacity': 20}]
SETTINGS = {'as_technicians': [], 'separate_installers': [{'name': '위드제이(시스템행거)', 'kind': 'outsource'}]}


def test_day_part_people_has_separate_name_with_kind():
    part = _day_part([], worker_settings=WORKERS, settings=SETTINGS, day='2026-12-09')
    sep = [p for p in part['people'] if p.get('sep')]
    assert [(p['name'], p['sep']) for p in sep] == [('위드제이(시스템행거)', 'outsource')]


def test_settings_people_mine_and_search_have_separate_name_last():
    people = _settings_people(WORKERS, SETTINGS['separate_installers'])
    assert [p['name'] for p in people] == ['강민수', '고동일', '위드제이(시스템행거)']
    assert people[-1]['sep'] == 'outsource'
    assert not any(p.get('sep') for p in people[:-1])


def test_settings_people_without_separate_box_unchanged():
    people = _settings_people(WORKERS)
    assert [p['name'] for p in people] == ['강민수', '고동일']
    assert not any('sep' in p for p in people)
