"""쌓여 있는 엇갈림 카드를 놓을 자리 판정으로 다시 갈라, 진짜 부딪치는 카드만 남긴다. 판(RESORT_POLICY)마다 한 번 한다.

판이 바뀌면 가른 기록을 비우고 처음부터 다시 한다. 처음 부른 때 열려 있던 카드까지만, 한 바퀴에 PER_TICK 장씩 가른다.
'넘긴 상담 배우기'나 '배운 것 바로 반영'이 꺼져 있으면 하지 않는다. 결과에는 수와 코드만 담는다.
- 그대로 두는 카드: 어긋나는 두 구절이 이미 적힌 카드, 짚은 지식이 없거나 쓰이지 않는 카드, 비슷한 안이 이미 있는 카드.
- same · decided · not_rule: 카드를 닫는다.
- adds · new: 근거 상담이 한 곳이면 기다리는 말로 모으고 카드를 닫는다. 두 곳 이상이면 지식으로 넣고 카드를 닫는다.
- repeat: 기다리는 말에 근거를 합친다. 두 곳이 되면 어디에 놓을지 한 번 더 묻는다.
- contradicts: 카드를 열어 두고 첫 줄에 어긋나는 두 구절을 적는다. 카드가 짚은 지식이 아닌 다른 지식과 부딪치면 손대지 않는다.
- 판정자를 부를 수 없으면 이번 바퀴를 멈추고, 그 카드는 다음 바퀴에 다시 본다.

넣는 길은 밤 배우기와 같은 `handoff_learning.route` 의 _settle 과 _repeat 를 쓴다.
"""

from __future__ import annotations

import copy
import datetime
import logging
import re
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.assistant.service.channel_read import naive_utc
from foms.areas.assistant.service.handoff.learn_settings import HANDOFF_LEARN_FIELD
from foms.areas.assistant.service.handoff_learning.gates import (
    AGENT,
    CARD_PREFIX,
    CLASH_HEAD,
    MAX_TITLE,
    _card_rows,
    _duplicate,
    _store_code,
    close_cards,
    seen_proposals,
)
from foms.areas.assistant.service.handoff_learning.place import (
    CONTRADICTS,
    DECIDED,
    NOT_RULE,
    Placement,
    REPEAT,
    SAME,
    UNAVAILABLE,
    learned_vector,
    place,
)
from foms.areas.assistant.service.handoff_learning.prompt import DIFFERS, REASON_WORDS, knowledge_rows
from foms.areas.assistant.service.handoff_learning.route import Said, _flat, _repeat, _settle, after_filed, clash_line
from foms.areas.assistant.service.handoff_learning.run import auto_learn
from foms.areas.assistant.service.knowledge import load_approved
from foms.areas.assistant.service.learning_ai import off_reason
from foms.areas.assistant.service.send.reply import SEND_BRAND
from foms.persistence.brain.models import BrainChange
from foms.services.brain.constants import BORN_REF_HEADS, CHANGE_OPEN, STATUS_ACTIVE
from foms.services.brain.errors import BrainError as BrainStoreError
from foms.services.brain.photo_cards import ABOUT_PREFIX
from foms.services.brain.proposals import Proposer, after_values, known_text
from foms.services.brain.store import current_object
from foms.areas.assistant.service.handoff_learning import held
from models import CsAgentTurn, SystemSetting

logger = logging.getLogger("foms.services.cs_agent.handoff_learning_resort")
__all__ = ["PER_TICK", "RESORT_POLICY", "STORE_KEY", "resort_cards"]
STORE_KEY = "cs_agent_card_resort"
RESORT_POLICY = 3
PER_TICK = 16

#: 넣은 안의 까닭 글 — 앞 조각은 밤 배우기와 같다(더함이면 그 뒤에 '지금 지식에 더함'이 붙는다).
REASON = "넘긴 상담 배우기 · 쌓인 엇갈림 카드를 놓을 자리 판정으로 다시 가름(사장님 11-23)"
WHY = "쌓인 엇갈림 카드 다시 가르기(사장님 11-23)"
_DROP = (SAME, DECIDED, NOT_RULE)  # 카드를 닫는 판정 답
Card = tuple[int, str, str, str, list[Any]]  # (안 id, 카드 열쇠, 짚은 지식 열쇠, 견줄 글, 근거)

#: 응대 절차 글(무엇을 묻고 · 안내하고 · 넘기는지)이면 정책, 아니면 사실(지시문 3번과 같은 가름).
_PROCEDURE = re.compile(r"(안내|묻|물어|권|답|보내|알리|넘기|확인)[가-힣]*(한다|는다|했다|준다|드린다)")


def _doc(row: Any) -> dict[str, Any]:
    """저장 값 → ``{"policy": 판, "until": 가를 카드 id 끝, "checked": [가른 카드 id], "done": 끝남}`` 사본."""
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    until = value.get("until")
    checked = value.get("checked") if isinstance(value.get("checked"), list) else []
    return {"policy": value.get("policy") if isinstance(value.get("policy"), int) else 0,
            "until": until if isinstance(until, int) and not isinstance(until, bool) else None,
            "checked": [i for i in checked if isinstance(i, int) and not isinstance(i, bool)],
            "done": value.get("done") is True}


def _row(session: Any) -> Any:
    """표 줄을 잠가 읽는다(없으면 먼저 만들어 커밋)."""
    if session.get(SystemSetting, STORE_KEY) is None:
        session.add(SystemSetting(setting_key=STORE_KEY, setting_value={},
                                  description="AI 상담팀원 넘긴 상담 배우기 — 쌓인 엇갈림 카드 다시 가르기(한 번)"))
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
    return session.get(SystemSetting, STORE_KEY, populate_existing=True, with_for_update=True)


def _save(session: Any, doc: dict[str, Any]) -> None:
    """잠가 다시 읽은 줄에 쓰고 커밋한다(가른 id 는 같은 판의 앞 값과 합친다)."""
    row = _row(session)
    old = _doc(row)
    before = old["checked"] if old["policy"] == doc["policy"] else []
    row.setting_value = {**doc, "checked": sorted({*before, *doc["checked"]})}
    flag_modified(row, "setting_value")
    session.commit()


def _kind(text: str) -> str:
    """새 지식 유형 — 응대 절차면 정책, 아니면 사실."""
    return "policy" if _PROCEDURE.search(text) else "fact"


def _turns(session: Any, evidence: list[Any]) -> tuple[list[int], dict[str, list[str]], set[str]]:
    """카드 근거 차례(``case:<id>``) — (있는 차례 id, 상담마다 가린 직원 답, 넘긴 까닭 말)."""
    wanted = {int(e[5:]) for e in evidence if isinstance(e, str) and e.startswith("case:") and e[5:].isdigit()}
    ids: list[int] = []
    replies: dict[str, list[str]] = {}
    reasons: set[str] = set()
    if wanted:
        for turn_id, chat, reply, reason in session.execute(
                select(CsAgentTurn.id, CsAgentTurn.chat_id, CsAgentTurn.staff_reply_masked, CsAgentTurn.handoff_reason)
                .where(CsAgentTurn.id.in_(wanted)).order_by(CsAgentTurn.id)):
            ids.append(int(turn_id))
            replies.setdefault(str(chat), []).append(reply or "")
            reasons.add(REASON_WORDS.get(reason, "그 밖"))
    return ids, replies, reasons


def _title(change: Any, text: str) -> str:
    """카드에 적힌 짧은 이름(없거나 길면 글 앞 :data:`MAX_TITLE` 자)."""
    values = after_values(change.fields)
    payload = values.get("payload") if isinstance(values.get("payload"), dict) else {}
    label = str(payload.get("pref_label") or "").strip()
    return label if label and len(label) <= MAX_TITLE and "\n" not in label else text.split("\n", 1)[0][:MAX_TITLE].strip()


def _mark(session: Any, change: Any, verdict: Placement) -> None:
    """부딪침 — 카드 글 첫 줄에 어긋나는 두 구절을 넣는다(열린 채 · 커밋)."""
    fields = copy.deepcopy(change.fields)
    fields["text"]["after"] = "\n".join((clash_line(verdict), str(fields["text"].get("after") or "")))
    change.fields = fields
    flag_modified(change, "fields")
    session.commit()


def _left_as_is(change: Any) -> Optional[str]:
    """다시 가르지 않을 카드면 센 코드, 가를 카드면 ``None``."""
    if change is None or change.status != CHANGE_OPEN:  # 이 바퀴 앞 카드에 합쳐 닫혔다
        return "merged"
    if str(after_values(change.fields).get("text") or "").startswith(CLASH_HEAD):  # 놓을 자리 판정자가 만든 카드
        return "kept"
    return None


def _judge(session: Any, card: Card, title: str, ctx: dict[str, Any]) -> tuple[Any, Placement]:
    """놓을 자리 판정자에게 묻는다 — (글의 뜻 벡터, 판정). 커밋한다."""
    _id, _key, target_key, body, _evidence = card
    vector = learned_vector(session, title=title, text=body, now=ctx["now"])
    waiting = held.near(session, brand=SEND_BRAND, text=body, vector=vector, item=target_key)
    verdict = place(session, key=target_key, title=title, text=body, cfg=ctx["cfg"], now=ctx["now"], vector=vector,
                    held=waiting)
    session.commit()  # 판정자 부르기가 연 트랜잭션을 닫는다
    return vector, verdict


def _clash(session: Any, change: Any, target_key: str, verdict: Placement) -> str:
    """부딪침 — 카드가 짚은 항목과 어긋날 때만 두 구절을 적는다."""
    if verdict.target != target_key:
        return "clash_elsewhere"
    _mark(session, change, verdict)
    return "marked"


def _route_args(card: Card, title: str, target: Any, replies: dict[str, list[str]], vector: Any,
                ctx: dict[str, Any]) -> dict[str, Any]:
    """밤 배우기와 같은 길(:func:`.route._settle` · :func:`.route._repeat`)에 넘기는 값."""
    change_id, _key, target_key, body, evidence = card
    allowed = "\n".join([ctx["known"], *(one for told in replies.values() for one in told)])
    common = dict(reason=REASON, proposer=Proposer.agent_named(AGENT), now=naive_utc(ctx["now"]), known=allowed,
                  evidence=[e for e in evidence  # 옛 카드의 about · 딸린 연결 줄(link: · link_to:)은 옮기지 않는다
                            if not (isinstance(e, str) and e.startswith((ABOUT_PREFIX, *BORN_REF_HEADS)))])
    whole = _flat(target.text)
    return dict(raw={"op": DIFFERS, "item_type": _kind(body), "key": target_key},
                card=dict(title=title, text=body, number=change_id, common=common, now=ctx["now"], seen=ctx["seen"]),
                replies=replies, known=ctx["known"], approved=ctx["approved"], pointing=True, vector=vector,
                wraps=bool(whole) and whole in _flat(body))


def _move(session: Any, card: Card, verdict: Placement, said: Said, route: dict[str, Any], ctx: dict[str, Any]) -> str:
    """판정대로 놓는다 — 지식으로 넣거나, 기다리는 말로 두거나, 카드만 닫는다. 센 코드."""
    if verdict.verdict == REPEAT:
        if held.held_row(session, verdict.target) is None:
            return "place_unknown"
        placed = _repeat(session, verdict, said, pointed=card[2], cfg=ctx["cfg"], client=None, **route)
        settled = placed[0] == "held" or held.held_row(session, verdict.target) is None  # 기다림 · 올라감 · 버려짐
    else:
        placed = _settle(session, verdict, said, **route)
        settled = verdict.verdict in _DROP or placed[0] == "held"
    code, make, *_rest = placed
    if make is not None:
        return _file(session, card[0], placed, ctx)
    if code == "place_unavailable":  # 다시 물을 때 판정자를 못 부름 — 다음 바퀴에 다시
        return "unavailable"
    if settled:
        close_cards(session, [card[0]], ctx["now"])
        session.commit()
    return code or "kept"


def _file(session: Any, change_id: int, placed: tuple[Any, ...], ctx: dict[str, Any]) -> str:
    """안을 넣고 카드를 닫는다(커밋). 제안 길 관문에 막히면 되돌리고 카드로 둔다."""
    _code, make, merged, done, waited = placed
    try:
        made = make()
        session.commit()
    except BrainStoreError as exc:  # 글 · 숫자 · 근거 관문 — 카드로 둔다
        session.rollback()
        return _store_code(exc)
    extra = after_filed(session, made, waited=waited, merged=merged, auto=ctx["auto"], now=ctx["now"])
    if extra != "applied" or change_id not in merged:  # 지식(반영 · 승인 대기)으로 옮겼다 — 같은 말이 두 곳에 남지 않게
        close_cards(session, [change_id], ctx["now"])
    session.commit()
    return done if extra == "applied" else f"{done}_open"


def _one(session: Any, card: Card, ctx: dict[str, Any]) -> str:
    """카드 하나(모듈 설명) — 센 코드. ``unavailable`` 이면 부르는 쪽이 이 바퀴를 멈춘다."""
    change_id, _key, target_key, body, evidence = card
    change = session.get(BrainChange, change_id, populate_existing=True)
    left = _left_as_is(change)
    if left is not None:
        return left
    target = current_object(session, target_key)
    if target is None or target.status != STATUS_ACTIVE:
        return "target"
    dup = _duplicate(body, ctx["seen"])
    if dup is not None:
        return dup
    ids, replies, reasons = _turns(session, evidence)
    if not replies:
        return "evidence"
    title = _title(change, body)
    vector, verdict = _judge(session, card, title, ctx)
    if verdict.verdict == UNAVAILABLE:
        return "unavailable"
    if verdict.verdict == CONTRADICTS:
        return _clash(session, change, target_key, verdict)
    said = Said(tuple(ids), frozenset(replies), tuple(sorted(reasons)), WHY, len(replies))
    return _move(session, card, verdict, said, _route_args(card, title, target, replies, vector, ctx), ctx)


def resort_cards(session: Any, *, now: datetime.datetime) -> dict[str, Any]:
    """쌓인 엇갈림 카드 다시 가르기 한 바퀴(모듈 설명). 커밋한다. 숫자 · 코드만 돌려준다."""
    off, cfg = off_reason(session, HANDOFF_LEARN_FIELD)
    if off is not None:
        session.rollback()
        return {"off": off}
    doc = _doc(_row(session))
    session.commit()
    if doc["policy"] < RESORT_POLICY:  # 판이 바뀌었다 — 가른 표를 비우고 처음부터(모듈 설명)
        doc = {"policy": RESORT_POLICY, "until": None, "checked": [], "done": False}
    if doc["done"] and doc["policy"] >= RESORT_POLICY:
        return {"off": "done"}
    auto = auto_learn(session, cfg)
    if auto is None:  # 바로 반영이 꺼져 있으면 관리자가 카드로 고른다
        session.rollback()
        return {"off": "no_auto"}
    cards = _card_rows(session)
    if doc["until"] is None:
        doc["until"] = max((card[0] for card in cards), default=0)
    seen_ids = set(doc["checked"])
    todo = [card for card in cards if card[0] <= doc["until"] and card[0] not in seen_ids]
    rows = knowledge_rows(session)
    approved_cs = [item.text for item in load_approved(session, SEND_BRAND).items]
    ctx = {"now": now, "auto": auto, "cfg": cfg, "known": "\n".join([known_text(session), *approved_cs]),
           "approved": [row.text for row in rows if row.text] + approved_cs,
           "seen": [s for s in seen_proposals(session) if not str(s[1] or "").startswith(CARD_PREFIX)]}
    session.commit()
    counts: dict[str, Any] = {"checked": 0, "left": 0, "halted": None}
    checked: list[int] = []
    for card in todo[:PER_TICK]:
        code = _one(session, card, ctx)
        if code == "unavailable":  # 판정자를 못 부른다 — 이 카드는 다음 바퀴에 다시
            counts["halted"] = "judge_unavailable"
            break
        checked.append(card[0])
        counts[code] = counts.get(code, 0) + 1
    counts["checked"] = len(checked)
    counts["left"] = len(todo) - len(checked)
    done = counts["left"] == 0
    _save(session, {"policy": RESORT_POLICY, "until": doc["until"], "checked": checked, "done": done})
    logger.info("[CS 엇갈림 카드 다시 가르기] %s", " ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return counts


def card_resort_state(session: Any) -> Optional[dict[str, Any]]:
    """저장된 진행(시험 · 진단)."""
    row = session.get(SystemSetting, STORE_KEY, populate_existing=True)
    return _doc(row) if row is not None else None
