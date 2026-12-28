"""발송처리가 옛 코드와 같은지 견준다. 고르는 줄 · 막는 까닭 · 네이버로 보낸 것 · 연결 줄에 적은 것 · 오류를 모두 본다."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.orm import object_session

from db import db_session
from models import ExternalOrderLink
from tests.support.naver_twin import CLIENT, DB, pair

OLD = "fulfillment:"
STAMP = "2026-09-15T03:00:00"
HOME = {"tel1": "01011112222", "baseAddress": "서울시 강남구 테헤란로 152"}
BODY, EXTRA = "본품", "추가구성상품"
SENT_AT = "2026-09-13T15:30:00.0Z"
CONFIRMED = {"place_confirmed_at": "2026-09-10T01:00:00"}
SENT = {**CONFIRMED, "dispatched_at": "2026-09-11T01:00:00", "dispatched_by": 3}
PARTIAL = {"canceled_at": "2026-09-14T01:00:00", "cancel_scope": "partial"}
WHOLE = {"canceled_at": "2026-09-14T01:00:00", "cancel_scope": "household"}
CANCEL_FAILED = {"last_error": "취소 거절", "last_error_at": "2026-09-14T01:00:00", "last_error_action": "cancel"}
DISPATCH_FAILED = {**CONFIRMED, "last_error": "옛 거절", "last_error_at": "2026-09-14T01:00:00",
                   "last_error_action": "dispatch"}
LONG = "가" * 600


def _row(state: Any = None, *, place: str | None = None, relation: str | None = "NEW", claim: str = "",
         sent: str = "", goods: str = BODY) -> dict[str, Any]:
    return {"state": state, "place": place, "relation": relation, "claim": claim, "sent": sent, "goods": goods}


READY = _row(CONFIRMED)
CLAIMED = _row(claim="CANCEL_REQUEST")


def _plant(house: str, rows: list[dict[str, Any]]) -> list[ExternalOrderLink]:
    """한 집을 심는다. 상품주문번호는 ``집 이름-차례`` 다."""
    made = []
    for at, row in enumerate(rows):
        product = {"productOrderId": f"{house}-{at}", "shippingAddress": HOME, "productClass": row["goods"]}
        if row["claim"]:
            product.update(claimStatus=row["claim"], claimType=row["claim"].split("_")[0])
        raw = {"order": {"orderId": house}, "productOrder": product}
        if row["sent"]:
            raw["delivery"] = {"sendDate": row["sent"]}
        made.append(ExternalOrderLink(
            channel="NAVER", external_id=f"{house}-{at}", external_order_no=house, sync_status="LINKED",
            place_order_status=row["place"], raw_snapshot=raw,
            triage_state={"fulfillment": row["state"], "dock": {"a": 1}} if row["state"] else None))
        if row["relation"] is not None:
            made[-1].relation = row["relation"]
    db_session.add_all(made)
    db_session.commit()
    return made


def _asked(sent: dict[str, Any]) -> list[str]:
    return [row["productOrderId"] for row in (sent.get("json") or {}).get("dispatchProductOrders", [])]


def _naver(refused: dict[str, str] | None = None, broken: Exception | None = None,
           reply: Any = None) -> Callable[[str, str, dict], Any]:
    """``refused`` 에 든 번호만 거절하고 나머지는 받는 네이버."""

    def answer(_method: str, path: str, sent: dict) -> Any:
        if path.endswith("/oauth2/token"):
            return None
        if broken is not None:
            raise broken
        if reply is not None:
            return reply
        ids, no = _asked(sent), refused or {}
        return {"data": {"successProductOrderIds": [pid for pid in ids if pid not in no],
                         "failProductOrderInfos": [{"productOrderId": pid, "message": no[pid]} for pid in ids
                                                   if pid in no]}}
    return answer


def _many(name: str) -> tuple[Callable, Callable]:
    """여러 번 부르고 답이나 오류를 모으는 (옛것, 새것). 부른 뒤 DB 에 아직 안 내려간 줄이 있는지도 적는다."""

    def make(function: Callable) -> Callable:
        def run(session: Any, client: Any, calls: list[dict[str, Any]]) -> list[Any]:
            seen = []
            for options in calls:
                try:
                    given = (session, client) if client else (session,)
                    answer = function(*given, **options)
                except Exception as error:  # noqa: BLE001 — 어떤 오류든 종류와 글을 양쪽이 견준다
                    answer = (type(error).__name__, str(error), type(error.__cause__).__name__)
                seen.append((answer, len(session.dirty)))
            return seen
        return run

    old, new = pair(OLD + name)
    return make(old), make(new)


def _press(twin: Any, houses: dict[str, list[dict[str, Any]]], wire: Any = None, **options: Any) -> tuple[Any, dict, list]:
    """집마다 첫 줄로 발송처리를 한 번씩 누른다. ``(답, 줄, 네이버로 보낸 번호들)``."""
    rows = {name: _plant(name, made) for name, made in houses.items()}
    seen = twin.same(_many("dispatch_order"), DB, CLIENT,
                     [{"link_id": made[0].id, **options} for made in rows.values()], wire=wire or _naver())
    assert all(dirty == 0 for _answer, dirty in seen.result)
    asked = [_asked(sent) for sent in seen.wire if _asked(sent)]
    return dict(zip(rows, [answer for answer, _dirty in seen.result], strict=True)), rows, asked


def _said(row: ExternalOrderLink) -> dict[str, Any]:
    return (row.triage_state or {}).get("fulfillment") or {}


def _marked(rows: list[ExternalOrderLink]) -> list[int]:
    """이번에 발송이 막혔거나 실패했다고 적힌 줄의 차례."""
    return [at for at, row in enumerate(rows)
            if (_said(row).get("last_error_action"), _said(row).get("last_error_at")) == ("dispatch", STAMP)]


# ---- 어느 줄을 보내나 ----


def test_보낼_줄만_골라_본품부터_보낸다(twin) -> None:
    houses = {
        "하나": [READY],
        "네이버에서 확인": [_row(place="ok")],
        "추가구성이 앞": [_row(CONFIRMED, goods=EXTRA), READY, _row(CONFIRMED, goods=EXTRA), READY],
        "추가결제만": [_row(relation="ADDON"), _row(relation="ADDON")],
        "부분 취소가 섞임": [_row(PARTIAL), READY],
        "클레임이 섞임": [CLAIMED, READY, _row(CONFIRMED, claim="RETURN_DONE")],
        "부분 취소가 네이버에서 끝남": [READY, _row(PARTIAL, claim="CANCEL_DONE")],
        "끝난 교환과 거부된 취소": [_row(CONFIRMED, claim="EXCHANGE_DONE"), _row(CONFIRMED, claim="CANCEL_REJECT")],
        "일부는 보냄": [_row(SENT), READY],
        "일부는 판매자센터에서 보냄": [_row(CONFIRMED, sent=SENT_AT), READY],
        "앞서 거절됨": [_row(DISPATCH_FAILED)],
    }
    answers, rows, asked = _press(twin, houses, actor_user_id=7)

    sent = {name: [pid.rsplit("-", 1)[1] for pid in answer["dispatched"]] for name, answer in answers.items()}
    assert sent == {
        "하나": ["0"], "네이버에서 확인": ["0"], "추가구성이 앞": ["1", "3", "0", "2"], "추가결제만": ["0", "1"],
        "부분 취소가 섞임": ["1"], "클레임이 섞임": ["1"], "부분 취소가 네이버에서 끝남": ["0"],
        "끝난 교환과 거부된 취소": ["0", "1"], "일부는 보냄": ["1"], "일부는 판매자센터에서 보냄": ["1"], "앞서 거절됨": ["0"]}
    assert asked == [answer["dispatched"] for answer in answers.values()]
    assert answers["클레임이 섞임"] == {
        "dispatched": ["클레임이 섞임-1"], "skipped": ["클레임이 섞임-0", "클레임이 섞임-2"],
        "claim_skipped": ["클레임이 섞임-0", "클레임이 섞임-2"]}
    assert answers["부분 취소가 섞임"]["skipped"] == ["부분 취소가 섞임-0"]
    assert answers["부분 취소가 섞임"]["claim_skipped"] == [] == [at for made in rows.values() for at in _marked(made)]
    assert _said(rows["앞서 거절됨"][0]) == {
        **CONFIRMED, "last_error": "", "last_error_at": "", "last_error_action": "", "dispatched_at": STAMP,
        "dispatched_by": 7, "delivery_method": "DIRECT_DELIVERY"}
    assert rows["앞서 거절됨"][0].triage_state["dock"] == {"a": 1}
    assert _said(rows["일부는 보냄"][0]) == SENT and _said(rows["일부는 판매자센터에서 보냄"][0]) == CONFIRMED


def test_배송방법과_시각을_주면_그대로_쓴다(twin) -> None:
    rows = _plant("집", [READY])
    seen = twin.same(OLD + "dispatch_order", DB, CLIENT, link_id=rows[0].id, delivery_method="VISIT_RECEIPT",
                     now=dt.datetime(2026, 9, 14, 15, 0, 1, 7000), wire=_naver())
    assert seen.wire[-1]["json"]["dispatchProductOrders"] == [{
        "productOrderId": "집-0", "deliveryMethod": "VISIT_RECEIPT", "dispatchDate": "2026-09-15T00:00:01.007+09:00"}]
    assert _said(rows[0])["dispatched_at"] == "2026-09-14T15:00:01.007000"
    assert _said(rows[0])["dispatched_by"] is None and _said(rows[0])["delivery_method"] == "VISIT_RECEIPT"


# ---- 네이버를 부르지 않는 때 ----


def test_막아야_할_집은_네이버를_부르지_않는다(twin) -> None:
    houses = {
        "모두 클레임": [CLAIMED, _row(CONFIRMED, claim="RETURN_DONE")],
        "부분 취소와 클레임뿐": [_row(PARTIAL), CLAIMED],
        "집을 취소": [READY, _row(WHOLE)],
        "취소가 실패": [READY, _row(CANCEL_FAILED)],
        "클레임이 섞였고 취소가 실패": [READY, _row(CANCEL_FAILED), CLAIMED],
        "확인 전이 섞임": [READY, _row(), _row(PARTIAL), CLAIMED],
        "재결제인데 확인 전": [_row(relation="REPAY")],
        "추가결제와 신규": [_row(relation="ADDON"), _row()],
        "확인 상태가 다름": [_row(place="NOT_YET"), _row(place=" ok ")],
        "모두 판매자센터에서 보냄": [_row(CONFIRMED, sent=SENT_AT), _row(CONFIRMED, sent="읽지 못할 글")],
        "우리와 판매자센터가 나눠 보냄": [_row(SENT), _row(CONFIRMED, sent=SENT_AT), _row(SENT, sent=SENT_AT)],
    }
    answers, rows, asked = _press(twin, houses)

    assert asked == [] and {answer[0] for answer in answers.values()} == {"FulfillmentError"}
    assert {name: _marked(made) for name, made in rows.items()} == {
        "모두 클레임": [0, 1], "부분 취소와 클레임뿐": [1], "집을 취소": [0, 1], "취소가 실패": [0],
        "클레임이 섞였고 취소가 실패": [0, 2], "확인 전이 섞임": [1], "재결제인데 확인 전": [0],
        "추가결제와 신규": [0, 1], "확인 상태가 다름": [0, 1], "모두 판매자센터에서 보냄": [0, 1],
        "우리와 판매자센터가 나눠 보냄": [1]}
    assert "발주확인이 먼저" in answers["확인 전이 섞임"][1] and _said(rows["취소가 실패"][1]) == CANCEL_FAILED
    # 줄마다 제 발송 시각을 적고, 오류 글은 첫 줄의 것이다.
    centre = [_said(row)["last_error"] for row in rows["모두 판매자센터에서 보냄"]]
    assert answers["모두 판매자센터에서 보냄"][1] == centre[0]
    assert "2026-09-14 00:30" in centre[0] and "읽지 못할 글" in centre[1]


def test_보낼_것이_없으면_조용히_끝난다(twin) -> None:
    houses = {
        "모두 보냄": [_row(SENT), _row(SENT, sent=SENT_AT)],
        "모두 부분 취소": [_row(PARTIAL), _row(PARTIAL)],
        "보낸 것과 클레임": [_row(SENT), CLAIMED],
    }
    answers, rows, asked = _press(twin, houses)

    assert asked == [] == [at for made in rows.values() for at in _marked(made)]
    assert {name: (answer["dispatched"], len(answer["skipped"]), answer["claim_skipped"])
            for name, answer in answers.items()} == {
        "모두 보냄": ([], 2, []), "모두 부분 취소": ([], 2, []), "보낸 것과 클레임": ([], 2, ["보낸 것과 클레임-1"])}


def test_없는_줄이면_오류(twin) -> None:
    seen = twin.same(OLD + "dispatch_order", DB, CLIENT, link_id=999999, error="FulfillmentError")
    assert "999999" in str(seen.error) and not seen.wire


def test_클레임이_걸린_줄이_새어_들면_보내지_않는다(twin) -> None:
    def leak(rows: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
        session = object_session(rows[0])
        return [*rows, *session.query(ExternalOrderLink).filter(ExternalOrderLink.external_id.in_(["집-1", "집-2"]))
                .order_by(ExternalOrderLink.id)]

    twin.swap(OLD + "dispatch_call_order", leak)
    answers, rows, asked = _press(twin, {"집": [READY, CLAIMED, CLAIMED]})

    assert answers["집"][0] == "FulfillmentError" and "(집-1, 집-2)" in answers["집"][1]
    assert asked == [] == _marked(rows["집"])


# ---- 네이버의 답 ----


@pytest.mark.parametrize(("wire", "sent", "marked"), [
    (_naver({"집-1": "재고 확인"}), [0], [1]),
    (_naver({"집-0": "거절", "집-1": "재고 확인"}), [], [0, 1]),
    (_naver(reply={"data": {"successProductOrderIds": ["집-1"]}}), [1], [0]),
    (_naver(reply={"data": {"모르는 칸": 1}}), [0, 1], []),
    (_naver(broken=ConnectionError("연결이 끊겼습니다")), [], [0, 1]),
    (_naver(reply=(400, {"code": "BAD", "message": LONG})), [], [0, 1]),
], ids=["일부만 받음", "모두 거절", "성공 목록에서 빠짐", "모르는 모양", "부르다 끊김", "네이버가 오류로 답함"])
def test_네이버가_한_답대로_적는다(twin, wire, sent, marked) -> None:
    answers, rows, asked = _press(twin, {"집": [_row(DISPATCH_FAILED), READY, CLAIMED]}, wire)

    assert asked and all(ids == ["집-0", "집-1"] for ids in asked)
    assert [at for at, row in enumerate(rows["집"]) if _said(row).get("dispatched_at") == STAMP] == sent
    assert _marked(rows["집"]) == marked
    assert isinstance(answers["집"], tuple) == bool(marked)


def test_긴_오류_글은_500자까지_적고_누른_사람에게는_다_보인다(twin, caplog) -> None:
    class Broken:
        def dispatch_product_orders(self, _rows: list) -> None:
            raise RuntimeError(LONG)

    rows = _plant("집", [READY])
    seen = twin.same(OLD + "dispatch_order", DB, Broken(), link_id=rows[0].id, error="FulfillmentError")
    assert _said(rows[0])["last_error"] == LONG[:500] and str(seen.error).endswith(LONG)
    assert isinstance(seen.error.__cause__, RuntimeError)
    said = [record.getMessage() for record in caplog.records if "발송처리 실패" in record.getMessage()]
    assert len(said) == 2 and said[0] == said[1] and f"link={rows[0].id}:" in said[1]


def test_다시_누르면_남은_것만_보낸다(twin) -> None:
    rows = _plant("집", [READY, READY])
    replies = iter([{"집-1": "재고 확인"}, {}] * 2)

    def answer(method: str, path: str, sent: dict) -> Any:
        return None if path.endswith("/oauth2/token") else _naver(next(replies))(method, path, sent)

    seen = twin.same(_many("dispatch_order"), DB, CLIENT, [{"link_id": rows[0].id}] * 3, wire=answer)

    assert [_asked(sent) for sent in seen.wire if _asked(sent)] == [["집-0", "집-1"], ["집-1"]]
    first, second, third = [answer for answer, _dirty in seen.result]
    assert first[0] == "FulfillmentError" and "집-1: 재고 확인" in first[1]
    assert (second["dispatched"], second["skipped"]) == (["집-1"], ["집-0"])
    assert (third["dispatched"], third["skipped"]) == ([], ["집-0", "집-1"])


def test_남기는_로그가_같다(twin, caplog) -> None:
    """화면에 남지 않는 일은 로그로만 알 수 있다."""
    with caplog.at_level(logging.INFO):
        _press(twin, {"일부": [_row(CONFIRMED, sent=SENT_AT), READY], "모두": [_row(CONFIRMED, sent=SENT_AT)],
                      "거절": [READY]}, _naver({"거절-0": "거절"}))
    said = [(record.levelname, record.getMessage()) for record in caplog.records if "발송처리" in record.getMessage()]
    assert len(said) == 8 and said[:4] == said[4:]


# ---- 일꾼이 멈췄을 때 까닭 남기기 ----


def test_일꾼이_멈춘_까닭을_집_전체에_적는다(twin, caplog) -> None:
    house, other = _plant("집", [READY, _row(SENT)]), _plant("다른 집", [READY])
    calls = [{"link_id": house[1].id, "action": "cancel", "reason": LONG},
             {"link_id": 999999, "action": "cancel", "reason": "로그인이 풀렸습니다"},
             {"link_id": other[0].id, "action": "confirm", "reason": "멈춤", "now": dt.datetime(2026, 9, 1, 2, 3)}]

    seen = twin.same(_many("record_task_failure"), DB, None, calls)

    assert [answer for answer, _dirty in seen.result] == [None] * 3
    assert [(_said(row)["last_error"], _said(row)["last_error_action"], _said(row)["last_error_at"])
            for row in [*house, *other]] == [(LONG[:500], "cancel", STAMP)] * 2 + [
        ("멈춤", "confirm", "2026-09-01T02:03:00")]
    lost = [record for record in caplog.records if "집을 못 찾음" in record.getMessage()]
    assert len(lost) == 2 and lost[0].getMessage() == lost[1].getMessage() and all(row.exc_info for row in lost)
