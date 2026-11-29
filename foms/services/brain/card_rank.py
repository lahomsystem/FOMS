"""승인 대기 카드 차례 = 쓰임 × 위험(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 2단계 5).

- 차례 값 = (1 + 쓰인 횟수) × 위험. 쓰인 횟수는 카드의 지식(연결은 시작 지식) — 카드 재료 ``usage_count`` 그대로.
- 위험 3: 가격 규칙 · 사장님 결정 · 상용구 · 연결 ``value_from`` · ``quantity_from`` · ``excludes`` · ``requires``.
  위험 2: 정책 · 규격 · 제작 조건 · 도면 규칙. 위험 1: 그 밖. 연결은 (연결 종류 · 시작 유형 · 끝 유형) 가운데 큰 값.
- 사람이 올린 카드는 지금처럼 먼저(기다리는 사람이 있다 — 오래된 순). 같은 값이면 오래된 것 먼저. 화면에는 값을 안 보인다.

제안함 카드 줄(:func:`order_key`)과 AI 주 자리 고르기 질의(:func:`rank_sql` — :func:`.inbox.shown_ai_ids`)와 카드를 올리는
스크립트(되채우기 · 다시 보기)가 같은 값을 쓴다.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from sqlalchemy import case, or_, select

from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.store import is_current
from foms.services.brain.usage import usage_total

HIGH_TYPES: frozenset[str] = frozenset({"price_rule", "owner_decision", "template"})
HIGH_KINDS: frozenset[str] = frozenset({"value_from", "quantity_from", "excludes", "requires"})
MID_TYPES: frozenset[str] = frozenset({"policy", "spec", "build_rule", "drawing_rule"})


def risk(item_type: Optional[str], link_kind: Optional[str] = None, end_type: Optional[str] = None) -> int:
    """위험 1 ~ 3(모듈 설명)."""
    if link_kind in HIGH_KINDS or {item_type, end_type} & HIGH_TYPES:
        return 3
    return 2 if {item_type, end_type} & MID_TYPES else 1


def rank(usage: Any, weight: int) -> int:
    """차례 값 = (1 + 쓰인 횟수) × 위험."""
    return (1 + max(0, int(usage or 0))) * weight


def is_person(main: Mapping[str, Any]) -> bool:
    """사람이 올린 카드인가(AI · 옮기기 묶음이 아니다)."""
    return not main.get("ai") and main.get("action") != "import"


def order_key(card: Mapping[str, Any], end_types: Mapping[int, str]) -> tuple:
    """카드 차례 열쇠 — 사람 카드 먼저(오래된 순), 그다음 차례 값 큰 순 · 같으면 오래된 순."""
    main = card["main"]
    link = main.get("link") or {}
    value = 0 if is_person(main) else rank(card.get("usage_count"), risk(card.get("type"), link.get("kind"),
                                                                         end_types.get(main["id"])))
    return (not is_person(main), -value, main.get("created_at") or "", card["id"])


def order_plan(session: Any, lines: Sequence[Any]) -> list[Any]:
    """잇기 계획 줄(``{"from", "kind", "to"}``)을 차례 값 큰 순으로(같으면 계획 차례 그대로) — 카드를 올리는 스크립트가 하루
    상한 안에서 같은 값으로 고르게(2단계 6). 시작 · 끝 지금 줄은 한 질의로 읽는다."""
    keys = sorted({str(line.get(k)) for line in lines if isinstance(line, Mapping) for k in ("from", "to")})
    rows = {key: (kind, usage) for key, kind, usage in session.execute(select(
        BrainObject.item_key, BrainObject.item_type, BrainObject.usage_count).where(
        is_current(BrainObject), BrainObject.item_key.in_(keys)))} if keys else {}

    def value(line: Any) -> int:
        if not isinstance(line, Mapping):
            return 0
        start, end = rows.get(str(line.get("from")), (None, 0)), rows.get(str(line.get("to")), (None, 0))
        return rank(start[1], risk(start[0], line.get("kind"), end[0]))

    return sorted(lines, key=lambda line: -value(line))


def rank_sql(cur: Any, far: Any) -> Any:
    """질의 차례 값 — 같은 셈(``cur`` = 그 항목 · 시작 지식 지금 줄, ``far`` = 연결 끝 지식 지금 줄)."""
    high = or_(BrainChange.item_type.in_(sorted(HIGH_TYPES)), BrainChange.link_kind.in_(sorted(HIGH_KINDS)),
               far.item_type.in_(sorted(HIGH_TYPES)))
    mid = or_(BrainChange.item_type.in_(sorted(MID_TYPES)), far.item_type.in_(sorted(MID_TYPES)))
    return (1 + usage_total(cur)) * case((high, 3), (mid, 2), else_=1)
