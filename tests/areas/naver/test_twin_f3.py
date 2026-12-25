"""반품 접수 · 승인 · 거부와 취소 승인이 옛 코드와 같은지 견준다. 보낸 차례 · 연결 줄에 적은 것 · 오류를 모두 본다."""

from __future__ import annotations

import functools
from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest

from db import db_session
from models import ExternalOrderLink
from tests.support.naver_twin import CLIENT, DB, pair, same_answer

OLD = "fulfillment:"
STAMP = "2026-09-15T03:00:00"
HOME = {"tel1": "01011112222", "baseAddress": "서울시 강남구 테헤란로 152"}
SENT = {"dispatched_at": "2026-09-11T01:00:00"}
ASKED = {"requested_at": "2026-09-12T01:00:00"}
RETURN_FAILED = {"last_error": "옛 거절", "last_error_at": "2026-09-14T01:00:00", "last_error_action": "return"}
CANCEL_FAILED = {**RETURN_FAILED, "last_error_action": "cancel"}
CONFIRM_FAILED = {**RETURN_FAILED, "last_error_action": "confirm"}
LONG = "가" * 600


def _row(state: Any = None, *, claim: str = "", kind: str = "", hold: str = "", extra: bool = False,
         bought: bool = False, sent: str = "", back: Any = None, cancel: Any = None) -> dict[str, Any]:
    return {"state": state, "claim": claim, "kind": kind or claim.split("_")[0], "hold": hold, "extra": extra,
            "bought": bought, "sent": sent, "back": back, "cancel": cancel}


def _detail(pid: str, claim: str, kind: str = "RETURN", hold: str = "") -> dict[str, Any]:
    """네이버가 주는 상품주문 한 건."""
    block = {name: value for name, value in (("claimStatus", claim), ("holdbackStatus", hold)) if value}
    return {"order": {"orderId": pid.rpartition("-")[0]}, kind.lower() or "return": block,
            "productOrder": {"productOrderId": pid, "claimStatus": claim, "claimType": kind}}


def _plant(house: str, rows: list[dict[str, Any]]) -> list[ExternalOrderLink]:
    """한 집을 심는다. 상품주문번호는 ``집 이름-차례`` 다."""
    made = []
    for at, row in enumerate(rows):
        raw = _detail(f"{house}-{at}", row["claim"], row["kind"], row["hold"])
        raw["productOrder"].update(shippingAddress=HOME, productClass="추가구성상품" if row["extra"] else "본품",
                                   productOrderStatus="PURCHASE_DECIDED" if row["bought"] else "DELIVERED")
        if row["sent"]:
            raw["delivery"] = {"sendDate": row["sent"]}
        parts = {"fulfillment": row["state"], "return": row["back"], "cancel": row["cancel"], "dock": {"a": 1}}
        made.append(ExternalOrderLink(
            channel="NAVER", external_id=f"{house}-{at}", external_order_no=house, sync_status="LINKED",
            raw_snapshot=raw, triage_state={name: part for name, part in parts.items() if part}))
    db_session.add_all(made)
    db_session.commit()
    return made


def _refuse(pid: str, why: str = "네이버 거절") -> dict[str, Any]:
    return {"data": {"successProductOrderIds": [], "failProductOrderInfos": [{"productOrderId": pid, "message": why}]}}


def _naver(says: dict[str, Any] | None = None, *, now: dict[str, Any] | None = None, status: str = "RETURN_REQUEST",
           query: Any = None) -> Callable[[str, str, dict], Any]:
    """가짜 네이버. ``says`` 는 ``번호`` 나 ``번호 할 일`` 마다의 답이고 없으면 받는다. ``now`` 는 다시 물었을 때의 상태다."""

    def answer(_method: str, path: str, sent: dict) -> Any:
        if path.endswith("/oauth2/token"):
            return None
        if path.endswith("/query"):
            if query is not None:
                found = query
            else:
                known = {pid: (now or {}).get(pid, status) for pid in sent["json"]["productOrderIds"]}
                found = {"data": [said if isinstance(said, dict) else _detail(pid, said, said.split("_")[0])
                                  for pid, said in known.items() if said is not None]}
        else:
            pid, step = path.partition("/product-orders/")[2].split("/", 1)
            accepted = {"data": {"successProductOrderIds": [pid], "failProductOrderInfos": []}}
            found = (says or {}).get(f"{pid} {step.rpartition('/')[2]}", (says or {}).get(pid, accepted))
        if isinstance(found, Exception):
            raise found
        return found
    return answer


def _many(name: str) -> tuple[Callable, Callable]:
    """여러 번 부르고 답이나 오류를 모으는 (옛것, 새것). 부른 뒤 DB 에 아직 안 내려간 줄이 있는지도 적는다."""

    def make(function: Callable) -> Callable:
        def run(session: Any, client: Any, calls: list[dict[str, Any]]) -> list[Any]:
            seen = []
            for options in calls:
                try:
                    answer = function(session, client, **options)
                except Exception as error:  # noqa: BLE001 — 어떤 오류든 종류와 글을 양쪽이 견준다
                    answer = (type(error).__name__, str(error), type(error.__cause__).__name__)
                seen.append((answer, len(session.dirty)))
            return seen
        return run

    old, new = pair(OLD + name)
    return make(old), make(new)


class _Pressed:
    """집마다 한 번씩 누른 결과. ``answers`` · ``rows`` 는 집 이름으로, ``sent`` 는 보낸 차례로 담는다."""

    def __init__(self, twin: Any, name: str, houses: dict[str, list[dict[str, Any]]], wire: Any = None,
                 each: dict[str, dict[str, Any]] | None = None, *, settled: bool = True, **options: Any) -> None:
        self.rows = {house: _plant(house, made) for house, made in houses.items()}
        calls = [{"link_id": made[0].id, "actor_user_id": 7, **options, **(each or {}).get(house, {})}
                 for house, made in self.rows.items()]
        seen = twin.same(_many(name), DB, CLIENT, calls, wire=wire or _naver())
        self.answers = dict(zip(houses, [answer for answer, _dirty in seen.result], strict=True))
        assert not settled or all(dirty == 0 for _answer, dirty in seen.result)
        paths = [sent.get("path") or sent.get("url") or "" for sent in seen.wire]
        self.wire = seen.wire
        self.sent = [" ".join(path.partition("/product-orders/")[2].split("/claim/")) for path in paths
                     if "/claim/" in path]
        self.asked_again = sum(path.endswith("/query") for path in paths)

    def said(self, house: str, part: str = "fulfillment", key: str = "last_error") -> list[Any]:
        return [((row.triage_state or {}).get(part) or {}).get(key) for row in self.rows[house]]

    def sent_of(self, house: str) -> list[str]:
        return [line.removeprefix(f"{house}-") for line in self.sent if line.startswith(f"{house}-")]


def _return(twin: Any, houses: dict, wire: Any = None, **options: Any) -> _Pressed:
    return _Pressed(twin, "request_return", houses, wire, **{"reason": "INTENT_CHANGED", **options})


# ---- 반품 접수: 보낼 줄 고르기 ----


def test_집_전체의_반품을_추가구성부터_접수한다(twin) -> None:
    pressed = _return(twin, {
        "하나": [_row(SENT)],
        "판매자센터에서 보냄": [_row(sent="2026-09-13T15:30:00.0Z")],
        "추가구성이 뒤": [_row(SENT), _row(SENT, extra=True), _row(SENT), _row(SENT, extra=True)],
        "일부만 보냄": [_row(), _row(SENT)],
        "일부는 접수함": [_row(SENT, back=ASKED), _row(SENT)],
        "모두 접수함": [_row(SENT, back=ASKED), _row(SENT, back=ASKED)],
        "접수한 뒤 교환 중": [_row(SENT, claim="EXCHANGE_REQUEST", back=ASKED)],
        "일부는 구매확정": [_row(SENT, bought=True), _row(SENT)],
        "접수한 것과 구매확정": [_row(SENT, back=ASKED), _row(SENT)],
        "앞서 실패": [_row({**SENT, **RETURN_FAILED}, back={"failed_at": "x", "failed_reason": "옛 거절"})],
        "끝난 교환": [_row(SENT, claim="EXCHANGE_DONE")],
        "거절된 반품": [_row(SENT, claim="RETURN_REJECT")],
    }, detail="보기 까닭")

    assert pressed.sent_of("추가구성이 뒤") == ["1 return/request", "3 return/request", "0 return/request", "2 return/request"]
    assert pressed.sent_of("일부만 보냄") == pressed.sent_of("일부는 접수함") == ["1 return/request"]
    assert pressed.answers["모두 접수함"] == {
        "returned": [], "skipped": ["모두 접수함-0", "모두 접수함-1"], "scope": "household", "auto_added": []}
    assert all(isinstance(answer, dict) and answer.get("approved", []) == [] for answer in pressed.answers.values())
    assert pressed.asked_again == 0, "접수만 할 때는 승인하지 않는다"
    assert pressed.said("앞서 실패", "return", "failed_at") == [""] and pressed.said("하나", "return", "requested_by") == [7]


def test_고른_줄만_접수한다(twin) -> None:
    houses = {name: [_row(SENT), _row(SENT, extra=True), _row(SENT)] for name in (
        "추가구성만", "본품만", "집 밖 번호", "빈 목록", "빈 글자", "겹친 번호")}
    houses |= {"접수한 줄": [_row(SENT, back=ASKED), _row(SENT)],
               "막힌 줄": [_row(SENT, claim="RETURN_REQUEST"), _row(SENT)],
               "막힌 줄은 안 고름": [_row(SENT, claim="RETURN_REQUEST"), _row(SENT)],
               "보내지 않은 줄": [_row(), _row(SENT)],
               "교환 중": [_row(SENT, claim="EXCHANGE_REQUEST"), _row(SENT)],
               "교환 중인 줄을 고름": [_row(SENT, claim="EXCHANGE_REQUEST"), _row(SENT)],
               "덮지 못한 추가구성": [_row(SENT), _row(extra=True)],
               "교환이 끝난 추가구성": [_row(SENT), _row(SENT, claim="EXCHANGE_DONE", back=ASKED, extra=True)]}
    picked = {"추가구성만": ["추가구성만-1"], "본품만": ["본품만-0"], "집 밖 번호": ["집 밖 번호-0", "남의 번호"], "빈 목록": [],
              "빈 글자": [" ", ""], "겹친 번호": ["겹친 번호-2", "겹친 번호-1", "겹친 번호-2"], "접수한 줄": ["접수한 줄-0"],
              "막힌 줄": ["막힌 줄-0", "막힌 줄-1"], "막힌 줄은 안 고름": ["막힌 줄은 안 고름-1"],
              "보내지 않은 줄": ["보내지 않은 줄-0", "보내지 않은 줄-1"], "교환 중": ["교환 중-1"],
              "교환 중인 줄을 고름": ["교환 중인 줄을 고름-0"], "덮지 못한 추가구성": ["덮지 못한 추가구성-0"],
              "교환이 끝난 추가구성": ["교환이 끝난 추가구성-0"]}
    pressed = _return(twin, houses, each={name: {"product_order_ids": ids} for name, ids in picked.items()})

    assert pressed.sent_of("추가구성만") == ["1 return/request"]
    assert pressed.sent_of("본품만")[0] == "1 return/request" and pressed.answers["본품만"]["scope"] == "partial"
    for house in ("집 밖 번호", "빈 목록", "빈 글자"):
        assert pressed.answers[house][0] == "FulfillmentError" and pressed.said(house) == [None] * 3
    for house in ("막힌 줄", "교환 중", "교환 중인 줄을 고름", "보내지 않은 줄", "덮지 못한 추가구성"):
        assert pressed.answers[house][0] == "FulfillmentError" and pressed.sent_of(house) == [], house
        assert any(pressed.said(house, "return", "failed_reason")), house
    assert pressed.answers["접수한 줄"]["returned"] == [] and pressed.sent_of("막힌 줄은 안 고름") == ["1 return/request"]


# ---- 반품 접수: 보내기 전에 막기 ----


def test_접수하면_안_되는_집은_부르지_않고_까닭을_적는다(twin) -> None:
    pressed = _return(twin, {
        "발송 전": [_row(), _row()],
        "발송 전에 클레임": [_row(claim="CANCEL_REQUEST")],
        "모두 구매확정": [_row(SENT, bought=True), _row(SENT, bought=True)],
        "구매확정과 접수": [_row(SENT, back=ASKED), _row(SENT, bought=True)],
        "교환 중": [_row(SENT), _row(SENT, claim="EXCHANGE_REQUEST"), _row()],
        "모두 막힘": [_row(SENT, claim="RETURN_REQUEST"), _row(SENT, claim="CANCEL_DONE")],
        "추가구성이 안 나감": [_row(SENT), _row(SENT), _row(extra=True), _row(extra=True)],
        "추가구성은 취소됨": [_row(SENT), _row({"canceled_at": "x"}, extra=True)],
    })

    for house in ("발송 전", "발송 전에 클레임", "모두 구매확정", "구매확정과 접수", "교환 중", "모두 막힘", "추가구성이 안 나감"):
        assert pressed.answers[house][0] == "FulfillmentError" and pressed.sent_of(house) == [], house
        assert pressed.answers[house][1] in pressed.said(house), house
    assert pressed.sent_of("추가구성은 취소됨") == ["0 return/request"]
    # 까닭은 막힌 줄에만 적는다. 반품 칸의 실패는 보내려던 줄이 있을 때만 남는다.
    assert pressed.said("구매확정과 접수")[0] is None and pressed.said("교환 중")[2] is None
    assert pressed.said("추가구성이 안 나감")[2:] == [None, None] and "2건" in pressed.answers["추가구성이 안 나감"][1]
    assert pressed.said("발송 전", "return", "failed_at") == pressed.said("교환 중", "return", "failed_at")[:2] == [None] * 2
    assert pressed.said("모두 막힘", "return", "failed_at") == [STAMP] * 2


def test_막힌_줄은_빼고_나머지를_보낸_뒤_실패로_알린다(twin) -> None:
    pressed = _return(twin, {
        "막힌 줄이 섞임": [_row(SENT), _row(SENT, claim="RETURN_REQUEST"), _row(SENT)],
        "막힌 추가구성": [_row(SENT), _row(SENT, claim="RETURN_DONE", extra=True)],
        "막힌 줄도 있고 거절도 있음": [_row(SENT), _row(SENT, claim="CANCEL_REQUEST"), _row(SENT)],
    }, _naver({"막힌 줄도 있고 거절도 있음-0": _refuse("막힌 줄도 있고 거절도 있음-0")}), approve=True)

    for house, sent in (("막힌 줄이 섞임", ["0", "2"]), ("막힌 추가구성", ["0"]), ("막힌 줄도 있고 거절도 있음", ["0", "2"])):
        assert pressed.answers[house][0] == "FulfillmentError" and f"{house}-1: 이미" in pressed.answers[house][1]
        assert [line.split()[0] for line in pressed.sent_of(house) if line.endswith("request")] == sent
    assert pressed.said("막힌 줄이 섞임", "return", "approved_at") == [STAMP, None, STAMP]


@pytest.mark.parametrize("reason", ["", None, "SOLD_OUT", "모르는 코드", " intent_changed "])
def test_사유_코드를_가린다(twin, reason) -> None:
    pressed = _return(twin, {"집": [_row(SENT)]}, reason=reason)
    assert len(pressed.sent) == (1 if reason == " intent_changed " else 0)


def test_없는_줄이면_멈춘다(twin) -> None:
    for name, options in (("request_return", {"reason": "INTENT_CHANGED"}), ("reject_return", {"reason": "까닭"}),
                          ("approve_cancel", {}), ("approve_return", {})):
        twin.same(OLD + name, DB, CLIENT, link_id=99999, error="FulfillmentError", **options)


# ---- 반품 접수: 네이버의 답 ----


def test_접수에_대한_답대로_적는다(twin) -> None:
    three = [_row(SENT), _row(SENT), _row(SENT)]
    pressed = _return(twin, {name: three for name in ("일부 거절", "모두 거절", "끊김", "막는 답", "긴 까닭", "딴 번호 거절")}, _naver({
        "일부 거절-1": _refuse("일부 거절-1"), **{f"모두 거절-{at}": _refuse(f"모두 거절-{at}", f"까닭 {at}") for at in range(3)},
        "끊김-0": ConnectionError("끊어짐"), "막는 답-1": (400, {"code": "BAD", "message": "처리할 수 없음"}),
        "긴 까닭-0": RuntimeError(LONG), "긴 까닭-1": _refuse("긴 까닭-1", LONG),
        "딴 번호 거절-1": _refuse("딴 번호 거절-0")}))

    assert all(answer[0] == "FulfillmentError" and "접수 실패" in answer[1] for answer in pressed.answers.values())
    assert len(pressed.sent) >= 18, "한 건이 실패해도 나머지를 계속 보낸다"
    assert pressed.said("일부 거절", "return", "requested_at") == [STAMP, None, STAMP]
    assert pressed.said("일부 거절", "return", "failed_reason") == ["", "네이버 거절", ""]
    assert pressed.said("모두 거절") == ["까닭 0", "까닭 1", "까닭 2"]
    assert pressed.said("끊김", key="last_error_action") == ["return", None, None]


# ---- 접수에 이어 승인 ----

HELD = _detail("보류-0", "RETURN_REQUEST", hold="HOLDBACK")


def test_접수한_것만_이어서_승인한다(twin) -> None:
    one, two = [_row(SENT)], [_row(SENT), _row(SENT, extra=True)]
    houses = {"모두 승인": two, "접수 거절": two, "접수 모두 거절": one, "보류": two, "아직 안 넘어옴": one, "상태 없음": one,
              "답에 없음": two, "수거중": one, "수거 끝": one, "승인 거절": two, "승인 끊김": two, "승인 까닭이 긺": one,
              "둘 다 실패": two}
    pressed = _return(twin, houses, _naver({
        "접수 거절-1": _refuse("접수 거절-1"), "접수 모두 거절-0": _refuse("접수 모두 거절-0"),
        "승인 거절-1 approve": _refuse("승인 거절-1"), "승인 끊김-1 approve": ConnectionError("끊어짐"),
        "승인 까닭이 긺-0 approve": RuntimeError(LONG), "둘 다 실패-1 request": _refuse("둘 다 실패-1"),
        "둘 다 실패-0 approve": _refuse("둘 다 실패-0", LONG),
    }, now={"보류-0": HELD, "아직 안 넘어옴-0": "RETURN_DONE", "상태 없음-0": "", "답에 없음-1": None,
            "수거중-0": "COLLECTING", "수거 끝-0": "COLLECT_DONE"}), approve=True)

    assert pressed.answers["모두 승인"]["approved"] == ["모두 승인-1", "모두 승인-0"]
    assert pressed.sent_of("모두 승인") == ["1 return/request", "0 return/request", "1 return/approve", "0 return/approve"]
    assert pressed.sent_of("접수 모두 거절") == ["0 return/request"] and "승인 안 됨" not in pressed.answers["접수 모두 거절"][1]
    assert pressed.sent_of("보류") == ["1 return/request", "0 return/request", "1 return/approve"]
    assert "보류를 걸어" in pressed.said("보류")[0] and pressed.said("보류", "return", "holdback_status")[0] == "HOLDBACK"
    for house in ("아직 안 넘어옴", "상태 없음"):
        assert pressed.sent_of(house) == ["0 return/request"] and "승인 안 됨" in pressed.answers[house][1]
        # 접수는 되었으므로 다시 접수하게 만드는 실패는 적지 않는다.
        assert pressed.said(house, "return", "failed_at") == [""]
        assert pressed.said(house, key="last_error_action") == ["return-approve"]
    for house in ("수거중", "수거 끝"):
        assert pressed.answers[house]["approved"] == [f"{house}-0"]
    assert [bool(at) for at in pressed.said("승인 거절", "return", "approved_at")] == [True, False]
    assert "접수 실패" in pressed.answers["둘 다 실패"][1] and " / 승인 안 됨" in pressed.answers["둘 다 실패"][1]


@pytest.mark.parametrize("query", [ConnectionError("끊어짐"), RuntimeError(LONG), {"data": []}, {"data": ["깨진 줄"]}, {}])
def test_승인_전에_상태를_못_읽으면_승인하지_않는다(twin, query) -> None:
    pressed = _return(twin, {"집": [_row(SENT), _row(SENT)]}, _naver(query=query), approve=True)
    assert pressed.sent_of("집") == ["0 return/request", "1 return/request"]
    assert pressed.answers["집"][0] == "FulfillmentError" and all(pressed.said("집", "return", "approve_skipped_reason"))


def test_승인_답이_모르는_번호를_거절하면_멈춘다(twin) -> None:
    for name, claim in (("request_return", ""), ("approve_return", "RETURN_REQUEST")):
        options = {"reason": "INTENT_CHANGED", "approve": True} if name == "request_return" else {}
        house = f"집 {name}"
        pressed = _Pressed(twin, name, {house: [_row(SENT, claim=claim)]},
                           _naver({f"{house}-0 approve": _refuse("모르는 번호")}), settled=False, **options)
        assert pressed.answers[house][0] == "KeyError"


def test_다시_누르면_접수하지_않는다(twin) -> None:
    rows = _plant("집", [_row(SENT)])
    calls = [{"link_id": rows[0].id, "reason": "INTENT_CHANGED", "approve": approve} for approve in (False, False, True)]
    seen = twin.same(_many("request_return"), DB, CLIENT, calls, wire=_naver())
    assert [answer["returned"] for answer, _dirty in seen.result] == [["집-0"], [], []]


def test_시각을_안_주면_지금을_주면_그때를_적는다(twin) -> None:
    then = datetime(2026, 1, 2, 3, 4, 5)
    for name, part, key, claim, options in (
            ("request_return", "return", "requested_at", "", {"reason": "INTENT_CHANGED"}),
            ("reject_return", "return", "rejected_at", "RETURN_REQUEST", {"reason": "까닭"}),
            ("approve_return", "return", "approved_at", "RETURN_REQUEST", {}),
            ("approve_cancel", "cancel", "approved_at", "CANCEL_REQUEST", {})):
        houses = {f"{name} 지금": [_row(SENT, claim=claim)], f"{name} 그때": [_row(SENT, claim=claim)]}
        pressed = _Pressed(twin, name, houses, _naver(status=claim), {f"{name} 그때": {"now": then}}, **options)
        assert [pressed.said(house, part, key) for house in houses] == [[STAMP], [then.isoformat()]]


# ---- 이미 들어온 요청을 승인하거나 거부하기 ----

CLAIMS = ["", "RETURN_REQUEST", "RETURN_REQUESTED", "RETURN_DONE", "RETURN_REJECT", "CANCEL_REQUEST", "CANCEL_REQUESTED",
          "CANCEL_DONE", "CANCEL_REJECT", "EXCHANGE_REQUEST"]
ODD = [("COLLECTING", "RETURN"), ("COLLECT_DONE", "RETURN"), ("CANCELING", "CANCEL"), ("return_request", "RETURN")]
DONE = [{}, {"back": {"approved_at": "x"}}, {"back": {"rejected_at": "x"}}, {"back": ASKED},
        {"cancel": {"approved_at": "x"}}, {"cancel": {"superseded_at": "x"}}]


@pytest.mark.parametrize("name", ["is_return_rejectable", "is_cancel_approvable", "is_return_approvable"])
def test_보낼_줄인지_가린다(twin, name) -> None:
    kinds = [(claim, "") for claim in CLAIMS] + ODD
    made = [_row(claim=claim, kind=kind, **more) for claim, kind in kinds for more in [*DONE, {"hold": "HOLDBACK"}]]
    rows = _plant("집", made)
    old, new = pair(OLD + name)
    ids = [row.id for row in rows]

    def many(function: Callable) -> Callable:
        return lambda session: [function(session.get(ExternalOrderLink, at)) for at in ids]

    assert set(twin.same((many(old), many(new)), DB).result) == {True, False}
    bare = ExternalOrderLink(channel="NAVER", external_id="빈 줄")
    assert old(bare) is new(bare) is False


ACTIONS: dict[str, tuple[str, dict[str, Any]]] = {
    "approve_cancel": ("CANCEL_REQUEST", {}),
    "approve_return": ("RETURN_REQUEST", {}),
    "reject_return": ("RETURN_REQUEST", {"reason": " 시공을 마쳤습니다 "}),
}
STEP = {"approve_cancel": "cancel/approve", "approve_return": "return/approve", "reject_return": "return/reject"}
MARK = {"approve_cancel": ("cancel", "approved_at"), "approve_return": ("return", "approved_at"),
        "reject_return": ("return", "rejected_at")}


@pytest.mark.parametrize("name", ACTIONS)
def test_요청이_걸린_줄만_차례대로_보낸다(twin, name) -> None:
    claim, options = ACTIONS[name]
    part, key = MARK[name]
    ready = _row(SENT, claim=claim)
    other = "RETURN_REQUEST" if claim.startswith("CANCEL") else "CANCEL_REQUEST"
    pressed = _Pressed(twin, name, {
        "섞임": [ready, _row(SENT, claim=claim, extra=True), ready, _row(SENT), _row(SENT, claim=other)],
        "이미 처리": [_row(SENT, claim=claim, **{"cancel" if part == "cancel" else "back": {key: "x"}})],
        "보류": [_row(SENT, claim=claim, hold="HOLDBACK")], "보류와 하나": [_row(SENT, claim=claim, hold="HOLDBACK"), ready],
        "없음": [_row(SENT)],
        "옛 실패": [_row({**SENT, **state}, claim=claim) for state in (CANCEL_FAILED, RETURN_FAILED, CONFIRM_FAILED)],
    }, _naver(status=claim), **options)

    first = ["0", "2", "1"] if name == "reject_return" else ["1", "0", "2"]
    assert pressed.sent_of("섞임") == [f"{at} {STEP[name]}" for at in first]
    assert pressed.said("섞임", part, key) == [STAMP] * 3 + [None] * 2
    assert pressed.sent_of("보류와 하나") == [f"1 {STEP[name]}"]
    for house in ("이미 처리", "보류", "없음"):
        assert pressed.answers[house][0] == "FulfillmentError" and pressed.said(house) == [None]
    # 승인이 끝나면 같은 갈래의 옛 실패만 내린다. 거부는 내리지 않는다.
    still = [bool(text) for text in pressed.said("옛 실패")]
    assert still[2] and still.count(True) == (3 if name == "reject_return" else 2)
    if name != "reject_return":
        assert len(pressed.answers["옛 실패"]["cleared_link_ids"]) == 1


@pytest.mark.parametrize("name", ACTIONS)
def test_네이버의_답대로_적는다(twin, name) -> None:
    claim, options = ACTIONS[name]
    part, key = MARK[name]
    three = [_row({**SENT, **CANCEL_FAILED}, claim=claim), _row(SENT, claim=claim), _row(SENT, claim=claim)]
    pressed = _Pressed(twin, name, {house: three for house in ("일부 거절", "모두 거절", "끊김", "막는 답", "긴 까닭")}, _naver({
        "일부 거절-1": _refuse("일부 거절-1"), **{f"모두 거절-{at}": _refuse(f"모두 거절-{at}", f"까닭 {at}") for at in range(3)},
        "끊김-0": ConnectionError("끊어짐"), "막는 답-1": (400, {"code": "BAD", "message": "처리할 수 없음"}),
        "긴 까닭-0": RuntimeError(LONG), "긴 까닭-1": _refuse("긴 까닭-1", LONG)}, status=claim), **options)

    assert all(answer[0] == "FulfillmentError" for answer in pressed.answers.values())
    assert pressed.said("일부 거절", part, key) == [STAMP, None, STAMP]
    assert pressed.said("모두 거절", part, key) == [None] * 3 and "까닭 2" in pressed.answers["모두 거절"][1]
    assert "네이버 거절" in pressed.said("일부 거절")[1] and "끊어짐" in pressed.said("끊김")[0]
    assert all(len(text) <= 500 for text in pressed.said("긴 까닭") if text)


@pytest.mark.parametrize("name", ACTIONS)
@pytest.mark.parametrize("query", [ConnectionError("끊어짐"), RuntimeError(LONG), {"data": []}, {"data": ["깨진 줄", {}]}, {}])
def test_지금_상태를_못_읽으면_보내지_않는다(twin, name, query) -> None:
    claim, options = ACTIONS[name]
    pressed = _Pressed(twin, name, {"집": [_row(SENT, claim=claim), _row(SENT, claim=claim)]}, _naver(query=query), **options)
    assert pressed.sent == [] and pressed.answers["집"][0] == "FulfillmentError" and all(pressed.said("집"))
    assert set(pressed.said("집", key="last_error_at")) == {STAMP}


@pytest.mark.parametrize("name", ACTIONS)
def test_모두_상태가_바뀌었으면_보내지_않는다(twin, name) -> None:
    claim, options = ACTIONS[name]
    moved = {"집-0": claim.split("_")[0] + "_DONE", "집-1": "", "집-2": None}
    pressed = _Pressed(twin, name, {"집": [_row(SENT, claim=claim)] * 3}, _naver(now=moved), **options)
    assert pressed.sent == [] and pressed.answers["집"][0] == "FulfillmentError" and all(pressed.said("집"))


def test_일부만_상태가_바뀌었을_때(twin) -> None:
    for name, (claim, options) in ACTIONS.items():
        house = f"집 {name}"
        pressed = _Pressed(twin, name, {house: [_row(SENT, claim=claim)] * 3},
                           _naver(now={f"{house}-1": "RETURN_DONE"}, status=claim), settled=False, **options)
        assert pressed.sent_of(house) == [f"0 {STEP[name]}", f"2 {STEP[name]}"]
        # 취소 승인은 뺀 줄을 다시 찾다가 멈춘다. 옛 코드가 그렇다.
        assert pressed.answers[house][0] == ("KeyError" if name == "approve_cancel" else "FulfillmentError")
        assert pressed.said(house, *MARK[name]) == [STAMP, None, STAMP]


@pytest.mark.parametrize("reason", ["", None, "  ", LONG, "  앞뒤 빈칸  "])
def test_거부_문장을_그대로_보낸다(twin, reason) -> None:
    pressed = _Pressed(twin, "reject_return", {"집": [_row(SENT, claim="RETURN_REQUEST")]}, reason=reason)
    kept = str(reason or "").strip()[:500]
    assert pressed.said("집", "return", "reject_reason") == [kept or None] and len(pressed.sent) == bool(kept)


class _Asked:
    """상태를 다시 물으면 정해진 답을 주는 클라이언트."""

    def __init__(self, found: Any) -> None:
        self.found = found

    def get_product_orders(self, _pids: list[str]) -> Any:
        if isinstance(self.found, Exception):
            raise self.found
        return self.found


FOUND = [None, [], ConnectionError("끊어짐"), RuntimeError(LONG),
         ["깨진 줄", {}, _detail("1", "cancel_request", "CANCEL"), _detail("2", "CANCEL_DONE", "CANCEL"), _detail("9", "CANCELING")],
         [_detail("1", ""), _detail("2", "RETURN_REQUEST")]]


@pytest.mark.parametrize("found", FOUND)
def test_지금_상태로_다시_가린다(found) -> None:
    asked = _Asked(found)
    failures = {"2": "거절", "1": "거절", "3": "거절"}
    fresh = same_answer(OLD + "fresh_claim_statuses", asked, ["1", "2", "3"]).result
    assert bool(fresh[1]) is isinstance(found, Exception) and len(fresh[1]) <= 500
    same_answer(OLD + "_buyer_claim_superseded", asked, failures)
    for allowed in (("CANCEL_REQUEST",), ("RETURN_REQUEST", "CANCEL_DONE")):
        guards = tuple(functools.partial(guard, what="취소 승인") for guard in pair(OLD + "_stale_scope_guard"))
        blocked = same_answer(guards, asked, list(failures), allowed).result
        assert "3" in blocked


@pytest.mark.parametrize("found", [None, ["깨진 줄", None], [HELD, 3]])
def test_승인_전에_읽은_답이_깨져도_멈추지_않는다(twin, found) -> None:
    row = _plant("보류", [_row(SENT)])[0]

    def ask(function: Callable) -> Callable:
        return lambda session, at: function(
            _Asked(found), {"보류-0": session.get(ExternalOrderLink, at)}, ["보류-0"],
            stamp=datetime(2026, 9, 15), actor_user_id=7, link_id=at)

    old, new = pair(OLD + "_approve_returns")
    assert twin.same((ask(old), ask(new)), DB, row.id).result == []
    assert row.triage_state["return"]["approve_skipped_reason"]


def test_물을_것이_없으면_묻지_않는다() -> None:
    asked = _Asked(AssertionError("불렀다"))
    assert same_answer(OLD + "fresh_claim_statuses", asked, []).result == ({}, "")
    assert same_answer(OLD + "_buyer_claim_superseded", asked, {}).result == {}


def test_정한_값이_같다() -> None:
    for name in ("RETURN_APPROVABLE_STATUSES", "RETURN_APPROVABLE_STATUSES_DOCUMENTED", "RETURN_APPROVABLE_STATUSES_OBSERVED",
                 "RETURN_REJECTABLE_STATUSES", "RETURN_REJECT_REASON_MAX", "RETURN_REJECT_FILLS", "BUYER_CLAIM_SUPERSEDES",
                 "CANCEL_APPROVABLE_STATUSES"):
        old, new = pair(OLD + name)
        assert old == new and type(old) is type(new), name
