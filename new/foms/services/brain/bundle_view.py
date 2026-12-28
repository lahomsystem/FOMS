"""승인 대기 묶음 · 결정 기록 카드 재료(설계 글 ``docs/specs/2026-11-29-brain-cq-ruler_SPEC.md`` 6절 끝 줄) — 읽기만.

합치기 카드와 같은 상자(:mod:`.merge_view` 가 부른다 — :mod:`.inbox` 는 그대로). 줄: 그날 말씀(결정 기록만) · 이을 것("○○ → ○○
(위 항목)") · 못 잇는 것 — 까닭. 이을 것 · 못 잇는 것은 반영과 같은 함수(:func:`.bundle_plan.bundle_plan`)로 센다. 사장님 화면만.
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Mapping, Optional

from sqlalchemy import select

from foms.persistence.brain.models import BrainObject
from foms.services.brain.bundle_plan import BUNDLE_OF, LINK_REF, bundle_plan
from foms.services.brain.constants import BUNDLE_ACTIONS, DECISION_ACTION, OP_CREATE
from foms.services.brain.display import LINK_DISPLAY
from foms.services.brain.labels import pref_of
from foms.services.brain.proposals import after_values
from foms.services.brain.scope import Viewer
from foms.services.brain.store import is_current, kst_day

__all__ = ["HELD_LABELS", "bundle_bits", "bundle_items"]

#: 승인의 뜻 한 줄(6절).
GROUP_MEANING = "승인하면 견적 계산기에서 같은 종류인 아래 옵션들을 '{name}' 옵션 분류로 모읍니다. 옵션 금액과 계산기는 바뀌지 않습니다."
DECISION_MEANING = "사장님이 결정하신 내용입니다. 내용이 맞게 정리됐는지 확인해 주세요. 승인하면 이 결정이 아래 지식의 근거로 등록됩니다. 안내 내용과 금액은 바뀌지 않습니다."
#: 못 잇는 까닭 → 사장님 말.
HELD_LABELS: dict[str, str] = {"retired": "사용이 끝났거나 없는 지식입니다.", "brand": "하우드 지식이라 연결하지 않습니다.",
                               "open": "승인 대기 중인 다른 제안이 있습니다. 그 제안을 먼저 처리해 주세요.",
                               "already": "이미 연결되어 있습니다.", "rule": "연결 규칙에 맞지 않아 연결할 수 없습니다."}
_EMPTY: dict[str, Any] = {"said": "", "links": [], "held": []}
_HIDDEN_REFS: tuple[str, ...] = ("photo:", LINK_REF, BUNDLE_OF)


def _names(session: Any, keys: Iterable[str]) -> dict[str, str]:
    """키 → 화면 이름(지금 항목의 한글 이름 — 없으면 키). 한 질의."""
    wanted = sorted(set(keys))
    rows = session.execute(select(BrainObject.item_key, BrainObject.name, BrainObject.payload).where(
        is_current(BrainObject), BrainObject.item_key.in_(wanted))).all() if wanted else []
    found = {key: pref_of(name, payload) for key, name, payload in rows}
    return {key: found.get(key) or key for key in wanted}


def _title(change: Any) -> str:
    """새 항목 이름(제안의 대표 이름 → 이름)."""
    after = after_values(change.fields)
    return pref_of(str(after.get("name") or change.item_key), after.get("payload"))


def _card(session: Any, change: Any, today: datetime.date) -> dict[str, Any]:
    """카드 하나의 줄 재료."""
    plan = bundle_plan(session, change, today)
    names = _names(session, [key for _k, key in plan.links] + [key for _k, key, _r in plan.held])
    end = _title(change)
    line = lambda kind, key: f"{names.get(key, key)} ({LINK_DISPLAY.get(kind, (kind,))[0]}: {end})"  # noqa: E731
    said = after_values(change.fields).get("text") if change.action == DECISION_ACTION else ""
    return {"said": said if isinstance(said, str) else "", "links": [line(kind, key) for kind, key in plan.links],
            "held": [f"{names.get(key, key)}: {HELD_LABELS.get(reason, reason)}" for _kind, key, reason in plan.held]}


def bundle_items(session: Any, viewer: Viewer, changes: Iterable[Any], now: datetime.datetime) -> dict[int, dict[str, Any]]:
    """제안 번호 → 묶음 · 결정 기록 카드 줄 재료(사장님만 — 그 밖은 빈 dict)."""
    picked = [c for c in changes if getattr(c, "action", None) in BUNDLE_ACTIONS and c.op == OP_CREATE]
    if not picked or not viewer.is_admin:
        return {}
    today = kst_day(now)
    return {change.id: _card(session, change, today) for change in picked}


def bundle_bits(change: Any, bundles: Optional[Mapping[int, dict[str, Any]]]) -> dict[str, Any]:
    """제안 화면 재료에 얹는 칸 — ``bundle`` 줄 재료 · 승인의 뜻 · 근거 서랍(``link:`` 줄을 뺀다). 아니면 빈 dict."""
    if getattr(change, "action", None) not in BUNDLE_ACTIONS:
        return {}
    meaning = (DECISION_MEANING if change.action == DECISION_ACTION else GROUP_MEANING.format(name=_title(change)))
    evidence = [str(e) for e in (change.evidence or []) if not str(e).startswith(_HIDDEN_REFS)]
    return {"meaning": meaning, "evidence": evidence, "bundle": (bundles or {}).get(change.id) or dict(_EMPTY)}
