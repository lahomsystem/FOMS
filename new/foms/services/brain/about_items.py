"""③ 질문 카드가 다루는 지식 찾기 — 읽기만(inbox.py 에서 떼어 냄).

새 카드는 근거에 ``about:<키>`` 를 달고 나온다(:mod:`.plan_proposals`). 그 전에 만들어져 ``plan:`` 근거만 있는 옛 카드는
다루는 지식을 잃어 화면에 '회사 지식'이 안 떴다. 그래서 근거에 ``about:`` 가 없는 질문 카드는 카드 글에서 관련 지식을 찾는다.

찾는 법(:func:`guess_keys`): ① 카드 글의 「 」 구절을 지식 글에 품은 항목 ② 카드 글의 '…' 구절 · 제목의 '주제:' 머리(콜론 앞) · 지식 이름이 글에 든 것 · '승인 항목 · 기준 답 · 매크로' 같은 말을 이름에 가진 항목
③ 없으면 카드 글의 긴 줄을 품은 항목. 보는 사람이 볼 수
있는 지금 판만, 카드 자신 · 질문 · 엇갈림 항목은 뺀다. 구절을 많이 품은 순으로 앞 :data:`GUESS_LIMIT` 개.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from sqlalchemy import select

from foms.persistence.brain.models import BrainChange, BrainObject
from foms.services.brain.about_fresh import RECORDED
from foms.services.brain.constants import AGENT_WORK_TYPES
from foms.services.brain.inbox_bins import owner_decides
from foms.services.brain.scope import Viewer, allowed_scopes
from foms.services.brain.store import current_object, is_current

__all__ = ["ABOUT_REF", "GUESS_PREFIX", "about_items", "card_title_of", "guess_keys"]

ABOUT_REF = "about:"
#: 찾아 낸(근거에 안 적힌) 지식을 :func:`about_items` 결과에 싣는 칸 이름 머리 — ``~<제안 번호>`` 에 항목 목록.
GUESS_PREFIX = "~"
GUESS_LIMIT = 3
MIN_PHRASE = 4
QUOTED = re.compile(r"「([^」]{%d,})」" % MIN_PHRASE)
SINGLE_QUOTED = re.compile(r"['‘]([^'’]{%d,})['’]" % MIN_PHRASE)
#: 카드 글이 지식 이름 대신 가리키는 말 — 이 말이 이름에 든 항목도 관련으로 본다(약하게).
TOPIC_WORDS = ("승인 항목", "정본", "기준 답", "매크로", "상품 상세")


def card_title_of(row: BrainObject) -> str:
    """지금 항목의 한글 대표 이름(없으면 이름)."""
    label = (row.payload or {}).get("pref_label") if isinstance(row.payload, dict) else None
    return label.strip() if isinstance(label, str) and label.strip() else row.name


def _card_text(change: BrainChange) -> str:
    after = ((change.fields or {}).get("text") or {}).get("after")
    return after if isinstance(after, str) else ""


def _norm(text: str) -> str:
    """견줄 때만 쓰는 꼴 — 글자와 숫자만 남긴다(띄어쓰기 · 가운뎃점 · 따옴표 차이를 없앤다)."""
    return re.sub(r"[\W_]+", "", text or "")


def _phrases(text: str) -> list[str]:
    quoted = list(dict.fromkeys(m.strip() for m in (*QUOTED.findall(text), *SINGLE_QUOTED.findall(text))))
    if quoted:
        return quoted[:4]
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return list(dict.fromkeys(line for line in lines if len(line) >= MIN_PHRASE * 2))[:4]


def _topic_head(first_line: str) -> str:
    """제목의 '주제:' 머리 — 첫 콜론 앞(너무 길면 주제가 아니라 문장이니 빈 글)."""
    first_line = re.sub(r"^\s*주제\s*[:：]\s*", "", first_line)  # 글머리에 '주제:' 를 단 꼴이면 그 뒤가 주제
    head = re.split(r"[:：]", first_line, maxsplit=1)[0] if re.search(r"[:：]", first_line) else ""
    return head if MIN_PHRASE - 1 <= len(_norm(head)) <= 30 else ""


def _title_scores(text: str, catalog: list[tuple[str, str, str]]) -> dict[str, int]:
    """카드 글(첫 줄)로 항목 이름을 견준 점수 — 주제 머리 · 항목 이름이 글에 들어 있음 3점, 쓰는 말('승인 항목' · '기준 답' …)만
    겹침 1점. ``catalog`` = (키, 이름, 대표 이름) 목록."""
    first = next((ln for ln in text.splitlines() if ln.strip()), "")
    head, body = _norm(_topic_head(first)), _norm(first)
    words = [_norm(w) for w in TOPIC_WORDS if w in first]
    scores: dict[str, int] = {}
    for key, name, title in catalog:
        names = [n for n in (_norm(title), _norm(name)) if n]
        if any((head and (head in n or (len(n) >= MIN_PHRASE - 1 and n in head))) or (len(n) >= MIN_PHRASE and n in body)
               for n in names):
            scores[key] = 3
        elif any(w in n for w in words for n in names):
            scores[key] = 1
    return scores


def _catalog(session: Any, viewer: Viewer) -> list[tuple[str, str, str]]:
    """볼 수 있는 지금 판 항목의 (키, 이름, 대표 이름) — 카드 하나가 아니라 한 번에 읽어 카드마다 견준다."""
    query = select(BrainObject).where(is_current(BrainObject), BrainObject.item_type.notin_(AGENT_WORK_TYPES))
    scopes = allowed_scopes(viewer)
    if scopes is not None:
        query = query.where(BrainObject.visibility.in_(scopes))
    return [(r.item_key, r.name or "", card_title_of(r)) for r in session.execute(query).scalars()]


def guess_keys(session: Any, viewer: Viewer, change: BrainChange,
               catalog: list[tuple[str, str, str]] | None = None) -> list[str]:
    """근거에 ``about:`` 가 없는 질문 카드의 관련 지식 키 — 모듈 설명의 찾는 법. 못 찾으면 빈 목록."""
    text = _card_text(change)
    phrases = _phrases(text)
    if not phrases:
        return []
    scopes = allowed_scopes(viewer)
    query = select(BrainObject).where(is_current(BrainObject), BrainObject.item_key != change.item_key,
                                      BrainObject.item_type.notin_(AGENT_WORK_TYPES))
    if scopes is not None:
        query = query.where(BrainObject.visibility.in_(scopes))
    found: dict[str, int] = {}
    for phrase in phrases:
        rows = session.execute(query.where(BrainObject.text.contains(phrase, autoescape=True)).limit(5)).scalars()
        for row in rows:
            found[row.item_key] = found.get(row.item_key, 0) + 2
    cat = _catalog(session, viewer) if catalog is None else catalog
    for key, score in _title_scores(text, [c for c in cat if c[0] != change.item_key]).items():
        found[key] = found.get(key, 0) + score
    return sorted(found, key=lambda k: (-found[k], k))[:GUESS_LIMIT]


def about_items(session: Any, viewer: Viewer, changes: Iterable[BrainChange]) -> dict[str, Any]:
    """엇갈림 · 질문 제안 근거의 다루는 항목(``about:<키>``) → 이름 · 지금 글 · 판(볼 수 있는 것만 — ③ 질문 카드). 지금 판 기록
    시각은 속 칸(:data:`.about_fresh.RECORDED`)으로 — 카드마다 '생긴 뒤 바뀜' 판정에만 쓰고 화면에는 빼고 보낸다.
    근거에 ``about:`` 가 없는 질문 카드는 :func:`guess_keys` 로 찾은 항목 목록을 ``~<제안 번호>`` 칸에 싣는다."""
    changes = list(changes)
    explicit = {c.id: [e[len(ABOUT_REF):] for e in (c.evidence or []) if isinstance(e, str) and e.startswith(ABOUT_REF)]
                for c in changes}
    todo = [c for c in changes if not explicit[c.id] and owner_decides(c.op, c.item_type)]
    catalog = _catalog(session, viewer) if todo else []
    guessed = {c.id: guess_keys(session, viewer, c, catalog) for c in todo}
    keys = sorted({k for ks in (*explicit.values(), *guessed.values()) for k in ks})
    scopes = allowed_scopes(viewer)
    items: dict[str, dict[str, Any]] = {}
    for key in keys:
        row = current_object(session, key)
        if row is not None and (scopes is None or row.visibility in scopes):
            items[key] = {"key": key, "title": card_title_of(row), "text": row.text or "", "version": row.version,
                          RECORDED: row.recorded_at}
    out: dict[str, Any] = dict(items)
    for cid, ks in guessed.items():
        out[f"{GUESS_PREFIX}{cid}"] = [{**items[k], "guessed": True} for k in ks if k in items]
    return out
