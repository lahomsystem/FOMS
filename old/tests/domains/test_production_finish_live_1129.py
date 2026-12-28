"""다른 검수 직원이 마지막 장을 끝내면 내 카드에도 [제작 완료]가 바로(사장님 2026-11-29 답 78 "남은 작은 것 고치기" 첫째).

예전: 검수 파트 계정의 완료 검수 카드 [제작 완료](``finish_offer.card_finish`` — 판이 그릴 때만)는 30초 받아 오기에 실리지 않아, 다른 검수
직원이 마지막 장을 끝내면 내 화면에는 [다시 받기] 전까지 단추가 안 생겼고, 그사이 다른 장이 완료 취소돼도 단추가 남았다.

이제(``GET /api/production/part-marks`` 의 ``finish``):
* 검수 파트 계정만 · 이번 받기에 표시 줄이 바뀌었거나 막힘을 새로 계산한 주문만 — 값은 판과 같은 ``card_finish`` 그대로(재료 또는 None).
  주문 통째 막힘(보류 · 도면 고치는 중 · 생산 단계 아님)이면 None.
* 화면(parts-sync.js)은 받은 값으로 그 주문 검수 카드에 단추를 넣고 뺀다 — 카드 키 그대로, 다시 받기 0번.
* 쿼리: 바뀐 주문이 없는 받기 · 검수 아닌 계정 = 그대로. 표시 줄이 바뀐 받기(검수 계정) = +2(그 주문 JSON · 표시 줄 전부),
  막힘을 새로 계산한 받기면 주문 JSON 은 그 읽기와 한 번에(+1).

되돌리면 실패: 응답에 ``finish`` 가 없음 · 마지막 장 뒤에도 None · 완료 취소 · 보류 · 제작 완료 뒤에도 재료가 남음 · 검수 아닌 계정에 값 ·
쿼리 수가 바뀜 · JS 가 받은 값으로 단추를 안 넣거나 안 뺌. 이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import re
from html import unescape

from sqlalchemy import event

from db import engine
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from tests.domains.test_production_multi_holder_board import _act, _card, _node, _page, cohort  # noqa: F401
from tests.support import production_words_complete as complete_words
from tests.support.production_factory_seed import PART_NONE, factory_user, mixed_order, put_mark
from tests.support.production_part_claim_seed import login, make_order, mark

SYNC = "/api/production/part-marks"
PAST = "2000-01-01T00:00:00"
FUTURE = "2100-01-01T00:00:00"  # 바뀐 표시 줄 0 — 평소 받기
DONE3 = PRODUCTION_PART_KEYS[:-1]


def _sync(client, oid: int, since: str = PAST) -> dict:
    resp = client.get(SYNC, query_string={"order_ids": str(oid), "since": since})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


def _counted(client, oid: int, since: str = PAST) -> tuple[dict, int]:
    seen: list[str] = []

    def _before(conn, cursor, statement, params, context, executemany):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", _before)
    try:
        body = _sync(client, oid, since)
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return body["data"], len(seen)


def _done(client, who, seed, j: int) -> dict:
    """검수 한 장 맡기 → 완료(진짜 카드 쓰기 API)."""
    login(client, who)
    assert mark(client, seed, j, "inspect", "take", "none").status_code == 200
    resp = mark(client, seed, j, "inspect", "done", "need")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def _board_finish(client, who, key: str):
    """판이 그린 카드의 ``data-pp-finish``(없으면 None)."""
    found = re.search(r'data-pp-finish="([^"]+)"', _card(_page(client, who), key))
    return json.loads(unescape(found.group(1))) if found else None


def _ready(oid: int, sheets: int = 2) -> dict:
    return {"order_id": oid, "factory": None, "sheets": sheets, "run": complete_words.COMPLETE}


def test_다른_검수_직원이_마지막_장을_끝내면_받아_오기에_생기고_완료_취소하면_사라진다(client, cohort) -> None:  # noqa: F811
    han, kang = factory_user("한검수", part="inspect"), factory_user("강검수", part="inspect")
    seed = make_order(2, steps_done=DONE3)
    _done(client, han, seed, 0)
    login(client, han)
    assert _sync(client, seed.id)["data"]["finish"] == {str(seed.id): None}  # 검수 한 장 남음 — 아직
    _done(client, kang, seed, 1)  # 남이 마지막 장
    login(client, han)
    got = _sync(client, seed.id)["data"]["finish"]
    assert got == {str(seed.id): _ready(seed.id)}
    assert got[str(seed.id)] == _board_finish(client, han, seed.keys[0])  # 판이 그리는 값과 같은 판정 하나
    login(client, kang)
    assert mark(client, seed, 1, "inspect", "undo", "done").status_code == 200  # 그 장 완료 취소
    login(client, han)
    assert _sync(client, seed.id)["data"]["finish"] == {str(seed.id): None}
    assert _board_finish(client, han, seed.keys[0]) is None


def test_보류하면_없어지고_풀면_다시_생긴다_제작_완료되면_없어진다(client, cohort) -> None:  # noqa: F811
    han, kang = factory_user("한검수", part="inspect"), factory_user("강검수", part="inspect")
    lead = factory_user("박반장", lead=True)
    seed = make_order(2, steps_done=DONE3)
    _done(client, han, seed, 0)
    _done(client, kang, seed, 1)
    login(client, han)
    assert _sync(client, seed.id, FUTURE)["data"]["finish"] == {str(seed.id): _ready(seed.id)}  # 막힘 첫 계산(표시 줄 0)
    assert _sync(client, seed.id, FUTURE)["data"]["finish"] == {}  # 바뀐 것 없는 평소 받기 = 안 실음(화면 값 그대로)
    login(client, lead)
    assert client.post(f"/api/orders/{seed.id}/production/hold", json={"active": True, "reason": "자재 기다림"}).status_code == 200
    login(client, han)
    held = _sync(client, seed.id, FUTURE)["data"]
    assert held["blocks"][str(seed.id)]["all"]["kind"] == "hold" and held["finish"] == {str(seed.id): None}
    login(client, lead)
    assert client.post(f"/api/orders/{seed.id}/production/hold", json={"active": False}).status_code == 200
    login(client, han)
    assert _sync(client, seed.id, FUTURE)["data"]["finish"] == {str(seed.id): _ready(seed.id)}
    login(client, lead)
    assert client.post(f"/api/orders/{seed.id}/production/complete", json={}).status_code == 200
    login(client, han)
    done = _sync(client, seed.id, FUTURE)["data"]
    assert done["blocks"][str(seed.id)]["all"]["code"] == "NOT_IN_PRODUCTION" and done["finish"] == {str(seed.id): None}


def test_섞인_주문은_내_공장_재료만(client, cohort) -> None:  # noqa: F811
    one, two = factory_user("한검수", part="inspect"), factory_user("강검수", factory=2, part="inspect")
    other = factory_user("오검수", factory=2, part="inspect")
    seed = mixed_order(3, f2=(2,))
    for part in DONE3:
        put_mark(seed, 2, part, "DONE", other)
    put_mark(seed, 2, "inspect", "DONE", other)  # 2공장 장을 남(오검수)이 다 끝냄 · 1공장 장은 아직
    login(client, two)
    got = _sync(client, seed.id)["data"]["finish"][str(seed.id)]
    assert got is not None and got["factory"] == 2 and got["run"] == f"2공장 {complete_words.COMPLETE}"
    assert got == _board_finish(client, two, seed.keys[2])
    login(client, one)
    assert _sync(client, seed.id)["data"]["finish"] == {str(seed.id): None}


def test_검수_아닌_계정은_싣지_않고_쿼리도_그대로(client, cohort) -> None:  # noqa: F811
    han = factory_user("한검수", part="inspect")
    seed = make_order(2, steps_done=DONE3)
    _done(client, han, seed, 0)
    _done(client, han, seed, 1)
    for who in (factory_user("박반장", lead=True), factory_user("김재단", part="cut"),
                factory_user("정관리", role="ADMIN", team=None)):
        login(client, who)
        _sync(client, seed.id)  # 세션 첫 요청 · 막힘 캐시 채우기
        data, n = _counted(client, seed.id)
        assert data["finish"] == {} and len(data["marks"]) == 2, who.name
        assert n == 2, (who.name, n)  # 로그인 사용자 · 주문 ⟕ 표시 줄 — 고치기 전과 같다


def test_검수_계정_쿼리_수(client, cohort) -> None:  # noqa: F811
    han = factory_user("한검수", part="inspect")
    seed = make_order(2, steps_done=DONE3)
    _done(client, han, seed, 0)
    _done(client, han, seed, 1)
    login(client, han)
    cold, n_cold = _counted(client, seed.id)  # 막힘 캐시 빔 + 표시 줄 바뀜: 주문 JSON 은 막힘 읽기와 한 번에
    assert n_cold == 4 and cold["finish"] == {str(seed.id): _ready(seed.id)}  # 사용자 · 주문⟕표시 · 주문 JSON · 표시 줄 전부(전 3)
    warm, n_warm = _counted(client, seed.id)  # 캐시 참 + 표시 줄 바뀜
    assert n_warm == 4 and warm["finish"] == cold["finish"]  # 사용자 · 주문⟕표시 · 주문 JSON · 표시 줄 전부(전 2)
    idle, n_idle = _counted(client, seed.id, FUTURE)  # 바뀐 것 없는 평소 받기
    assert n_idle == 2 and idle["finish"] == {}  # 고치기 전과 같다


def _has_finish(shape: list) -> list[str]:
    out: list[str] = []
    for node in shape:
        if node.get("act") == "finish":
            out.append(node["text"])
        out += _has_finish(node.get("kids") or [])
    return out


def test_JS_받아_오기가_받은_값으로_단추를_넣고_뺀다_카드_키_그대로(client, cohort, tmp_path) -> None:  # noqa: F811
    han, kang = factory_user("한검수", part="inspect"), factory_user("강검수", part="inspect")
    seed = make_order(2, steps_done=DONE3)
    _done(client, han, seed, 0)
    login(client, kang)
    assert mark(client, seed, 1, "inspect", "take", "none").status_code == 200
    page = tmp_path / "han.html"
    page.write_text(_page(client, han, PART_NONE), encoding="utf-8")  # 강검수가 아직 작업 중일 때 연 한검수 화면
    login(client, kang)
    assert mark(client, seed, 1, "inspect", "done", "need").status_code == 200  # 강검수가 마지막 장 [검수 완료]만
    login(client, han)
    ready = _sync(client, seed.id)
    assert ready["data"]["finish"] == {str(seed.id): _ready(seed.id)}
    login(client, kang)
    assert mark(client, seed, 1, "inspect", "undo", "done").status_code == 200
    login(client, han)
    gone = _sync(client, seed.id)
    assert gone["data"]["finish"] == {str(seed.id): None}
    steps = [{"do": "card", "key": seed.keys[0]}, {"do": "card", "key": seed.keys[1]}, {"do": "sync"},
             {"do": "card", "key": seed.keys[0]}, {"do": "card", "key": seed.keys[1]}, {"do": "sync"},
             {"do": "card", "key": seed.keys[0]}, {"do": "card", "key": seed.keys[1]}]
    res = _node(page, {"sync": True, "gets": [ready, gone], "steps": steps})
    out = res["out"]
    before, mid, after = (out[0]["card"], out[1]["card"]), (out[3]["card"], out[4]["card"]), (out[6]["card"], out[7]["card"])
    assert [_has_finish(c["act"]) for c in before] == [[], []]  # 열 때는 강검수 작업 중 — 단추 없음
    assert (mid[0]["state"], mid[1]["state"]) == ("done", "done")
    assert [_has_finish(c["act"]) for c in mid] == [[complete_words.COMPLETE], [complete_words.COMPLETE]]  # 다시 받기 없이 생김(두 장 다 — 판과 같은 꼴)
    assert [_has_finish(c["act"]) for c in after] == [[], []]  # 완료 취소 뒤 사라짐
    assert [c["key"] for c in before + mid + after] == [seed.keys[0], seed.keys[1]] * 3  # 카드 키 그대로
    assert [c["method"] for c in res["calls"]] == ["GET", "GET"]  # 받아 오기 둘뿐(쓰기 · 다시 받기 0)
    # 받은 뒤 칸 = 같은 때 서버가 그린 칸(되돌릴 수 있는 내 장 [검수 완료 취소][제작 완료] · 남의 장 [완료 글][제작 완료])
    login(client, kang)
    assert mark(client, seed, 1, "inspect", "take", "none").status_code == 200
    assert mark(client, seed, 1, "inspect", "done", "need").status_code == 200
    board = _page(client, han, PART_NONE)
    for j, card in enumerate(mid):
        assert _has_finish(card["act"]) == [complete_words.COMPLETE] and f'data-pp-act="finish">{complete_words.COMPLETE}</button>' in _act(_card(board, seed.keys[j]))
