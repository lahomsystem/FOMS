"""밤 이어 붙이기의 외톨이 채우기 — 연결이 하나도 없는 옛 지식을 그 밤 남는 자리에 채워 AI 에게 연결 후보를 묻는다.

밤 이어 붙이기(:mod:`.handoff_learning_link`)는 그 밤 학습 에이전트가 새로 만든 지식만 시작으로 본다. 그래서 그 전부터 연결이
하나도 없는 살아 있는 지식(외톨이)은 아무도 후보를 만들지 않는다. 패널 '연결 없는 옛 지식도 이어 붙이기'
(:data:`.handoff_learn_settings.ORPHAN_FIELD`)가 켜져 있을 때만(처음 끔 — 끄면 표를 읽지도 쓰지도 않는다) 그 밤 자리(한 번 20개) 가운데
남는 자리를 외톨이로 채운다.

1. **외톨이** — 지금 판 · 반영 · 기간 안 · 모두가 보는 · 라홈 · 공통의 사실 · 정책 · 상황 · 제작 조건 가운데 나가는 연결도 들어오는
   연결도 지금 유효한 것이 하나도 없는 지식. 만든 이 · 날짜는 가리지 않고 **오래된 것부터**. 사람 근거 둘이 없는 지식은 에이전트
   제안 근거 관문에 막히니 보내지 않고 수만 센다(밤 뒷길과 같다). 그 막힌 지식도 같은 설정 표 줄에 '막힌 날'
   (``held``)로 적어 14일 동안 다시 훑지 않는다 — 안 그러면 막힌 것이 쌓여 훑는 창(500개)을 다 차지한다.
2. **14일에 한 번만** — 물은 날을 설정 표 한 줄(:data:`STORE_KEY`)에 ``{"asked": {지식 키: 마지막 물은 날(KST 날짜)}}`` 로 둔다.
   그 밤 보낸 판 표지(:data:`.handoff_learning_link.STORE_KEY`)는 날마다 지워져 쓸 수 없다. 14일이 지난 줄은 쓸 때 지운다.
   부르기가 성공했을 때만 남긴다(돈 상한 · 부르기 실패면 남기지 않아 다음 밤에 다시 묻는다).

밤 이어 붙이기 모듈이 이 모듈을 부르므로 여기서 불러오지 않고 넘겨받는다(``host``). 숫자만 돌려준다(글 · 키 없음).
"""

from __future__ import annotations

import datetime
from typing import Any, Sequence

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain.ai_gates import PASS, evidence_gate
from foms.services.brain.constants import BRAND_COMMON, SCOPE_ALL, STATUS_ACTIVE
from foms.services.brain.store import in_force, is_current
from foms.services.cs_agent.handoff_learn_settings import ORPHAN_FIELD
from models import SystemSetting

__all__ = ["ASK_EVERY", "STORE_KEY", "asked_days", "extend", "orphans", "remember"]

STORE_KEY = "cs_agent_handoff_learn_link_orphans"
#: 같은 지식을 다시 묻기까지 날수 · 표에 두는 줄 상한 · 한 번에 훑는 외톨이 수.
ASK_EVERY, MAX_ASKED, MAX_SCAN = 14, 2000, 500
#: 라홈 · 공통만 — 넓히지 않는다(2026-12-11 판단): 잇기 대상 목록(:func:`.handoff_learning_link_prompt.target_rows`)이 라홈 · 공통뿐이라
#: 다른 브랜드 지식은 물어도 이을 대상이 없고, 브랜드를 넘는 잇기는 어차피 바로 못 넣는다. 다른 브랜드 대상 목록이 생길 때 같이 넓힌다.
BRANDS: tuple[str, ...] = ("LAHOM", BRAND_COMMON)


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
    rows = [row for row in orphans(session, today, sorted(skip), host.SOURCE_TYPES) if host._mark(row) not in sent]  # noqa: SLF001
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
