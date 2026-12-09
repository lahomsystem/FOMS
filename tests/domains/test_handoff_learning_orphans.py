"""밤 이어 붙이기 외톨이 채우기 — 연결 없는 옛 지식을 남는 자리에 채우고 14일에 한 번만 묻는다 · 같은 유형 ``broader``.

합성 지식 · 가짜 학습 모델만(네트워크 0). 글 · 이름은 합성이다.
"""

from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.services.brain.errors import BrainError
from foms.services.brain.proposals import Proposer, propose_link
from foms.services.brain.store import current_link, current_object
from foms.services.cs_agent import handoff_learning_link as link
from foms.services.cs_agent import handoff_learning_link_prompt as lp
from foms.services.cs_agent import handoff_learning_orphans as orph
from foms.services.cs_agent.handoff_learn_settings import AUTO_FIELD, LINK_FIELD, ORPHAN_FIELD
from foms.services.cs_agent.settings import read_settings
from models import SystemSetting
from tests.domains.test_cs_handoff_learning import on
from tests.domains.test_cs_learn_link import (  # noqa: F401 — world 는 fixture
    DAY, answer, learned_item, ln, night, user_text, world,
)
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.support.brain_support import link as tie
from tests.support.cs_agent_fakes import FakeAnthropic, at, keys, naive  # noqa: F401 — keys 는 fixture

OLD = "lahom/handoff-synth-orphan-a"
OLD2 = "lahom/handoff-synth-orphan-b"
BEFORE = at(5, 1)  # 엿새 전 — 그 밤 몫이 아닌 옛 지식
TODAY = datetime.date.fromisoformat(DAY)


def _old(admin, key, when=BEFORE, item_type="fact"):
    return learned_item(admin, key, f"합성 옛 지식 글 {key[-1]}", item_type=item_type, when=when,
                        name=f"합성 옛 이름 {key[-1]}")


def _extend(picked=()):
    return orph.extend(db_session, DAY, list(picked), cfg=read_settings(db_session, log=False), sent=frozenset(), host=link)


def _stored():
    db_session.expire_all()
    row = db_session.get(SystemSetting, orph.STORE_KEY)
    return None if row is None else row.setting_value


def test_switch_off_does_nothing(world):
    _old(world, OLD)
    on(**{LINK_FIELD: True})
    assert read_settings(db_session, log=False).get(ORPHAN_FIELD) is False
    assert _extend() == ([], {"orphan": 0, "orphan_held": 0})
    client = FakeAnthropic({"items": []})
    assert "link" not in night(client) and client.params == []  # 그 밤 새 지식이 없으면 부르지 않는다 — 예전 그대로
    assert _stored() is None  # 표를 쓰지 않는다


def test_switch_on_fills_only_the_spare_room_oldest_first(world, monkeypatch):
    _old(world, OLD, when=at(5, 1))
    _old(world, OLD2, when=at(6, 1))
    on(**{LINK_FIELD: True, AUTO_FIELD: True, ORPHAN_FIELD: True})
    picked, counts = _extend()
    assert [r.item_key for r in picked] == [OLD, OLD2] and counts == {"orphan": 2, "orphan_held": 1}  # 오래된 것부터 · 사람이 만든 합성 문은 근거가 모자라 센다
    monkeypatch.setattr(link, "MAX_ITEMS", 1)
    picked, counts = _extend()
    assert [r.item_key for r in picked] == [OLD] and counts["orphan"] == 1  # 남는 자리만
    tonight = learned_item(world, "lahom/handoff-synth-tonight", "합성 오늘 글")
    picked, _ = _extend([tonight])
    assert [r.item_key for r in picked] == [tonight.item_key]  # 자리가 없으면 그 밤 몫만


def test_linked_knowledge_is_not_an_orphan(world):
    _old(world, OLD, item_type="policy")
    _old(world, OLD2, item_type="policy")
    keys_now = lambda: {r.item_key for r in orph.orphans(db_session, TODAY, [], link.SOURCE_TYPES)}  # noqa: E731
    assert {OLD, OLD2} <= keys_now()
    tie(db_session, world, "broader", OLD, OLD2)
    db_session.commit()
    assert not ({OLD, OLD2} & keys_now())  # 들어오는 · 나가는 연결이 있으면 외톨이가 아니다


def test_asked_once_per_14_days(world):
    row = _old(world, OLD)
    on(**{LINK_FIELD: True, ORPHAN_FIELD: True})
    orph.remember(db_session, [row], DAY)
    assert _stored() == {"asked": {OLD: DAY}}
    assert _extend()[0] == []  # 14일 안에는 다시 안 묻는다
    later = (TODAY + datetime.timedelta(days=orph.ASK_EVERY)).isoformat()
    picked, counts = orph.extend(db_session, later, [], cfg=read_settings(db_session, log=False), sent=frozenset(), host=link)
    assert [r.item_key for r in picked] == [OLD]  # 14일 뒤엔 다시 묻는다
    orph.remember(db_session, [row], later)
    assert _stored() == {"asked": {OLD: later}, "held": {"lahom/shelf-depth": later}}  # 오래된 줄은 쓸 때 정리된다


def test_night_run_asks_orphan_and_remembers_only_on_success(world):
    _old(world, OLD)
    learned_item(world, "lahom/handoff-synth-tonight", "합성 오늘 글")
    on(**{LINK_FIELD: True, AUTO_FIELD: True, ORPHAN_FIELD: True})
    client = FakeAnthropic({"items": []})
    counts = night(client)["link"]
    assert counts["orphan"] == 1 and f"[{OLD}]" in user_text(client.params[0])
    assert _stored() == {"asked": {OLD: DAY}, "held": {"lahom/shelf-depth": DAY}}  # 근거가 모자라 막힌 것도 날짜를 남긴다


def test_held_orphan_is_not_scanned_again_for_14_days(world):
    _old(world, OLD)
    on(**{LINK_FIELD: True, AUTO_FIELD: True, ORPHAN_FIELD: True})
    _, counts = _extend()
    assert counts["orphan_held"] == 1 and _stored() == {"held": {"lahom/shelf-depth": DAY}}
    assert _extend()[1] == {"orphan": 1, "orphan_held": 0}  # 막힌 것은 건너뛰어 훑는 창을 차지하지 않는다
    later = (TODAY + datetime.timedelta(days=orph.ASK_EVERY)).isoformat()
    cfg = read_settings(db_session, log=False)
    assert orph.extend(db_session, later, [], cfg=cfg, sent=frozenset(), host=link)[1]["orphan_held"] == 1  # 14일 뒤엔 다시


def test_broader_is_offered_and_same_type_only(world):
    assert "broader" in lp.KINDS and "broader" in lp.schema()["properties"]["items"]["items"]["properties"]["links"]["items"][
        "properties"]["kind"]["enum"]
    a = _old(world, OLD, item_type="policy")
    b = _old(world, OLD2, item_type="policy")
    fact = _old(world, "lahom/handoff-synth-orphan-c", item_type="fact")
    assert link.check_target(db_session, a, "broader", OLD2, TODAY)[0] is None  # 정책 → 정책
    assert link.check_target(db_session, a, "broader", fact.item_key, TODAY)[0] == "not_allowed"  # 다른 유형
    with pytest.raises(BrainError):  # 제안 길도 같은 유형이 아니면 막는다
        propose_link(db_session, op="link_add", kind="broader", from_key=OLD, to_key=fact.item_key, reason="합성",
                     proposer=Proposer.user(world.id), now=naive(BEFORE))
    db_session.rollback()
    assert current_link(db_session, "broader", OLD, OLD2) is None and b is not None


def test_broader_cycle_is_refused(world):
    from foms.services.brain.apply import apply_change
    a, b = _old(world, OLD, item_type="policy"), _old(world, OLD2, item_type="policy")
    change = propose_link(db_session, op="link_add", kind="broader", from_key=OLD, to_key=OLD2, reason="합성",
                          proposer=Proposer.user(world.id), now=naive(BEFORE))
    apply_change(db_session, change.id, actor=world, now=naive(BEFORE))
    db_session.commit()
    assert link.check_target(db_session, b, "broader", OLD, TODAY)[0] in ("rule", "exists", "not_allowed")  # 거꾸로는 고리
    assert link.check_target(db_session, b, "broader", OLD, TODAY)[0] == "rule"
    assert current_object(db_session, OLD) is not None and a is not None
