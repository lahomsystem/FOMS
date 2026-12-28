"""나눠 시공 주문 — 도면 카드 길로 앞 날 몫 제작 완료(설계서 2026-12-17-split-date-production §8-2 · §13, F6).

되돌리면 실패: 6385 꼴(제품 넷은 앞 날 · 둘은 뒷 날)에서 앞 날 도면 검수를 모두 끝내도 쓰기 응답에 ``date_ready`` 가 없음 ·
검수 카드 [제작 완료] 재료(``card_finish``)에 날이 없음 · 화면이 주문 통째가 준비될 때만 "제작 완료할까요?"를 엶.
마지막 날 몫은 지금처럼 주문 통째 제작 완료(``order_ready``)로 간다.
음성 대조군 — 나눔이 아닌 주문(같은 꼴 · 제품이 모두 같은 날)과 스위치를 끈 6385 꼴은 쓰기 응답 칸이 지금과 똑같고 재료도 그대로다.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order
from tests.domains.test_production_date_split_sheet import A, B, UIDS, split_6385
from tests.support import production_words_complete as complete_words
from tests.support.production_factory_seed import factory_user, put_mark
from tests.support.production_part_claim_seed import fresh, login, make_order, mark
from tests.support.production_roles import BEFORE_LAST

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"
SYNC = "/api/production/part-marks"
JS = Path(__file__).resolve().parents[2] / "static" / "js" / "production"
#: 나눔이 아닌 주문의 검수 완료 응답 칸(지금 그대로 — 새 칸이 붙으면 안 된다).
PLAIN_KEYS = {"mark", "order_step", "changed", "run_started", "run_cancelled", "order_ready", "factory_ready",
              "joined_late", "notice", "proxied", "holders_before"}


def _label(day: str) -> str:
    return f"{int(day[5:7])}/{int(day[8:10])}"


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐


@pytest.fixture
def insp():
    return factory_user("윤검수", part="inspect")


def _ready_before_inspect(seed, who) -> None:
    """재단 · 조립을 모든 장에 완료로 심는다(검수 순서 막힘을 비킨다 — 엣지는 보기 전용)."""
    for j in range(len(seed.keys)):
        for part in BEFORE_LAST:
            put_mark(seed, j, part, "DONE", who)


def _inspect(client, seed, j: int) -> dict:
    """검수 한 장 맡기 → 완료(진짜 카드 쓰기 API) — 완료 응답의 data."""
    assert mark(client, seed, j, "inspect", "take", "none").status_code == 200
    resp = mark(client, seed, j, "inspect", "done", "need")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _finish(client, oid: int):
    resp = client.get(SYNC, query_string={"order_ids": str(oid), "since": "2000-01-01T00:00:00"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()["data"]["finish"][str(oid)]


def test_6385_앞_날_검수를_모두_끝내면_date_ready_와_날짜_재료(client, insp):
    seed = split_6385()
    _ready_before_inspect(seed, insp)
    login(client, insp)
    for j in range(3):
        data = _inspect(client, seed, j)
        assert "date_ready" not in data and data["order_ready"] is None  # 앞 날 몫이 아직 남음
    assert _finish(client, seed.id) is None
    data = _inspect(client, seed, 3)  # 앞 날 제품 넷의 마지막 도면
    assert data["date_ready"] == {"order_id": seed.id, "date": A}
    assert data["order_ready"] is None and data["factory_ready"] is None  # 주문 통째는 아직(뒷 날 둘)
    assert _finish(client, seed.id) == {"order_id": seed.id, "factory": None, "date": A, "sheets": 4,
                                        "run": f"{_label(A)} 제작 완료"}
    # 화면이 고른 대로 날짜 완료 API — 앞 날이라 생산 그대로
    resp = client.post(f"/api/orders/{seed.id}/production/date-done", json={"date": A, "done": True})
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["data"]["final"] is False
    assert fresh(seed.id).erp_stage_code == "PRODUCTION"
    assert _finish(client, seed.id) is None  # 끝낸 날은 다시 안 묻는다


def test_6385_마지막_날_몫은_지금처럼_주문_통째_제작_완료(client, insp):
    seed = split_6385()
    _ready_before_inspect(seed, insp)
    login(client, insp)
    for j in range(4):
        _inspect(client, seed, j)
    assert client.post(f"/api/orders/{seed.id}/production/date-done", json={"date": A, "done": True}).status_code == 200
    assert "date_ready" not in _inspect(client, seed, 4)
    data = _inspect(client, seed, 5)  # 뒷 날(마지막) 몫의 마지막 도면
    assert "date_ready" not in data
    assert data["order_ready"] == {"order_id": seed.id}
    assert _finish(client, seed.id) == {"order_id": seed.id, "factory": None, "sheets": 6, "run": complete_words.COMPLETE}


def test_뒷_날을_먼저_끝내도_마지막_날은_날짜_묻기가_아니다(client, insp):
    seed = split_6385()
    _ready_before_inspect(seed, insp)
    login(client, insp)
    assert "date_ready" not in _inspect(client, seed, 4)
    assert "date_ready" not in _inspect(client, seed, 5)  # 마지막 날 묶음은 date_ready 를 안 준다
    assert _finish(client, seed.id) is None


def _plain_order():
    """음성 대조군 — 6385 와 같은 도면 여섯 장 · 제품 여섯, 제품이 모두 같은 날(나눔 아님)."""
    seed = split_6385()
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    sd["items"] = [{**item, "construction_date": A} for item in sd["items"]]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return seed


@pytest.mark.parametrize("shape", ["same_day", "flag_off", "plain"])
def test_음성_대조군_나눔이_아니면_응답과_재료가_지금_그대로(client, insp, monkeypatch, shape):
    if shape == "flag_off":
        monkeypatch.setenv(FLAG, "0")
    seed = {"same_day": _plain_order, "flag_off": split_6385, "plain": lambda: make_order(6)}[shape]()
    _ready_before_inspect(seed, insp)
    login(client, insp)
    for j in range(5):
        data = _inspect(client, seed, j)
        assert set(data) == PLAIN_KEYS, sorted(set(data) ^ PLAIN_KEYS)
        assert data["order_ready"] is None
    assert _finish(client, seed.id) is None  # 앞 날 넷이 끝나도 날짜 재료 없음
    data = _inspect(client, seed, 5)
    assert set(data) == PLAIN_KEYS and data["order_ready"] == {"order_id": seed.id}
    assert _finish(client, seed.id) == {"order_id": seed.id, "factory": None, "sheets": 6, "run": complete_words.COMPLETE}


def test_화면은_date_ready_로도_묻고_날짜_완료_API_로_보낸다():
    parts = (JS / "foms-production-parts.js").read_text(encoding="utf-8")
    finish = (JS / "foms-production-parts-finish.js").read_text(encoding="utf-8")
    assert "(data.order_ready || fac || (data.date_ready && p.date))" in parts
    assert "pend.date = dr && dr.date && !data.order_ready && !fac ? dr.date : null;" in finish
    assert f"pending.run = dayLabel(pending.date) + ' {complete_words.COMPLETE}';" in finish  # 실행 단추 [12/16 제작 완료]
    assert "label: day + ' 제품'" in finish  # 창 제목 "12/16 제품 제작 완료할까요?"
    assert "/production/date-done" in finish
    for name in ("foms-production-parts.js", "foms-production-parts-finish.js"):
        assert len((JS / name).read_text(encoding="utf-8").splitlines()) <= 300, name


def test_시드_꼴_확인():
    assert len(UIDS) == 6 and A < B
