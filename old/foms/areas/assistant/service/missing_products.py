"""계산기에 없는 가구 목록."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Mapping, Sequence

from sqlalchemy import String, cast, select

from foms.areas.assistant.schemas.quote.record import item_names_from
from foms.areas.assistant.service.quote.calc import HUMAN_NO_PRODUCT
from models import CsAgentTurn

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

    since = now_utc - datetime.timedelta(days=DAYS)
    rows = session.execute(
        select(CsAgentTurn.quote_lines, CsAgentTurn.created_at)
        .where(CsAgentTurn.created_at >= since, CsAgentTurn.quote_lines.is_not(None),
               cast(CsAgentTurn.quote_lines, String).like(f"%{HUMAN_NO_PRODUCT}%"))
    ).all()
    names = [str(p.get("name") or "") for p in products if isinstance(p, Mapping)]
    return summarize(((row[0], row[1]) for row in rows), names)
