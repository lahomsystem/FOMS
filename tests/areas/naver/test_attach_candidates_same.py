"""붙일 주문 찾기와 옛 네이버 주문의 사실이 옛 코드와 같은지 견준다."""

from __future__ import annotations

import random
from typing import Any

import pytest

from models import ExternalOrderLink, Order
from tests.areas.naver.shop import Calls, Link, all_of, days_ago, fill, order
from tests.support.naver_twin import DB, pair

CANDIDATES = "order_candidates:"


@pytest.fixture(params=range(6))
def shop(app, request) -> tuple[list[Order], list[ExternalOrderLink]]:
    """씨앗마다 다르게 채운 가게."""
    return fill(request.param, 12)


def test_후보_주문이_같다(twin, shop) -> None:
    _orders, links = shop
    calls: Calls = [((Link(link.id),), options) for link in links for options in ({}, {"limit": 1, "window_days": 3})]
    seen = twin.same(all_of(CANDIDATES + "find_order_candidates", calls), DB)
    assert any(seen.result)


def test_한_집의_사실이_같다(twin, shop) -> None:
    _orders, links = shop
    twin.same(all_of(CANDIDATES + "household_facts", [((Link(link.id),), {}) for link in links]), DB)


def test_직접_찾은_주문이_같다(twin, shop) -> None:
    orders, links = shop
    words = ["김보기", "0101111", "010-1111-2222", "테헤란로", "김", "", None, "없는사람",
             str(orders[0].id), f"#{orders[3].id}", "7"]
    calls: Calls = [((Link(link.id),), {"query": word, "limit": limit})
                    for link in (links[0], links[-1]) for word in words for limit in (10, 2)]
    seen = twin.same(all_of(CANDIDATES + "search_orders_for_attach", calls), DB)
    assert any(answer["rows"] for answer in seen.result)


def test_주문의_네이버_사실이_같다(twin, shop) -> None:
    orders, links = shop
    ids = [order.id for order in orders]
    options: list[dict[str, Any]] = [
        {}, {"with_approve": True}, {"relations": ("NEW",)}, {"relations": ("REPAY", "ADDON")},
        {"exclude_link_ids": {link.id for link in links}, "with_approve": True}]
    twin.same(all_of(CANDIDATES + "_naver_facts", [((ids,), option) for option in options] + [(([],), {})]), DB)


def test_옛_주문의_사실이_같다(twin, shop) -> None:
    orders, links = shop
    calls: Calls = [((order.id,), {"exclude_link_ids": {links[-1].id}, "since_at": since})
                    for order in orders for since in (None, days_ago(2), days_ago(20))]
    calls += [((wrong,), {"exclude_link_ids": set()}) for wrong in ("글자", None, 0, 999999)]
    twin.same(all_of(CANDIDATES + "origin_facts", calls), DB)


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_정리할_옛_주문이_같다(app, twin, seed) -> None:
    fill(seed, 60)
    seen = twin.same(all_of(CANDIDATES + "pending_origin_cleanup", [((), {"limit": 20}), ((), {"limit": 1})]), DB)
    assert seen.result[0]["count"] > 1


def test_걸린_까닭이_같다(app) -> None:
    pick = random.Random(3)
    old, new = pair(CANDIDATES + "_search_reason")
    for one in [order(pick) for _ in range(20)]:
        for text in ("김보기", "테헤란로", str(one.id), "없는 말"):
            for digits in ("01011112222", "", "7", str(one.id)):
                assert old(one, text=text, digits=digits) == new(one, text=text, digits=digits)
