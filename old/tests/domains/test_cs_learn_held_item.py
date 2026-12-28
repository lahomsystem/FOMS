"""기다리는 말 근거의 `item:<지식 키>` — 두 곳에 붙고 · 중복 없고 · 근거 수를 안 부풀리고 · near 가 같은 키를 고른다.

합성 글만(네트워크 0).
"""

from __future__ import annotations

from db import db_session
from foms.services.brain.ai_gates import sources
from tests.support.assistant_paths import handoff_learning_held as held
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_learning import NOW, admin  # noqa: F401 — fixture

ITEM = "lahom/urgent-install"


def _hold(text, *, item=None, chats=("c1",), evidence=("case:1", "staff:7")):
    row = held.hold(db_session, brand="lahom", title="합성 제목", text=text, chats=chats, turns=[1],
                    evidence=list(evidence), now=NOW, item=item)
    db_session.commit()
    return row


def test_hold_writes_item_once_and_add_turns_does_not_duplicate(admin):
    row = _hold("합성 문장 하나", item=ITEM)
    assert row.evidence.count(f"item:{ITEM}") == 1
    held.add_turns(row, chats=["c2"], turns=[2], evidence=["case:2"], now=NOW, item=ITEM)
    assert row.evidence.count(f"item:{ITEM}") == 1 and "case:2" in row.evidence
    other = _hold("합성 문장 둘")
    held.add_turns(other, chats=["c3"], turns=[3], evidence=["case:3"], now=NOW, item=ITEM)
    assert other.evidence.count(f"item:{ITEM}") == 1


def test_item_does_not_inflate_evidence_count(admin):
    row = _hold("합성 문장 셋", item=ITEM, evidence=["staff:7"])
    assert len(sources(row.evidence)) == 1


def test_near_picks_rows_with_same_item_key_only(admin):
    same = _hold("전혀 다른 말투의 합성 글 가나다", item=ITEM)
    _hold("라마바 사아자 전혀 별개 합성 글")
    keys = [one["key"] for one in held.near(db_session, brand="lahom", text="zzz qqq", item=ITEM)]
    assert keys == [held.held_key(same.id)]


def test_without_item_key_behaves_as_before(admin):
    row = _hold("합성 문장 넷")
    assert not any(str(e).startswith("item:") for e in row.evidence)
    assert held.near(db_session, brand="lahom", text="zzz qqq") == []
    assert held.near(db_session, brand="lahom", text="zzz qqq", item="") == []
