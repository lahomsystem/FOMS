"""계산기에 없는 가구 목록 — AI 상담이 계산기에 맞는 제품이 없어 담당자에게 넘긴 가구 이름을 모은다(관리자 화면).

설계서 ``docs/specs/2026-12-16-quote-missing-product-admin-add_SPEC.md`` 2번(사장님 12-16 "계산기에 없는건 관리자 확인 후
계산기에 넣게"). 견적 계산이 :data:`.quote_calc.HUMAN_NO_PRODUCT` 로 넘길 때 차례 줄 견적 기록(``quote_lines``)에 남긴 가구
이름(``item_names`` — :func:`.quote_record.item_names_from`)만 센다. 손님 글 · 금액 · 대화 id 는 내주지 않는다.

관리자가 계산기 제품 설정 화면에서 이 목록을 보고 `계산기에 넣기` 로 제품을 더한다(저장 = 관리자 확인). 같은 이름이 이미
계산기 제품 이름 안에 있으면(빈칸 빼고 견줌) ``in_calculator`` 가 참이다.
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Mapping, Sequence

from sqlalchemy import String, cast, select

from foms.services.cs_agent.quote_calc import HUMAN_NO_PRODUCT
from foms.services.cs_agent.quote_record import item_names_from

__all__ = ["DAYS", "MAX_ROWS", "missing_products", "summarize"]

DAYS = 30
MAX_ROWS = 50
_KST = datetime.timedelta(hours=9)


def _key(text: Any) -> str:
    """견줄 꼴 — 빈칸을 빼고 작은 글자로."""
    return "".join(str(text or "").split()).lower()


def summarize(rows: Iterable[tuple[Any, datetime.datetime]], product_names: Sequence[str]) -> list[dict[str, Any]]:
    """(견적 기록, 만든 때 UTC) 줄 → 이름마다 건수 · 마지막 날짜(KST) · 계산기에 있음. 많은 순 · 최근 순, :data:`MAX_ROWS` 까지."""
    found: dict[str, dict[str, Any]] = {}
    for record, created in rows:
        if not isinstance(record, Mapping) or record.get("code") != HUMAN_NO_PRODUCT:
            continue
        day = (created + _KST).date().isoformat() if isinstance(created, datetime.datetime) else ""
        for name in dict.fromkeys(item_names_from(record)):
            key = _key(name)
            if not key:
                continue
            item = found.setdefault(key, {"name": name, "count": 0, "last_date": ""})
            item["count"] += 1
            item["last_date"] = max(item["last_date"], day)
    names = [_key(n) for n in product_names if _key(n)]
    out = [dict(item, in_calculator=any(key in n for n in names)) for key, item in found.items()]
    out.sort(key=lambda item: (item["count"], item["last_date"]), reverse=True)
    return out[:MAX_ROWS]


def missing_products(session: Any, *, now_utc: datetime.datetime, products: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """최근 :data:`DAYS` 일 차례 줄에서 계산기에 없는 가구 목록(:func:`summarize`). 읽기만 한다."""
    from models import CsAgentTurn

    since = now_utc - datetime.timedelta(days=DAYS)
    rows = session.execute(
        select(CsAgentTurn.quote_lines, CsAgentTurn.created_at)
        .where(CsAgentTurn.created_at >= since, CsAgentTurn.quote_lines.is_not(None),
               cast(CsAgentTurn.quote_lines, String).like(f"%{HUMAN_NO_PRODUCT}%"))
    ).all()
    names = [str(p.get("name") or "") for p in products if isinstance(p, Mapping)]
    return summarize(((row[0], row[1]) for row in rows), names)
