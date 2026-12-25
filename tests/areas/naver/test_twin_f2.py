"""발주확인 · 취소 요청 · 보낼 대상 미리 보기 · 실패 표시 지우기가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from models import ExternalOrderLink
from tests.support.naver_twin import CLIENT, DB, fresh, pair, same_answer

OLD = "fulfillment:"
STAMP = "2026-09-15T03:00:00"
HOME = {"tel1": "01011112222", "baseAddress": "서울시 강남구 테헤란로 152"}
SENT_AT = "2026-09-13T15:30:00.0Z"
SENT = {"dispatched_at": "2026-09-11T01:00:00"}
CONFIRMED = {"place_confirmed_at": "2026-09-10T01:00:00"}
WHOLE = {"canceled_at": "2026-09-14T01:00:00", "cancel_scope": "household"}
PARTIAL = {**WHOLE, "cancel_scope": "partial"}
CLEARED = {"last_error": "", "last_error_at": "", "last_error_action": ""}
LONG = "가" * 600
CODE = "INTENT_CHANGED"


def _failed(action: str | None, text: str = "옛 거절", **more: Any) -> dict[str, Any]:
    return {**more, "last_error": text, "last_error_at": "2026-09-14T01:00:00",
            **({} if action is None else {"last_error_action": action})}


def _row(state: Any = None, *, addon: bool = False, claim: str = "", sent: str = "", place: str | None = None,
         sync: str = "LINKED", goods: str | None = "본품", returned: bool = False) -> dict[str, Any]:
    return {"state": state, "goods": "추가구성상품" if addon else goods, "claim": claim, "sent": sent, "place": place,
            "sync": sync, "returned": returned}


BODY, ADDON = _row(), _row(addon=True)
CLAIMED = _row(claim="CANCEL_REQUEST")
SWAPPING = _row(claim="EXCHANGE_REQUEST")


def _plant(house: str, rows: list[dict[str, Any]]) -> list[ExternalOrderLink]:
    """한 집을 심는다. 상품주문번호는 ``집 이름-차례`` 다."""
    made = []
    for at, row in enumerate(rows):
        product = {"productOrderId": f"{house}-{at}", "shippingAddress": HOME}
        if row["goods"]:
            product["productClass"] = row["goods"]
        if row["claim"]:
            product.update(claimStatus=row["claim"], claimType=row["claim"].split("_")[0])
        raw = {"order": {"orderId": house}, "productOrder": product}
        if row["sent"]:
            raw["delivery"] = {"sendDate": row["sent"]}
        triage: dict[str, Any] = {"dock": {"a": 1}}
        if row["state"]:
            triage["fulfillment"] = row["state"]
        if row["returned"]:
            triage["return"] = {"requested_at": "2026-09-14T01:00:00"}
        made.append(ExternalOrderLink(
            channel="NAVER", external_id=f"{house}-{at}", external_order_no=house, sync_status=row["sync"],
            place_order_status=row["place"], raw_snapshot=raw, triage_state=triage))
    db_session.add_all(made)
    db_session.commit()
    return made


def _many(name: str) -> tuple[Callable, Callable]:
    """여러 번 부르고 답이나 오류를 모으는 (옛것, 새것). 부른 뒤 DB 에 아직 안 내려간 줄이 있는지도 적는다."""

    def make(function: Callable) -> Callable:
        def run(session: Any, client: Any, calls: list[dict[str, Any]]) -> list[Any]:
            seen = []
            for options in calls:
                try:
                    answer = function(*((session, client) if client else (session,)), **options)
                except Exception as error:  # noqa: BLE001 — 어떤 오류든 종류와 글을 양쪽이 견준다
                    answer = (type(error).__name__, str(error), type(error.__cause__).__name__)
                seen.append((answer, len(session.dirty)))
            return seen
        return run

    old, new = pair(OLD + name)
    return make(old), make(new)


def _said(row: ExternalOrderLink) -> dict[str, Any]:
    return (row.triage_state or {}).get("fulfillment") or {}


def _marked(rows: list[ExternalOrderLink], action: str) -> list[int]:
    """이번에 막혔거나 실패했다고 적힌 줄의 차례."""
    return [at for at, row in enumerate(rows)
            if (_said(row).get("last_error_action"), _said(row).get("last_error_at")) == (action, STAMP)]


def _tails(ids: list[str]) -> list[int]:
    return [int(pid.rsplit("-", 1)[1]) for pid in ids]


# ---- 취소 요청 ----


def _shop(refused: dict[str, str] | None = None, *, cut: tuple[str, ...] = (), now: dict[str, str] | None = None,
          blind: bool = False, reply: Any = None) -> Callable[[str, str, dict], Any]:
    """취소를 받는 네이버. ``refused`` 는 거절하고 ``cut`` 은 부르다 끊긴다. ``now`` 는 다시 물었을 때의 클레임 상태다."""
    no = refused or {}

    def answer(_method: str, path: str, sent: dict) -> Any:
        if path.endswith("/oauth2/token"):
            return None
        if path.endswith("/product-orders/query"):
            if blind:
                return 400, {"code": "BAD", "message": "읽지 못함"}
            return {"data": [{"productOrder": {"productOrderId": pid, "claimStatus": (now or {}).get(pid, ""),
                                               "claimType": "CANCEL"}} for pid in sent["json"]["productOrderIds"]]}
        pid = path.split("/product-orders/")[1].split("/")[0]
        if pid in cut:
            raise ConnectionError("연결이 끊겼습니다")
        if reply is not None:
            return reply
        return {"data": {"successProductOrderIds": [] if pid in no else [pid],
                         "failProductOrderInfos": [{"productOrderId": pid, "message": no[pid]}] if pid in no else []}}
    return answer


def _canceled_calls(seen: Any) -> list[str]:
    """취소를 보낸 상품주문번호. 보낸 차례 그대로다."""
    return [sent["url"].split("/product-orders/")[1].split("/")[0] for sent in seen.wire
            if sent["url"].endswith("/claim/cancel/request")]


def _cancel(twin: Any, houses: dict[str, tuple[list[dict], list[int] | None]], wire: Any = None,
            **options: Any) -> tuple[dict[str, Any], dict[str, list], list[str]]:
    """집마다 첫 줄로 취소를 한 번씩 누른다. 고른 것이 ``None`` 이면 집 전체다. ``(답, 줄, 보낸 번호)``.

    취소는 부를 때마다 잠깐씩 기다려 가짜 시각이 흐르므로 적을 시각을 정해서 넘긴다.
    """
    rows = {name: _plant(name, made) for name, (made, _picked) in houses.items()}
    calls = [{"link_id": rows[name][0].id, "reason": CODE, "now": dt.datetime.fromisoformat(STAMP), **options,
              **({} if picked is None else {"product_order_ids": [f"{name}-{at}" for at in picked]})}
             for name, (_made, picked) in houses.items()]
    seen = twin.same(_many("cancel_order"), DB, CLIENT, calls, wire=wire or _shop())
    assert all(dirty == 0 for _answer, dirty in seen.result)
    return dict(zip(rows, [answer for answer, _dirty in seen.result], strict=True)), rows, _canceled_calls(seen)


def test_취소할_줄만_골라_추가구성부터_보낸다(twin) -> None:
    houses = {
        "하나": ([BODY], None),
        "집 전체": ([BODY, ADDON, BODY, ADDON], None),
        "일부는 취소함": ([_row(PARTIAL), BODY, _row(WHOLE, addon=True)], None),
        "끝난 교환과 거부된 취소": ([_row(claim="EXCHANGE_DONE"), _row(claim="CANCEL_REJECT")], None),
        "본품을 고름": ([BODY, ADDON, BODY, ADDON], [2]),
        "추가구성만 고름": ([BODY, ADDON, ADDON], [2]),
        "이미 취소한 것도 고름": ([_row(PARTIAL), BODY, BODY], [0, 1]),
        "추가구성이 이미 끝남": ([BODY, _row(addon=True, claim="CANCEL_DONE"), _row(addon=True, claim="RETURN_REQUEST"),
                       _row(addon=True, returned=True), _row(PARTIAL, addon=True)], [0]),
        "형제가 취소됨": ([BODY, _row(claim="CANCEL_DONE")], [0]),
        "앞서 거절됨": ([_row(_failed("cancel", **CONFIRMED))], None),
    }
    answers, rows, asked = _cancel(twin, houses, actor_user_id=7, detail="마음이 바뀜")

    assert {name: _tails(answer["canceled"]) for name, answer in answers.items()} == {
        "하나": [0], "집 전체": [1, 3, 0, 2], "일부는 취소함": [1], "끝난 교환과 거부된 취소": [0, 1],
        "본품을 고름": [1, 3, 2], "추가구성만 고름": [2], "이미 취소한 것도 고름": [1], "추가구성이 이미 끝남": [0],
        "형제가 취소됨": [0], "앞서 거절됨": [0]}
    assert asked == [pid for answer in answers.values() for pid in answer["canceled"]]
    assert _tails(answers["본품을 고름"]["auto_added"]) == [1, 3] and _tails(answers["본품을 고름"]["skipped"]) == [0]
    assert {name for name, answer in answers.items() if answer["scope"] == "household"} == {
        "하나", "집 전체", "일부는 취소함", "끝난 교환과 거부된 취소", "앞서 거절됨"}
    assert _said(rows["앞서 거절됨"][0]) == {
        **CONFIRMED, **CLEARED, "canceled_at": STAMP, "canceled_by": 7, "cancel_reason": CODE,
        "cancel_detail": "마음이 바뀜", "cancel_scope": "household"}
    assert _said(rows["본품을 고름"][2])["cancel_scope"] == "partial" and _said(rows["본품을 고름"][0]) == {}
    assert rows["하나"][0].triage_state["dock"] == {"a": 1}


def test_취소할_것이_없으면_조용히_끝난다(twin) -> None:
    houses = {"모두 취소함": ([_row(WHOLE), _row(WHOLE, claim="CANCEL_DONE")], None),
              "취소한 것만 고름": ([_row(PARTIAL), BODY], [0])}
    answers, rows, asked = _cancel(twin, houses)

    assert asked == [] == [at for made in rows.values() for at in _marked(made, "cancel")]
    assert answers == {
        name: {"canceled": [], "skipped": [f"{name}-0", f"{name}-1"], "scope": scope, "auto_added": []}
        for name, scope in (("모두 취소함", "household"), ("취소한 것만 고름", "partial"))}


def test_취소하면_안_되는_집은_네이버를_부르지_않는다(twin) -> None:
    houses = {
        "우리가 보냄": ([BODY, _row(SENT), _row(sent=SENT_AT)], None),
        "보낸 집의 교환": ([SWAPPING, _row(SENT)], None),
        "교환 중": ([BODY, SWAPPING, ADDON, _row(PARTIAL)], None),
        "골랐는데 형제가 교환 중": ([BODY, SWAPPING, BODY], [0]),
        "교환 중인 것을 고름": ([BODY, SWAPPING], [0, 1]),
        "모두 클레임": ([CLAIMED, _row(claim="RETURN_DONE"), _row(PARTIAL)], None),
        "클레임이 걸린 것을 고름": ([BODY, CLAIMED], [0, 1]),
        "보낸 것을 고름": ([BODY, _row(SENT), _row(sent=SENT_AT)], [0, 1, 2]),
        "추가구성을 이미 보냄": ([BODY, _row(SENT, addon=True), _row(addon=True, sent=SENT_AT), ADDON], [0]),
    }
    answers, rows, asked = _cancel(twin, houses)

    assert asked == [] and {answer[0] for answer in answers.values()} == {"FulfillmentError"}
    assert {name: _marked(made, "cancel") for name, made in rows.items()} == {
        "우리가 보냄": [1, 2], "보낸 집의 교환": [1], "교환 중": [0, 1, 2], "골랐는데 형제가 교환 중": [0],
        "교환 중인 것을 고름": [0, 1], "모두 클레임": [0, 1], "클레임이 걸린 것을 고름": [1], "보낸 것을 고름": [1, 2],
        "추가구성을 이미 보냄": [0, 3]}
    assert all(_said(made[at])["last_error"] == answers[name][1]
               for name, made in rows.items() for at in _marked(made, "cancel"))
    assert "반품으로 처리" in answers["보낸 집의 교환"][1] and "진행 중인 교환" in answers["교환 중인 것을 고름"][1]
    assert "2건" in answers["추가구성을 이미 보냄"][1]
    assert "(추가구성을 이미 보냄-1, 추가구성을 이미 보냄-2)" in answers["추가구성을 이미 보냄"][1]


def test_잘못_고르거나_모르는_사유면_표시도_남기지_않는다(twin) -> None:
    rows = _plant("집", [BODY, ADDON])
    ask = {"link_id": rows[0].id, "reason": CODE}
    calls = [{**ask, "reason": code} for code in (None, "", "없는 코드")] + [
        {**ask, "product_order_ids": ids} for ids in ([], ["", " ", None], ["집-0", "남의 것", "집-1", "또 남"])] + [
        {**ask, "link_id": 999999}]
    seen = twin.same(_many("cancel_order"), DB, CLIENT, calls)

    said = [answer[1] for answer, _dirty in seen.result]
    assert {answer[0] for answer, _dirty in seen.result} == {"FulfillmentError"} and not seen.wire
    assert all("사유 코드" in text for text in said[:3]) and said[3] == said[4] == "대상 상품주문을 고르세요."
    assert said[5].endswith(": 남의 것, 또 남") and "999999" in said[6]
    assert [_said(row) for row in rows] == [{}, {}]


def test_사유와_시각은_다듬어_적는다(twin) -> None:
    rows = _plant("집", [BODY])
    seen = twin.same(OLD + "cancel_order", DB, CLIENT, link_id=rows[0].id, reason=f" {CODE.lower()} ", detail=LONG,
                     now=dt.datetime(2026, 9, 1, 2, 3), product_order_ids=[" 집-0 ", "집-0"], wire=_shop())
    assert seen.wire[-1]["json"] == {"cancelReason": CODE, "cancelDetailedReason": LONG[:500]}
    said = _said(rows[0])
    assert (said["canceled_at"], said["cancel_reason"]) == ("2026-09-01T02:03:00", CODE)
    assert said["cancel_detail"] == LONG[:500] and said["canceled_by"] is None


def test_보내기_바로_앞에서_보낼_줄만_한_번_더_본다(twin) -> None:
    """앞의 검사가 놓친 클레임을 막는 마지막 문이다. 형제까지 보면 남은 상품주문의 취소가 막힌다."""
    def refuse(_session: Any, _links: list, *, action: str, stamp: dt.datetime, scope: list) -> None:
        raise ValueError(f"{action} {stamp.isoformat()} {[row.external_id for row in scope]}")

    twin.swap(OLD + "_claim_guard", refuse)
    answers, _rows, asked = _cancel(twin, {"집": ([BODY, _row(claim="CANCEL_DONE"), ADDON], [0])})
    assert answers["집"][1] == f"cancel {STAMP} ['집-2', '집-0']" and asked == []


@pytest.mark.parametrize(("wire", "done", "marked", "passed"), [
    (_shop({"집-0": "거절"}), [1, 2], [0], []),
    (_shop({"집-0": "거절", "집-1": LONG, "집-2": "거절"}), [], [0, 1, 2], []),
    (_shop(cut=("집-2",)), [0, 1], [2], []),
    (_shop(cut=("집-0", "집-1", "집-2")), [], [0, 1, 2], []),
    (_shop({"집-0": LONG, "집-1": "거절"}, now={"집-0": "CANCEL_REQUEST", "집-1": "RETURN_REQUEST"}), [2], [1], [0]),
    (_shop({"집-0": "거절", "집-1": "거절"}, now={"집-0": "CANCEL_DONE", "집-1": "CANCELING"}), [2], [], [0, 1]),
    (_shop({"집-0": "거절"}, blind=True), [1, 2], [0], []),
    (_shop(reply={"data": {"모르는 칸": 1}}), [0, 1, 2], [], []),
], ids=["일부 거절", "모두 거절", "하나가 끊김", "모두 끊김", "고객이 먼저 요청", "거절된 것이 모두 고객 요청", "다시 묻지 못함", "모르는 모양"])
def test_취소에_네이버가_한_답대로_적는다(twin, wire, done, marked, passed) -> None:
    answers, rows, asked = _cancel(twin, {"집": ([BODY, ADDON, _row(_failed("cancel"))], None)}, wire)

    assert list(dict.fromkeys(asked)) == ["집-1", "집-0", "집-2"]
    assert [at for at, row in enumerate(rows["집"]) if _said(row).get("canceled_at")] == done
    assert _marked(rows["집"], "cancel") == marked and isinstance(answers["집"], tuple) == bool(marked)
    axes = {at: (row.triage_state or {}).get("cancel") for at, row in enumerate(rows["집"])}
    assert [at for at, axis in axes.items() if axis] == passed
    for at in passed:
        assert axes[at]["superseded_at"] == STAMP and axes[at]["superseded_our_reason"] == CODE
        assert _said(rows["집"][at]) == {} and 0 < len(axes[at]["superseded_note"]) <= 500


def test_뺀_줄도_실패로_세고_나머지는_보낸다(twin) -> None:
    houses = {"집": ([CLAIMED, BODY, BODY, _row(claim="RETURN_DONE"), _row(WHOLE)], None),
              "둘째": ([CLAIMED, BODY], None)}
    answers, rows, asked = _cancel(twin, houses, _shop({"집-2": "거절"}, now={"둘째-0": "CANCEL_REQUEST"}))

    assert asked == ["집-1", "집-2", "둘째-1"]
    assert _marked(rows["집"], "cancel") == [0, 2, 3] and _marked(rows["둘째"], "cancel") == [0]
    text = answers["집"][1]
    assert text.index("집-2: 거절") < text.index("집-0: 이미 취소") < text.index("집-3: 이미 취소")
    assert answers["둘째"][0] == "FulfillmentError" and _said(rows["둘째"][1])["canceled_at"] == STAMP


def test_긴_오류_글은_500자까지_적는다(twin) -> None:
    class Broken:
        def request_cancel_product_order(self, _pid: str, **_body: Any) -> None:
            raise RuntimeError(LONG)

        def get_product_orders(self, _ids: list[str]) -> list:
            return []

        def confirm_place_orders(self, _ids: list[str]) -> None:
            raise RuntimeError(LONG)

    cancel, confirm = _plant("취소", [BODY]), _plant("확인", [BODY])
    twin.same(OLD + "cancel_order", DB, Broken(), link_id=cancel[0].id, reason=CODE, error="FulfillmentError")
    assert _said(cancel[0])["last_error"] == LONG[:500]
    seen = twin.same(OLD + "confirm_place_order", DB, Broken(), link_id=confirm[0].id, error="FulfillmentError")
    assert _said(confirm[0])["last_error"] == LONG[:500] and str(seen.error).endswith(LONG)
    assert isinstance(seen.error.__cause__, RuntimeError)


def test_취소를_다시_누르면_남은_것만_보낸다(twin) -> None:
    rows = _plant("집", [BODY, BODY])
    state = {"부른 수": 0}

    def answer(method: str, path: str, sent: dict) -> Any:
        if path.endswith("/claim/cancel/request"):
            state["부른 수"] += 1
            return _shop({"집-1": "거절"} if state["부른 수"] % 3 == 2 else {})(method, path, sent)
        return _shop()(method, path, sent)

    seen = twin.same(_many("cancel_order"), DB, CLIENT, [{"link_id": rows[0].id, "reason": CODE}] * 3, wire=answer)

    first, second, third = [answer for answer, _dirty in seen.result]
    assert _canceled_calls(seen) == ["집-0", "집-1", "집-1"] and "집-1: 거절" in first[1]
    assert (second["canceled"], second["skipped"]) == (["집-1"], ["집-0"])
    assert (third["canceled"], third["skipped"]) == ([], ["집-0", "집-1"])


# ---- 발주확인 ----


def _asked(sent: dict[str, Any]) -> list[str]:
    return (sent.get("json") or {}).get("productOrderIds", [])


def _centre(refused: dict[str, str] | None = None, *, cut: bool = False,
            reply: Any = None) -> Callable[[str, str, dict], Any]:
    """발주확인을 받는 네이버. ``refused`` 에 든 번호만 거절한다."""
    no = refused or {}

    def answer(_method: str, path: str, sent: dict) -> Any:
        if path.endswith("/oauth2/token"):
            return None
        if cut:
            raise ConnectionError("연결이 끊겼습니다")
        ids = _asked(sent)
        return reply or {"data": {
            "successProductOrderIds": [pid for pid in ids if pid not in no],
            "failProductOrderInfos": [{"productOrderId": pid, "message": no[pid]} for pid in ids if pid in no]}}
    return answer


def _confirm(twin: Any, houses: dict[str, list[dict]], wire: Any = None,
             **options: Any) -> tuple[dict[str, Any], dict[str, list], list[list[str]]]:
    rows = {name: _plant(name, made) for name, made in houses.items()}
    seen = twin.same(_many("confirm_place_order"), DB, CLIENT,
                     [{"link_id": made[0].id, **options} for made in rows.values()], wire=wire or _centre())
    assert all(dirty == 0 for _answer, dirty in seen.result)
    return (dict(zip(rows, [answer for answer, _dirty in seen.result], strict=True)), rows,
            [_asked(sent) for sent in seen.wire if _asked(sent)])


def test_확인할_줄만_골라_본품부터_보낸다(twin) -> None:
    houses = {
        "추가구성이 앞": [ADDON, BODY, ADDON, BODY],
        "일부는 확인함": [_row(CONFIRMED), _row(place=" ok "), BODY],
        "부분 취소가 섞임": [_row(PARTIAL, claim="CANCEL_DONE"), BODY],
        "앞서 거절됨": [_row(_failed("confirm"), sync="COLLECTED"), _row(_failed("dispatch", **CONFIRMED))],
        "모두 확인함": [_row(_failed("confirm", **CONFIRMED)), _row(_failed("return"), place="OK"), _row(CONFIRMED)],
        "빈 실패 글": [_row(_failed("confirm", "  ", **CONFIRMED))],
    }
    answers, rows, asked = _confirm(twin, houses, actor_user_id=7)

    assert {name: (_tails(answer["confirmed"]), _tails(answer["skipped"])) for name, answer in answers.items()} == {
        "추가구성이 앞": ([1, 3, 0, 2], []), "일부는 확인함": ([2], [0, 1]), "부분 취소가 섞임": ([1], [0]),
        "앞서 거절됨": ([0], [1]), "모두 확인함": ([], [0, 1, 2]), "빈 실패 글": ([], [0])}
    assert asked == [answer["confirmed"] for answer in answers.values() if answer["confirmed"]]
    assert _said(rows["앞서 거절됨"][0]) == {"place_confirmed_at": STAMP, "place_confirmed_by": 7, **CLEARED}
    assert rows["앞서 거절됨"][0].place_order_status == "OK" and rows["부분 취소가 섞임"][0].place_order_status is None
    # 이미 확인한 줄에 남은 옛 실패는 다시 보낼 일이 없어 여기서 지운다.
    assert _said(rows["앞서 거절됨"][1]) == _said(rows["모두 확인함"][0]) == {**CONFIRMED, **CLEARED}
    assert _said(rows["모두 확인함"][1]) == CLEARED and _said(rows["빈 실패 글"][0])["last_error"] == "  "


def test_확인하면_안_되는_집은_네이버를_부르지_않는다(twin) -> None:
    houses = {
        "클레임": [BODY, CLAIMED, _row(PARTIAL, claim="CANCEL_DONE")],
        "집을 취소": [BODY, _row(WHOLE)],
        "취소가 실패": [BODY, _row(_failed("cancel"))],
        "수집이 덜 됨": [BODY, _row(sync="FAILED")],
        "클레임과 수집": [CLAIMED, _row(sync="FAILED")],
        "취소와 수집": [_row(WHOLE), _row(sync="FAILED")],
    }
    answers, rows, asked = _confirm(twin, houses)

    assert asked == [] and {answer[0] for answer in answers.values()} == {"FulfillmentError"}
    assert {name: _marked(made, "confirm") for name, made in rows.items()} == {
        "클레임": [0, 1], "집을 취소": [0, 1], "취소가 실패": [0], "수집이 덜 됨": [0, 1], "클레임과 수집": [0, 1],
        "취소와 수집": [0, 1]}
    assert "걸린 주문" in answers["클레임과 수집"][1] and "취소한 주문" in answers["취소와 수집"][1]
    assert not any(_said(row).get("place_confirmed_at") for made in rows.values() for row in made)


@pytest.mark.parametrize(("wire", "done", "marked"), [
    (_centre({"집-1": "거절"}), [0], [1]),
    (_centre({"집-0": "거절", "집-1": "둘째 거절"}), [], [0, 1]),
    (_centre(cut=True), [], [0, 1]),
    (_centre(reply=(400, {"code": "BAD", "message": LONG})), [], [0, 1]),
    (_centre(reply={"data": {"모르는 칸": 1}}), [0, 1], []),
], ids=["일부 거절", "모두 거절", "부르다 끊김", "네이버가 오류로 답함", "모르는 모양"])
def test_발주확인에_네이버가_한_답대로_적는다(twin, wire, done, marked) -> None:
    answers, rows, asked = _confirm(twin, {"집": [_row(_failed("confirm")), BODY, _row(CONFIRMED)]}, wire)

    assert asked and all(ids == ["집-0", "집-1"] for ids in asked)
    assert [at for at, row in enumerate(rows["집"]) if _said(row).get("place_confirmed_at") == STAMP] == done
    assert [at for at, row in enumerate(rows["집"]) if row.place_order_status == "OK"] == done
    assert _marked(rows["집"], "confirm") == marked and isinstance(answers["집"], tuple) == bool(marked)


def test_발주확인을_다시_누르면_남은_것만_보낸다(twin) -> None:
    rows = _plant("집", [BODY, BODY])
    replies = iter([{"집-1": "거절"}, {}] * 2)

    def answer(method: str, path: str, sent: dict) -> Any:
        return None if path.endswith("/oauth2/token") else _centre(next(replies))(method, path, sent)

    calls = [{"link_id": rows[0].id, "now": dt.datetime(2026, 9, day)} for day in (1, 2, 3)] + [{"link_id": 999999}]
    seen = twin.same(_many("confirm_place_order"), DB, CLIENT, calls, wire=answer)

    assert [_asked(sent) for sent in seen.wire if _asked(sent)] == [["집-0", "집-1"], ["집-1"]]
    first, second, third, lost = [answer for answer, _dirty in seen.result]
    assert "집-1: 거절" in first[1] and "999999" in lost[1]
    assert second == {"confirmed": ["집-1"], "skipped": ["집-0"]}
    assert third == {"confirmed": [], "skipped": ["집-0", "집-1"]}
    assert [_said(row)["place_confirmed_at"][:10] for row in rows] == ["2026-09-01", "2026-09-02"]


def test_남기는_로그가_같다(twin, caplog) -> None:
    """화면에 남지 않는 일은 로그로만 알 수 있다."""
    with caplog.at_level(logging.INFO):
        _cancel(twin, {"취소": ([BODY, BODY, BODY, BODY], None), "취소됨": ([_row(WHOLE)], None), "하나": ([BODY], None)},
                _shop({"취소-0": "거절", "취소-1": "거절"}, cut=("취소-2",), now={"취소-0": "CANCEL_REQUEST"}))
        _confirm(twin, {"확인": [BODY], "거절": [BODY], "확인됨": [_row(CONFIRMED)]}, _centre({"거절-0": "거절"}))
        _confirm(twin, {"끊김": [BODY]}, _centre(cut=True))
        rows = _plant("실패", [_row(_failed("confirm")), _row(_failed("return"))])
        twin.same(_many("clear_failure"), DB, None, [{"link_id": rows[0].id}] * 2)
        twin.same(OLD + "_clear_settled_failures", rows, approve_action="return-approve", stamp=dt.datetime(2026, 9, 1))
    # 새 코드도 옛 로거 이름을 쓰므로 어느 파일이 남겼는지로 가른다.
    said = [(row.name, row.levelname, row.getMessage(), row.filename) for row in caplog.records if row.name.endswith(".fulfillment")]
    old = [one[:3] for one in said if one[3] == "fulfillment.py"]
    new = [one[:3] for one in said if one[3] in ("cancel.py", "place_order.py")]
    assert old == new and len(new) == 10


# ---- 실패 표시 지우기 ----


def test_확인한_실패만_지운다(twin) -> None:
    houses = {
        "같은 작업만": [_row(_failed("confirm", "하나", **CONFIRMED)), _row(_failed(" CONFIRM ")), _row(_failed("return")), BODY],
        "작업 이름이 없음": [_row(_failed(None)), _row(_failed("confirm")), _row(_failed("dispatch"))],
        "반품 실패": [_row(_failed("return")), _row(_failed("confirm"))],
        "기준 줄은 멀쩡": [BODY, _row(_failed("confirm")), _row(_failed("cancel", "  "))],
    }
    rows = {name: _plant(name, made) for name, made in houses.items()}
    calls = [{"link_id": made[0].id, "actor_user_id": 7} for made in rows.values()] + [
        {"link_id": str(rows["기준 줄은 멀쩡"][1].id), "now": dt.datetime(2026, 9, 1)}, {"link_id": 999999}]
    seen = twin.same(_many("clear_failure"), DB, None, calls)

    answers = [answer for answer, dirty in seen.result if dirty == 0]
    ids = {name: [row.id for row in made] for name, made in rows.items()}
    assert answers[:5] == [
        {"cleared": 2, "kept": 1, "action": "confirm", "link_ids": ids["같은 작업만"][:2]},
        {"cleared": 2, "kept": 1, "action": "confirm", "link_ids": ids["작업 이름이 없음"][:2]},
        {"cleared": 1, "kept": 1, "action": "return", "link_ids": ids["반품 실패"][:1]},
        {"cleared": 0, "kept": 1, "action": "", "link_ids": []},
        {"cleared": 1, "kept": 0, "action": "confirm", "link_ids": [ids["기준 줄은 멀쩡"][1]]}]
    assert answers[5][0] == "FulfillmentError"
    assert _said(rows["같은 작업만"][0]) == {
        **CONFIRMED, **CLEARED, "last_error_cleared": "하나", "last_error_cleared_action": "confirm",
        "failure_cleared_at": STAMP, "failure_cleared_reason": "human-ack", "failure_cleared_by": 7}


def test_승인이_끝나면_같은_일의_실패만_내린다(twin) -> None:
    actions = ["cancel", "cancel-approve", "return", "return-approve", "confirm", None]
    rows = _plant("집", [*(_row(_failed(action)) for action in actions), BODY])

    def each(function: Callable) -> Callable:
        return lambda _session, given, stamp: [
            function(given, approve_action=action, stamp=stamp)
            for action in ("return-reject", "cancel-approve", "return-approve")]

    old, new = pair(OLD + "_clear_settled_failures")
    seen = twin.same((each(old), each(new)), DB, rows, dt.datetime(2026, 9, 1))

    assert seen.result == [[], [rows[0].id, rows[1].id], [rows[2].id, rows[3].id]]
    assert [_said(row).get("failure_cleared_reason") for row in rows] == [
        "cancel-approved", "cancel-approved", "return-approved", "return-approved", None, None, None]
    assert _said(rows[4])["last_error"] == "옛 거절"


# ---- 보낼 대상 미리 보기 ----

PLANNED = [
    [BODY, ADDON], [CLAIMED, BODY, ADDON], [_row(SENT), _row(SENT, addon=True), _row(sent=SENT_AT)],
    [_row(PARTIAL), _row(SENT, returned=True), _row(SENT), ADDON], [BODY, _row(SENT, addon=True)],
    [_row(SENT), ADDON, _row(SENT, addon=True, claim="RETURN_REQUEST")], [_row(goods=None), _row(PARTIAL, addon=True)],
    [_row(SENT, claim="CANCEL_DONE"), _row(PARTIAL, claim="EXCHANGE_REQUEST"), SWAPPING],
    [_row(PARTIAL), _row(SENT, returned=True)], [_row(SENT, addon=True), ADDON],
]
PICKS: list[Any] = [None, [], ["", None], ["집-0"], ["집-1", " 집-0 ", "집-1"], ["집-2", "집-0"], ["집-1"],
                    ["집-0", "없음", "집-1", "또 없음"]]


@pytest.mark.parametrize("action", ["cancel", "return"])
@pytest.mark.parametrize("house", range(len(PLANNED)))
def test_보낼_대상을_미리_보여_준다(twin, house, action) -> None:
    rows = _plant("집", PLANNED[house])

    def each(function: Callable) -> Callable:
        return lambda given: [function(given, action=action, product_order_ids=picked) for picked in PICKS]

    old, new = pair(OLD + "plan_claim_scope")
    plans = twin.same((each(old), each(new)), rows).result

    assert all(plan["ok"] == (not plan["message"]) for plan in plans)
    assert plans[-1]["unknown"][-1] == "또 없음" and plans[1]["message"] == plans[2]["message"] == "대상 상품주문을 고르세요."
    if (house, action) == (0, "cancel"):
        assert plans[3]["todo"] == ["집-1", "집-0"] and plans[3]["auto_added"] == ["집-1"]
        assert [row["external_id"] for row in plans[3]["rows"]] == ["집-1", "집-0"]
    if (house, action) == (4, "cancel"):
        assert plans[3]["gap"] == ["집-1"] and "먼저 처리하라고" in plans[3]["message"]


def test_줄마다_보낼_수_없는_까닭(twin) -> None:
    rows = _plant("집", [BODY, _row(SENT), _row(PARTIAL), CLAIMED, _row(SENT, returned=True), _row(SENT, claim="RETURN_DONE")])

    def each(function: Callable) -> Callable:
        return lambda given: [[function(row, action)[1] for row in given] for action in ("cancel", "return")]

    old, new = pair(OLD + "_claim_row_reason")
    assert twin.same((each(old), each(new)), rows).result == [
        ["", "dispatched", "canceled_ours", "claim", "dispatched", "dispatched"],
        ["not_dispatched", "", "not_dispatched", "not_dispatched", "return_requested", "claim"]]


def test_아직_저장하지_않은_줄과_모르는_일() -> None:
    unsaved = fresh(lambda _side: ExternalOrderLink(channel="NAVER", external_id="집-0", external_order_no="집"))
    plan = same_answer(OLD + "plan_claim_scope", [unsaved], action="cancel", product_order_ids=None).result
    assert plan["rows"][0]["link_id"] == 0 and plan["todo"] == ["집-0"]
    same_answer(OLD + "plan_claim_scope", [], action="confirm", product_order_ids=None, error="ValueError")
    assert same_answer(OLD + "_normalize_product_order_ids", [1, " 1", "", None, 0, "2"]).result == ["1", "0", "2"]
