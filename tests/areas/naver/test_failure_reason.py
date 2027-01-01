"""멈춘 까닭을 화면에 보일 글로 바꾸는 일 — 새 코드가 옛 코드와 같은 글을 낸다."""

from __future__ import annotations

from collections.abc import Callable
from types import ModuleType

import pytest
from sqlalchemy.exc import OperationalError

from foms.areas.naver.service import client, client_base, failure_reason
from foms.services.integrations.naver_commerce import client as old_client

ERRORS: dict[str, Callable[[ModuleType], Exception]] = {
    "네이버가 말한 까닭": lambda side: side.NaverCommerceHTTPError(400, '{"message":"처리권한이 없는 상품주문번호"}', url="/v1/x"),
    "로그인 거절": lambda side: side.NaverCommerceAuthError("네이버 로그인이 거절되었습니다."),
    "우리가 쓴 글": lambda side: RuntimeError("수집 계정이 없습니다."),
    "DB 오류": lambda side: OperationalError("INSERT INTO external_order_links", {"name": "홍길동"}, Exception("끊김")),
    "없는 칸": lambda side: KeyError("productOrderId"),
}


@pytest.mark.parametrize("name", ERRORS)
def test_a_stopped_run_is_told_in_the_same_words(name: str) -> None:
    made = ERRORS[name]
    told = failure_reason.stopped_because(made(client_base))
    assert told == old_client.stopped_because(made(old_client))
    assert "INSERT" not in told and "홍길동" not in told


@pytest.mark.parametrize("name", ["_CUT_OFF", "_UNREADABLE"])
def test_a_run_that_only_reads_is_not_told_to_check_naver(name: str) -> None:
    """읽어 오기만 하는 일은 네이버에서 확인할 것이 없다. 취소나 발송처럼 누른 일에만 먼저 확인하라고 한다."""
    words = getattr(client, name)
    assert words == getattr(old_client, name) and words.endswith("네이버에서 상태를 확인한 뒤 다시 해 주세요.")
    told = failure_reason.stopped_because(client_base.NaverCommerceError(words))
    assert told == old_client.stopped_because(old_client.NaverCommerceError(words))
    assert told.endswith(" 잠시 뒤 다시 해 주세요.") and "확인한 뒤" not in told
