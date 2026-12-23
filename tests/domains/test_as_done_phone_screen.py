"""폰 시공 탭 AS 방문 현장 상세의 'AS 처리' 화면 — 세 상태 · 단추 · 글 · 열린 AS 다시 접수 막기 단추(사장님 2026-12-16).

고정하는 것(설계서 as-complete-mock/SPEC.md §4 · §9):
- 세 상태: open(처리 완료 단추) · done_installer(당일 쓴 본인만 고치기 · 완료 취소) · done_office(배지 · 완료일만, 옛 기사 줄 없음).
- 고칠 권한이 없으면 [고치기] · [완료 취소] 가 없다. 완결 사진은 다음 날에도 보인다(사장님 2026-12-22).
- 접수 글 · 처리 내용은 정리된 HTML 로 저장돼 있어도 "A & B" 가 그대로 보이고 <script> 는 글로만 보인다(``&amp;amp;`` 금지).
- AS 방문 상세에는 떠 있는 + 단추가 없다. 보통 시공 상세는 그대로(대조군).
- 열린 AS 가 있는데 사무 권한이 없는 시공팀에게는 [AS 접수] · [AS 사진 다시 올리기] 단추가 없고, ``data-as-open`` 은 그 사람에게만 붙는다.
이름 · 주소 · 글은 지어낸 것.
"""
from __future__ import annotations


from flask import render_template_string

from db import db_session
from models import OrderAttachment
from tests.domains.test_as_cancel import _order, _register, _reload
from tests.domains.test_as_installer_done_api import _assign, _cancel, _done, _office_finish, _set_completed_date
from tests.domains.test_construction_phone_home import _d
from tests.domains.test_construction_phone_home import _order as _cons_order
from tests.domains.test_packing_factory_screens import SHELL, _login

URL = "/erp/construction/dashboard"
RAW = "A & B <script>alert(1)</script> 문짝"
NOTE = "경첩 & 손잡이 <b>교체</b> 끝"


def _as_site(client, monkeypatch) -> int:
    """사무실(관리자)이 접수한 열린 AS — 본 시공자 칸이 비어 'AS 방문' 현장 상세로 그려진다."""
    _login(client, monkeypatch)
    oid = _order(stage="COMPLETED", sd_extra={"shipment": {}})
    _register(client, oid, RAW)
    return oid


def _site(client, oid: int) -> str:
    order = _reload(oid)  # 시공팀 폰은 '내 현장'만 보인다 — 접수 · 완료가 담당 칸을 비우니 보기 직전에 로그인 이름과 맞춘다
    order.manager_name = "김시공"
    db_session.commit()
    resp = client.get(f"{URL}?focus_order={oid}", headers=SHELL)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert 'data-asdone-state="' in html, "AS 방문 현장 상세가 아니다"
    return html


def _state(html: str) -> str:
    return html.split('data-asdone-state="', 1)[1].split('"', 1)[0]


def _acts(html: str) -> set[str]:
    import re

    return set(re.findall(r'data-asdone-act="([a-z-]+)"', html))


def _construction_done(client, monkeypatch, oid: int) -> None:
    _login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")
    _assign(oid, "김시공")  # 담당 기사만 끝낼 수 있다(사장님 2026-12-23)
    resp = _done(client, oid, NOTE)
    assert resp.status_code == 200, resp.get_data(as_text=True)


# ── 세 상태 ─────────────────────────────────────────────────────────────────

def test_open_state_shows_complete_button_and_plain_reception_text(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)
    html = _site(client, oid)
    assert _state(html) == "open" and {"submit", "go"} <= _acts(html)
    assert {"edit", "cancel-ask", "save"}.isdisjoint(_acts(html))
    assert "A &amp; B" in html and "&amp;amp;" not in html  # 접수 글: 한 번만 이스케이프
    assert "<script>alert(1)" not in html  # 정리 단계가 태그를 떼어 글자만 남긴다(실행되는 태그 없음)
    assert "A &amp; B alert(1)" in html


def test_done_installer_same_day_writer_can_edit_and_cancel(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)
    _construction_done(client, monkeypatch, oid)
    html = _site(client, oid)
    assert _state(html) == "done_installer" and {"edit", "cancel-ask", "save", "cancel-do", "keep"} <= _acts(html)
    assert html.count("경첩 &amp; 손잡이 교체 끝") == 2  # 읽는 글 · 고치기 칸 값 모두 한 번만 이스케이프, 태그는 글자만 남는다
    assert "&amp;amp;" not in html and "<b>교체" not in html
    assert "submit" not in _acts(html)


def test_done_installer_by_someone_else_has_no_edit_or_cancel(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)
    _construction_done(client, monkeypatch, oid)
    _login(client, monkeypatch, role="STAFF", team="CONSTRUCTION")  # 다른 시공팀 사람
    html = _site(client, oid)
    assert _state(html) == "done_installer"
    assert {"edit", "cancel-ask", "save", "cancel-do"}.isdisjoint(_acts(html))
    assert "사무실에 알려 주세요" in html
    assert "경첩 &amp; 손잡이" in html  # 글은 그대로 보인다


def test_done_installer_after_the_day_has_no_buttons_but_keeps_photos(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)
    _construction_done(client, monkeypatch, oid)
    log_id = next(e["id"] for e in _reload(oid).structured_data["shipment"]["as_log"] if "경첩" in e["text"])
    for name, bound in (("done.jpg", log_id), ("other.jpg", "not-this-line")):
        db_session.add(OrderAttachment(order_id=oid, filename=name, file_type="image", category="as",
                                       storage_key=f"k/{oid}/{name}", as_log_id=bound))
    db_session.commit()
    _set_completed_date(oid, "2000-01-01")
    html = _site(client, oid)
    assert _state(html) == "done_installer"
    assert {"edit", "cancel-ask", "save", "cancel-do"}.isdisjoint(_acts(html))
    assert f"k/{oid}/done.jpg" in html  # 완결 사진은 다음 날에도 보인다
    assert f"k/{oid}/other.jpg" not in html  # 대조군 — 다른 줄에 묶인 사진
    assert "경첩 &amp; 손잡이" in html and "1월 1일" in html


def test_done_office_shows_badge_and_date_only(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)
    _office_finish(client, oid)
    html = _site(client, oid)
    assert _state(html) == "done_office"
    assert {"submit", "edit", "cancel-ask", "save", "cancel-do"}.isdisjoint(_acts(html))
    assert "fld-asdone__photo" not in html


def test_done_office_ignores_an_old_released_installer_line(client, monkeypatch) -> None:
    """기사님이 끝냈다가 취소한 뒤 사무실이 끝낸 건 — 풀린 옛 기사 완료 글 · 이름을 이 건의 처리 내용으로 보이지 않는다."""
    oid = _as_site(client, monkeypatch)
    _construction_done(client, monkeypatch, oid)
    assert _cancel(client, oid).status_code == 200
    _login(client, monkeypatch)  # 사무실(관리자)
    _office_finish(client, oid)
    html = _site(client, oid)
    assert _state(html) == "done_office"
    assert "경첩" not in html and "손잡이" not in html


def test_as_visit_detail_has_no_floating_plus_button_but_normal_detail_keeps_it(client, monkeypatch) -> None:
    oid = _as_site(client, monkeypatch)  # 관리자 — 보통은 + 가 보이는 사람
    assert "foms-shell-fab" not in _site(client, oid)
    normal = _cons_order("보통현장", days=[_d(0)])
    resp = client.get(f"{URL}?focus_order={normal}", headers=SHELL)
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200 and "fld-detail" in html
    assert "foms-shell-fab" in html  # 대조군
    assert "data-asdone" not in html and "fld-asdone" not in html  # 보통 시공 상세는 그대로


# ── 열린 AS 다시 접수 막기 단추 ─────────────────────────────────────────────────

def _card(**over) -> dict:
    card = {"id": 7, "phase": "done", "phase_label": "시공완료", "as_visit": False, "as_open": False,
            "as_received_done": False, "customer": "가짜고객", "time_text": "10:00", "day": "2026-12-09"}
    card.update(over)
    return card


def _render_card(app, card: dict, can_edit_erp: bool) -> str:
    tpl = ("{% from 'construction/partials/mobile_site_card.html' import site_card with context %}"
           "{{ site_card(card, can=true) }}")
    with app.test_request_context():
        return render_template_string(tpl, card=card, can_edit_erp=can_edit_erp, can_act_construction=True)


def test_phone_card_hides_as_buttons_for_construction_team_when_as_is_open(app) -> None:
    html = _render_card(app, _card(as_open=True), can_edit_erp=False)
    assert "openAsAcceptModal" not in html and "openAsReuploadModal" not in html
    assert 'data-action="reuploadConstructionPhotos"' in html  # 시공 사진 다시 올리기는 그대로
    html = _render_card(app, _card(as_open=True, as_received_done=True), can_edit_erp=False)
    assert "openAsAcceptModal" not in html and "openAsReuploadModal" not in html


def test_phone_card_keeps_as_buttons_for_office_and_when_no_open_as(app) -> None:
    for as_open in (True, False):  # 사무 권한자: 열린 AS 가 있어도 그대로, 막는 표시도 없다
        html = _render_card(app, _card(as_open=as_open), can_edit_erp=True)
        assert 'data-action="openAsAcceptModal"' in html and "data-as-open" not in html
    html = _render_card(app, _card(as_open=False), can_edit_erp=False)  # 열린 AS 가 없으면 시공팀도 접수할 수 있다
    assert 'data-action="openAsAcceptModal"' in html and "data-as-open" not in html
    html = _render_card(app, _card(as_open=False, as_received_done=True), can_edit_erp=False)
    assert 'data-action="openAsReuploadModal"' in html and "data-as-open" not in html


def test_as_open_mark_is_attached_only_for_users_without_office_permission() -> None:
    """PC 표 · 태블릿 · 옛 폰 목록 — 막는 표시(data-as-open)는 사무 권한이 없는 사람에게만 붙고, 옛 목록은 단추를 감춘다."""
    root = __import__("pathlib").Path(__file__).resolve().parents[2] / "templates" / "construction" / "partials"
    cond = "o.as_open | default(false) and not can_edit_erp | default(false)"
    for name, count in (("filters_grid.html", 2), ("tablet_workmode_body.html", 1)):
        src = (root / name).read_text(encoding="utf-8")
        assert src.count(f"{{% if {cond} %}} data-as-open=\"1\"{{% endif %}}") == count, name
        assert 'data-as-open="1"{% endif %}' in src and "{% if o.as_open | default(false) %} data-as-open" not in src
    queue = (root / "mobile_queue.html").read_text(encoding="utf-8")
    assert "not (o.as_open | default(false) and not can_edit_erp | default(false))" in queue
    assert queue.index("openAsReuploadModal") > queue.index("not (o.as_open")
