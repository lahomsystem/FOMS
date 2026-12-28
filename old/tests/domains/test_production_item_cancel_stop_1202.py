"""품목을 취소하면 그 도면의 열린 작업 기록을 닫는다(사장님 2026-12-02 답 230 ①, 글자 그대로 "취소할 때 '작업 중' 표시 닫기" —
질문 창 설명 "품목을 취소하면 그 도면의 열린 작업 기록을 닫습니다(\"작업 멈춤\"으로 남음).").

확정 뒤 품목 하나를 취소하면 그 품목에 묶인 도면이 확정 도면에서 빠져(``drawing_excluded_files``) 판 · '내 공정' · '작업 중' 탭에서
카드가 사라진다. 그런데 그 도면에 누가 걸어 둔 '작업 중' 표시 줄은 열린 채 남았다 — 판 · 탭 숫자 · 사람 묶음은 지금 확정 도면만 돌아
보이지 않았지만, 표시 줄을 사람으로 세는 곳(관리자가 공장을 바꿀 때 "작업 중인 장이 n장")에는 유령으로 셌고, 바뀐 기록에는 시작만
있고 끝이 없었다.

고침: 취소 길(``erp_orders_item_cancel``) 같은 tx 에서 **이번 취소로 확정 도면에서 빠지는 장**의 열린 몫만 닫는다. 닫는 법 · 글은 도면이
바뀌어 옛 줄을 닫을 때와 같다(``mark_crew.finish(stopped=True)`` · 사건 ``via: 'restart'`` — 바뀐 기록 "김재단 작업 멈춤", 사장님 답 196).
다른 장 · 이미 끝낸 몫은 그대로. 현장 알람(답 217 ① — 그 도면 작업자에게만)은 닫은 뒤에도 그 사람에게 간다.

품목 취소는 진짜 API 로 한다. 진짜 알림은 안 나간다(실시간 · 폰은 가로챈다). 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from models import Order
from tests.domains.test_production_item_cancel_alarm_1202 import STOP, WIDE, _stops, _unlink
from tests.domains.test_production_item_cancel_tag_1202 import (  # noqa: F401  _cohort = 준비물(새 흐름 셸)
    HOME, TABLET, UIDS, _cohort, _login, _order, _user,
)
from tests.support.company_admin_paths import _held_marks_note
from tests.support.production_factory_seed import factory_user
from tests.support.production_floor_alarm_seed import capture, kinds, switch_on
from tests.support.production_part_claim_seed import HISTORY, ONE, events, row

STOP_WORD = "작업 멈춤"


@pytest.fixture
def crew(monkeypatch):
    """화장대(도면 3) · 붙박이장(도면 1)을 자르는 사람들 · 영업 · 반장. 현장 알람은 켜고 실제로는 안 보낸다."""
    switch_on(monkeypatch)
    capture(monkeypatch)
    return {"sales": _user("영업서가짜", team="SALES", role="MANAGER"), "lead": _user("박반장가짜", lead=True),
            "kim": _user("김재단가짜", part="cut"), "lee": _user("이재단가짜", part="cut"), "park": _user("박재단가짜", part="cut")}


def _press(client, who, oid: int, key: str, action: str, seen: str, seen_me: str = "none", **extra) -> None:
    _login(client, who, TABLET)
    body = {"order_id": oid, "drawing_key": key, "part": "cut", "action": action, "seen": seen, "seen_me": seen_me, **extra}
    resp = client.post(ONE, json=body)
    assert resp.status_code == 200, resp.get_json()


def _cancel(client, sales, oid: int, *, status: int = 200, **headers) -> None:
    _login(client, sales)
    resp = client.post(f"/api/orders/{oid}/items/{UIDS[2]}/cancel", json={"reason": "customer_change"}, headers=headers)
    assert resp.status_code == status, resp.get_json()


def _crew(r) -> list[tuple]:
    """표시 줄 사람 목록 — (이름, 완료한 이름, 멈춤 표지)."""
    return [(m.get("name"), m.get("done_name"), m.get("stopped")) for m in r.holders or []]


def _history(client, who, oid: int, key: str) -> list[tuple]:
    _login(client, who)
    resp = client.get(f"{HISTORY}?order_id={oid}&part=cut")
    assert resp.status_code == 200, resp.get_json()
    return [(i["kind"], i["by_name"], i["word"]) for i in resp.get_json()["data"]["items"] if i["drawing_key"] == key]


def _stopped_events(oid: int) -> list[dict]:
    return [e.payload for e in events(oid, "PRODUCTION_PART_MARKED") if (e.payload or {}).get("via") == "restart"]


def _counts(client, who) -> dict:
    _login(client, who, TABLET)
    return client.get(HOME + "?view=counts").get_json()["data"]["counts"]


# --------------------------------------------------------------------------- #
# 닫는다
# --------------------------------------------------------------------------- #
def test_취소로_빠지는_도면의_열린_작업_기록을_작업_멈춤으로_닫는다(client, crew) -> None:
    kim, park, far = crew["kim"], crew["park"], factory_user("먼공장가짜", factory=2, part="cut")
    oid, keys = _order("멈춤가짜")
    _press(client, kim, oid, keys[2], "take", "none")   # 화장대 도면
    _press(client, park, oid, keys[0], "take", "none")  # 붙박이장 도면
    assert _held_marks_note(db_session, kim, 1) is not None  # 취소 전: 김재단은 화장대 도면을 작업 중(진짜)
    _cancel(client, crew["sales"], oid)

    closed = row(oid, keys[2], "cut")
    assert closed.state == "DONE"  # 옛: NEED — 카드는 사라졌는데 '작업 중' 표시 줄이 열린 채 남았다
    assert _crew(closed) == [("김재단가짜", "김재단가짜", True)]  # 끝낸 것이 아니라 멈춘 것(답 196 과 같은 표지)
    assert row(oid, keys[0], "cut").state == "NEED" and _crew(row(oid, keys[0], "cut")) == [("박재단가짜", None, None)]  # 다른 장은 그대로
    assert _held_marks_note(db_session, kim, 1) is None  # 옛: "김재단가짜가 1공장에서 작업 중인 장이 1장 있어요. …"(유령)
    assert _history(client, crew["lead"], oid, keys[2]) == [("take", "김재단가짜", None), ("done", "김재단가짜", STOP_WORD)]
    payload = _stopped_events(oid)
    assert [(p["key"], p["action"], p["from"], p["to"]) for p in payload] == [(keys[2], "done", "NEED", "DONE")]
    # 현장 알람(답 217 ①)의 '멈추세요' 는 닫은 뒤에도 그 도면 작업자에게만 — 다른 도면 작업자는 같은 공장 생산팀 반장 글만(2026-12-10)
    assert _stops(kim.id) == [STOP] and _stops(park.id) == [WIDE]
    assert kinds(far.id) == []  # 다른 공장 생산팀(음성)


def test_재현_판_숫자와_사람_묶음은_원래_지금_도면만_본다(client, crew) -> None:
    """재현 확인 — '작업 중' 탭 숫자 · 사람 묶음은 고치기 전에도 취소된 도면을 세지 않았다(지금 확정 도면만 돈다). 고친 뒤에도 같다."""
    kim, park, lead = crew["kim"], crew["park"], crew["lead"]
    oid, keys = _order("재현가짜")
    _press(client, kim, oid, keys[2], "take", "none")
    _press(client, park, oid, keys[0], "take", "none")
    assert _counts(client, lead)["crew"] == 2 and _counts(client, kim)["mine"] == 1
    _cancel(client, crew["sales"], oid)
    assert _counts(client, lead)["crew"] == 1 and _counts(client, kim)["mine"] == 0
    _login(client, lead, TABLET)
    html = client.get(HOME + "?tab=crew").get_data(as_text=True)
    assert "박재단가짜 <small>· 재단 1장</small>" in html and "김재단가짜 <small>" not in html


def test_같이_작업하면_아직인_몫만_닫고_끝낸_몫은_그대로(client, crew) -> None:
    kim, lee = crew["kim"], crew["lee"]
    oid, keys = _order("같이가짜")
    _press(client, kim, oid, keys[2], "take", "none")
    _press(client, lee, oid, keys[2], "join", "need")
    _press(client, lee, oid, keys[2], "done", "need", "held")  # 이재단은 자기 몫을 끝냄(1/2 완료)
    assert row(oid, keys[2], "cut").state == "NEED"
    _cancel(client, crew["sales"], oid)
    closed = row(oid, keys[2], "cut")
    assert closed.state == "DONE"
    assert _crew(closed) == [("김재단가짜", "김재단가짜", True), ("이재단가짜", "이재단가짜", None)]  # 끝낸 몫에는 멈춤 표지를 안 붙인다
    assert _history(client, crew["lead"], oid, keys[2])[-1] == ("done", "김재단가짜", STOP_WORD)  # 이름 = 이번에 닫힌 몫 사람만
    assert _stops(kim.id) == [STOP]
    # 자기 몫을 끝낸 사람은 작업 중이 아니지만 그 도면을 작업한 사람이라 완료한 사람 몫 글로 받는다(2026-12-09 사장님 결정)
    assert _stops(lee.id) == [("품목이 취소됐어요", "어느 품목인지 반장에게 확인해 주세요.")]


# --------------------------------------------------------------------------- #
# 대조군 — 건드리지 않는다
# --------------------------------------------------------------------------- #
def test_대조군_이미_끝낸_기록은_그대로(client, crew) -> None:
    kim = crew["kim"]
    oid, keys = _order("끝냄가짜")
    _press(client, kim, oid, keys[2], "take", "none")
    _press(client, kim, oid, keys[2], "done", "need", "held")
    before = _crew(row(oid, keys[2], "cut"))
    _cancel(client, crew["sales"], oid)
    assert row(oid, keys[2], "cut").state == "DONE" and _crew(row(oid, keys[2], "cut")) == before  # 멈춤 표지 없음
    assert _stopped_events(oid) == []


def test_대조군_빠지는_도면이_없으면_아무것도_안_닫는다(client, crew) -> None:
    """품목과 안 이어진 도면뿐이면 확정 도면에서 빠지는 장이 없다 — 도면이 그대로 판에 있으니 작업 중 그대로(알람은 지금처럼 주문 전체)."""
    kim = crew["kim"]
    oid, keys = _order("안빠짐가짜")
    _unlink(oid)
    _press(client, kim, oid, keys[2], "take", "none")
    _cancel(client, crew["sales"], oid)
    assert row(oid, keys[2], "cut").state == "NEED" and _crew(row(oid, keys[2], "cut")) == [("김재단가짜", None, None)]
    assert _stopped_events(oid) == []


def test_대조군_취소가_실패하면_닫지_않는다(client, crew) -> None:
    """같은 tx — 버전이 어긋나 취소가 막히면(409) 작업 기록도 그대로."""
    kim = crew["kim"]
    oid, keys = _order("실패가짜")
    _press(client, kim, oid, keys[2], "take", "none")
    db_session.expire_all()
    stale = int(db_session.get(Order, oid).mutation_version or 0) + 7
    _cancel(client, crew["sales"], oid, status=409, **{"If-Match": str(stale)})
    assert row(oid, keys[2], "cut").state == "NEED" and _stopped_events(oid) == []
