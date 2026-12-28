"""확정 뒤 품목 취소 — 현장 알람 받는 사람 · 종 알림 사유 글(사장님 2026-12-02 답 217, 글자 그대로 "알람 받는 사람 고치기, 사유를 한글로").

① "취소된 품목의 도면만 작업하던 사람은 '멈추세요' 현장 알람을 못 받고, 다른 도면 작업자가 대신 받습니다" — 알람이 쓰기 **뒤**의 확정
   도면(취소한 품목 도면은 이미 빠짐)으로 작업 중인 사람을 골랐다. 설계서 2026-11-28-production-floor-alarm §4-9 의 3("만들 때 그 자리에서
   도면을 알 수 있으면 그 도면만으로 좁힌다")대로, 취소 때 빠지는 도면(품목에 묶인 장 · 같이 고른 장)을 작업하던 사람에게만 간다.
   빠지는 도면이 없으면(직접 올린 도면처럼 품목과 안 이어진 장) 지금처럼 그 주문 도면을 작업 중인 사람 모두.
   2026-12-10 부터는 그 공장 생산팀 나머지도 반장 글('품목이 취소됐어요 — 주문 화면에서 확인')을 받는다. '멈추세요' 글은 여전히 취소된
   품목 도면을 작업하던 사람만 받고, 다른 공장 생산팀은 아무것도 못 받는다.
② "품목 취소 종 알림의 사유가 'customer_change'처럼 영어 코드로 나갑니다" — 도면 작업실 화면과 같은 한글 표(고객 변심 · 기타)로. 기타의
   메모 글은 지금처럼 안 싣는다. 폰 배너는 원래 알림 글을 안 읽는다(고정 글) — 그대로인지도 본다.

품목 취소는 진짜 API 로 한다. 진짜 알림은 안 나간다(실시간 · 폰은 가로챈다). 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.notifications.push_sender import _build_payload
from models import Notification
from tests.domains.test_production_item_cancel_tag_1202 import TABLET, UIDS, _login, _order, _user
from tests.support.production_factory_seed import factory_user
from tests.support.production_floor_alarm_seed import alarms, capture, kinds, switch_on

STOP = ("멈추세요 — 품목이 취소됐어요", "어느 품목인지 반장에게 확인해 주세요.")
#: 넓혀서(같은 공장 생산팀 나머지) 받는 반장 글 — '멈추세요' 가 아니다.
WIDE = ("품목이 취소됐어요", "어느 품목인지 주문 화면에서 확인해 주세요.")


@pytest.fixture
def floor(client, monkeypatch):
    """화장대(도면 3) 재단 작업 중인 김재단 · 붙박이장(도면 1) 재단 작업 중인 박재단 · 영업 · 2공장 생산팀(이 주문은 1공장뿐)."""
    switch_on(monkeypatch)
    capture(monkeypatch)
    people = {"sales": _user("영업서가짜", team="SALES", role="MANAGER"), "kim": _user("김재단가짜", part="cut"),
              "park": _user("박재단가짜", part="cut"), "far": factory_user("먼공장가짜", factory=2, part="cut")}
    return people


def _take(client, who, oid: int, key: str) -> None:
    _login(client, who, TABLET)
    resp = client.post("/api/production/part-marks", json={"order_id": oid, "drawing_key": key, "part": "cut",
                                                           "action": "take", "seen": "none", "seen_me": "none"})
    assert resp.status_code == 200, resp.get_json()


def _cancel(client, sales, oid: int, body: dict) -> None:
    _login(client, sales)
    resp = client.post(f"/api/orders/{oid}/items/{UIDS[2]}/cancel", json=body)
    assert resp.status_code == 200, resp.get_json()


def _stops(uid: int) -> list[tuple[str, str]]:
    return [(n.title, n.message.split("\n")[-1]) for n in alarms(uid)]


def _unlink(oid: int) -> None:
    """도면을 품목과 안 이은 주문으로(직접 올린 도면처럼) — 품목 취소가 도면을 저절로 빼지 않는다."""
    from foms.services.orders.drawing_confirm_partial import _file_key  # noqa: PLC0415
    from models import Order  # noqa: PLC0415
    from sqlalchemy.orm.attributes import flag_modified  # noqa: PLC0415
    import copy  # noqa: PLC0415

    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_current_files"] = [{k: v for k, v in f.items() if k != "item_uids"} for f in sd["drawing_current_files"]
                                   if _file_key(f)]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


# --------------------------------------------------------------------------- #
# ① 현장 알람 받는 사람
# --------------------------------------------------------------------------- #
def test_취소된_품목_도면_작업자만_멈춤_알람(client, floor) -> None:
    oid, keys = _order("알람가짜")
    _take(client, floor["kim"], oid, keys[2])   # 화장대 도면
    _take(client, floor["park"], oid, keys[0])  # 붙박이장 도면
    _cancel(client, floor["sales"], oid, {"reason": "customer_change"})
    assert _stops(floor["kim"].id) == [STOP]  # 옛: [] — 쓰기 뒤 도면(화장대 장이 빠짐)으로 골라 못 받았다
    # 옛: 작업자 글('멈추세요') — 계속 만들어야 할 사람이 멈추라는 알람을 받았다. 지금은 같은 공장 생산팀 반장 글만(2026-12-10).
    assert _stops(floor["park"].id) == [WIDE] and _stops(floor["park"].id) != [STOP]
    assert kinds(floor["far"].id) == []  # 다른 공장 생산팀은 못 받는다(음성)


def test_같이_고른_직접_올린_도면_작업자도(client, floor) -> None:
    """취소 창에서 품목과 안 이어진 도면을 같이 빼면(exclude_drawing_keys) 그 장을 작업하던 사람이 받는다."""
    oid, keys = _order("같이뺌가짜")
    _unlink(oid)
    _take(client, floor["kim"], oid, keys[2])
    _take(client, floor["park"], oid, keys[0])
    _cancel(client, floor["sales"], oid, {"reason": "customer_change", "exclude_drawing_keys": [keys[2]]})
    assert _stops(floor["kim"].id) == [STOP] and _stops(floor["park"].id) == [WIDE]
    assert kinds(floor["far"].id) == []  # 다른 공장 생산팀(음성)


def test_대조군_빠지는_도면이_없으면_지금처럼_주문_전체(client, floor) -> None:
    """품목과 안 이어진 도면뿐이라 빠지는 장이 없으면 지금처럼 그 주문 도면을 작업 중인 사람 모두(설계서 §4-9 의 3)."""
    oid, keys = _order("안이음가짜")
    _unlink(oid)
    _take(client, floor["kim"], oid, keys[2])
    _take(client, floor["park"], oid, keys[0])
    _cancel(client, floor["sales"], oid, {"reason": "customer_change"})
    assert _stops(floor["kim"].id) == [STOP] and _stops(floor["park"].id) == [STOP]


# --------------------------------------------------------------------------- #
# ② 종 알림 사유 글
# --------------------------------------------------------------------------- #
def _bell(oid: int) -> list[Notification]:
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=oid, notification_type="PRODUCTION_ORDER_CHANGED").all()


@pytest.mark.parametrize("body, said", [
    ({"reason": "customer_change"}, "화장대 취소 · 고객 변심"),
    ({"reason": "other", "note": "자재 단종으로 못 만듦"}, "화장대 취소 · 기타"),  # 메모 글은 지금처럼 안 싣는다
])
def test_종_알림_사유는_한글(client, floor, body, said) -> None:
    oid, _keys = _order("종알림가짜")
    _cancel(client, floor["sales"], oid, body)
    rows = _bell(oid)
    assert rows and {n.message for n in rows} == {f"주문 #{oid} — 품목 취소 ({said})"}  # 옛: '… · customer_change' · '… · other'
    assert {n.title for n in rows} == {"[생산] 품목 취소 — 종알림가짜"}
    for n in rows:  # 폰 배너는 알림 글을 안 읽는다(번호 · 고객 이름 · 고정 글) — 사유 낱말이 아예 없다
        payload = _build_payload(n, "종알림가짜")
        shown = payload["title"] + payload["body"]
        assert "customer_change" not in shown and "other" not in shown and "고객 변심" not in shown and "자재" not in shown
