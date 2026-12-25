"""한꺼번에 발송할 때 우리 회사 주문을 가리는 답이 옛 코드와 같은지 견준다."""

from __future__ import annotations

from typing import Any

import pytest

from tests.support.naver_twin import pair


def _orderer(name: Any) -> dict[str, Any]:
    return {"parties": {"orderer": {"name": name}}}


@pytest.mark.parametrize(("document", "ours"), [
    (_orderer("라홈"), True),
    (_orderer("(주)라홈시스템"), True),
    (_orderer(" 라홈 "), True),
    (_orderer("다른가구"), False),
    (_orderer("라 홈"), False),
    (_orderer(""), False),
    (_orderer(None), False),
    ({"parties": {"orderer": None}}, False),
    ({"parties": None}, False),
    ({}, False),
    (None, False),
    ("라홈", False),
])
def test_우리_회사_주문만_고른다(document: Any, ours: bool) -> None:
    old, new = pair("bulk_dispatch:_is_lahom_orderer")

    assert old(document) is ours
    assert new(document) is ours
