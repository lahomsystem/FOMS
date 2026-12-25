"""밤 배우기가 낸 지식 제안을 관문으로 거르고, 통과한 것을 회사 지식 제안으로 넣는 조각들을 모았다.

제안을 하나씩 도는 곳은 `handoff_learning.route` 다. 막힌 제안은 까닭 코드로만 알린다. 관문은 이 차례로 본다.
1. 꼴(form), 2. 개인정보와 한자(mask), 3. 근거(evidence): 이번에 보낸 상담만 근거로 인정한다.
4. 숫자(numbers): 이미 있는 지식이나 근거로 든 직원 답에 그대로 있는 숫자만 받는다. 다른 말(differs)은 보지 않는다.
5. 고칠 대상(target): 고칠 수 있고 지시문에 글 전체가 실린 항목만 고친다.
6. 같음(same), 7. 겹침(open_proposal · rejected_before): 비슷한 제안이 열려 있거나 거절된 적이 있으면 넣지 않는다.

- 다른 말: 직원 말이 승인된 지식과 어긋나면 지식은 그대로 두고 엇갈림 카드를 올려 사람이 고르게 한다(_differs_card).
- 바로 고침: 같은 다른 말이 서로 다른 손님 DIFFERS_MIN_CHATS 곳 이상에서 나오면 고친 전체 글을 돌려준다(_fix_text).
  앞선 카드의 손님도 함께 세고, 합쳐진 카드는 close_cards 로 닫는다.
- 바로 반영: '배운 것 바로 반영'이 켜져 있으면 그 자리에서 반영한다(apply_now). 막히면 제안은 열린 채 남는다.
"""

from __future__ import annotations

import datetime
import re
from typing import Any, Callable, Optional, Sequence

from sqlalchemy import and_, or_, select, update

from foms.areas.assistant.service.case.memory import text_similarity
from foms.areas.assistant.service.channel_read import naive_utc
from foms.areas.assistant.service.handoff_learning.prompt import DIFFERS, ITEM_TYPES, OPS, updatable, whole_shown
from foms.areas.assistant.service.send.reply import SEND_BRAND
from foms.areas.assistant.service.state import KST
from foms.persistence.brain.models import BrainChange
from foms.services.brain.ai_gates import STUB_TYPES
from foms.services.brain.apply import AutoLearn, apply_change
from foms.services.brain.constants import (
    CHANGE_APPLIED,
    CHANGE_EXPIRED,
    CHANGE_OPEN,
    CHANGE_REJECTED,
    OP_CREATE,
    OP_UPDATE,
    SCOPE_ALL,
    STATUS_ACTIVE,
    TYPE_GRADES,
)
from foms.services.brain.errors import BrainError as BrainStoreError, BrainGateError
from foms.services.brain.gates import FAIL, numbers_known, text_gates
from foms.services.brain.photo_cards import ABOUT_PREFIX, DIFFERS_LINE
from foms.services.brain.proposals import Proposer, after_values, propose_create, propose_update
from foms.services.brain.store import current_object
from models import CsAgentTurn, SecurityLog

__all__ = [
    "AGENT", "CARD_PREFIX", "CLASH_HEAD", "DIFFERS_MIN_CHATS", "close_cards", "DUP_SIMILARITY", "EVIDENCE_MIN_CHATS",
    "MAX_FILED", "MERGED_ACTION", "NUMBER_MIN_CHATS", "SAME_SIMILARITY", "apply_now", "open_cards", "seen_proposals",
]

#: 제안한 이(``agent:cs_handoff_learning``) — 화면 이름표는 :data:`foms.services.brain.display.AGENT_LABELS`(시험이 맞춘다).
AGENT = "cs_handoff_learning"
MAX_FILED, MAX_SEEN, MAX_REFUSED = 30, 200, 2000
UNDONE_ACTION = "auto_learn_undone"  # :data:`foms.services.brain.learned.UNDONE`(그 모듈을 부르면 돌려 부르기가 된다 — 시험이 맞춘다)
MAX_TITLE, MAX_TEXT, MAX_WHY = 40, 600, 300
SAME_SIMILARITY, DUP_SIMILARITY = 0.85, 0.8
NUMBER_MIN_CHATS = 1

#: 다른 말을 바로 고치는 손님(상담) 수 하한 — '2번 이상 나온 것은 바로 수정'. 그 아래는 엇갈림 카드.
DIFFERS_MIN_CHATS = 2
CARD_PREFIX, MAX_REPEATS = "conflict/lahom-handoff-", 10  # noqa: FOMS1 — 저장되는 지식 열쇠다
MERGED_ACTION = "merged"  # 같은 말이 다시 나와 바로 고침에 합쳐진 앞 엇갈림 카드의 닫힌 까닭(기간 끝남과 같은 상태)

#: 근거 손님(상담) 수 하한 — 사실 · 정책은 한 손님 사례로도 낸다(승인이 관문). 숫자는 :data:`NUMBER_MIN_CHATS`.
EVIDENCE_MIN_CHATS = 1
TAG, SOURCE, REF_PREFIX = "handoff-learn", "handoff_learn", "handoff_learn:"
APPROVED_BY = "넘긴 상담 배우기 카드"  # 지식 문서 승인 칸(실제 승인은 카드 승인 — 사진 카드와 같은 꼴)

#: 엇갈림 카드 글 첫 줄 — 놓을 자리 판정자가 낸 어긋나는 두 구절. 그 다음 줄이 :data:`DIFFERS_LINE`.
CLASH_HEAD = "어긋남 — "
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _unclashed(text: str) -> str:
    """엇갈림 카드 글에서 첫 줄 두 구절(:data:`CLASH_HEAD`)을 뺀 글 — 같은 말 · 겹침 견주기는 예전 꼴(표시 줄 + 직원 말)로 한다."""
    return text.split("\n", 1)[1] if text.startswith(CLASH_HEAD) and "\n" in text else text


def _line(value: Any, limit: int) -> Optional[str]:
    """한 줄 글(앞뒤 빈칸 뺌 · 1 ~ 상한 자) — 아니면 ``None``."""
    text = value.strip() if isinstance(value, str) else ""
    return text if text and len(text) <= limit and "\n" not in text else None


def _body(value: Any) -> Optional[str]:
    """지식 글(앞뒤 빈칸 뺌 · 1 ~ :data:`MAX_TEXT` 자) — 아니면 ``None``."""
    text = value.strip() if isinstance(value, str) else ""
    return text if text and len(text) <= MAX_TEXT else None


def seen_proposals(session: Any) -> list[tuple[str, Optional[str], str, str]]:
    """넘김 학습이 낸 열린 · 거절된 안과 바로 반영했다가 관리자가 지운 안(거절로 친다) — (상태, 키, 이름, 글) 새 것부터
    :data:`MAX_SEEN` 개(겹침 관문 · 지시문 '이미 낸 제안')."""
    undone = and_(BrainChange.status == CHANGE_APPLIED, BrainChange.decided_action == UNDONE_ACTION)
    base = select(BrainChange.status, BrainChange.item_key, BrainChange.fields).where(
        BrainChange.proposed_by == Proposer.agent_named(AGENT).name, BrainChange.op.in_((OP_CREATE, OP_UPDATE)))
    # 열린 것과 거절 · 지운 것을 따로 읽는다 — 엇갈림 카드는 저절로 닫히지 않아, 한 질의로 읽으면 관리자의 거절이 창 밖으로 밀린다
    rows = [*session.execute(base.where(BrainChange.status == CHANGE_OPEN).order_by(BrainChange.id.desc()).limit(MAX_SEEN)),
            *session.execute(base.where(or_(BrainChange.status == CHANGE_REJECTED, undone))
                             .order_by(BrainChange.id.desc()).limit(MAX_REFUSED))]
    out = []
    for status, key, fields in rows:
        status = CHANGE_REJECTED if status == CHANGE_APPLIED else status  # 관리자가 지운 것 — 거절과 같이 다시 안 넣는다
        values = after_values(fields)
        payload = values.get("payload") if isinstance(values.get("payload"), dict) else {}
        if isinstance(values.get("text"), str) and values["text"].strip():
            out.append((status, key, str(payload.get("pref_label") or key or ""), _unclashed(values["text"])))
    return out


def _card_rows(session: Any, keys: Optional[Sequence[str]] = None) -> list[tuple[int, str, str, str, list[Any]]]:
    """넘김 학습이 올린 열린 엇갈림 카드 — (제안 id, 카드 키, 대상 항목 키, 직원이 한 말, 근거) 새 것부터."""
    stmt = select(BrainChange.id, BrainChange.item_key, BrainChange.fields, BrainChange.evidence).where(
        BrainChange.proposed_by == Proposer.agent_named(AGENT).name, BrainChange.status == CHANGE_OPEN,
        BrainChange.op == OP_CREATE, BrainChange.item_key.like(CARD_PREFIX + "%"))
    if keys is not None:
        stmt = stmt.where(BrainChange.item_key.in_(list(keys)))
    out = []
    for change_id, key, fields, evidence in session.execute(stmt.order_by(BrainChange.id.desc()).limit(MAX_SEEN)):
        values = after_values(fields)
        payload = values.get("payload") if isinstance(values.get("payload"), dict) else {}
        text = _unclashed(str(values.get("text") or "")).replace(DIFFERS_LINE, "", 1).strip()
        if isinstance(payload.get("target"), str) and text:
            out.append((int(change_id), str(key), payload["target"], text, list(evidence or [])))
    return out


def open_cards(session: Any) -> list[tuple[str, str, str]]:
    """지시문 '이미 모아 둔 다른 말' — (카드 키, 대상 항목 키, 직원이 한 말)."""
    return [(key, target, text) for _id, key, target, text, _evidence in _card_rows(session)]


def _repeats(session: Any, raw: dict[str, Any], target_key: str) -> tuple[list[int], set[str]]:
    """두뇌가 '같은 말'이라고 고른 앞 엇갈림 카드(대상이 같은 열린 카드만) — (제안 id 목록, 그 근거 상담 id)."""
    keys = [k.strip() for k in raw.get("repeats") or [] if isinstance(k, str) and k.strip().startswith(CARD_PREFIX)]
    rows = [row for row in _card_rows(session, keys[:MAX_REPEATS]) if row[2] == target_key] if keys else []
    turns = {int(e[5:]) for row in rows for e in row[4] if isinstance(e, str) and e.startswith("case:") and e[5:].isdigit()}
    chats = session.execute(select(CsAgentTurn.chat_id).where(CsAgentTurn.id.in_(turns))).scalars() if turns else ()
    return [row[0] for row in rows], {str(chat) for chat in chats}


def _fix_text(session: Any, raw: dict[str, Any], target_key: str, chats: set[str]) -> tuple[Optional[str], list[int], int]:
    """다른 말을 바로 고칠 수 있나(모듈 설명) — (고친 전체 글 또는 ``None``, 닫을 앞 카드 id, 서로 다른 손님 수)."""
    fixed = _body(raw.get("fixed_text"))
    prior, before = _repeats(session, raw, target_key)
    customers = len(chats | before)
    if fixed is None or customers < DIFFERS_MIN_CHATS or fixed.startswith(DIFFERS_LINE):
        return None, prior, customers
    gates = text_gates([fixed], "")
    return (None if FAIL in (gates["mask"], gates["hanja"]) else fixed), prior, customers


def close_cards(session: Any, ids: Sequence[int], now: datetime.datetime) -> None:
    """바로 고침 · 새 지식에 합쳐진 엇갈림 카드를 닫는다(열린 것만 — 커밋은 부르는 쪽)."""
    if not ids:
        return
    done = session.execute(update(BrainChange).where(BrainChange.id.in_(list(ids)), BrainChange.status == CHANGE_OPEN)
                           .values(status=CHANGE_EXPIRED, decided_at=naive_utc(now), decided_action=MERGED_ACTION)
                           .execution_options(synchronize_session="fetch"))
    session.add(SecurityLog(user_id=None, action="BRAIN_MERGE", target_type="brain_change", target_id=None,
                            timestamp=naive_utc(now), message=f"BRAIN_MERGE count={int(done.rowcount or 0)}",
                            detail={"changes": [int(i) for i in ids]}))


def _replies(ids: Sequence[int], by_id: dict[int, dict[str, Any]]) -> dict[str, list[str]]:
    """근거 차례의 가린 직원 답 — 상담(손님)마다."""
    out: dict[str, list[str]] = {}
    for turn_id in ids:
        out.setdefault(by_id[turn_id]["chat_id"], []).append(by_id[turn_id]["reply"] or "")
    return out


def _sent_turns(raw: dict[str, Any], by_id: dict[int, dict[str, Any]]) -> list[int]:
    """안이 근거로 든 차례 id(정렬) — 꼴이 틀리거나 이번에 보내지 않은 차례가 섞였으면 빈 목록."""
    ids = raw.get("evidence_turn_ids")
    if not isinstance(ids, list) or not ids or any(isinstance(i, bool) or not isinstance(i, int) for i in ids):
        return []
    return sorted(set(ids)) if set(ids) <= set(by_id) else []


def _evidence(raw: dict[str, Any], by_id: dict[int, dict[str, Any]]) -> list[int]:
    """근거 관문 — 통과면 근거 차례 id(정렬), 아니면 빈 목록."""
    ids = _sent_turns(raw, by_id)
    chats = {by_id[i]["chat_id"] for i in ids}
    return ids if len(chats) >= EVIDENCE_MIN_CHATS else []


def _sources(ids: Sequence[int], by_id: dict[int, dict[str, Any]]) -> list[str]:
    """제안 근거 — 사례(손님 갈래)마다 ``case:id`` + 답한 직원(채널톡 상담원 id)마다 ``staff:id``. 회사 지식 제안 길의 근거 관문
    (서로 다른 사람 둘)이 손님 한 명 + 답한 직원 한 명으로도 지나게(한 손님 사례로도 안을 낸다)."""
    staff = sorted({str(by_id[i]["staff"]) for i in ids if by_id[i].get("staff")})
    return [*(f"case:{i}" for i in ids), *(f"staff:{person}" for person in staff)]


def _numbers_ok(texts: Sequence[str], known: str, replies: dict[str, list[str]]) -> bool:
    """숫자 관문 — 조각마다 이미 있는 지식에 있거나, 손님 :data:`NUMBER_MIN_CHATS` 곳 이상의 고른 직원 답에 그대로 있다."""
    for token in (token for text in texts for token in _NUMBER.findall(text)):
        if numbers_known(token, known):
            continue
        if sum(1 for said in replies.values() if any(numbers_known(token, one) for one in said)) < NUMBER_MIN_CHATS:
            return False
    return True


def _duplicate(text: str, seen: Sequence[tuple[str, Optional[str], str, str]]) -> Optional[str]:
    """겹침 관문 — 넘김 학습이 낸 비슷한 안이 열려 있으면 ``open_proposal``, 거절됐으면 ``rejected_before``(키 상관없이)."""
    for status, _key, _label, seen_text in seen:
        if text_similarity(text, seen_text) >= DUP_SIMILARITY:
            return "open_proposal" if status == CHANGE_OPEN else "rejected_before"
    return None


def _open_on(session: Any, key: str) -> bool:
    """그 키에 누구든 열린 안이 있나(동작 상관없이)."""
    return session.execute(select(BrainChange.id).where(BrainChange.status == CHANGE_OPEN,
                                                        BrainChange.item_key == key).limit(1)).first() is not None


def _doc_values(item_type: str, title: str, text: str, doc_id: str, today: str) -> dict[str, Any]:
    """새 사실 · 정책 → 지식 문서 유형 값 칸(:func:`foms.services.brain.doc_bridge.doc_item_of` 가 문서 항목으로 바꾼다). 이름은
    한글 이름(문서 id 의 날 숫자가 제안 길 숫자 관문에 걸리지 않게 — 이름 · 글의 숫자는 관문을 지난 것뿐이다)."""
    return {"name": title, "text": text, "status": STATUS_ACTIVE, "risk_grade": TYPE_GRADES[item_type],
            "checked_at": today, "evidence_kind": "case", "evidence_ref": f"{REF_PREFIX}{doc_id}",
            "visibility": SCOPE_ALL,
            "payload": {"doc_id": doc_id, "intents": [], "tags": [TAG], "source": SOURCE, "approved_by": APPROVED_BY,
                        "approved_at": today, "pref_label": title}}


def _filer(session: Any, raw: dict[str, Any], *, title: str, text: str, number: int, common: dict[str, Any],
           now: datetime.datetime, seen: Sequence[Any], approved: Sequence[str], skip_gates: Sequence[str] = (),
           ) -> tuple[Optional[str], Optional[Callable[[], Any]]]:
    """대상 · 같음 · 겹침 관문 → (막힌 까닭 코드, 넣는 함수). ``skip_gates`` 는 고치기 안에서 막지 않을 제안 길 관문."""
    local = now.astimezone(KST)
    if raw.get("op") == "create":
        if any(text_similarity(text, known) >= SAME_SIMILARITY for known in approved):
            return "same", None
        dup = _duplicate(text, seen)
        if dup is not None:
            return dup, None
        # 한 밤에 여러 번 부른다 — 부른 시각까지 넣어 겹치지 않게(숫자만 이으면 가림 관문이 계좌 · 전화 꼴로 본다)
        doc_id = f"handoff-{local:%Y%m%d}-h{local:%H}m{local:%M}-{number}"
        key, item_type = f"lahom/{doc_id}", raw["item_type"]  # noqa: FOMS1 — 저장되는 지식 열쇠다
        if current_object(session, key) is not None or _open_on(session, key):
            return "open_proposal", None
        values = _doc_values(item_type, title, text, doc_id, local.date().isoformat())
        return None, lambda: propose_create(session, key=key, brand=SEND_BRAND, layer="common", item_type=item_type,
                                            values=values, skip_gates=skip_gates, **common)
    wanted = raw.get("key").strip() if isinstance(raw.get("key"), str) else ""
    target = current_object(session, wanted) if wanted else None
    if target is None or not updatable(target) or not whole_shown(target):  # 잘려 실린 긴 글은 고치지 않는다
        return "target", None
    if " ".join((target.text or "").split()) == " ".join(text.split()):
        return "same", None
    dup = _duplicate(text, seen)
    if dup is not None or _open_on(session, target.item_key):
        return dup or "open_proposal", None
    return None, lambda: propose_update(session, key=target.item_key, base_version=target.version,
                                        after={"text": text}, skip_gates=skip_gates, **common)


def _differs_card(session: Any, target_key: Optional[str], *, title: str, text: str, number: int, common: dict[str, Any],
                  now: datetime.datetime, seen: Sequence[Any], clash: str = "") -> str:
    """다른 말 → 그 승인 항목에 대한 엇갈림 카드(모듈 설명 — ``clash`` 는 글 첫 줄 두 구절). 넣으면 ``conflict_card``, 아니면 막힌
    까닭 코드. 빈 설명 칸은 대상이 아니다."""
    target = current_object(session, target_key) if target_key else None
    if target is None or target.status != STATUS_ACTIVE or target.item_type in STUB_TYPES:
        return "target"
    dup = _duplicate(text, seen)
    if dup is not None:
        return dup
    key = f"conflict/lahom-handoff-{now.astimezone(KST):%Y%m%d-h%Hm%M}-{number}"  # noqa: FOMS1 — 저장되는 지식 열쇠다
    if current_object(session, key) is not None or _open_on(session, key):
        return "open_proposal"
    values = {"name": key.split("/", 1)[1], "text": "\n".join(filter(None, (clash, DIFFERS_LINE, text))), "status": STATUS_ACTIVE,
              "visibility": target.visibility, "evidence_kind": "case", "evidence_ref": f"{REF_PREFIX}{key.split('/', 1)[1]}",
              "payload": {"target": target.item_key, "target_version": target.version, "pref_label": title}}
    evidence = [*common["evidence"], f"{ABOUT_PREFIX}{target.item_key}"]
    propose_create(session, key=key, brand=SEND_BRAND, layer=target.layer, item_type="conflict", values=values,
                   links=[("out", "about", target.item_key)],  # 근거 줄 about: 은 그대로 · 연결은 반영 때 같이 들어간다
                   **{**common, "evidence": evidence, "reason": f"{common['reason']} · {DIFFERS_LINE}"[:500]})
    return "conflict_card"


def apply_now(session: Any, change: Any, auto: Optional[AutoLearn], now: datetime.datetime) -> Optional[str]:
    """바로 반영(모듈 설명) — 반영했으면 ``None``, 막혔으면 ``auto_blocked``(제안은 열린 채). 커밋은 부르는 쪽."""
    if auto is None or change is None:
        return None
    try:
        apply_change(session, change.id, actor=None, now=naive_utc(now), auto=auto)
    except BrainStoreError:  # 기준 판 바뀜 · 꼴 · 지식 문서 다시 쓰기 — 넣지 않고 승인 대기에 둔다
        session.rollback()
        return "auto_blocked"
    return None


def _store_code(exc: BrainStoreError) -> str:
    """제안 길이 막은 까닭 코드 — 관문이면 ``brain_<관문 이름>``, 그 밖은 오류 코드(소문자)."""
    if isinstance(exc, BrainGateError):
        return "brain_" + "_".join(sorted(set(exc.failed)))
    return str(getattr(exc, "code", "brain")).lower()


def _check(raw: dict[str, Any], by_id: dict[int, dict[str, Any]], known: str
           ) -> tuple[Optional[str], Optional[str], Optional[str], Optional[str], list[int]]:
    """꼴 · 가림 · 근거 · 숫자 관문 → (막힌 까닭, 이름, 글, 까닭, 근거 차례)."""
    title, text, why = _line(raw.get("title"), MAX_TITLE), _body(raw.get("text")), _line(raw.get("why"), MAX_WHY)
    if raw.get("op") not in OPS or raw.get("item_type") not in ITEM_TYPES or None in (title, text, why):
        return "form", None, None, None, []
    if text.startswith((DIFFERS_LINE, CLASH_HEAD)):  # 엇갈림 카드 표시 줄을 지식 글로 흉내 내지 못하게
        return "form", None, None, None, []
    gates = text_gates([title, text, why], "")
    if gates["mask"] == FAIL or gates["hanja"] == FAIL:
        return "mask", None, None, None, []
    ids = _evidence(raw, by_id)
    if not ids:
        return "evidence", None, None, None, []
    replies = _replies(ids, by_id)
    # 다른 말은 숫자 관문을 보지 않는다 — 직원이 말한 다른 치수 · 값이 바로 관리자가 골라야 할 것이다(카드는 ADMIN 만 본다)
    if raw.get("op") != DIFFERS and not _numbers_ok([title, text, why], known, replies):
        return "numbers", None, None, None, []
    return None, title, text, why, ids


def _try_card(session: Any, target_key: Optional[str], card: dict[str, Any], *, fallback: str = "target") -> str:
    """엇갈림 카드 넣기(커밋) — 대상이 없으면 ``fallback``, 제안 길이 막으면 그 코드."""
    try:
        code = _differs_card(session, target_key, **card)
        session.commit()
    except BrainStoreError as exc:
        session.rollback()
        return _store_code(exc)
    return fallback if code == "target" else code
