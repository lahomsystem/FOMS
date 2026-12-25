"""생산 자재 목록 관리 화면(``/erp/production/materials``) — 스위치 · 권한 · 고치기 단추(SQLite 레인).

설계서 2026-12-17-production-materials §6 · §8 · §11 D. 표 · 거르기 · 저장은 JS 가 API 로 하므로(``foms-production-materials-admin*.js``) 여기서는
겉틀만 본다: 스위치 꺼짐 404 · 생산팀 · 관리자는 새 자재 폼 + 데이터 속성 · 보기만 하는 사람은 폼 없음 · 협력사 · 로그인 없음은 막힘.
프리랜서는 ``tests/security/test_freelancer_production_home.py`` 의 읽기 길 표가 붙잡는다.
되돌리면 실패: 스위치를 안 보고 화면이 열림 · 보기만 하는 사람에게 고치기 칸이 나옴 · 협력사에게 열림.
"""
from __future__ import annotations

import pytest

from db import db_session
from models import User
from tests.domains.test_production_materials import (  # noqa: F401 — fixture 는 이름으로 불려 온다
    _login,
    _person,
    _switch_off_by_default,
    switch_on,
)
from tests.support.production_materials_paths import PATHS
from tests.support.production_materials_seed import screens_of_both

PAGE = "/erp/production/materials"
EDIT_MARKS = ('id="fpmNfAdd"', "새 자재 넣기")


def _html(resp) -> str:
    return resp.get_data(as_text=True)


def test_switch_off_is_404_for_everyone(client):
    _login(client, _person("김재단"))
    assert client.get(PAGE).status_code == 404
    _login(client, _person("관리자", role="ADMIN", team="CS"))
    assert client.get(PAGE).status_code == 404


def test_production_team_and_admin_get_the_form(client, switch_on):
    for person in (_person("김재단"), _person("관리자", role="ADMIN", team="CS")):
        _login(client, person)
        resp = client.get(PAGE)
        body = _html(resp)
        assert resp.status_code == 200, person.name
        assert all(mark in body for mark in EDIT_MARKS), person.name
        assert 'data-can-edit="true"' in body and "자재 목록" in body and "공장에서 직접 적은 자재" in body
        assert PATHS.get("admin_script") in body and PATHS.get("admin_style") in body
        assert 'data-fpm-cats="[&#34;BOARD&#34;' in body and 'data-fpm-units="[&#34;' in body  # 종류 · 단위 표는 data-* 로 넘어간다


def test_viewer_without_write_right_sees_list_but_no_edit_controls(client, switch_on):
    for person in (_person("한검수", team="CS"), _person("조회", role="VIEWER", team="PRODUCTION")):
        _login(client, person)
        resp = client.get(PAGE)
        body = _html(resp)
        assert resp.status_code == 200, person.name
        assert 'data-can-edit="false"' in body and "보기만" in body
        assert [mark for mark in EDIT_MARKS if mark in body] == [], person.name


def test_partner_and_anonymous_are_blocked(client, switch_on):
    _login(client, _person("협력", partner=True))
    assert client.get(PAGE).status_code in (302, 403)
    assert "자재 목록" not in _html(client.get(PAGE))
    with client.session_transaction() as sess:
        sess.clear()
    anon = client.get(PAGE)
    assert anon.status_code in (302, 401) and "자재 목록" not in _html(anon)


def test_page_has_no_inline_style_or_script(client, switch_on):
    _login(client, _person("김재단"))
    body = _html(client.get(PAGE))
    main = body[body.index('data-fpm-admin'):body.index('id="fpmToast"')]  # 공용 머리 · 꼬리 글은 빼고 이 화면 몫만
    assert " style=" not in main and "<script>" not in main and "onclick=" not in main


@pytest.mark.parametrize("url", [PAGE, f"{PAGE}/stats"])
def test_old_and_new_screens_are_the_same(client, switch_on, monkeypatch, url):
    """사람 · 언어마다 두 코드의 답 번호, 틀에 넘긴 값, 그린 글이 같다."""
    monkeypatch.setenv("FOMS_PRODUCTION_LANG", "on")
    people = [_person("김재단"), _person("관리자", role="ADMIN", team="CS"), _person("한검수", team="CS"), _person("협력", partner=True)]
    english = _person("박영어")
    db_session.get(User, english.id).production_lang = "en"
    db_session.commit()
    shown = {}
    for person in [*people, english]:
        _login(client, person)
        old, new = screens_of_both(client, monkeypatch, url)
        assert new == old, person.name
        shown[person.name] = old
    assert [shown[name][0] for name in ("김재단", "관리자", "한검수", "박영어")] == [200] * 4 and shown["협력"][0] in (302, 403)
    assert len(shown["김재단"][2]) == 1 and shown["김재단"][3] != shown["박영어"][3]
    with client.session_transaction() as sess:
        sess.clear()
    old, new = screens_of_both(client, monkeypatch, url)
    assert new == old and old[0] in (302, 401)
    monkeypatch.delenv("FOMS_PRODUCTION_MATERIALS", raising=False)
    _login(client, people[0])
    old, new = screens_of_both(client, monkeypatch, url)
    assert new == old and old[0] == 404
