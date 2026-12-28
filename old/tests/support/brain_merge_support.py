"""합치기 카드 시험 재료(설계 글 ``docs/specs/2026-11-29-brain-merge-card_SPEC.md`` 8절) — 합성 사람 · 합성 지식 · 합성 연결만.

손으로 꾸민 합성 이름 · 글(금액 · 손님 글 · 직원 이름 · 회사 지식 글 없음). 숫자는 숫자 관문 시험에 쓰는 작은 꾸민 수뿐이다.

남길 지식 ``KEEP``(규격) ← 은퇴할 지식 셋(규격 ``OLD`` · 용어 ``WORD`` · 규격 ``THIRD``) — 라홈 · 공통 층 · 모두 보임. 연결은 가름
표(2절 5)의 칸마다 하나씩 둔다:

- 옮김: ``OLD → DOOR`` 적용 · ``OLD → setting:a`` 값 정본(그다음 ``THIRD → setting:b`` 는 이번 합치기 몫까지 세어 상한에 걸림).
- 뺌: ``OLD → SLIDE`` 적용(남길 지식에 이미 있음) · ``THIRD → KEEP`` 위 항목(자기 자신으로 감).
- 그대로: ``Q → OLD`` 위 항목(고리 — ``KEEP → Q`` 가 있다) · ``WORD → TERM`` 위 항목(같은 유형만) · ``DOOR → OLD`` 필요(맞서는 짝 —
  ``DOOR → KEEP`` 제외가 있다) · ``FACT → WORD`` 씀(좁힘 — 사실은 용어만 쓴다) · ``THIRD → setting:b``(개수 상한).
"""

from __future__ import annotations

import datetime
from typing import Any

from foms.services.brain.merge_plan import propose_merge
from tests.support.brain_screen_support import people
from tests.support.brain_support import NOW, create, link, setting

KEEP, OLD, WORD, THIRD = "lahom/mg-keep", "lahom/mg-old", "lahom/mg-word", "lahom/mg-third"
DOOR, SLIDE, FACT, TERM, Q = "common/mg-door", "common/mg-slide", "lahom/mg-fact", "lahom/mg-term", "lahom/mg-q"
SET_A, SET_B = "setting:mg_merge_a", "setting:mg_merge_b"
RETIRE = [OLD, WORD, THIRD]
DOC = {"approved_by": "합성", "approved_at": "2026-10-20"}
KEEP_TEXT = "합성 문 높이는 600 이다"
OLD_TEXT = "합성 옛 높이는 600 이고 시공은 2일"
MERGED_TEXT = "합성 문 높이는 600 이고 시공은 2일"
WHY = "합성 두 벌 정리"
LATER = NOW + datetime.timedelta(minutes=5)
#: 연결 정체(종류, 시작, 끝) — 가름 기대값.
MOVED = {("applies_to", OLD, DOOR): ("applies_to", KEEP, DOOR), ("value_from", OLD, SET_A): ("value_from", KEEP, SET_A)}
DROPPED = {("applies_to", OLD, SLIDE), ("broader", THIRD, KEEP)}
STAYED = {("broader", Q, OLD), ("broader", WORD, TERM), ("requires", DOOR, OLD), ("uses", FACT, WORD),
          ("value_from", THIRD, SET_B)}


def lahom(session: Any, admin: Any, key: str, item_type: str = "spec", **vals: Any) -> Any:
    """라홈 · 공통 층 지식 하나(지식 문서 유형이면 문서 칸을 단다)."""
    if item_type in ("fact", "price_rule", "policy"):
        vals["payload"] = {"doc_id": key.rsplit("/", 1)[-1].replace("-", "_"), **DOC, **vals.get("payload", {})}
    return create(session, admin, key, item_type=item_type, brand="LAHOM", **vals)


def merge_world(session: Any) -> dict[str, Any]:
    """사람 + 지식 + 연결(커밋함) — ``{"people", "admin"}``."""
    who = people(session)
    admin = who["admin"]
    lahom(session, admin, KEEP, name="합성 문 높이", text=KEEP_TEXT, payload={"pref_label": "합성 남길 높이"})
    lahom(session, admin, OLD, name="합성 문 높이 옛 글", text=OLD_TEXT,
          payload={"pref_label": "합성 옛 높이", "aliases": ["합성 문키"]})
    lahom(session, admin, WORD, item_type="term", name="합성 높이 낱말", text="합성 높이 낱말 뜻",
          payload={"hidden_labels": ["합성 놉이"]})
    lahom(session, admin, THIRD, name="합성 문 높이 셋째", text="합성 셋째 높이 글")
    lahom(session, admin, Q, name="합성 넓은 높이")
    lahom(session, admin, TERM, item_type="term", name="합성 위 낱말")
    lahom(session, admin, FACT, item_type="fact", name="합성 높이 사실", text="합성 높이 사실 글")
    create(session, admin, DOOR, name="합성 여닫이 문짝")
    create(session, admin, SLIDE, name="합성 미닫이 문짝")
    setting(session, SET_A.split(":", 1)[1])
    setting(session, SET_B.split(":", 1)[1])
    for kind, start, end in (("applies_to", OLD, DOOR), ("applies_to", KEEP, SLIDE), ("applies_to", OLD, SLIDE),
                             ("broader", THIRD, KEEP), ("uses", FACT, WORD), ("broader", WORD, TERM),
                             ("value_from", OLD, SET_A), ("value_from", THIRD, SET_B), ("broader", Q, OLD),
                             ("broader", KEEP, Q), ("requires", DOOR, OLD), ("excludes", DOOR, KEEP)):
        link(session, admin, kind, start, end)
    session.commit()
    return {"people": who, "admin": admin}


def make_card(session: Any, *, text: str = MERGED_TEXT, retire: list[str] | None = None, keep: str = KEEP,
              now: datetime.datetime = NOW) -> Any:
    """합치기 카드 하나(커밋함)."""
    card = propose_merge(session, keep=keep, retire=list(retire or RETIRE), text=text, reason=WHY, now=now)
    session.commit()
    return card
