"""생산 탭 'AS' 묶음 줄 [AS 생산 완료] · [취소](사장님 2026-12-22 "AS도 생산에서 만들거나 자재를 챙겨야 되니깐 완료 버튼 하나는 만들어").

* 서비스: 아직(None) → 완료 → 취소 → 아직, 같은 값 두 번 = 바뀜 없음, 미결 판정 뒤 · 새 접수 건이면 다시 아직. 'production' 은 손으로 못 남긴다.
* API: 생산 쓰기 사람 아님 403 · AS 주문 아님 409 · 200 + AS 기록에 한 줄.
* 화면: 태블릿 · PC([고치기] 켬) 'AS' 줄에 단추, 완료면 '생산 완료' + [취소]. 보기만 하는 PC 는 아직이면 칸 없음 · 완료면 표만. 재시공 줄 · 만들 것 줄엔 없다.
되돌리면 실패: 기록 종류 · 멱등 · 회차 거르기 · API 문 · 매크로 칸 · can_act 거르기. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import datetime
import json
import re
import time
from pathlib import Path

import pytest
from db import db_session
from foms.areas.production_base.service import as_production_done as new_as_done
from foms.services.datetime_kst import get_today_kst
from foms.services.orders import as_log
from foms.services.production import as_production_done as old_as_done
from foms.services.production.as_production_done import as_production_state, set_as_production_done, with_production_done
from models import Order, OrderScheduleDate
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_floor_assets import with_old_tags
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import fresh, login, make_order, make_user
from tests.support.as_visits_paths import append_verdict_log, coerce_client_log_type
from tests.support.production_steps_read import answer_and_rows

BTN = 'class="fph-asdone"'
OK = "✓ 생산 완료"


class _Who:
    def __init__(self, name="한생산", uid=7):
        self.name, self.id = name, uid


class _Order:
    def __init__(self, sd):
        self.structured_data = sd


def _set(order, user, done):
    """DB 없이 한 줄 쌓기 — 쓰기 길(set_as_production_done)이 부르는 같은 셈."""
    sd = with_production_done(order.structured_data, user, done)
    if sd is not None:
        order.structured_data = sd
    return {"as_done": as_production_state(order.structured_data), "changed": sd is not None}


def _sd(cycle="c1"):
    return {"as_lifecycle": {"current_cycle_id": cycle}, "shipment": {"as_log": []}}


# ── 서비스 ──────────────────────────────────────────────────────────

def test_done_then_undo_round_trip():
    order = _Order(_sd())
    assert as_production_state(order.structured_data) is None
    res = _set(order, _Who(), True)
    assert res["changed"] is True and res["as_done"]["by"] == "한생산" and res["as_done"]["at_text"]
    again = _set(order, _Who("두번째"), True)
    assert again["changed"] is False and again["as_done"]["by"] == "한생산"  # 같은 값 두 번 = 쓰지 않는다
    log = order.structured_data["shipment"]["as_log"]
    prod = [e for e in log if e.get("type") == "production"]
    assert len(prod) == 1 and prod[0]["done"] is True and prod[0]["text"] == "생산 완료"
    assert prod[0]["round"] == 1 and prod[0]["cycle_id"] == "c1" and prod[0]["by_id"] == 7
    undo = _set(order, _Who(), False)
    assert undo["changed"] is True and undo["as_done"] is None
    assert _set(order, _Who(), False)["changed"] is False
    texts = [e["text"] for e in order.structured_data["shipment"]["as_log"] if e.get("type") == "production"]
    assert texts == ["생산 완료", "생산 완료 취소"]


def test_new_round_or_new_cycle_resets():
    order = _Order(_sd())
    _set(order, _Who(), True)
    sd = order.structured_data
    assert as_production_state(sd) is not None
    after_verdict = copy.deepcopy(sd)
    append_verdict_log(after_verdict, verdict="unresolved", text="", by="상담", by_id=1)  # 미결 = 다음 회차
    assert as_production_state(after_verdict) is None
    new_cycle = copy.deepcopy(sd)
    new_cycle["as_lifecycle"]["current_cycle_id"] = "c2"
    assert as_production_state(new_cycle) is None
    deleted = copy.deepcopy(sd)
    for e in deleted["shipment"]["as_log"]:
        e["deleted"] = True
    assert as_production_state(deleted) is None


def test_production_type_is_server_only():
    with pytest.raises(ValueError):
        coerce_client_log_type("production")
    assert coerce_client_log_type("memo") == "memo"  # 대조군 — 손으로 남기는 기록은 그대로


# ── API · 화면 ──────────────────────────────────────────────────────

@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _day() -> str:
    return (get_today_kst() + datetime.timedelta(days=2)).isoformat()


def _as_order(name="가상 에이에스") -> int:
    """단계 밖 AS 접수 주문 + 이틀 뒤 AS 방문일 — 생산 탭 'AS' 묶음 줄 하나."""
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="Seoul",
                  product="붙박이장", status="AS_RECEIVED", is_erp_order=True, erp_stage_code="",
                  structured_data={"workflow": {"stage": ""}, "schedule": {"as_visit": {"date": _day()}}})  # 저장 때 일정 줄을 이 칸에서 다시 짓는다
    db_session.add(order)
    db_session.commit()
    return order.id


def _post(client, oid, done):
    return client.post(f"/api/orders/{oid}/production/as-done", json={"done": done})


def _prod_lines(oid):
    return [e for e in ((fresh(oid).structured_data or {}).get("shipment") or {}).get("as_log") or [] if e.get("type") == "production"]


def test_api_gates_and_writes_one_line(client, cohort):
    oid = _as_order()
    login(client, make_user("남영업", team="SALES"))
    res = _post(client, oid, True)
    assert res.status_code == 403 and res.get_json()["success"] is False
    lead = factory_user("박반장", lead=True)
    login(client, lead)
    plain = make_order(1).id  # 생산 주문(AS 아님) — 대조군
    res = _post(client, plain, True)
    assert res.status_code == 409 and res.get_json()["data"]["code"] == "NOT_AS"
    assert _post(client, oid, "yes").status_code == 400
    before = fresh(oid).mutation_version or 0
    res = _post(client, oid, True)
    body = res.get_json()
    assert res.status_code == 200 and body["success"] is True and body["data"]["changed"] is True
    assert body["data"]["as_done"]["by"] == "박반장"
    assert len(_prod_lines(oid)) == 1 and _prod_lines(oid)[0]["done"] is True
    again = _post(client, oid, True).get_json()
    assert again["data"]["changed"] is False and len(_prod_lines(oid)) == 1
    assert fresh(oid).mutation_version == before + 1  # 정식 쓰기 길 — 쓴 때만 버전이 오른다
    undo = _post(client, oid, False).get_json()
    assert undo["data"] == {"as_done": None, "changed": True} and len(_prod_lines(oid)) == 2


def _row_html(html: str, oid: int) -> str:
    start = html.find(f'data-foms-home-revisit="{oid}"')
    assert start >= 0, oid
    end = html.find("data-foms-home-revisit=", start + 10)
    return html[start:end if end > 0 else len(html)]


def _page(client, cookies) -> str:
    login(client, factory_user("박반장", lead=True))
    set_cookies(client, cookies)
    return with_old_tags(client.get(f"{HOME}?day={_day()}").get_data(as_text=True))


def _mark_done(oid):
    order = db_session.get(Order, oid)
    set_as_production_done(db_session, order, _Who("한생산", factory_user("한생산").id), True)
    db_session.commit()


@pytest.mark.parametrize("cookies", [TABLET, {**PC, "foms_prod_edit": str(int(time.time()))}], ids=["tablet", "pc-edit"])
def test_writer_screens_show_button_then_done_with_cancel(client, cohort, cookies):
    oid = _as_order()
    html = _page(client, cookies)
    row = _row_html(html, oid)
    assert f'data-foms-as-done="{oid}"' in row and BTN in row and "AS 생산 완료" in row
    assert "foms-production-as-done.js" in html
    _mark_done(oid)
    row = _row_html(_page(client, cookies), oid)
    assert OK in row and "한생산" in row and ">취소</button>" in row and BTN not in row


def test_as_rows_are_list_rows_like_normal_orders(client, cohort):
    """사장님 2026-12-22 "생산>as도 일반 주문 건 처럼 리스트 형태로 해" — 작은 칸이 아니라 만들 것 줄과 같은 칸 넷."""
    oid = _as_order()
    html = _page(client, TABLET)
    assert f'<div class="fph-dr is-asvisit" data-foms-home-revisit="{oid}">' in html
    row = _row_html(html, oid)
    for part in ("fph-dr__sg", "fph-dr__who", "fph-dr__why", "fph-dr__steps", "fph-dr__dw"):
        assert part in row, part


def test_viewer_pc_sees_only_done_mark(client, cohort):
    oid = _as_order()
    html = _page(client, PC)  # [고치기] 꺼짐 = 보기만
    assert f'data-foms-as-done="{oid}"' not in _row_html(html, oid) and "foms-production-as-done.js" not in html
    _mark_done(oid)
    row = _row_html(_page(client, PC), oid)
    assert OK in row and "한생산" in row and "<button" not in row.split(OK, 1)[1].split("</div>", 1)[0]


def test_remake_and_make_rows_have_no_button(client, cohort, monkeypatch):
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    oid = _as_order()
    remake = Order(received_date=get_today_kst().isoformat(), customer_name="가상 재시공", phone="010-0000-0000", address="Seoul",
                   product="식탁", status="ORDER_RECEIVED", is_erp_order=True, erp_stage_code="COMPLETED",
                   structured_data={"remake": {"current_cycle_id": "c1", "cycles": [
                       {"cycle_id": "c1", "status": "MAKING", "reason": "make", "note": "다리", "items": [{"name": "식탁"}]}]}})
    db_session.add(remake)
    db_session.commit()
    db_session.add(OrderScheduleDate(order_id=remake.id, kind="remake_visit", date=_day(), source="beta_schedule"))
    db_session.commit()
    rid = remake.id
    html = _page(client, TABLET)
    assert BTN in _row_html(html, oid)
    assert "data-foms-as-done" not in _row_html(html, rid)  # 재시공 줄엔 단추가 없다(음성 대조군)
    assert html.count("data-foms-as-done=") == 1
    # 사장님 2026-12-22 "재시공도 목록으로" — 작은 칸(fph-wi)이 아니라 AS · 만들 것과 같은 줄, 사유 · 도면 칸은 그대로
    assert f'<div class="fph-dr is-remake" data-foms-home-revisit="{rid}">' in html
    row = _row_html(html, rid)
    for part in ('<span class="fph-dr__sg">재시공</span>', "제작 잘못", "다리", "fph-dr__why", "fph-dr__dw", "도면팀 확인 전"):
        assert part in row, part


def test_pc_row_button_and_drawing_link_sit_above_name_overlay():
    """PC 꼴 줄은 이름 링크 덮개(.fpc-nm::after)가 줄 전체를 덮는다 — 단추 · 도면 링크가 그 위에 없으면 눌러도 작업 시트로 넘어간다."""
    root = Path(__file__).resolve().parents[2] / "static/css/contexts/production"
    assert re.search(r"\.fpc-nm::after \{[^}]*inset: 0", (root / "pc.css").read_text(encoding="utf-8"))  # 덮개가 있다는 전제
    css = (root / "home.css").read_text(encoding="utf-8")
    for selector in (".fpc-r .fph-asdone-cell", ".fpc-r .fph-rvdw > a"):
        rule = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
        assert rule and "position:relative" in rule.group(1) and "z-index:1" in rule.group(1), selector


@pytest.mark.parametrize("presses, wrote", [
    ((True,), True), ((True, True), True), ((True, False), True), ((True, False, True), True), ((False,), False),
])
@pytest.mark.parametrize("doc", ["사전", "빈 문서", "글자로 담긴 문서"])
def test_new_code_adds_the_as_done_line_the_same(app, monkeypatch, doc, presses, wrote):
    """같은 주문을 옛 코드와 새 코드로 차례대로 눌러 답과 남은 줄을 견준다."""
    order = db_session.get(Order, _as_order())
    if doc != "사전":
        order.structured_data = {} if doc == "빈 문서" else json.dumps(order.structured_data)
        db_session.commit()
    user = factory_user("박반장", lead=True)

    def press(module):
        return [module.set_as_production_done(db_session, db_session.get(Order, order.id), user, done) for done in presses]

    monkeypatch.setattr(as_log, "new_as_log_id", lambda: "al_1")  # 기록 번호는 부를 때마다 새로 짓는 값이라 고정한다
    old, new = (answer_and_rows(monkeypatch, lambda m=module: press(m)) for module in (old_as_done, new_as_done))
    assert new == old
    assert new[2] is wrote and new[0][0]["changed"] is wrote
