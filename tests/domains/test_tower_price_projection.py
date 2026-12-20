"""모바일 홈 달력 시공 금액 — 얇은 문서로 읽어도 금액이 한 글자도 다르지 않다는 계약 (설계서 2026-12-19 3절).

지키는 것은 넷이다.

1. 금액 함수가 읽는 칸이 모두 :data:`TOWER_PRICE_SD_SPEC` 안에 있다(칸 하나를 빼면 깨진다).
2. 옛 길(문서 통째) · 새 길(얇은 문서)의 네 반환값(날짜별 금액 · 기간 합 · 칸 금액 · 이달 발주 합)이 같다.
3. 쿼리 수가 주문 수와 상관없이 4번으로 일정하다.
4. 시공 일정 짝이 하나도 없으면 DB 연결에 손대지 않는다.

SQL 이 만든 얇은 문서가 파이썬이 만든 것과 같다는 증명은 PG 레인
(``tests/postgres/test_tower_price_projection_pg.py``)이 맡는다.
"""
from __future__ import annotations

import copy

import foms.services.orders.dashboard_control_tower as ct
from db import db_session
from foms.services import settlement_source as ss
from tests.domains.settlement_source_helpers import spec_without, uncovered_reads
from tests.domains.tower_price_helpers import (
    DATE_SETS,
    PUSH_VARIANTS,
    TOWER_SHAPES,
    WISH_DATE,
    old_construction_amount_parts,
    seed_tower_orders,
)
from tests.services.integrations.naver_list_snapshot_helpers import traced
from tests.support.query_count import count_queries


def _consume(sd) -> None:
    """달력 금액이 문서에서 읽는 것 전부(출고가 · 발주 · 영발 보냄 표시)."""
    ct._record_construction_price(sd, {}, set(), set(), 1)


def _trace() -> set:
    ops: set = set()
    for sd in TOWER_SHAPES.values():
        for push in PUSH_VARIANTS.values():
            doc = copy.deepcopy(sd)
            if isinstance(doc, dict):
                doc.update(copy.deepcopy(push))
            _consume(traced(doc, (), ops))
    return ops


def test_amount_reads_only_listed_fields_with_negative_control():
    """읽힌 칸이 모두 목록 안 — 칸 하나를 뺀 목록이면 같은 측정이 짚는다."""
    ops = _trace()
    assert not uncovered_reads(ops, ct.TOWER_PRICE_SD_SPEC)
    for path in (("totals",), ("payment",), ("payments",), ("items", ss.ARRAY_ITEMS, "price"),
                 ("channeltalk_push", "pushed"), ("channeltalk_push_drawing", "pushed")):
        dropped = spec_without(ct.TOWER_PRICE_SD_SPEC, path)
        assert uncovered_reads(ops, dropped), f"{path} 를 빼도 시험이 안 깨진다 — 표본이 그 칸을 안 읽는다"


def test_amount_spec_is_exactly_the_listed_fields():
    """목록이 넓어져도 깨진다 — 금액에 쓰지 않는 가지(출고 정보 등)를 더하면 얇은 문서가 다시 두꺼워진다."""
    assert ct.TOWER_PRICE_SD_SPEC == {
        "items": {ss.ARRAY_ITEMS: {"price": None}},
        "totals": None,
        "payment": None,
        "payments": None,
        "channeltalk_push": {"pushed": None},
        "channeltalk_push_drawing": {"pushed": None},
    }


def _seed(app) -> None:
    seed_tower_orders(db_session)
    db_session.commit()


def test_old_and_new_paths_return_the_same_four_values(app):
    """발주만 · 영발만 · 둘 다 · 시공일 여러 날 · 희망 시공일 — 네 반환값이 옛 길과 같다."""
    _seed(app)
    base = ct._tower_base_query(db_session, None)
    month_by_date, month_total, month_pushed, month_drawing = ct._construction_amount_parts(
        base, DATE_SETS["한 달"])
    assert month_total > 0 and month_pushed and month_drawing > 0, "빈 결과끼리 같다는 거짓 통과"
    assert WISH_DATE in month_by_date, "희망 시공일 금액이 빠졌다"
    for label, dates in DATE_SETS.items():
        new = ct._construction_amount_parts(base, dates)
        old = old_construction_amount_parts(base, dates)
        assert new == old, label
    assert ct._construction_amounts(base, DATE_SETS["한 달"]) == (month_by_date, month_total)


def test_old_and_new_differ_when_a_field_is_dropped(app, monkeypatch):
    """음성 대조군 — 자유 입력이 든 갈래를 뺀 목록으로 읽으면 옛 길과 갈린다."""
    _seed(app)
    base = ct._tower_base_query(db_session, None)
    expected = old_construction_amount_parts(base, DATE_SETS["한 달"])
    for path in (("payment",), ("totals",), ("items", ss.ARRAY_ITEMS, "price")):
        monkeypatch.setattr(ct, "TOWER_PRICE_SD_SPEC", spec_without(ct.TOWER_PRICE_SD_SPEC, path))
        assert ct._construction_amount_parts(base, DATE_SETS["한 달"]) != expected, path
        monkeypatch.undo()


def _count_new(base, dates) -> int:
    return count_queries(lambda: ct._construction_amount_parts(base, dates))[1]


def test_query_count_is_fixed_regardless_of_order_count(app):
    """주문이 늘어도 쿼리는 4번 — 짝 읽기 · 얇은 문서 · 주문별 시공일 · 희망 시공일."""
    seed_tower_orders(db_session)
    db_session.commit()
    base = ct._tower_base_query(db_session, None)
    few = _count_new(base, DATE_SETS["하루"])
    many = _count_new(base, DATE_SETS["한 달"])
    seed_tower_orders(db_session)
    db_session.commit()
    doubled = _count_new(base, DATE_SETS["한 달"])
    assert few == many == doubled == 4, (few, many, doubled)
    old = count_queries(lambda: old_construction_amount_parts(base, DATE_SETS["한 달"]))[1]
    assert old == 3


def test_no_pairs_means_the_session_is_never_touched():
    """짝이 하나도 없으면 DB 연결(session)이 없는 가짜 쿼리로도 그대로 돌아온다."""

    class _NoSessionQuery:
        def join(self, *a, **k):
            return self

        def filter(self, *a, **k):
            return self

        def with_entities(self, *a, **k):
            return self

        def all(self):
            return []

    assert ct._construction_amount_parts(_NoSessionQuery(), ["2026-11-03"]) == ({}, 0, {}, 0)
