"""AS 담당 기사님 폰 AS 탭 화면(시안 mobile-as-installer-tab.html 10판) — 화면 쪽 계약.

- AS 담당 기사님이 폰으로 ``/erp/as`` 를 열면 새 화면만 나오고 사무실용 카드(재접수 단추)는 안 나온다.
- 상세 조각은 고객 이름과 완결 · 미결 단추를 그리고, AS 담당이 아닌 시공팀에게는 403 이다.
- 새 템플릿에는 인라인 style 이 없다.
"""
from __future__ import annotations

import pathlib

import pytest

from foms.web.cs import as_installer_page
from tests.domains.test_as_installer_verdict_api import _login_installer, _open_as

ROOT = pathlib.Path(__file__).resolve().parents[2]


@pytest.fixture
def phone(monkeypatch):
    monkeypatch.setattr(as_installer_page, "resolve_shell_variant_cached", lambda _uid: "v2")
    monkeypatch.setattr(as_installer_page, "is_mobile_v2_shell", lambda _v: True)


def test_as_installer_phone_gets_new_screen_only(client, phone) -> None:
    _open_as(client)
    _login_installer(client)
    resp = client.get("/erp/as")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "data-asi-root" in html
    assert "재접수" not in html
    assert "as-installer-board.js" in html


def test_wide_cookie_keeps_office_screen(client, phone) -> None:
    _login_installer(client)
    client.set_cookie("foms_vw", "wide")
    html = client.get("/erp/as").get_data(as_text=True)
    assert "data-asi-root" not in html


def test_detail_fragment_shows_customer_and_verdict_buttons(client, phone) -> None:
    oid = _open_as(client)
    _login_installer(client)
    resp = client.get(f"/erp/as/installer-detail/{oid}")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200, html[:500]
    assert f'data-asi-order="{oid}"' in html
    assert 'data-asi-verdict="ok"' in html and 'data-asi-verdict="ng"' in html
    assert "AS 도면" in html and "AS 사진" in html and "고객 AS 사진" not in html


def test_plain_construction_member_cannot_open_detail(client) -> None:
    """AS 담당이 아니고 본인에게 걸린 AS 도 없는 시공팀은 문(302)이나 라우트(403)에서 막힌다."""
    oid = _open_as(client)
    _login_installer(client, name="다른기사", as_installer=False)
    resp = client.get(f"/erp/as/installer-detail/{oid}")
    assert resp.status_code in (302, 403)
    assert "data-asi-verdict" not in resp.get_data(as_text=True)
    assert client.get("/erp/as").status_code == 302


def test_plain_installer_with_assigned_as_sees_own_tab(client) -> None:
    """일반 기사님도 본인 AS 가 걸리면 AS 탭(본인 것만) — PC 쿠키여도 사무실 목록은 안 연다(사장님 12-17)."""
    oid = _open_as(client)
    _login_installer(client, as_installer=False)
    client.set_cookie("foms_vw", "wide")
    html = client.get("/erp/as").get_data(as_text=True)
    assert "data-asi-root" in html and "재접수" not in html
    assert client.get(f"/erp/as/installer-detail/{oid}").status_code == 200
    rows = client.get("/api/as/installer-board").get_json()["data"]["rows"]
    assert [r["order_id"] for r in rows] == [oid] and rows[0]["is_mine"]


def test_plain_installer_cannot_open_other_installers_as(client) -> None:
    """본인 AS 가 하나 있어도 남의 AS 상세 · 목록은 안 보인다."""
    mine = _open_as(client)
    other = _open_as(client)
    from tests.domains.test_as_installer_verdict_api import _reload
    from foms.persistence.main.db import db_session
    from sqlalchemy.orm.attributes import flag_modified
    import copy

    order = _reload(other)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["construction_workers"] = ["남의기사"]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _login_installer(client, as_installer=False)
    assert client.get(f"/erp/as/installer-detail/{other}").status_code == 403
    assert client.get(f"/erp/as/installer-detail/{mine}").status_code == 200
    rows = client.get("/api/as/installer-board").get_json()["data"]["rows"]
    assert [r["order_id"] for r in rows] == [mine]


@pytest.mark.parametrize("rel", ["templates/cs/partials/as_installer_body.html",
                                 "templates/cs/partials/as_installer_detail.html", "templates/cs/as_installer.html"])
def test_new_templates_have_no_inline_style(rel: str) -> None:
    assert "style=" not in (ROOT / rel).read_text(encoding="utf-8")


def _detail_of(sd: dict, today: str = "2026-12-17") -> dict:
    import datetime
    from types import SimpleNamespace

    from foms.services.construction.as_installer_detail import build_installer_detail

    order = SimpleNamespace(id=1, structured_data=sd, customer_name="홍길동", as_completed_date=None)
    return build_installer_detail(order, SimpleNamespace(name="김대수", username="ds"), datetime.date.fromisoformat(today))


def test_detail_after_unresolved_without_new_date_shows_undated() -> None:
    """미결 뒤 날짜를 다시 잡지 않은 건 — 목록(round_visit_date)처럼 상세도 '날짜 미정' 이다(옛 방문일 지남 아님)."""
    sd = {"schedule": {"as_visit": {"date": "2026-12-10"}},
          "shipment": {"as_log": [{"id": "v1", "type": "verdict", "verdict": "unresolved", "round": 1,
                                   "ts": "2026-12-12T01:00:00", "text": "다시 가야 함"}]}}
    d = _detail_of(sd)
    assert d["badge"]["kind"] == "plan" and "날짜 미정" in d["badge"]["text"]
    assert d["visit_text"] == "미정"
    # 대조: 미결 기록이 없으면 지난 방문일은 그대로 '방문일 지남'
    d2 = _detail_of({"schedule": {"as_visit": {"date": "2026-12-10"}}, "shipment": {"as_log": []}})
    assert d2["badge"]["kind"] == "late"


def test_timeline_text_is_sanitized_html_not_double_escaped() -> None:
    """AS 기록 글은 저장 때 정리된 HTML — 폰도 사무실처럼 |safe 로 찍어 &amp;lt; 로 보이지 않게 한다."""
    sd = {"shipment": {"as_log": [{"id": "c1", "type": "reception", "round": 1, "ts": "2026-12-12T01:00:00",
                                   "text": "문 <b>삐걱</b> &amp; 경첩 &lt;교체&gt;<script>x()</script>", "by": "접수"}]}}
    text = _detail_of(sd)["timeline"][0]["text"]
    assert "&amp;lt;" not in text and "&amp;amp;" not in text
    assert "&lt;교체&gt;" in text and "<script" not in text
    html = (ROOT / "templates/cs/partials/as_installer_detail.html").read_text(encoding="utf-8")
    assert "{{ t.text|safe }}" in html


def test_board_summary_unescapes_entities() -> None:
    from foms.services.construction.as_board import _short_content

    assert _short_content({"shipment": {"as_content": "<p>문 &amp; 경첩&nbsp;교체</p>"}}) == "문 & 경첩 교체"


def test_first_as_words_only_when_no_past_as() -> None:
    """새로 접수한 둘째 AS 는 회차가 다시 1 이라, 접수 건 수로 '첫 AS' 인지 본다."""
    from foms.services.construction.as_installer_detail import _has_past_as
    assert _has_past_as({}) is False
    assert _has_past_as({"as_lifecycle": {"cycles": [{"cycle_id": "a"}]}}) is False
    assert _has_past_as({"as_lifecycle": {"cycles": [{"cycle_id": "a"}, {"cycle_id": "b"}]}}) is True
