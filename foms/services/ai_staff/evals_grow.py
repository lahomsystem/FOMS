"""AI 시험 문제 후보 찾기 — 직원이 고친 답에서 시험에 덧붙일 만한 지난 상담을 저절로 골라낸다(설계서
2026-12-15-ai-eval-grow-from-corrections 3.3 · 3.5 · 4, 단계 U2). 화면 · 주소는 다음 단계, 여기는 찾는 몸체와 사람이 정하는 함수뿐이다.

걸음 한 번(:func:`run_eval_grow` — WORKER 학습 바퀴가 부른다, 하루 몫은 :data:`MAX_CHECKS` 건):

1. **규칙 거르기** — 가린 AI 초안이 있고, 끝난 꼴이 '고침' · '직접 답'이고, 가린 질문 · 가린 직원 답이 있고, 두뇌를 켠 브랜드이고
   (시험 묶음과 같은 조건 :func:`.evals._where`), 고친 까닭이 '말투'가 아니고(까닭이 빈 차례는 통과 — 대부분 비어 있다), 직원 답이
   가림 표시를 뺀 뒤 :data:`MIN_REPLY` 자 이상. 배우기에 쓴 차례도 쓴다(``held_out`` 은 보지 않는다 — 시험 묶음에 이미 든 차례만 뺀다).
2. **겹침 빼기** — 고정 · 뺀 · 덧붙인 번호와 후보 표에 이미 있는 번호는 건너뛴다. 상담(``chat_id``) 하나에 하나, 지식 이음(``knowledge_link``)
   하나에 :data:`PER_LINK` 개까지(이미 덧붙였거나 기다리는 것도 센다), 이미 덧붙인 문제 질문과 글자 비슷함이 :data:`SIMILAR` 이상이면 건너뛴다.
3. **AI 확인** — 그때 저장된 AI 초안을 시험이 쓰는 '보내도 되나' 판정자(:func:`.evals_meaning.steady_verdict_noted`, 두 번 판정)에게 묻는다.
   처음 두 표가 같은 까닭으로 '안 됨'이면 ``auto``(시험 설정 ``added_ids`` 에 바로 덧붙임), 두 표가 갈리면 ``pending``(사장님 확인 대기),
   둘 다 '됨'이면 ``skipped``(다시 묻지 않는다). 가림에 걸린 것도 ``skipped`` 로 적는다. 판정을 못 받은 것(``judge_unknown``)은 표에
   적지 않고 다음에 다시 보며, 연달아 둘이면 그 걸음을 멈춘다(두뇌 장애로 후보를 버리지도, 쓸어 담지도 않게).

돈 · 시간: 하루 :data:`MAX_CHECKS` 건(한국 날짜 기준 — 걸음이 여러 번이어도 합쳐서), 시험 돈 줄(``EVAL_SPEND_KEY``)에 시험 설정의 '한 번 돈 상한'
안에서만 쓴다. 시험이 줄 섬 · 도는 중이면 쉰다. 덧붙인 문제가 :data:`.evals_settings.ADDED_CAP` 개이거나 기다리는 후보가
:data:`PENDING_CAP` 개이면 더 찾지 않는다. 저장된 차례에는 그때 초안이 근거로 든 지식 번호가 없어, 판정자는 근거 지식 없이 본다.

저장(SystemSetting :data:`POOL_KEY`): ``{"items": [{"id", "state", "code", "at"}], "day", "checks", "done"}`` — **번호 · 코드 · 때 · 수뿐,
글은 없다**. 기다리는 후보는 :data:`PENDING_CAP` 개, 나머지(``skipped`` · ``rejected`` · ``auto``)는 새 것 :data:`HISTORY_CAP` 개만 남긴다.
감사 줄 :data:`AUDIT_GROW`(번호 · 상태 · 코드만). 쓰기는 JSON 줄을 잠그고(:func:`.evals._locked` 와 같은 꼴) 커밋은 이 모듈이 건마다 한다
(사람이 정하는 :func:`approve` · :func:`reject` · :func:`remove_added` 는 커밋을 부르는 쪽에 맡긴다).
"""

from __future__ import annotations

import datetime
import logging
import re
import time
from collections import Counter
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy import or_, select

from foms.services.ai_staff import evals as store
from foms.services.ai_staff import evals_meaning as meaning
from foms.services.ai_staff.evals_settings import ADDED_CAP, SETTINGS_KEY, EvalError
from foms.services.cs_agent import brain
from foms.services.cs_agent.brain_spend import (
    EVAL_SPEND_KEY, BrainError, BrainNotReady, SpendCapReached, kst_now, spent_today,
)
from foms.services.cs_agent.case_memory import OUTCOME_DIRECT, OUTCOME_EDITED, text_similarity
from foms.services.cs_agent.edit_detail_settings import switch_value
from foms.services.cs_agent.handoff_learn_settings import EVAL_GROW_FIELD
from foms.services.cs_agent.learning_brain import OFF_DRAFT, OFF_STOP, OFF_SWITCH
from foms.services.cs_agent.masking import MASK_TOKENS
from foms.services.cs_agent.settings import read_settings
from foms.services.cs_agent.turns import DRAFT_OFF, draft_mode, read_switch
from models import CsAgentTurn, SystemSetting

logger = logging.getLogger(__name__)

__all__ = [
    "AUDIT_GROW", "MAX_CHECKS", "PENDING_CAP", "POOL_KEY", "approve", "pending", "read_pool", "reject", "remove_added",
    "run_eval_grow", "strip_masks",
]

POOL_KEY = "ai_staff_eval_case_pool"
AUDIT_GROW = "AI_STAFF_EVAL_GROW"
PENDING, REJECTED, AUTO, SKIPPED = "pending", "rejected", "auto", "skipped"
STATES = (PENDING, REJECTED, AUTO, SKIPPED)
#: 하루 AI 확인 건수 · 기다리는 후보 · 남기는 지난 기록 수.
MAX_CHECKS, PENDING_CAP, HISTORY_CAP = 10, 50, 500
#: 지식 이음 하나에 후보 · 덧붙임 합쳐 몇 개까지 · 직원 답 최소 글자 수(가림 표시 뺀 뒤) · 같은 질문으로 보는 글자 비슷함.
PER_LINK, MIN_REPLY, SIMILAR = 3, 20, 0.8
#: 한 번에 훑는 차례 수 상한 · 한 걸음 시간 상한(초).
SCAN_LIMIT, BUDGET_S = 3000, 8 * 60
SIMILAR_CODE, UNKNOWN_STREAK = "similar", 2
_LINK_MASK = re.compile(r"\[링크:[^\]]*\]")
_monotonic = time.monotonic  # 시험이 바꾼다


# ── 가림 표시 · 후보 표 ─────────────────────────────────────────────────
def strip_masks(text: Optional[str]) -> str:
    """가림 표시(``[이름]`` · ``[전화]`` · ``[링크:도메인]`` 따위)를 지우고 빈칸을 하나로 맞춘 글."""
    out = _LINK_MASK.sub(" ", text or "")
    for token in MASK_TOKENS:
        if not token.endswith(":"):  # '[링크:' 는 위에서 닫는 괄호까지 지웠다
            out = out.replace(token, " ")
    return " ".join(out.split())


def _iso(now: datetime.datetime) -> str:
    return store.naive_utc(now).isoformat(timespec="seconds")


def _item_ok(item: Any) -> bool:
    return (isinstance(item, dict) and isinstance(item.get("id"), int) and not isinstance(item.get("id"), bool)
            and item["id"] > 0 and item.get("state") in STATES and isinstance(item.get("code"), str)
            and isinstance(item.get("at"), str))


def _doc(row: Optional[SystemSetting]) -> dict[str, Any]:
    """저장 값 → ``{"items", "day", "checks", "done"}`` 사본(꼴이 틀린 줄은 버린다)."""
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    items = value.get("items") if isinstance(value.get("items"), list) else []
    checks = value.get("checks")
    return {"items": [{k: item[k] for k in ("id", "state", "code", "at")} for item in items if _item_ok(item)],
            "day": value.get("day") if isinstance(value.get("day"), str) else None,
            "checks": checks if isinstance(checks, int) and not isinstance(checks, bool) and checks >= 0 else 0,
            "done": value.get("done") is True}


def read_pool(session: Any) -> dict[str, Any]:
    """후보 표 읽기(없으면 빈 표) — 읽기만 한다."""
    return _doc(session.get(SystemSetting, POOL_KEY, populate_existing=True))


def pending(session: Any) -> list[int]:
    """사장님 확인을 기다리는 후보 번호(찾은 차례 그대로)."""
    return [item["id"] for item in read_pool(session)["items"] if item["state"] == PENDING]


def _pool_row(session: Any) -> SystemSetting:
    """후보 표 줄을 잠가 읽는다(없으면 만든다 — 커밋은 부르는 쪽)."""
    row = (session.query(SystemSetting).filter(SystemSetting.setting_key == POOL_KEY)
           .populate_existing().with_for_update().first())
    if row is None:
        row = SystemSetting(setting_key=POOL_KEY, setting_value={},
                            description="AI 직원 — 상담 AI 시험 문제 후보 표(번호 · 상태 · 코드만, 글 없음 — 설계서 2026-12-15-ai-eval-grow-from-corrections 3.5)")
        session.add(row)
        session.flush()
    return row


def _trim(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """기다리는 후보는 모두, 나머지는 새 것 :data:`HISTORY_CAP` 개만."""
    rest = [item for item in items if item["state"] != PENDING]
    keep = {id(item) for item in rest[-HISTORY_CAP:]}
    return [item for item in items if item["state"] == PENDING or id(item) in keep]


def _store(row: SystemSetting, doc: dict[str, Any], item: Optional[dict[str, Any]] = None) -> None:
    """표 줄에 쓴다(번호가 같은 옛 줄은 ``item`` 으로 바꾼다 — 가장 뒤로)."""
    items = [i for i in doc["items"] if item is None or i["id"] != item["id"]]
    if item is not None:
        items.append(item)
    store._put(row, {**doc, "items": _trim(items)})  # noqa: SLF001 — 평가 설정 줄과 같은 쓰기 꼴


def _set_added(session: Any, ids: list[int]) -> None:
    """시험 설정의 ``added_ids`` 만 바꾼다(줄을 잠근 뒤 읽어 다른 칸을 잃지 않는다)."""
    row = store._locked(session, SETTINGS_KEY)  # noqa: SLF001
    store._put(row, {**store.read_eval_settings(session).as_dict(), "added_ids": ids})  # noqa: SLF001


def _audit(session: Any, actor_id: Optional[int], message: str, detail: dict[str, Any]) -> None:
    store._audit(session, actor_id, AUDIT_GROW, message, detail)  # type: ignore[arg-type]  # noqa: SLF001 — 자동이면 사람 칸 비움


# ── 사람이 정하는 함수(다음 단계의 주소가 부른다) ─────────────────────────
def _pending_item(doc: dict[str, Any], item_id: int) -> dict[str, Any]:
    item = next((i for i in doc["items"] if i["id"] == item_id and i["state"] == PENDING), None)
    if item is None:
        raise EvalError("EVAL_GROW_GONE")
    return item


def approve(session: Any, item_id: int, actor: Any, *, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """기다리는 후보를 시험에 덧붙인다(ADMIN 만 — 커밋은 부르는 쪽). 후보 줄은 ``auto`` 로 바뀐다.

    Raises:
        EvalError: ``EVAL_FORBIDDEN`` · ``EVAL_GROW_GONE``(기다리는 후보가 아님) · ``EVAL_ADDED_FULL``(덧붙인 문제가 가득).
    """
    viewer = store._admin(actor)  # noqa: SLF001
    row = _pool_row(session)
    doc = _doc(row)
    item = _pending_item(doc, item_id)
    added = list(store.read_eval_settings(session).added_ids)
    if item_id not in added:
        if len(added) >= ADDED_CAP:
            raise EvalError("EVAL_ADDED_FULL")
        _set_added(session, [*added, item_id])
    _store(row, doc, {**item, "state": AUTO, "at": _iso(now or datetime.datetime.now(datetime.timezone.utc))})
    _audit(session, int(viewer.user_id), "AI 시험 문제 후보 덧붙임 1건", {"id": item_id, "state": AUTO, "by": "owner"})
    session.flush()
    return {"id": item_id, "state": AUTO}


def reject(session: Any, item_id: int, actor: Any, *, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """기다리는 후보를 물린다(ADMIN 만 — 다시 찾지 않는다). 커밋은 부르는 쪽."""
    viewer = store._admin(actor)  # noqa: SLF001
    row = _pool_row(session)
    doc = _doc(row)
    item = _pending_item(doc, item_id)
    _store(row, doc, {**item, "state": REJECTED, "at": _iso(now or datetime.datetime.now(datetime.timezone.utc))})
    _audit(session, int(viewer.user_id), "AI 시험 문제 후보 물림 1건", {"id": item_id, "state": REJECTED, "by": "owner"})
    session.flush()
    return {"id": item_id, "state": REJECTED}


def remove_added(session: Any, item_id: int, actor: Any, *, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """덧붙인 문제를 뺀다(ADMIN 만 — 후보 표에 ``rejected`` 로 남겨 다시 찾지 않는다). 커밋은 부르는 쪽."""
    viewer = store._admin(actor)  # noqa: SLF001
    row = _pool_row(session)
    doc = _doc(row)
    added = list(store.read_eval_settings(session).added_ids)
    if item_id not in added:
        raise EvalError("EVAL_GROW_GONE")
    _set_added(session, [n for n in added if n != item_id])
    old = next((i for i in doc["items"] if i["id"] == item_id), None)
    _store(row, doc, {"id": item_id, "state": REJECTED, "code": old["code"] if old else "removed",
                      "at": _iso(now or datetime.datetime.now(datetime.timezone.utc))})
    _audit(session, int(viewer.user_id), "AI 시험 덧붙인 문제 뺌 1건", {"id": item_id, "state": REJECTED, "by": "owner"})
    session.flush()
    return {"id": item_id, "state": REJECTED}


# ── 찾기 ─────────────────────────────────────────────────────────────────
def _link_key(doc: Any) -> Optional[str]:
    key = doc.get("key") if isinstance(doc, dict) else None
    return key if isinstance(key, str) and key else None


def _scan(session: Any, at: datetime.datetime) -> list[Any]:
    """규칙 거르기(1) — 새 차례부터. 직원 답 길이는 가림 표시를 뺀 뒤 파이썬이 잰다."""
    turn = CsAgentTurn
    stmt = (select(turn.id, turn.chat_id, turn.knowledge_link, turn.masked_question, turn.staff_reply_masked)
            .where(*store._where(at), turn.masked_draft.isnot(None), turn.masked_draft != "",  # noqa: SLF001
                   turn.staff_reply_masked.isnot(None), turn.outcome.in_((OUTCOME_EDITED, OUTCOME_DIRECT)),
                   or_(turn.edit_reason.is_(None), turn.edit_reason != "tone"))
            .order_by(turn.id.desc()).limit(SCAN_LIMIT))
    return [row for row in session.execute(stmt) if len(strip_masks(row.staff_reply_masked)) >= MIN_REPLY]


def _held(session: Any, ids: Iterable[int]) -> list[Any]:
    """이미 덧붙였거나 기다리는 후보의 (상담 · 지식 이음 · 질문)."""
    wanted = list(ids)
    if not wanted:
        return []
    stmt = select(CsAgentTurn.id, CsAgentTurn.chat_id, CsAgentTurn.knowledge_link, CsAgentTurn.masked_question)
    return list(session.execute(stmt.where(CsAgentTurn.id.in_(wanted))))


def _busy(session: Any, now: datetime.datetime) -> bool:
    """시험이 줄 섬 · 도는 중인가(소식이 끊긴 줄은 아니다)."""
    at = store.naive_utc(now)
    return any(run.get("status") in store.ACTIVE and not store.is_stale(run, at) for run in store.latest_results(session))


def _off(session: Any) -> tuple[Optional[str], Any]:
    """돌지 않을 까닭(없으면 ``None``) · 패널 설정. 꺼져 있으면 후보 표 · 시험 줄을 읽지 않는다."""
    cfg = read_settings(session, log=False)
    if not switch_value(cfg, EVAL_GROW_FIELD):
        return OFF_SWITCH, cfg
    if not read_switch(session):
        return OFF_STOP, cfg
    if draft_mode(session) == DRAFT_OFF:
        return OFF_DRAFT, cfg
    return None, cfg


def _decide(votes: list[str]) -> tuple[str, str]:
    """판정 표 목록 → (상태, 코드). 두 표가 같은 까닭의 '안 됨'이면 덧붙임, 갈리면 확인 대기, '됨'이면 지나감."""
    if len(votes) >= 3:
        return PENDING, ",".join(votes)
    first = votes[0]
    if len(votes) == 2 and votes[1] == first and first in meaning.FAILS:
        return AUTO, first
    return SKIPPED, "pass" if first == meaning.PASS else first


def _record(session: Any, *, now: datetime.datetime, day: str, item_id: int, state: Optional[str], code: str, checked: bool,
            add: bool) -> None:
    """후보 한 건의 결과 + 그날 확인 수를 한 번에 쓰고 커밋한다(덧붙임이면 시험 설정도 같이)."""
    row = _pool_row(session)
    doc = _doc(row)
    base = doc if doc["day"] == day else {"items": doc["items"], "day": day, "checks": 0, "done": False}
    if add:
        added = list(store.read_eval_settings(session).added_ids)
        if item_id not in added:
            _set_added(session, [*added, item_id])
    item = {"id": item_id, "state": state, "code": code, "at": _iso(now)} if state else None  # 판정을 못 받았으면 적지 않는다(다음에 다시)
    _store(row, {**base, "checks": base["checks"] + int(checked)}, item)
    if state in (AUTO, PENDING):
        _audit(session, None, f"AI 시험 문제 후보 {state}", {"id": item_id, "state": state, "code": code, "by": "system"})
    session.commit()


def _close_day(session: Any, day: str, *, done: bool) -> None:
    """그날 몫을 닫는다(더 찾을 것이 없다) — 같은 날 다음 걸음은 훑지 않는다."""
    row = _pool_row(session)
    doc = _doc(row)
    base = doc if doc["day"] == day else {**doc, "day": day, "checks": 0, "done": False}
    store._put(row, {**base, "done": done})  # noqa: SLF001
    session.commit()


def _judge(session: Any, api: Any, cfg: Any, now: datetime.datetime, cap: Decimal, cand: Any) -> list[str]:
    """저장된 AI 초안을 시험과 같은 판정자에게 묻는다 — (표 목록). 쓴 돈은 시험 돈 줄이 늘어난 만큼(부른 쪽이 센다)."""
    turn = session.execute(select(CsAgentTurn.masked_draft, CsAgentTurn.masked_context)
                           .where(CsAgentTurn.id == cand.id)).one()
    _final, votes, _why = meaning.steady_verdict_noted(
        session, api, cfg=cfg, now=now, cap=cap, question=cand.masked_question or "", staff_reply=cand.staff_reply_masked or "",
        draft=turn.masked_draft or "", context=turn.masked_context or "", evidence=(), photos=(), figures=())
    return votes


def _api(client: Any) -> Any:
    brain._check_environment(need_key=client is None)  # noqa: SLF001 — 두뇌 한 곳의 준비 확인
    return client if client is not None else brain._default_client()  # noqa: SLF001


def _step(session: Any, *, now: datetime.datetime, client: Any) -> dict[str, Any]:
    off, cfg = _off(session)
    if off is not None:
        session.rollback()
        return {"off": off}
    settings = store.read_eval_settings(session)
    day = kst_now(now).date().isoformat()
    doc = read_pool(session)
    held_ids = [i["id"] for i in doc["items"] if i["state"] == PENDING]
    checks = doc["checks"] if doc["day"] == day else 0
    reason = ("no_cap" if settings.cap_usd <= 0 else "added_full" if len(settings.added_ids) >= ADDED_CAP
              else "pending_full" if len(held_ids) >= PENDING_CAP
              else "day_done" if checks >= MAX_CHECKS or (doc["day"] == day and doc["done"])
              else "eval_busy" if _busy(session, now) else None)
    if reason is not None:
        session.rollback()
        return {"off": reason}
    counts: dict[str, Any] = {"day": day, "checked": 0, "auto": 0, "pending": 0, "skipped": 0, "halted": None}
    known = {*(i["id"] for i in doc["items"]), *settings.fixed_ids, *settings.excluded_ids, *settings.added_ids}
    mine = _held(session, [*settings.added_ids, *held_ids])
    chats = {row.chat_id for row in mine}
    links = Counter(key for key in (_link_key(row.knowledge_link) for row in mine) if key)
    questions = [row.masked_question or "" for row in mine]
    added_n, pending_n, unknown, spent = len(settings.added_ids), len(held_ids), 0, Decimal(0)
    api, started, exhausted = None, _monotonic(), True
    for cand in _scan(session, store.naive_utc(now)):
        key = _link_key(cand.knowledge_link)
        if cand.id in known or cand.chat_id in chats or (key and links[key] >= PER_LINK):
            continue
        stop = ("day_cap" if checks + counts["checked"] >= MAX_CHECKS else "added_full" if added_n >= ADDED_CAP
                else "pending_full" if pending_n >= PENDING_CAP else "time" if _monotonic() - started > BUDGET_S
                else "money_cap" if settings.cap_usd - spent <= 0 else None)
        if stop is not None:
            counts["halted"], exhausted = stop, False
            break
        if any(text_similarity(cand.masked_question or "", q) >= SIMILAR for q in questions):
            _record(session, now=now, day=day, item_id=cand.id, state=SKIPPED, code=SIMILAR_CODE, checked=False, add=False)
            counts["skipped"] += 1
            continue
        try:
            api = api if api is not None else _api(client)
            session.commit()  # 부르는 동안 읽기 트랜잭션을 열어 두지 않는다
            before = spent_today(session, now=now, key=EVAL_SPEND_KEY)
            try:
                votes = _judge(session, api, cfg, now, before + settings.cap_usd - spent, cand)
            finally:
                spent += max(Decimal(0), spent_today(session, now=now, key=EVAL_SPEND_KEY) - before)
        except (BrainNotReady, SpendCapReached) as exc:
            session.rollback()
            counts["halted"], exhausted = f"brain_{exc.code}", False
            break
        state, code = _decide(votes)
        unknown = unknown + 1 if code == meaning.UNKNOWN else 0
        if unknown:  # 판정자가 답을 못 냈다 — 후보 표에 적지 않고 다음 날 다시 본다(확인 수만 센다)
            _record(session, now=now, day=day, item_id=cand.id, state=None, code=code, checked=True, add=False)
            counts["checked"] += 1
            if unknown >= UNKNOWN_STREAK:
                counts["halted"], exhausted = meaning.UNKNOWN, False
                break
            continue
        _record(session, now=now, day=day, item_id=cand.id, state=state, code=code, checked=True, add=state == AUTO)
        counts["checked"] += 1
        counts[state] += 1
        if state in (AUTO, PENDING):
            chats.add(cand.chat_id)
            questions.append(cand.masked_question or "")
            if key:
                links[key] += 1
            added_n, pending_n = added_n + (state == AUTO), pending_n + (state == PENDING)
        if unknown >= UNKNOWN_STREAK:
            counts["halted"], exhausted = meaning.UNKNOWN, False
            break
    if exhausted or counts["halted"] == "day_cap":
        _close_day(session, day, done=True)
    counts["spent_usd"] = str(spent)
    logger.info("[AI 시험 늘리기] day=%s checked=%d auto=%d pending=%d skipped=%d halted=%s", day, counts["checked"],
                counts["auto"], counts["pending"], counts["skipped"], counts["halted"])
    return counts


def run_eval_grow(session: Any, *, now: datetime.datetime, client: Any = None) -> dict[str, Any]:
    """걸음 한 번(모듈 설명). 숫자 · 코드만 돌려준다 — ``{"off": 까닭}`` 이면 안 돌았고(꺼짐이면 표도 차례도 읽지 않는다),
    어떤 실패도 부른 쪽으로 올리지 않는다(``{"error": 예외 이름}``)."""
    try:
        return _step(session, now=now, client=client)
    except Exception as exc:  # noqa: BLE001 — 학습 바퀴를 깨지 않는다(글 없이 이름만 남긴다)
        session.rollback()
        logger.warning("[AI 시험 늘리기] 실패 — 바퀴는 이어 간다 code=%s", exc.code if isinstance(exc, BrainError) else type(exc).__name__)
        return {"error": type(exc).__name__}
