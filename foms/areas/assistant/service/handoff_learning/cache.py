"""밤 배우기가 한 밤에 여러 번 보내는 지식 목록을 처음 한 번만 만들어 두고, 같은 글을 다시 보내 캐시 값을 아낀다.

- 관리 화면 칸(CACHE_FIELD)이 꺼져 있으면 None 을 돌려주고 DB 를 건드리지 않는다.
- 만든 목록은 메모리가 아니라 설정 표 한 줄(STORE_KEY)에 둔다. 그래야 다시 배포하거나 서버 둘이 겹쳐 돌아도
  그날 밤에는 모두 같은 글을 보낸다. 날이 바뀌면 새 목록으로 덮어쓴다.
- 항목 순서는 파이썬 글자 차례로 정한다(ordered). DB 정렬에 맡기면 순서가 달라져 캐시가 깨질 수 있다.
- 그날 밤 새로 들어가거나 바뀐 항목은 `handoff_learning.prompt` 가 사용자 글에 따로 싣는다.
- 또 부를 모델에만: 캐시는 모델마다 따로 쌓이고, 쓰는 값이 보통 입력보다 비싸다. 그래서 같은 모델을 또 부를 일이 남았거나
  WARM_FOR 안에 쓴 캐시가 살아 있을 때만 캐시 표시를 단다(cache_wanted). 마지막으로 쓴 시각은 note_warm 이 적는다.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Optional, Sequence

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.assistant.service.channel_read import naive_utc
from foms.areas.assistant.service.handoff.learn_settings import CACHE_FIELD
from foms.areas.assistant.service.handoff_learning.prompt import ITEM_TYPES, knowledge_lines
from foms.areas.assistant.service.send.reply import SEND_BRAND
from foms.areas.assistant.service.photo import learning_prompt as onto_prompt
from models import SystemSetting

__all__ = ["STORE_KEY", "WARM_FOR", "NightLists", "cache_wanted", "night_lists", "note_warm", "ordered"]
STORE_KEY = "cs_agent_handoff_learn_lists"

#: 같은 모델 앞 부르기가 캐시를 쓰거나 읽은 뒤 이 시간 안이면 아직 살아 있다고 본다(1시간 캐시 — 바퀴 사이 15분 + 바퀴 시간 여유).
WARM_FOR = datetime.timedelta(minutes=50)


@dataclass(frozen=True)
class NightLists:
    """그 밤 굳힌 목록 줄 — 회사 지식(:func:`handoff_learning.prompt.knowledge_lines`) · 온톨로지."""

    knowledge: tuple[str, ...]
    ontology: tuple[str, ...]


def ordered(rows: Sequence[Any]) -> list[Any]:
    """항목 → 굳힐 차례(고칠 수 있는 기본 브랜드 사실 · 정책이 먼저 — :func:`handoff_learning.prompt.knowledge_rows` 와 같은 갈래, 그
    안은 키의 파이썬 글자 차례)."""
    return sorted(rows, key=lambda row: (not (row.brand == SEND_BRAND and row.item_type in ITEM_TYPES),
                                         str(row.item_key or "")))


def _lines(value: Any) -> Optional[tuple[str, ...]]:
    """저장 값의 줄 목록(꼴이 틀리면 ``None`` — 다시 굳힌다)."""
    if not isinstance(value, list) or not all(isinstance(line, str) for line in value):
        return None
    return tuple(value)


def _locked(session: Any) -> Any:
    """굳힌 목록 줄을 잠가 읽는다(없으면 먼저 만들어 커밋 — 두 컨테이너가 같이 만들면 하나만 남는다)."""
    if session.get(SystemSetting, STORE_KEY) is None:
        session.add(SystemSetting(setting_key=STORE_KEY, setting_value={},
                                  description="AI 상담팀원 밤 배우기 — 그 밤 굳힌 회사 지식 목록(캐시 앞부분)"))
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
    return session.get(SystemSetting, STORE_KEY, populate_existing=True, with_for_update=True)


def _stored(row: Any, day: str) -> Optional[NightLists]:
    """저장 줄이 그 날 굳힌 목록이면 그것(아니면 ``None``)."""
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    knowledge, ontology = _lines(value.get("knowledge")), _lines(value.get("ontology"))
    if value.get("day") != day or knowledge is None or ontology is None:
        return None
    return NightLists(knowledge, ontology)


def night_lists(session: Any, cfg: Any, day: str, rows: Sequence[Any], onto_rows: Sequence[Any]) -> Optional[NightLists]:
    """그 밤 굳힌 목록(모듈 설명) — 끔이면 ``None``(DB 에 닿지 않는다).

    같은 날 굳힌 줄이 있으면 그대로 돌려준다(읽기만). 없거나(그 밤 첫 부르기 · 켠 뒤 첫 부르기) 다른 날 것이면 지금 항목(``rows`` —
    :func:`handoff_learning.prompt.knowledge_rows`, ``onto_rows`` — :func:`photo.learning_prompt.knowledge_rows`)으로 새로
    굳혀 줄을 잠그고 적는다(커밋 — 그 사이 다른 컨테이너가 먼저 적었으면 그것을 쓴다)."""
    if cfg.get(CACHE_FIELD) is not True:
        return None
    kept = _stored(session.get(SystemSetting, STORE_KEY, populate_existing=True), day)
    if kept is not None:
        return kept
    fresh = NightLists(tuple(knowledge_lines(ordered(rows))),  # 잠그기 전에 — 커밋하면 항목 줄이 만료된다
                       tuple(onto_prompt.knowledge_lines(sorted(onto_rows, key=lambda row: str(row.item_key or "")))))
    row = _locked(session)
    kept = _stored(row, day)
    if kept is None:
        row.setting_value = {"day": day, "knowledge": list(fresh.knowledge), "ontology": list(fresh.ontology)}
        flag_modified(row, "setting_value")
    session.commit()
    return fresh if kept is None else kept


def cache_wanted(session: Any, day: str, model: str, now: datetime.datetime, *, more: bool) -> bool:
    """이 부르기에 캐시 표시를 달까(모듈 설명 '또 부를 모델에만') — ``more`` (이번 묶음 뒤에도 같은 갈래 사례가 남음)이거나, 그 밤
    같은 모델 캐시가 아직 살아 있음. 읽기만 한다."""
    if more:
        return True
    row = session.get(SystemSetting, STORE_KEY, populate_existing=True)
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    warm = value.get("warm") if value.get("day") == day and isinstance(value.get("warm"), dict) else {}
    try:
        stamp = datetime.datetime.fromisoformat(warm[model]) if isinstance(warm.get(model), str) else None
    except ValueError:
        stamp = None
    return stamp is not None and datetime.timedelta(0) <= naive_utc(now) - stamp < WARM_FOR


def note_warm(session: Any, day: str, model: str, now: datetime.datetime, tokens: Any, *, marked: bool) -> None:
    """표시를 단(``marked``) 부르기가 캐시를 쓰거나 읽었으면 그 모델 시각을 같은 줄 ``warm`` 칸에 적는다(커밋 — 다른 날 줄이면
    두기만). 표시가 없었으면 아무것도 안 한다."""
    if not marked or not (getattr(tokens, "cache_read", 0) or getattr(tokens, "cache_write", 0)):
        return
    row = _locked(session)
    value = dict(row.setting_value) if isinstance(row.setting_value, dict) else {}
    if value.get("day") == day:
        warm = value.get("warm") if isinstance(value.get("warm"), dict) else {}
        row.setting_value = {**value, "warm": {**warm, model: naive_utc(now).isoformat()}}
        flag_modified(row, "setting_value")
    session.commit()
