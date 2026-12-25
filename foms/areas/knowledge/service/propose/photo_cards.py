"""다시 배운 사진 교훈 카드 → 승인 대기 제안."""

from __future__ import annotations

import datetime
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Sequence

from sqlalchemy import select

from foms.areas.knowledge.service.items.constants import (
    CHANGE_OPEN,
    KEY_RE,
    KIND_TYPES,
    MAX_REASON,
    SCOPE_ALL,
    STATUS_ACTIVE,
    TYPE_GRADES,
    TYPE_KINDS,
)
from foms.areas.knowledge.service.items.errors import (
    BrainGateError,
    BrainRejectedError,
    BrainShapeError,
    BrainTargetError,
)
from foms.areas.knowledge.service.items.store import current_object, kst_day
from foms.areas.knowledge.service.propose.ai_gates import MIN_SOURCES, people
from foms.areas.knowledge.service.propose.gates import FAIL, text_gates
from foms.areas.knowledge.service.propose.proposals import Proposer, known_text, propose_create
from foms.areas.knowledge.service.propose.template_fix import doc_row
from foms.persistence.brain.models import BrainChange
from foms.services.datetime_kst import now_utc_naive

#: 제안한 이 — 주간 사진 학습(:data:`foms.services.cs_agent.photo_learning.AGENT`)과 같은 이름(시험이 맞춘다).
AGENT = "cs_photo"

#: 제안 액션 이름 — 주 상한 · 4주 닫힘에서 빠진다(:data:`.constants.UNCAPPED_AI_ACTIONS` · D175 '사진 카드만 다 보이기').
ACTION = "photo_relearn"
APPROVED_BY = "D174 사진 다시 학습"  # 지식 문서 승인 칸(실제 승인은 카드 승인)
TAG, SOURCE, REF_PREFIX, ABOUT_PREFIX = "photo-relearn", "photo_relearn", "photo_relearn:", "about:"
DIFFERS_LINE = "승인된 규칙과 다름"

#: 관리자가 질문 창에서 직접 고른 카드(D178) — 제안 까닭 맨 앞 표시. AI 관문(부딪침 · 근거 · 평가)은 넘기고 글 관문의 가림 · 한자는
#: 그대로 막는다(제안한 이 이름은 그대로 ``agent:cs_photo`` — 화면은 AI 제안으로 보이고 까닭에 고른 사람이 보인다).
OWNER_PICKED_LINE = "사장님이 고름(자동 판정 넘김)"
OWNER_PICKED_BLOCKING = ("mask", "hanja")
CARD_TYPES: tuple[str, ...] = ("policy", "fact")
CARD_BRANDS: dict[str, str] = {"lahom": "LAHOM", "haud": "HAUD"}  # noqa: FOMS1 — 열쇠는 카드 파일에 저장된 브랜드 값이다
MAX_TITLE, MAX_CARD_TEXT, MAX_NOTE = 40, 400, 300
FILED, SKIPPED, BLOCKED = "filed", "skipped", "blocked"

#: 카드 키 — 문서 id ``photo-<슬러그>`` 가 지식 문서 id 꼴(64자 안)에 들게 슬러그는 58자까지.
_KEY = re.compile(r"(lahom|haud)/photo-([a-z0-9][a-z0-9_.-]{0,57})")  # noqa: FOMS1 — 카드 키는 이미 저장된 글이라 머리를 그대로 읽어야 한다
_PERSON = re.compile(r"customer:[0-9a-f]{10}")
_OVERLAP = re.compile(r"new|(?:same_as|conflicts):\S{1,120}")


@dataclass(frozen=True)
class Card:
    """꼴 검사를 지난 카드 하나(글은 repr 에 싣지 않는다)."""

    key: str
    brand: str
    item_type: str
    slug: str
    title: str = ""
    text: str = ""
    support: int = 0
    overlap: str = "new"
    note: Optional[str] = None
    people: tuple[str, ...] = ()
    about: Optional[str] = None

    def __repr__(self) -> str:
        return f"Card(key={self.key!r})"

    @property
    def doc_id(self) -> str:
        """지식 문서 id."""
        return f"photo-{self.slug}"

    @property
    def target_key(self) -> str:
        """넣을 brain 키 — 부딪침 카드는 엇갈림 항목 키."""
        return f"conflict/{self.brand.lower()}-photo-{self.slug}" if self.about else self.key


def _line(value: Any, limit: int) -> Optional[str]:
    """한 줄 글(앞뒤 빈칸 뺌 · 1 ~ 상한 자) — 아니면 ``None``."""
    text = value.strip() if isinstance(value, str) else ""
    return text if text and len(text) <= limit and "\n" not in text else None


def parse_card(raw: Any) -> Optional[Card]:
    """카드 꼴 검사 — 틀리면 ``None``. ``people`` 은 꼴(``customer:`` + 16진 10자)이 모두 맞을 때만 싣는다(아니면 빈 묶음 —
    근거 관문 앞에서 막힌다)."""
    if not isinstance(raw, Mapping):
        return None
    match = _KEY.fullmatch(raw.get("key") or "") if isinstance(raw.get("key"), str) else None
    text = raw.get("text").strip() if isinstance(raw.get("text"), str) else ""
    support, note, about = raw.get("support_chats"), raw.get("note"), raw.get("about")
    if (match is None or raw.get("brand") != match.group(1) or raw.get("type") not in CARD_TYPES
            or _line(raw.get("title"), MAX_TITLE) is None or not text or len(text) > MAX_CARD_TEXT
            or isinstance(support, bool) or not isinstance(support, int) or support < 0
            or not isinstance(raw.get("overlap"), str) or not _OVERLAP.fullmatch(raw["overlap"])
            or not (note is None or (isinstance(note, str) and len(note) <= MAX_NOTE))
            or not (about is None or (isinstance(about, str) and KEY_RE.fullmatch(about)))):
        return None
    given = raw.get("people")
    valid = isinstance(given, list) and all(isinstance(p, str) and _PERSON.fullmatch(p) for p in given)
    return Card(key=match.group(0), brand=CARD_BRANDS[match.group(1)], item_type=raw["type"], slug=match.group(2),
                title=raw["title"].strip(), text=text, support=support, overlap=raw["overlap"],
                note=(" ".join(note.split()) or None) if isinstance(note, str) else None,
                people=tuple(dict.fromkeys(given)) if valid else (), about=about)


def reason_of(card: Card, *, owner_picked: bool = False) -> str:
    """제안 까닭 — (관리자가 고름) · 사진 + 상담 전체 대화 다시 학습 · 근거 상담 수(대략) · 부딪침이면 그 표시 · 메모(상한 안)."""
    head = f"사진 + 상담 전체 대화 다시 학습 · 근거 상담 약 {card.support}곳"
    head = f"{OWNER_PICKED_LINE} · {head}" if owner_picked else head
    line = f"{head} · {DIFFERS_LINE}" if card.about else head
    line = f"{line} — {card.note}" if card.note else line
    return line if len(line) <= MAX_REASON else line[:MAX_REASON - 1] + "…"


def side_gates(card: Card, known: str) -> list[str]:
    """제안 길 관문 밖 글(제목 · 메모)의 떨어진 관문 이름 — 가림 · 한자, 숫자는 지식 항목 제목만."""
    title = text_gates([card.title], known)
    note = text_gates([card.note], "") if card.note else {}
    failed = [name for name, value in title.items() if value == FAIL and not (name == "numbers" and card.about)]
    failed += [name for name, value in note.items() if value == FAIL and name != "numbers"]
    return sorted(set(failed))


def _open_change(session: Any, key: str) -> bool:
    """그 키의 열린 제안이 있나(동작 상관없이)."""
    return session.execute(select(BrainChange.id).where(BrainChange.status == CHANGE_OPEN,
                                                        BrainChange.item_key == key).limit(1)).first() is not None


def _doc_values(card: Card, today: str) -> dict[str, Any]:
    """보통 카드 → 지식 문서 유형 값 칸(:func:`.doc_bridge.doc_item_of` 가 문서 항목으로 바꾼다)."""
    return {"name": card.slug, "text": card.text, "status": STATUS_ACTIVE, "risk_grade": TYPE_GRADES[card.item_type],
            "checked_at": today, "evidence_kind": "observation", "evidence_ref": f"{REF_PREFIX}{card.doc_id}",
            "visibility": SCOPE_ALL,
            "payload": {"doc_id": card.doc_id, "intents": [], "tags": [TAG], "source": SOURCE,
                        "approved_by": APPROVED_BY, "approved_at": today, "pref_label": card.title}}


def _propose(session: Any, card: Card, *, known: str, now: datetime.datetime, owner_picked: bool = False) -> Optional[str]:
    """제안 하나를 넣는다(flush 만). 부딪침 카드의 다루는 항목이 없으면 그 까닭 코드, 넣었으면 ``None``. ``owner_picked`` 면
    에이전트 관문을 돌리지 않는 같은 이름의 제안한 이(D178)."""
    proposer = Proposer.agent_named(AGENT)
    proposer = Proposer(proposer.name, agent=False) if owner_picked else proposer
    common = dict(reason=reason_of(card, owner_picked=owner_picked), proposer=proposer, now=now, known=known,
                  action=ACTION)
    if card.about is None:
        item_type, layer = KIND_TYPES[TYPE_KINDS[card.item_type]]
        propose_create(session, key=card.key, brand=card.brand, layer=layer, item_type=item_type,
                       values=_doc_values(card, kst_day(now).isoformat()), evidence=list(card.people), **common)
        return None
    target = current_object(session, card.about)
    if target is None:
        return "about_missing"
    values = {"name": card.slug, "text": f"{DIFFERS_LINE}\n{card.text}", "status": STATUS_ACTIVE,
              "visibility": target.visibility, "evidence_kind": "observation",
              "evidence_ref": f"{REF_PREFIX}{card.doc_id}",
              "payload": {"target": target.item_key, "target_version": target.version, "pref_label": card.title}}
    propose_create(session, key=card.target_key, brand=card.brand, layer=target.layer, item_type="conflict",
                   values=values, evidence=[*card.people, f"{ABOUT_PREFIX}{target.item_key}"],
                   links=[("out", "about", target.item_key)], **common)
    return None


#: 카드 하나의 결과 — (``filed`` · ``skipped`` · ``blocked``, 까닭 코드 · 관문 이름).
CardResult = tuple[str, tuple[str, ...]]


def _text_failures(card: Card, known: str, *, picked: bool) -> list[str]:
    """글 때문에 떨어진 관문 이름 — 관리자가 고른 카드도 글의 가림 · 한자는 막는다(에이전트 관문 대신)."""
    failed = side_gates(card, known)
    if picked:
        failed += [n for n, v in text_gates([card.text], known).items() if v == FAIL and n in OWNER_PICKED_BLOCKING]
    return sorted(set(failed))


def _already_there(session: Any, card: Card) -> Optional[str]:
    """같은 것이 이미 있으면 그 까닭 코드 — 지금 항목 · 지식 문서가 먼저, 그다음 열린 제안."""
    if current_object(session, card.target_key) is not None or (
            card.about is None and doc_row(session, card.brand, card.doc_id) is not None):
        return "existing"
    return "open_proposal" if _open_change(session, card.target_key) else None


def _put_card(session: Any, card: Card, *, known: str, now: datetime.datetime, picked: bool) -> CardResult:
    """확인을 지난 카드를 제안으로 넣고, 제안 길이 막은 것은 까닭 코드로 바꾼다."""
    try:
        missing = _propose(session, card, known=known, now=now, owner_picked=picked)
    except BrainGateError as exc:
        return BLOCKED, tuple(sorted(set(exc.failed)))
    except BrainRejectedError:
        return SKIPPED, ("rejected_before",)
    except BrainShapeError:
        return BLOCKED, ("shape",)
    except BrainTargetError:
        return SKIPPED, ("existing",)
    return (BLOCKED, (missing,)) if missing else (FILED, ())


def file_card(session: Any, raw: Any, *, known: str, now: datetime.datetime,
              seen: set[str], owner_picked: Iterable[str] = ()) -> CardResult:
    """카드 하나 → (``filed`` · ``skipped`` · ``blocked``, 까닭 코드 · 관문 이름). 넣으면 flush 만(끝맺음은 부르는 쪽)."""
    card = parse_card(raw)
    if card is None:
        return BLOCKED, ("shape",)
    if card.overlap.startswith("same_as:"):
        return SKIPPED, ("same_as",)
    if card.target_key in seen:
        return SKIPPED, ("duplicate",)
    seen.add(card.target_key)
    if len(people(card.people)) < MIN_SOURCES:
        return BLOCKED, ("evidence",)
    picked = card.about is None and card.key in set(owner_picked)
    failed = _text_failures(card, known, picked=picked)
    if failed:
        return BLOCKED, tuple(failed)
    there = _already_there(session, card)
    if there is not None:
        return SKIPPED, (there,)
    return _put_card(session, card, known=known, now=now, picked=picked)


def _shown_key(raw: Any) -> Optional[str]:
    """결과에 싣는 키 — 카드 키 꼴일 때만(꼴이 틀린 칸에 글이 들어 있어도 내지 않게)."""
    key = raw.get("key") if isinstance(raw, Mapping) else None
    return key if isinstance(key, str) and _KEY.fullmatch(key) else None


def file_cards(session: Any, cards: Sequence[Any], *, apply: bool, now: Optional[datetime.datetime] = None,
               only_keys: Iterable[str] = (), limit: Optional[int] = None,
               owner_picked: Iterable[str] = ()) -> dict[str, Any]:
    """카드 파일을 열린 제안으로 넣는다(반영 없음). ``apply`` 가 아니면 카드마다 되돌린다(brain 쓰기 0 — 수는 넣을 때와 같다).

    Args:
        only_keys: 이 카드 키만(스테이징 시험 — 비우면 모두).
        limit: 앞에서부터 이 수만(미리 보기 — 부딪침 판정자 돈을 아낀다).
        owner_picked: 관리자가 질문 창에서 고른 보통 카드 키(D178) — 에이전트 관문 대신 가림 · 한자만 본다.

    Returns:
        ``{"applied", "cards", "filed", "skipped", "blocked", "results": [{"index", "key", "result", "codes"}]}`` —
        글 없음. ``blocked`` 는 관문 이름 · 까닭 코드 → 카드 수.
    """
    now = now or now_utc_naive()
    wanted = set(only_keys)
    chosen = [(i, raw) for i, raw in enumerate(cards) if not wanted or _shown_key(raw) in wanted]
    chosen = chosen[:limit] if limit is not None else chosen
    known = known_text(session)
    picked_keys = frozenset(owner_picked)
    seen: set[str] = set()
    counts: dict[str, Counter[str]] = {SKIPPED: Counter(), BLOCKED: Counter()}
    results, filed = [], 0
    for index, raw in chosen:
        committed = False
        try:
            result, codes = file_card(session, raw, known=known, now=now, seen=seen, owner_picked=picked_keys)
            if apply and result == FILED:
                session.commit()
                committed = True
        finally:
            if not committed:  # 미리 보기 · 넘김 · 막힘 · 오류 — 이 카드의 쓰기를 남기지 않는다
                session.rollback()
        filed += result == FILED
        if result != FILED:
            counts[result].update(codes)
        results.append({"index": index, "key": _shown_key(raw), "result": result, "codes": list(codes)})
    return {"applied": bool(apply), "cards": len(chosen), "filed": filed, "skipped": dict(sorted(counts[SKIPPED].items())),
            "blocked": dict(sorted(counts[BLOCKED].items())), "results": results}
