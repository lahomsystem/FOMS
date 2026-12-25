"""제안함 · 결정의 순수 규칙 — 제안함 화면과 결정 동작이 같은 판정을 쓴다."""

from __future__ import annotations

import datetime
import json
from typing import Any, Mapping, Optional

from foms.areas.knowledge.service.items.constants import (
    AI_EXPIRE_DAYS,
    KEY_FIELD_ORDER,
    OP_DELETE,
    OP_UPDATE,
    OWNER_CARD_ACTIONS,
)
from foms.areas.knowledge.service.items.schemas import PAYLOAD, edit_props
from foms.areas.knowledge.service.items.store import kst_day

AGENT_PREFIX = "agent:"
_KST = datetime.timedelta(hours=9)


def is_agent(proposed_by: Optional[str]) -> bool:
    """에이전트(AI)가 만든 제안인가."""
    return bool(proposed_by) and str(proposed_by).startswith(AGENT_PREFIX)


def value_text(value: Any) -> str:
    """칸 값 → 견주기 · 보이기 글(없음은 빈 글, 목록은 ' · ', 객체는 키 정렬 JSON)."""
    if value is None:
        return ""
    if isinstance(value, list):
        return " · ".join(str(v) for v in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def key_field(op: str, fields: Optional[Mapping[str, Any]]) -> Optional[str]:
    """등급 B 확인 칸 — 바뀐 칸 가운데 정한 차례 앞의 것(지우기는 이름). 칸이 없으면 ``None``."""
    names = set(fields or {})
    if op == OP_DELETE:
        return "name" if "name" in names else next(iter(sorted(names)), None)
    return next((name for name in KEY_FIELD_ORDER if name in names), next(iter(sorted(names)), None))


def confirm_value(op: str, fields: Optional[Mapping[str, Any]],
                  item_type: Optional[str] = None) -> tuple[Optional[str], str]:
    """(확인 칸, 확인 글) — 지우기는 지우는 값(전), 그 밖은 새 값(후). 실음 칸이면 속성 틀의 바뀐 첫 칸
    (``payload.<칸>`` — 7.7 속성 틀)."""
    name = key_field(op, fields)
    if name is None:
        return None, ""
    entry = (fields or {}).get(name) or {}
    if name == "payload" and op != OP_DELETE:  # 틀이 없는 유형도 이름표 칸은 칸 하나로(설계서 7.9 ① 이름 표)
        before = entry.get("before") if isinstance(entry.get("before"), dict) else {}
        after = entry.get("after") if isinstance(entry.get("after"), dict) else {}
        for prop in edit_props(item_type):
            sub = prop.path[len(PAYLOAD):]
            if before.get(sub) != after.get(sub):
                return prop.path, value_text(after.get(sub))
    return name, value_text(entry.get("before") if op == OP_DELETE else entry.get("after"))


def phone_ok(op: str, fields: Optional[Mapping[str, Any]], action: Optional[str] = None) -> bool:
    """휴대폰에서 넣을 수 있나 — 칸 하나 고침만(D103). 사장님만 정하는 카드(합치기 · 다시 보기 · 묶음 · 결정 기록)는 늘 'PC 에서
    볼 것'(설계 글 2026-11-29 3절 · cq-ruler 3단계 4)."""
    return op == OP_UPDATE and len(fields or {}) == 1 and action not in OWNER_CARD_ACTIONS


def week_start(now: datetime.datetime) -> datetime.datetime:
    """이번 주(한국 월요일 0시)의 UTC naive 시각."""
    day = kst_day(now)
    monday = day - datetime.timedelta(days=day.weekday())
    return datetime.datetime.combine(monday, datetime.time()) - _KST


def ai_cutoff(now: datetime.datetime) -> datetime.datetime:
    """이보다 앞에 만든 AI 제안은 기간이 끝났다(저절로 닫힘)."""
    return now - datetime.timedelta(days=AI_EXPIRE_DAYS)


def clamp_ms(value: Any) -> Optional[int]:
    """화면이 잰 결정 시간(밀리초) — 정수 1 ~ 하루만, 그 밖은 ``None``(측정 없음). 0 은 '잼 없음'이다(카드 다듬기 1단계 2 —
    옛 화면 · 표가 못 잰 값을 0 으로 보내 '5초 안 누름'으로 셌다)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = int(value)
    return number if 1 <= number <= 86_400_000 else None
