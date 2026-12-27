"""기사님 폰 [완결] / [미결] — POST /api/orders/<id>/as/installer-verdict, PC 판정의 미결 표시 연동,
AS 담당 문 열기, GET /api/as/installer-board (ASINST-01 설계서 §1 · §2 · §3 · §4 · §5).

고정하는 것:
- 완결: 기사님 완료 줄 + 1회차 완결 판정 + 건 끝냄 + 미결 표시 꺼짐. 미결: 완료 줄 + 미결 판정 + 2회차가 열리고 미결 표시 켜짐.
- 미결 뒤 새 회차는 '날짜 미정'이고, 사무실이 방문일을 다시 잡아야 단추가 나온다(§4).
- 이미 정한 회차 409(누가 정했는지 맞는 글), 남의 건 · 방문 전 403, AS 담당이 아닌 시공팀 403 — 아무것도 안 바뀜.
- 같은 요청 번호로 다시 보내면 처음 응답 그대로, 다른 내용이면 409.
- PC 판정 API 도 미결 표시를 같이 바꾸되, 끝난 AS 에는 미결 표시를 다시 켜지 않는다.
- 기사님 미결 기록은 'AS 완료'가 아니라 'AS 방문'으로 보인다.
- 목록 범위는 고른 주 + 날짜 미정 + 오늘 전에 못 끝낸 것, '지남'은 오늘 기준.
- AS 담당은 /erp/as 에 들어가고, 아닌 시공팀은 시공 화면으로 돌려보낸다.
이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import copy
import datetime
import itertools

from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.erp_display import get_today_kst
from models import User
from tests.domains.test_as_cancel import _login, _order, _register, _reload
from tests.support.as_visits_paths import decorate_entry

URL = "/api/orders/{}/as/installer-verdict"
_seq = itertools.count(1)


def _today() -> str:
    return get_today_kst().strftime("%Y-%m-%d")


def _login_installer(client, *, name: str = "가짜기사", as_installer: bool | None = True) -> User:
    n = next(_seq)
    user = User(username=f"as-inst-{n}", password=generate_password_hash("pw"), role="STAFF", team="CONSTRUCTION",
                name=name, is_active=True, as_installer=as_installer)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _open_as(client, *, visit: str | None = None) -> int:
    """사무실이 접수하고 방문일을 잡은 열린 AS(기사 '가짜기사')."""
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "가짜 문짝 처짐")
    resp = client.post(f"/api/orders/{oid}/as/schedule", json={"visit_date": visit or _today(), "visit_time": "10:00"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    order = _reload(oid)  # 접수가 기사 칸을 비우므로 AS 기사를 직접 넣는다(출고 화면에서 정하는 자리)
    sd = copy.deepcopy(order.structured_data)
    sd.setdefault("shipment", {})["construction_workers"] = ["가짜기사"]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return oid


def _sd(oid: int) -> dict:
    return _reload(oid).structured_data


def _log(oid: int, kind: str) -> list[dict]:
    return [e for e in (_sd(oid).get("shipment") or {}).get("as_log") or [] if e.get("type") == kind]


def _verdict(client, oid: int, verdict: str, **extra):
    return client.post(URL.format(oid), json={"verdict": verdict, **extra})


def test_resolved_closes_the_case_and_clears_pending(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    resp = _verdict(client, oid, "resolved", text="경첩 갈아 끼움")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    data = resp.get_json()["data"]
    assert data["verdict"] == "resolved" and data["round"] == 1 and data["as_pending"] is False and data["completed"]
    completions = _log(oid, "completion")
    verdicts = _log(oid, "verdict")
    assert [e["id"] for e in completions] == [data["log_id"]]
    assert [e["verdict"] for e in verdicts] == ["resolved"] and verdicts[0]["round"] == 1
    order = _reload(oid)
    assert order.as_completed_date == _today()
    assert order.structured_data["shipment"]["as_pending"] is False


def test_unresolved_opens_next_round_and_sets_pending(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    resp = _verdict(client, oid, "unresolved")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    data = resp.get_json()["data"]
    assert data["round"] == 1 and data["current_round"] == 2 and data["as_pending"] is True
    assert not data["completed"]
    assert [e["text"] for e in _log(oid, "completion")] == ["AS 미결"]
    order = _reload(oid)
    assert not order.as_completed_date  # 미결은 건을 끝내지 않는다
    assert order.structured_data["shipment"]["as_pending"] is True
    # 2회차는 '날짜 미정' — 방문일이 다시 잡히기 전에는 폰에 단추가 없고 판정도 막힌다(§4)
    board = client.get(f"/api/as/installer-board?week={_today()}&state=open").get_json()["data"]
    row = next(r for r in board["rows"] if r["order_id"] == oid)
    assert row["round"] == 2 and row["visit_date"] is None and not row["can_verdict"] and not row["overdue"]
    early = _verdict(client, oid, "resolved", round=2)
    assert early.status_code == 403
    assert early.get_json()["error"] == "방문 날에 완결 · 미결 단추가 나옵니다."
    # 사무실이 2회차 방문일을 다시 잡으면 정할 수 있다
    _login(client)
    resp = client.post(f"/api/orders/{oid}/as/schedule", json={"visit_date": _today(), "visit_time": "14:00"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    _login_installer(client)
    again = _verdict(client, oid, "resolved", round=2)
    assert again.status_code == 200, again.get_data(as_text=True)
    assert again.get_json()["data"]["round"] == 2


def test_unresolved_visit_is_not_labelled_as_done(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    assert _verdict(client, oid, "unresolved").status_code == 200
    assert decorate_entry(_log(oid, "completion")[0])["type_label"] == "AS 방문"


def test_already_decided_round_is_409(client) -> None:
    oid = _open_as(client)
    _login(client)  # 사무실이 먼저 정한다
    resp = client.post(f"/api/orders/{oid}/as/verdict", json={"verdict": "resolved"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    before = copy.deepcopy(_sd(oid))
    _login_installer(client)
    resp = _verdict(client, oid, "unresolved")
    assert resp.status_code == 409
    assert resp.get_json()["error"] == "사무실에서 이미 정했습니다."
    assert _sd(oid) == before


def test_already_decided_message_names_who_decided(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    assert _verdict(client, oid, "resolved").status_code == 200
    resp = _verdict(client, oid, "unresolved")  # 본인이 이미 정한 회차
    assert resp.status_code == 409
    assert resp.get_json()["error"] == "이미 완결로 정했습니다."
    _login_installer(client, name="다른기사")  # 다른 AS 담당 기사님
    resp = _verdict(client, oid, "unresolved")
    assert resp.status_code == 409
    assert resp.get_json()["error"] == "가짜기사 기사님이 이미 정했습니다."


def test_same_request_again_returns_first_answer(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    first = _verdict(client, oid, "resolved", idempotency_key="as-inst-key-1")
    assert first.status_code == 200, first.get_data(as_text=True)
    again = _verdict(client, oid, "resolved", idempotency_key="as-inst-key-1")
    assert again.status_code == 200, again.get_data(as_text=True)
    one, two = first.get_json()["data"], again.get_json()["data"]
    assert two["replayed"] is True and one["replayed"] is False
    assert {k: v for k, v in two.items() if k != "replayed"} == {k: v for k, v in one.items() if k != "replayed"}
    assert len(_log(oid, "completion")) == 1 and len(_log(oid, "verdict")) == 1
    other = _verdict(client, oid, "unresolved", idempotency_key="as-inst-key-1")
    assert other.status_code == 409
    assert "같은 요청 번호" in other.get_json()["error"]


def test_same_unresolved_request_again_does_not_open_round_three(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    first = _verdict(client, oid, "unresolved", idempotency_key="as-inst-key-2")
    again = _verdict(client, oid, "unresolved", idempotency_key="as-inst-key-2")
    assert first.status_code == 200 and again.status_code == 200, again.get_data(as_text=True)
    assert again.get_json()["data"]["current_round"] == 2 and again.get_json()["data"]["replayed"] is True
    assert len(_log(oid, "verdict")) == 1


def test_round_mismatch_is_409(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    resp = _verdict(client, oid, "resolved", round=3)
    assert resp.status_code == 409
    assert "회차" in resp.get_json()["error"]


def test_someone_elses_case_or_future_visit_is_403(client) -> None:
    oid = _open_as(client)
    _login_installer(client, name="다른기사")
    before = copy.deepcopy(_sd(oid))
    resp = _verdict(client, oid, "resolved")
    assert resp.status_code == 403
    assert resp.get_json()["error"] == "가짜기사 기사님 건입니다."
    assert _sd(oid) == before

    tomorrow = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    oid2 = _open_as(client, visit=tomorrow)
    _login_installer(client)
    resp = _verdict(client, oid2, "resolved")
    assert resp.status_code == 403
    assert resp.get_json()["error"] == "방문 날에 완결 · 미결 단추가 나옵니다."


def test_plain_construction_member_is_403(client) -> None:
    """AS 담당도 아니고 본인 AS 도 아닌 시공팀은 403."""
    oid = _open_as(client)
    _login_installer(client, name="다른기사", as_installer=None)
    resp = _verdict(client, oid, "resolved")
    assert resp.status_code == 403
    assert not _log(oid, "verdict")


def test_plain_installer_can_decide_own_as(client) -> None:
    """일반 기사님도 본인에게 걸린 AS 는 완결 · 미결을 남긴다(사장님 12-17)."""
    oid = _open_as(client)
    _login_installer(client, as_installer=None)
    assert _verdict(client, oid, "resolved").status_code == 200
    assert _log(oid, "verdict")


def test_bad_verdict_is_400(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    assert _verdict(client, oid, "maybe").status_code == 400


def test_office_verdict_also_syncs_pending(client) -> None:
    oid = _open_as(client)
    _login(client)
    resp = client.post(f"/api/orders/{oid}/as/verdict", json={"verdict": "unresolved"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert _sd(oid)["shipment"]["as_pending"] is True
    resp = client.post(f"/api/orders/{oid}/as/verdict", json={"verdict": "resolved"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert _sd(oid)["shipment"]["as_pending"] is False


def test_office_unresolved_on_finished_case_keeps_pending_off(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    assert _verdict(client, oid, "resolved").status_code == 200  # 건이 끝났다
    _login(client)
    resp = client.post(f"/api/orders/{oid}/as/verdict", json={"verdict": "unresolved"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert _sd(oid)["shipment"]["as_pending"] is False


def test_as_installer_can_open_as_tab_but_plain_member_cannot(client) -> None:
    _login_installer(client)
    resp = client.get("/erp/as")
    assert resp.status_code == 200, resp.status_code
    _login_installer(client, as_installer=None)
    resp = client.get("/erp/as")
    assert resp.status_code == 302


def test_installer_board_lists_week(client) -> None:
    oid = _open_as(client)
    _login_installer(client)
    resp = client.get(f"/api/as/installer-board?view=region&week={_today()}&state=open")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    body = resp.get_json()
    assert body["success"] and body["error"] is None
    row = next(r for r in body["data"]["rows"] if r["order_id"] == oid)
    assert row["is_mine"] and row["can_verdict"] and row["round"] == 1 and row["visit_date"] == _today()
    assert body["data"]["view"] == "region" and body["data"]["regions"]

    _login_installer(client, name="다른기사", as_installer=None)  # 본인 AS 도 없는 시공팀
    assert client.get("/api/as/installer-board").status_code == 403


def test_installer_board_range_and_overdue_use_today(client) -> None:
    today = get_today_kst()
    past = _open_as(client, visit=(today - datetime.timedelta(days=10)).isoformat())
    far = _open_as(client, visit=(today + datetime.timedelta(days=30)).isoformat())
    _login_installer(client)
    rows = client.get(f"/api/as/installer-board?week={_today()}&state=open").get_json()["data"]["rows"]
    ids = {r["order_id"]: r for r in rows}
    assert past in ids and ids[past]["overdue"]  # 오늘 전에 못 끝낸 것은 어느 주를 골라도 '지남'으로 나온다
    assert far not in ids  # 먼 뒤 주의 건은 그 주를 골라야 나온다
    next_week = (today + datetime.timedelta(days=30)).isoformat()
    rows = client.get(f"/api/as/installer-board?week={next_week}&state=open").get_json()["data"]["rows"]
    ids = {r["order_id"]: r for r in rows}
    assert far in ids and not ids[far]["overdue"] and past in ids


def test_installer_board_lists_only_my_cases(client) -> None:
    """기사님 폰 AS 탭은 본인이 맡은 AS 만(사장님 12-17 — 다른 기사 건은 안 뜬다)."""
    mine = _open_as(client)
    other = _open_as(client)
    order = _reload(other)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["construction_workers"] = ["다른기사"]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _login_installer(client)
    ids = {r["order_id"] for r in client.get(f"/api/as/installer-board?week={_today()}&state=open").get_json()["data"]["rows"]}
    assert mine in ids and other not in ids
