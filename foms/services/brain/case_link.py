"""상담 사례가 기댄 회사 지식 잇기 — 15분 바퀴의 학습 몫 한 걸음(설계 글 ``docs/plans/2026-12-12-case-to-knowledge-link-design.md``).

사례마다 지식 노드를 만들지 않는다(D355). 사례(직원이 답한 끝난 상담)의 가린 질문과 가린 직원 답을 뜻 벡터로 바꿔 가까운 회사 지식
후보 다섯을 찾고(:func:`candidates`), AI 가 직원 답이 기댄 지식 하나를 고른다(:mod:`.case_link_judge`). 결과는 사례 줄의 한 칸
(``CsAgentTurn.knowledge_link``)에 적는다 — ``{"v": 판 번호, "key": 지식 키 또는 null, "conf": …, "at": 고른 날, "topic": …}``.

- **높음만 센다**: 받침 상담 수(:mod:`.case_backrefs`)는 key 가 있고 conf 가 high 인 줄만 센다. mid 는 key 를 남기되 세지 않는다
  (12-13 정답 사례 재기: high 는 틀림으로 잡힌 31건을 읽어 보니 거의 다 정답표 쪽 잘못이었고, mid 는 37% — 설계서 '틀림 10% 넘으면 mid 뺌').
- **낮음 · 없음도 적는다**: key 는 null 이다(안 적으면 날마다 다시 묻는다). 없음은 주제별 '지식이 없는 질문' 요약(:func:`none_summary`)으로
  보인다. 쓸 수 없는 사례(가림 · 글 없음)는 conf ``skip`` 으로 적어 다시 묻지 않는다.
- **되돌리기는 판 번호로**: :func:`undo_version` 이 그 판이 적은 칸을 비운다(확신 등급만 골라서도 된다).
- **표**: 하루 표(SystemSetting 한 줄 — 날 · 잠깐 잠금 · 끝남 · 오늘 이미 시도한 사례 번호)와 요약 한 줄(화면은 그 줄만 읽는다 — 손님 글 원문은
  없다). 스위치(``case_link_enabled``)가 꺼져 있으면 표도 사례도 읽지 않는다.
- **돈 · 끊김**: 학습 돈 줄(:func:`foms.services.cs_agent.learning_brain.call_learning`)이 상한을 센다. 모자라거나 준비가 안 되면 그날 닫는다.
  부르기가 실패한 사례는 그날 다시 묻지 않고 다음 날 다시 한다. 하루 판정은 :data:`DAY_CALLS` 번까지이고, 밤 배우기 창(KST
  :data:`QUIET_HOURS`)에는 쉰다 — 밤 배우기 · 낮 잇기 · 상담 초안 몫을 먹지 않게.
- **바깥으로 보내는 글**: 사례 글을 뜻 벡터로 바꾸는 일은 '상담 사례 의미 검색 자료'(``CASE_FIELD``) 스위치가 켜져 있어야 한다.
- **사라진 지식**: 합치기 · 은퇴로 적힌 키가 살아 있는 지식이 아니게 되면 그 칸을 비워 다시 고르게 한다(:func:`clear_gone_keys`).

로그 · 결과에는 숫자 · 코드만 싣는다(글 · 키 · 이름 없음).
"""

from __future__ import annotations

import datetime
import logging
import time
from collections import Counter
from decimal import Decimal
from typing import Any, Iterable, Optional, Sequence

from sqlalchemy import null, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.persistence.brain.models import BrainObject
from foms.persistence.brain.vectors import brain_embeddings
from foms.services.brain.case_link_judge import CONF_HIGH, CONF_LOW, CONF_MID, CONF_NONE, Cand, Verdict, judge_case
from foms.services.brain.chat_settings import CASE_FIELD, EMBED_FIELD, read_chat_settings
from foms.services.brain.constants import STATUS_ACTIVE
from foms.services.brain.embed_sources import case_text
from foms.services.brain.embeddings import (
    MAX_BATCH, MODEL, SOURCE_CASE, SOURCE_ITEM, EmbedUnavailable, embed_texts, nearest_rows, off_reason as embed_off_reason,
    safe_text, store_vector, text_hash,
)
from foms.services.brain.store import is_current
from foms.services.cs_agent.brain_spend import BrainNotReady, SpendCapReached
from foms.services.cs_agent.case_material import case_pair
from foms.services.cs_agent.case_memory import LEARNING_OUTCOMES
from foms.services.cs_agent.handoff_learn_settings import CASE_LINK_FIELD
from foms.services.cs_agent.learning_brain import off_reason
from foms.services.cs_agent.state import KST
from models import CsAgentTurn, SystemSetting

logger = logging.getLogger(__name__)

__all__ = ["COUNTED_CONF", "DAY_CALLS", "EXCLUDED_TYPES", "KEPT_CONF", "QUIET_HOURS", "LINK_VERSION", "SKIP", "STORE_KEY", "SUMMARY_KEY", "TOP_K", "candidates",
           "case_vectors", "clear_gone_keys", "none_summary", "pending_cases", "read_summary", "refresh_summary", "run_case_link", "undo_version",
           "write_link"]

LINK_VERSION = 1
#: 후보에서 빼는 지식 유형 — 직원 답이 '기댈' 글이 아니라 목록 · 이름표 성격이다.
EXCLUDED_TYPES = ("option", "product_line", "part_kind", "bom_rule", "owner_decision")
TOP_K = 5
#: 받침 상담 수에 세는 확신 등급.
COUNTED_CONF = (CONF_HIGH,)
#: 칸에 지식 키를 남기는 확신 등급(mid 는 남기되 세지 않는다 — 나중에 다시 보거나 올릴 수 있게).
KEPT_CONF = (CONF_HIGH, CONF_MID)
SKIP = "skip"  # 쓸 수 없는 사례(가림 · 글 없음 · 벡터 없음)를 적는 등급 — 다시 묻지 않고 요약에도 안 센다
STORE_KEY = "cs_agent_case_link_day"
SUMMARY_KEY = "cs_agent_case_link_summary"
#: 운영 사례가 시작된 날(UTC) · 한 바퀴 몫 · 한 바퀴 시간 상한(초) · 잠깐 잠금 · 후보 글 길이 · 요약 칸 수 · 하루 시도 표지 상한.
SINCE = datetime.datetime(2026, 10, 29)
PER_PASS, BUDGET_S, LEASE = 10, 240, datetime.timedelta(minutes=10)
TEXT_CHARS, GROUPS_MAX, TOPICS_SHOWN, MAX_TRIED = 500, 20, 40, 600
OTHER_LABEL = "그 밖"
#: 하루 판정 상한(지난 사례 몰아 돌리기는 :mod:`scripts.maintenance.brain_case_link_backfill` 몫) · 쉬는 시간(밤 배우기 창과 같다).
DAY_CALLS, QUIET_HOURS = 100, (0, 7)


# ── 사례 · 후보 ─────────────────────────────────────────────────────────
def pending_cases(session: Any, *, since: datetime.datetime, limit: int,
                  skip: Iterable[int] = ()) -> list[tuple[int, Optional[str], Optional[str]]]:
    """칸이 빈 끝난 사례 ``(번호, 가린 질문, 가린 직원 답)`` — 직원 답이 있고 떼어 두지 않은 것, 새 것부터. ``skip`` 번호는 뺀다."""
    stmt = select(CsAgentTurn.id, CsAgentTurn.masked_question, CsAgentTurn.staff_reply_masked).where(
        CsAgentTurn.knowledge_link.is_(None), CsAgentTurn.outcome.in_(LEARNING_OUTCOMES), CsAgentTurn.held_out.is_(False),
        CsAgentTurn.masked_question.isnot(None), CsAgentTurn.staff_reply_masked.isnot(None), CsAgentTurn.created_at >= since)
    skipped = sorted({int(i) for i in skip})
    if skipped:
        stmt = stmt.where(CsAgentTurn.id.notin_(skipped))
    return [(int(i), q, a) for i, q, a in session.execute(stmt.order_by(CsAgentTurn.id.desc()).limit(int(limit))).all()]


def case_vectors(session: Any, ids: Iterable[int]) -> dict[int, list[float]]:
    """사례 번호 → 뜻 벡터(``cs_case`` 근원 — 없는 번호는 빠진다)."""
    wanted = sorted({str(int(i)) for i in ids})
    if not wanted:
        return {}
    rows = session.execute(select(brain_embeddings.c.source_key, brain_embeddings.c.embedding).where(
        brain_embeddings.c.source_kind == SOURCE_CASE, brain_embeddings.c.model == MODEL,
        brain_embeddings.c.source_key.in_(wanted))).all()
    return {int(key): [float(x) for x in vector] for key, vector in rows}


def _fill_vectors(session: Any, bodies: dict[int, str], have: dict[int, list[float]], *, cfg: Any,
                  now: datetime.datetime) -> dict[int, list[float]]:
    """벡터가 없는 사례만 만들어 남긴다(묶음마다 커밋 — :func:`foms.services.brain.embed_sources._store_todo` 와 같은 길).
    실패는 :class:`EmbedUnavailable`. 모두 담은 사본을 돌려준다."""
    out = dict(have)
    todo = [(i, b) for i, b in bodies.items() if i not in out]
    for start in range(0, len(todo), MAX_BATCH):
        chunk = todo[start:start + MAX_BATCH]
        for (turn_id, body), vector in zip(chunk, embed_texts(session, [b for _i, b in chunk], input_type="document",
                                                              cfg=cfg, now=now)):
            store_vector(session, SOURCE_CASE, str(turn_id), None, vector, text_hash(body), now)
            out[turn_id] = vector
        session.commit()
    return out


def candidates(session: Any, vector: Sequence[float]) -> list[Cand]:
    """뜻이 가까운 살아 있는 지식 후보 — 가까운 순 :data:`TOP_K` 개. 유형 :data:`EXCLUDED_TYPES` 는 뺀다. 글은 :data:`TEXT_CHARS` 자까지,
    바깥 처리자에게 보내도 되는 것(:func:`.embeddings.safe_text`)만."""
    join = ((brain_embeddings.c.source_key == BrainObject.item_key) & (brain_embeddings.c.source_version == BrainObject.version))
    found = nearest_rows(session, list(vector), source_kind=SOURCE_ITEM, target=BrainObject, on=join, limit=TOP_K,
                         where=(is_current(BrainObject), BrainObject.status == STATUS_ACTIVE,
                                BrainObject.item_type.notin_(EXCLUDED_TYPES)))
    if not found:
        return []
    rows = {row.item_key: row for row in session.scalars(select(BrainObject).where(
        is_current(BrainObject), BrainObject.item_key.in_([key for key, _s in found])))}
    out: list[Cand] = []
    for key, _similar in found:
        row = rows.get(key)
        body = ((row.text or row.name or "") if row is not None else "")[:TEXT_CHARS]
        if row is not None and safe_text(f"{row.name}\n{body}"):
            out.append(Cand(key, row.item_type, row.name or "", body))
    return out


def clear_gone_keys(session: Any) -> int:
    """적힌 키가 지금 살아 있는 지식이 아닌 칸을 비운다(합치기 · 은퇴 뒤 다시 고르게). 커밋한다 — 비운 줄 수."""
    alive = select(BrainObject.item_key).where(is_current(BrainObject), BrainObject.status == STATUS_ACTIVE)
    key = CsAgentTurn.knowledge_link["key"].as_string()
    done = session.execute(update(CsAgentTurn).where(CsAgentTurn.knowledge_link.isnot(None), key.isnot(None),
                                                     key.notin_(alive))
                           .values(knowledge_link=null()).execution_options(synchronize_session=False))
    session.commit()
    return int(done.rowcount or 0)


# ── 적기 · 되돌리기 ──────────────────────────────────────────────────────
def link_doc(verdict: Verdict, *, day: str) -> dict[str, Any]:
    """사례 칸에 적을 값. key 는 high · mid 일 때만 남는다(낮음 · 없음 · 쓸 수 없음은 null)."""
    kept = verdict.key is not None and verdict.conf in KEPT_CONF
    return {"v": LINK_VERSION, "key": verdict.key if kept else None, "conf": verdict.conf, "at": day,
            "topic": verdict.topic if verdict.conf == CONF_NONE else None}


def write_link(session: Any, turn_id: int, verdict: Verdict, *, day: str) -> bool:
    """칸이 아직 빈 사례에만 적는다(사람 · 다른 바퀴가 먼저 적었으면 건드리지 않는다). 커밋한다 — 적었으면 참."""
    done = session.execute(update(CsAgentTurn).where(CsAgentTurn.id == int(turn_id), CsAgentTurn.knowledge_link.is_(None))
                           .values(knowledge_link=link_doc(verdict, day=day)).execution_options(synchronize_session=False))
    session.commit()
    return bool(done.rowcount)


def undo_version(session: Any, version: int, *, conf: Optional[str] = None) -> int:
    """그 판이 적은 칸을 비운다(``conf`` 를 주면 그 확신 등급만). 커밋한다 — 비운 줄 수."""
    stmt = update(CsAgentTurn).where(CsAgentTurn.knowledge_link.isnot(None),
                                     CsAgentTurn.knowledge_link["v"].as_integer() == int(version))
    if conf is not None:
        stmt = stmt.where(CsAgentTurn.knowledge_link["conf"].as_string() == conf)
    done = session.execute(stmt.values(knowledge_link=null()).execution_options(synchronize_session=False))
    session.commit()
    refresh_summary(session, datetime.datetime.now(datetime.timezone.utc))  # 화면 요약도 바로 맞춘다
    return int(done.rowcount or 0)


# ── '지식이 없는 질문' 요약 ───────────────────────────────────────────────
def none_summary(session: Any) -> dict[str, Any]:
    """key 없이 '없음'으로 적힌 줄을 주제별로 묶는다 — ``{"total", "groups": [{"label", "count", "last"}]}``(많은 순 · 이름 순,
    :data:`GROUPS_MAX` 칸). 글은 주제 이름뿐이다(손님 글 원문 없음)."""
    rows = session.execute(select(CsAgentTurn.knowledge_link).where(
        CsAgentTurn.knowledge_link.isnot(None), CsAgentTurn.knowledge_link["conf"].as_string() == CONF_NONE)).scalars().all()
    count: Counter[str] = Counter()
    last: dict[str, str] = {}
    for doc in rows:
        if not isinstance(doc, dict) or doc.get("key") is not None:
            continue
        label = doc.get("topic") if isinstance(doc.get("topic"), str) and doc.get("topic") else OTHER_LABEL
        count[label] += 1
        at = doc.get("at") if isinstance(doc.get("at"), str) else ""
        last[label] = max(last.get(label, ""), at)
    ranked = sorted(count.items(), key=lambda kv: (kv[0] == OTHER_LABEL, -kv[1], kv[0]))[:GROUPS_MAX]
    return {"total": sum(count.values()), "groups": [{"label": k, "count": n, "last": last[k]} for k, n in ranked]}


def refresh_summary(session: Any, now: datetime.datetime) -> dict[str, Any]:
    """요약을 다시 세어 설정 표 한 줄에 둔다(커밋). 화면은 이 줄만 읽는다."""
    value = {**none_summary(session), "at": now.astimezone(KST).isoformat(timespec="seconds"), "v": LINK_VERSION}
    row = session.get(SystemSetting, SUMMARY_KEY, populate_existing=True)
    if row is None:
        session.add(SystemSetting(setting_key=SUMMARY_KEY, setting_value=value,
                                  description="AI 상담팀원 사례 → 지식 잇기 — 지식이 없는 질문 주제별 요약(숫자 · 주제 이름만)"))
    else:
        row.setting_value = value
        flag_modified(row, "setting_value")
    session.commit()
    return value


def read_summary(session: Any) -> Optional[dict[str, Any]]:
    """저장된 요약(없으면 ``None``) — 읽기만 한다."""
    row = session.get(SystemSetting, SUMMARY_KEY, populate_existing=True)
    return row.setting_value if row is not None and isinstance(row.setting_value, dict) else None


def _known_topics(session: Any) -> list[str]:
    value = read_summary(session) or {}
    groups = value.get("groups") if isinstance(value.get("groups"), list) else []
    labels = [g.get("label") for g in groups if isinstance(g, dict) and isinstance(g.get("label"), str)]
    return [label for label in labels if label != OTHER_LABEL][:TOPICS_SHOWN]


# ── 하루 표(SystemSetting 한 줄) ──────────────────────────────────────────
def _doc(row: Any, day: str) -> dict[str, Any]:
    """저장 값 → ``{"day", "lease", "done", "tried", "calls"}`` 사본(다른 날이면 모두 새 날 값)."""
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    if value.get("day") != day:
        return {"day": day, "lease": None, "done": False, "tried": [], "calls": 0}
    tried = [i for i in value.get("tried") or [] if isinstance(i, int) and not isinstance(i, bool)]
    calls = value.get("calls") if isinstance(value.get("calls"), int) and not isinstance(value.get("calls"), bool) else 0
    return {"day": day, "lease": value.get("lease") if isinstance(value.get("lease"), str) else None,
            "done": value.get("done") is True, "tried": tried, "calls": calls}


def _leased(doc: dict[str, Any], now: datetime.datetime) -> bool:
    try:
        return doc["lease"] is not None and datetime.datetime.fromisoformat(doc["lease"]) > now
    except ValueError:
        return False


def _locked(session: Any) -> Any:
    """표 줄을 잠가 읽는다(없으면 먼저 만들어 커밋 — 두 컨테이너가 같이 만들면 하나만 남는다)."""
    if session.get(SystemSetting, STORE_KEY) is None:
        session.add(SystemSetting(setting_key=STORE_KEY, setting_value={},
                                  description="AI 상담팀원 사례 → 지식 잇기 — 하루 표(잠금 · 오늘 시도한 사례)"))
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
    return session.get(SystemSetting, STORE_KEY, populate_existing=True, with_for_update=True)


def _put(row: Any, doc: dict[str, Any]) -> None:
    row.setting_value = doc
    flag_modified(row, "setting_value")


def _claim(session: Any, day: str, now: datetime.datetime) -> Optional[dict[str, Any]]:
    """잠깐 잠금을 남기고(커밋) 오늘 표를 돌려준다 — 닫혔거나 다른 바퀴가 도는 중이면 ``None``."""
    row = _locked(session)
    doc = _doc(row, day)
    if doc["done"] or _leased(doc, now):
        session.rollback()
        return None
    _put(row, {**doc, "lease": (now + LEASE).isoformat()})
    session.commit()
    return doc


def _finish(session: Any, day: str, tried: Sequence[int], *, done: bool, calls: int = 0) -> None:
    """잠금을 풀고 오늘 시도한 번호 · 판정 수를 남긴다(커밋). ``done`` 이거나 판정이 :data:`DAY_CALLS` 에 닿으면 그날을 닫는다."""
    row = _locked(session)
    doc = _doc(row, day)
    total = doc["calls"] + int(calls)
    _put(row, {**doc, "tried": list(dict.fromkeys([*doc["tried"], *tried]))[-MAX_TRIED:], "lease": None,
               "done": doc["done"] or done or total >= DAY_CALLS, "calls": total})
    session.commit()


# ── 한 걸음 ──────────────────────────────────────────────────────────────
def _counts(day: str) -> dict[str, Any]:
    return {"day": day, "pending": 0, "judged": 0, "linked": 0, "mid": 0, "low": 0, "none": 0, "skipped": 0, "no_cand": 0, "failed": 0,
            "embedded": 0, "regone": 0, "spent_usd": "0", "halted": None}


def _judge_all(session: Any, items: list[tuple[int, str, str]], vectors: dict[int, list[float]], *, cfg: Any, day: str,
               now: datetime.datetime, client: Any, counts: dict[str, Any], tried: list[int], started: float,
               room: int) -> None:
    """사례마다 후보 → 판정 → 적기(건마다 커밋). 돈 상한 · 준비 안 됨이면 멈추고 ``counts["halted"]`` 에 코드."""
    topics = _known_topics(session)
    spent = Decimal(0)
    for turn_id, question, answer in items:
        if time.monotonic() - started > BUDGET_S:
            counts["halted"] = "time"
            break
        if counts["judged"] + counts["failed"] >= room:
            counts["halted"] = "day_cap"
            break
        found = candidates(session, vectors[turn_id])
        if not found:
            counts["no_cand"] += 1
            tried.append(turn_id)
            continue
        try:
            verdict = judge_case(session, question=question, answer=answer, cands=found, topics=topics, cfg=cfg, now=now,
                                 client=client)
        except (BrainNotReady, SpendCapReached) as exc:
            counts["halted"] = f"brain_{exc.code}"
            break
        tried.append(turn_id)
        if verdict is None:
            counts["failed"] += 1
            continue
        spent += verdict.cost
        counts["judged"] += 1
        if write_link(session, turn_id, verdict, day=day):
            counts["linked" if verdict.key and verdict.conf in COUNTED_CONF else "mid" if verdict.conf == CONF_MID
                   else "low" if verdict.conf == CONF_LOW else "none" if verdict.conf == CONF_NONE else "linked"] += 1
            if verdict.topic and verdict.topic not in topics:
                topics.append(verdict.topic)
    counts["spent_usd"] = str(spent)


def _off(session: Any, now: datetime.datetime) -> tuple[Optional[str], Any, Any]:
    """돌지 않을 까닭(없으면 ``None``) · 학습 설정 · 뜻 찾기 설정."""
    off, cfg = off_reason(session, CASE_LINK_FIELD)
    if off is not None:
        return off, cfg, None
    if QUIET_HOURS[0] <= now.astimezone(KST).hour < QUIET_HOURS[1]:
        return "quiet_hours", cfg, None
    chat_cfg = read_chat_settings(session)
    for field in (EMBED_FIELD, CASE_FIELD):  # 지식 뜻 찾기 · 상담 글 바깥 보내기 둘 다 켜져야 한다
        reason = embed_off_reason(session, chat_cfg, field)
        if reason is not None:
            return f"embed_{reason}", cfg, chat_cfg
    return None, cfg, chat_cfg


def _prepare(session: Any, items: list[tuple[int, Optional[str], Optional[str]]], *, day: str,
             counts: dict[str, Any]) -> tuple[list[tuple[int, str, str]], dict[int, str]]:
    """보낼 수 있는 사례만 고른다 — 가림 · 글 없음은 :data:`SKIP` 으로 적어 다시 묻지 않는다(모델에 보내지 않는다)."""
    usable: list[tuple[int, str, str]] = []
    bodies: dict[int, str] = {}
    for turn_id, question, answer in items:
        pair, body = case_pair(question or "", answer or ""), case_text(question, answer)
        if pair is None or body is None:
            write_link(session, turn_id, Verdict(None, SKIP, None, Decimal(0)), day=day)
            counts["skipped"] += 1
            continue
        usable.append((turn_id, pair[0], pair[1]))
        bodies[turn_id] = body
    return usable, bodies


def run_case_link(session: Any, *, now: datetime.datetime, client: Any = None) -> dict[str, Any]:
    """걸음 한 번(모듈 설명). 숫자 · 코드만 돌려준다 — 안 돌면 ``{"off": 까닭}``(꺼짐이면 표 · 사례를 읽지도 쓰지도 않는다)."""
    off, cfg, chat_cfg = _off(session, now)
    if off is not None:
        session.rollback()
        return {"off": off}
    day = now.astimezone(KST).date().isoformat()
    doc = _claim(session, day, now)
    if doc is None:
        return {"off": "busy"}
    counts, tried, started = _counts(day), [], time.monotonic()
    try:
        counts["regone"] = clear_gone_keys(session)
        items = pending_cases(session, since=SINCE, limit=PER_PASS, skip=doc["tried"])
        counts["pending"] = len(items)
        usable, bodies = _prepare(session, items, day=day, counts=counts)
        if usable:
            have = case_vectors(session, bodies)
            vectors = _fill_vectors(session, bodies, have, cfg=chat_cfg, now=now)
            counts["embedded"] = len(vectors) - len(have)
            _judge_all(session, usable, vectors, cfg=cfg, day=day, now=now, client=client, counts=counts, tried=tried,
                       started=started, room=max(0, DAY_CALLS - doc["calls"]))
    except EmbedUnavailable as exc:
        session.rollback()
        counts["halted"] = f"embed_{exc.code}"
    except Exception:
        session.rollback()
        counts["halted"] = "error"
        raise
    finally:
        if counts["linked"] or counts["mid"] or counts["none"] or counts["low"] or counts.get("regone"):
            refresh_summary(session, now)
        _finish(session, day, tried, done=str(counts["halted"]).startswith(("brain_", "embed_")),
                calls=counts["judged"] + counts["failed"])
    logger.info("[CS 사례 잇기] day=%s pending=%d judged=%d linked=%d mid=%d low=%d none=%d skipped=%d no_cand=%d failed=%d "
                "embedded=%d regone=%d halted=%s", day, counts["pending"], counts["judged"], counts["linked"], counts["mid"],
                counts["low"], counts["none"], counts["skipped"], counts["no_cand"], counts["failed"], counts["embedded"],
                counts.get("regone", 0), counts["halted"])
    return counts
