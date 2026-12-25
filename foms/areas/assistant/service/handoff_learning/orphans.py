"""연결이 하나도 없는 옛 지식(외톨이)을 밤마다 남는 자리에 채워, AI 가 이을 곳을 찾게 한다.

'연결 없는 옛 지식도 이어 붙이기' 칸이 꺼져 있으면 외톨이를 찾지 않는다.
1. 외톨이: 지금 쓰이고 유효 기간 안이며 모두에게 보이는 기본 브랜드 · 공통 지식 가운데, 나가는 연결도 들어오는 연결도 없는 것.
   오래된 것부터 고른다. 근거가 모자란 지식은 제안을 내도 막히므로 보내지 않고 수만 센다.
2. 한 번 물은 지식은 14일 동안 다시 묻지 않는다. 물은 날은 설정 한 줄(STORE_KEY)에 적고, AI 부르기가 성공했을 때만 남긴다.
   근거가 모자라 막힌 지식도 막힌 날을 적어 14일 동안 뺀다. 그러지 않으면 막힌 것이 쌓여 한 번에 훑는 500개를 다 차지한다.

`handoff_learning.link` 가 이 파일을 부른다. 서로 물리지 않도록 그 모듈은 불러오지 않고 `host` 인자로 받는다.
"""

from __future__ import annotations

import datetime
from typing import Any, Sequence

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.assistant.service.handoff.learn_settings import ORPHAN_FIELD
from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain.ai_gates import PASS, evidence_gate
from foms.services.brain.constants import BRAND_COMMON, SCOPE_ALL, STATUS_ACTIVE
from foms.services.brain.store import in_force, is_current
from models import SystemSetting

__all__ = ["ASK_EVERY", "STORE_KEY", "asked_days", "extend", "orphans", "remember"]
STORE_KEY = "cs_agent_handoff_learn_link_orphans"

#: 같은 지식을 다시 묻기까지 날수 · 표에 두는 줄 상한 · 한 번에 훑는 외톨이 수.
ASK_EVERY, MAX_ASKED, MAX_SCAN = 14, 2000, 500

#: 기본 브랜드 · 공통만 — 넓히지 않는다: 잇기 대상 목록(:func:`handoff_learning.link_prompt.target_rows`)이 기본 브랜드 · 공통뿐이라
#: 다른 브랜드 지식은 물어도 이을 대상이 없고, 브랜드를 넘는 잇기는 어차피 바로 못 넣는다. 다른 브랜드 대상 목록이 생길 때 같이 넓힌다.
BRANDS: tuple[str, ...] = ("LAHOM", BRAND_COMMON)  # noqa: FOMS1 — 상담 표에 저장된 브랜드 코드다


def _asked(row: Any, part: str = "asked") -> dict[str, str]:
    """저장 값의 한 칸(``asked`` 물은 날 · ``held`` 막힌 날) → ``{키: 날짜 글}``(틀린 칸은 버린다)."""
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    asked = value.get(part)
    return {k: v for k, v in asked.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(asked, dict) else {}


def asked_days(session: Any, today: datetime.date) -> dict[str, datetime.date]:
    """14일 안에 물었거나 막힌 지식 → 그 날(잠그지 않고 읽는다)."""
    out: dict[str, datetime.date] = {}
    row = session.get(SystemSetting, STORE_KEY, populate_existing=True)
    for key, text in [*_asked(row).items(), *_asked(row, "held").items()]:
        try:
            day = datetime.date.fromisoformat(text)
        except ValueError:
            continue
        if (today - day).days < ASK_EVERY:
            out[key] = max(day, out.get(key, day))
    return out


def orphans(session: Any, today: datetime.date, skip: Sequence[str], types: Sequence[str]) -> list[Any]:
    """외톨이(모듈 설명 1) — 오래된 것부터. ``skip`` 은 이미 고른 · 14일 안에 물은 키."""
    live = (is_current(BrainLink), in_force(BrainLink, today))
    stmt = (select(BrainObject).where(
        is_current(BrainObject), BrainObject.status == STATUS_ACTIVE, in_force(BrainObject, today),
        BrainObject.visibility == SCOPE_ALL, BrainObject.brand.in_(BRANDS), BrainObject.item_type.in_(tuple(types)),
        ~exists().where(BrainLink.from_key == BrainObject.item_key, *live),
        ~exists().where(BrainLink.to_key == BrainObject.item_key, *live),
        *([BrainObject.item_key.notin_(sorted(skip))] if skip else []))
        .order_by(BrainObject.recorded_at, BrainObject.item_key).limit(MAX_SCAN))
    return list(session.scalars(stmt))


def extend(session: Any, day: str, picked: Sequence[Any], *, cfg: Any, sent: frozenset[str],
           host: Any) -> tuple[list[Any], dict[str, int]]:
    """그 밤 이을 지식(``picked``) 뒤에 남는 자리만큼 외톨이를 붙인다 — (새 목록, ``{"orphan", "orphan_held"}``). 스위치가 꺼져
    있으면 그대로(표를 읽지 않는다). ``host`` 는 밤 이어 붙이기 모듈(``MAX_ITEMS`` · ``_mark`` · ``source_evidence``)."""
    counts = {"orphan": 0, "orphan_held": 0}
    room = host.MAX_ITEMS - len(picked)
    if cfg.get(ORPHAN_FIELD) is not True or room <= 0:
        return list(picked), counts
    today = datetime.date.fromisoformat(day)
    skip = {row.item_key for row in picked} | set(asked_days(session, today))
    rows = [row for row in orphans(session, today, sorted(skip), host.SOURCE_TYPES) if host._mark(row) not in sent]  # noqa: SLF001 — 같은 구역이 함께 쓰는 안쪽 함수다
    evidence = host.source_evidence(session, rows) if rows else {}
    ready = [row for row in rows if evidence_gate(evidence.get(row.item_key, [])) == PASS]
    counts.update(orphan=len(ready[:room]), orphan_held=len(rows) - len(ready))
    held = [row for row in rows if row not in ready]
    if held:
        remember(session, [], day, held=held)  # 막힌 것은 14일 동안 다시 훑지 않는다
    return [*picked, *ready[:room]], counts


def remember(session: Any, rows: Sequence[Any], day: str, *, held: Sequence[Any] = ()) -> None:
    """물은 날(``rows``) · 막힌 날(``held``)을 남긴다(커밋) — 14일 지난 줄은 지운다. 표 줄을 잠가 읽는다(두 컨테이너가 겹쳐도
    줄이 섞이지 않게)."""
    if not rows and not held:
        return
    if session.get(SystemSetting, STORE_KEY) is None:
        session.add(SystemSetting(setting_key=STORE_KEY, setting_value={},
                                  description="AI 상담팀원 밤 이어 붙이기 — 연결 없는 지식을 마지막으로 물은 날"))
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
    row = session.get(SystemSetting, STORE_KEY, populate_existing=True, with_for_update=True)
    today = datetime.date.fromisoformat(day)
    value: dict[str, dict[str, str]] = {}
    for part, new in (("asked", rows), ("held", held)):
        kept = {k: v for k, v in _asked(row, part).items() if _fresh(v, today)}
        kept.update({r.item_key: day for r in new})
        if kept:
            value[part] = dict(sorted(kept.items(), key=lambda kv: kv[1])[-MAX_ASKED:])
    row.setting_value = value
    flag_modified(row, "setting_value")
    session.commit()


def _fresh(text: str, today: datetime.date) -> bool:
    try:
        return (today - datetime.date.fromisoformat(text)).days < ASK_EVERY
    except ValueError:
        return False
