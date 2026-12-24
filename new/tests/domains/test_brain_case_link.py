"""상담 사례가 기댄 회사 지식 잇기(설계 글 ``docs/plans/2026-12-12-case-to-knowledge-link-design.md``) — 꺼짐이면 표 · 모델 · 사례를
안 건드린다 · 높음 · 중간만 key 가 적힌다 · 낮음 · 없음은 key 없이 적힌다(다시 안 묻는다) · 쓸 수 없는 사례는 모델에 안 보낸다 ·
판 번호로 되돌린다 · 요약에 손님 글이 없다 · 모델이 못 쓸 답을 주면 적지 않는다.

합성 지식 · 합성 사례 · 가짜 학습 모델 · 가짜 벡터만(네트워크 0).
"""

from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.vectors import vector_metadata
from foms.services.brain import case_link as link
from foms.persistence.brain.models import BrainObject
from foms.services.brain.chat_settings import CASE_FIELD, EMBED_FIELD, read_chat_settings
from foms.services.brain.embed_sources import run_embed
from foms.services.brain.embeddings import embedder_source
from foms.services.cs_agent import learning_pass
from foms.services.cs_agent.handoff_learn_settings import CASE_LINK_FIELD
from models import CsAgentTurn, SystemSetting
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture(두뇌 env · 진짜 SDK 막기)
from tests.domains.test_cs_handoff_learning import on
from tests.domains.test_cs_weekly_fix import into_brain
from tests.support.brain_chat_support import NOW_KST, axis, chat_on, fake_embedder
from tests.support.brain_support import create, person
from tests.support.cs_agent_fakes import FakeAnthropic, at, keys  # noqa: F401 — keys 는 fixture

NOON = at(11, 15)
DAY = "2026-11-11"
DOOR, SHELF = "common/synth-door", "common/synth-shelf"
MEANING = {"문짝": axis(0), "선반": axis(1), "배송": axis(2)}
CASES = {  # 질문 낱말 → 모델이 줄 답
    "문짝 높음": {"pick": "1", "confidence": "high", "topic": ""},
    "선반 중간": {"pick": "1", "confidence": "mid", "topic": ""},
    "문짝 낮음": {"pick": "1", "confidence": "low", "topic": ""},
    "배송 없음": {"pick": "none", "confidence": "low", "topic": "배송 일정"},
}


class Judge(FakeAnthropic):
    """사례 글에 든 낱말로 답을 정하는 가짜 학습 모델."""

    def create(self, **params):
        content = params["messages"][0]["content"]
        text = content if isinstance(content, str) else "".join(b.get("text", "") for b in content)
        self.answers = [next((a for word, a in CASES.items() if word in text), CASES["배송 없음"])]
        return super().create(**params)


def _case(question, reply="합성 답"):
    db_session.add(CsAgentTurn(brand="LAHOM", chat_id=f"c-{question}", last_user_message_id=f"m-{question}", state="stored",
                               attempts=1, masked_question=question, staff_reply_masked=reply, outcome="edited"))
    db_session.commit()


def links():
    db_session.expire_all()
    return {t.masked_question: t.knowledge_link for t in db_session.scalars(select(CsAgentTurn))}


def row(key):
    db_session.expire_all()
    return db_session.get(SystemSetting, key)


def run(client, now=NOON):
    return link.run_case_link(db_session, now=now, client=client)


@pytest.fixture
def world(channel):  # noqa: F811
    """벡터 표 + 의미 찾기 켬 + 지식 둘(벡터까지) + 사례 넷 + 쓸 수 없는 사례 하나."""
    engine = db_session.get_bind()
    vector_metadata.create_all(engine)
    chat_on(db_session, **{EMBED_FIELD: True, CASE_FIELD: True, "embed_daily_cap_usd": "1.00"})
    admin = person(db_session, "case-link-admin")
    into_brain(admin)
    for key, name, text in ((DOOR, "합성 문짝 안내", "문짝은 경첩으로 단다"), (SHELF, "합성 선반 안내", "선반 깊이는 합성 값이다")):
        doc = {"doc_id": key.rsplit("/", 1)[-1].replace("-", "_"), "approved_by": "합성", "approved_at": "2026-10-20"}
        create(db_session, admin, key, item_type="fact", name=name, text=text, payload=doc)
    db_session.commit()
    with embedder_source(fake_embedder(MEANING)):
        run_embed(db_session, cfg=read_chat_settings(db_session), now=NOW_KST, apply=True, sources=("brain_item",))
    for question in CASES:
        _case(question)
    _case("")  # 가린 질문이 비어 모델에 보낼 수 없다
    yield
    db_session.remove()
    vector_metadata.drop_all(engine)


def test_off_by_default_never_touches_the_row_the_cases_nor_the_model(world):
    on()  # 넘긴 상담 배우기만 켬
    client = Judge({})
    with embedder_source(fake_embedder(MEANING)):
        assert run(client) == {"off": "switch_off"}
        assert learning_pass.run_learning(db_session, now=NOON, stop_check=lambda: None, client=client) is None
    assert client.params == [] and row(link.STORE_KEY) is None and row(link.SUMMARY_KEY) is None
    assert all(value is None for value in links().values())


def test_without_meaning_search_nothing_runs(world):
    on(**{CASE_LINK_FIELD: True})
    chat_on(db_session, **{EMBED_FIELD: False})
    client = Judge({})
    assert run(client) == {"off": "embed_off"} and client.params == [] and row(link.STORE_KEY) is None


def test_without_case_material_consent_case_text_never_leaves(world):
    on(**{CASE_LINK_FIELD: True})
    chat_on(db_session, **{CASE_FIELD: False})  # '상담 사례 의미 검색 자료'가 꺼지면 상담 글을 바깥에 안 보낸다
    client = Judge({})
    assert run(client) == {"off": "embed_off"} and client.params == [] and row(link.STORE_KEY) is None


def test_rests_in_the_night_learning_window(world):
    on(**{CASE_LINK_FIELD: True})
    client = Judge({})
    assert run(client, now=at(11, 3)) == {"off": "quiet_hours"} and client.params == [] and row(link.STORE_KEY) is None


def test_day_cap_closes_the_day(world, monkeypatch):
    on(**{CASE_LINK_FIELD: True})
    monkeypatch.setattr(link, "DAY_CALLS", 2)
    client = Judge({})
    with embedder_source(fake_embedder(MEANING)):
        counts = run(client)
        again = run(client)
    assert counts["judged"] == 2 and counts["halted"] == "day_cap" and len(client.params) == 2
    assert row(link.STORE_KEY).setting_value["calls"] == 2 and row(link.STORE_KEY).setting_value["done"] is True
    assert again == {"off": "busy"} and len(client.params) == 2


def test_a_retired_knowledge_key_is_cleared_to_be_picked_again(world):
    on(**{CASE_LINK_FIELD: True})
    with embedder_source(fake_embedder(MEANING)):
        run(Judge({}))
    door = db_session.scalars(select(BrainObject).where(BrainObject.item_key == DOOR, BrainObject.superseded_at.is_(None))).one()
    door.status = "retired"
    db_session.commit()
    assert link.clear_gone_keys(db_session) == 1
    assert links()["문짝 높음"] is None and links()["선반 중간"]["key"] == SHELF


def test_an_unexpected_error_still_releases_the_lease(world, monkeypatch):
    on(**{CASE_LINK_FIELD: True})

    def boom(*_a, **_k):
        raise RuntimeError("합성 오류")

    monkeypatch.setattr(link, "candidates", boom)
    with embedder_source(fake_embedder(MEANING)), pytest.raises(RuntimeError):
        run(Judge({}))
    assert row(link.STORE_KEY).setting_value["lease"] is None


def test_only_high_and_mid_carry_a_key_low_none_and_unusable_are_written_without_one(world):
    on(**{CASE_LINK_FIELD: True})
    client = Judge({})
    with embedder_source(fake_embedder(MEANING)):
        counts = run(client)
    assert (counts["pending"], counts["judged"], counts["linked"], counts["mid"], counts["low"], counts["none"], counts["skipped"]) == (5, 4, 1, 1, 1, 1, 1)
    assert counts["failed"] == 0 and counts["halted"] is None and len(client.params) == 4  # 쓸 수 없는 사례는 모델에 안 갔다
    found = links()
    assert found["문짝 높음"] == {"v": 1, "key": DOOR, "conf": "high", "at": DAY, "topic": None}
    assert found["선반 중간"] == {"v": 1, "key": SHELF, "conf": "mid", "at": DAY, "topic": None}
    assert found["문짝 낮음"] == {"v": 1, "key": None, "conf": "low", "at": DAY, "topic": None}
    assert found["배송 없음"] == {"v": 1, "key": None, "conf": "none", "at": DAY, "topic": "배송 일정"}
    assert found[""]["conf"] == "skip" and found[""]["key"] is None
    with embedder_source(fake_embedder(MEANING)):
        again = run(client)  # 적힌 사례는 다시 안 묻는다
    assert again["pending"] == 0 and len(client.params) == 4


def test_summary_groups_the_no_knowledge_cases_by_topic_without_customer_text(world):
    on(**{CASE_LINK_FIELD: True})
    with embedder_source(fake_embedder(MEANING)):
        run(Judge({}))
    summary = link.read_summary(db_session)
    assert summary["total"] == 1 and summary["groups"] == [{"label": "배송 일정", "count": 1, "last": DAY}]
    dumped = json.dumps(row(link.SUMMARY_KEY).setting_value, ensure_ascii=False)
    assert all(word not in dumped for word in CASES) and "합성 답" not in dumped


def test_undo_version_clears_only_that_version_and_confidence(world):
    on(**{CASE_LINK_FIELD: True})
    with embedder_source(fake_embedder(MEANING)):
        run(Judge({}))
    assert link.undo_version(db_session, 2) == 0
    assert link.undo_version(db_session, 1, conf="low") == 1
    assert links()["문짝 낮음"] is None and links()["문짝 높음"] is not None
    assert link.undo_version(db_session, 1) == 4
    assert all(value is None for value in links().values())


def test_an_unusable_answer_writes_nothing_and_is_not_asked_again_the_same_day(world):
    on(**{CASE_LINK_FIELD: True})
    client = FakeAnthropic({"pick": "9", "confidence": "high", "topic": ""})  # 후보 밖 번호
    with embedder_source(fake_embedder(MEANING)):
        counts = run(client)
        calls = len(client.params)
        again = run(client)
    assert counts["failed"] == 4 and counts["judged"] == 0 and counts["skipped"] == 1
    assert all(value is None or value["conf"] == "skip" for value in links().values())
    assert again["pending"] == 0 and len(client.params) == calls  # 그날은 다시 안 묻는다
