"""낮에 사람이 승인한 배우기 지식 그날 이어 붙이기(설계 글 ``docs/specs/2026-12-12-learn-link-day_SPEC.md``) — 처음 끔이면 표도
모델도 안 건드린다 · 낮 승인 + 글자 맞춤 + AI 같은 대상이면 AI 이름으로 바로 이어 'AI 가 배운 것'에 뜬다 · 두 번 돌려도 연결은 하나 ·
조건이 빠지면 제안만 · 밤 창 · 저절로 넣은 지식 · 만든 이 · 24시간 · 이미 연결 · 하루 횟수 · 돈 상한은 안 이어 붙인다 · 밤 표(굳힌 목록 ·
보낸 판)는 안 건드린다 · 낮에 물은 지식은 밤 외톨이 채우기가 14일 안에 다시 안 묻는다.

합성 지식 · 가짜 학습 모델만(네트워크 0). 손님 글 · 직원 이름 · 금액 · 회사 지식 글 없음.
"""

from __future__ import annotations

import datetime
import logging

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain import decide, learned
from foms.services.brain.apply import AutoLearn, apply_change
from foms.services.brain.proposals import Proposer, propose_create, propose_update
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link, current_object
from foms.services.cs_agent import handoff_learning_cache as cache
from foms.services.cs_agent import handoff_learning_day as day
from foms.services.cs_agent import handoff_learning_link as link
from foms.services.cs_agent import handoff_learning_orphans as orphans
from foms.services.cs_agent import learning_pass
from foms.services.cs_agent.handoff_learn_settings import AUTO_FIELD, CACHE_FIELD, LINK_DAY_FIELD, ORPHAN_FIELD
from foms.services.cs_agent.handoff_learning_gates import AGENT, _doc_values
from foms.services.cs_agent.settings import read_settings
from models import SystemSetting
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture(승인 지식 · 두뇌 env · 진짜 SDK 막기)
from tests.domains.test_cs_handoff_learning import on
from tests.domains.test_cs_weekly_fix import into_brain
from tests.support.brain_support import agent_judge, create, link as tie, person
from tests.support.cs_agent_fakes import FakeAnthropic, at, keys, naive  # noqa: F401 — keys 는 fixture


class Truncated(FakeAnthropic):
    """답이 출력 상한에 끊긴 채 오는 가짜 모델(``stop_reason`` 이 ``max_tokens``)."""

    def create(self, **params):
        return super().create(**params).model_copy(update={"stop_reason": "max_tokens"})

DAY = "2026-11-11"
NOON, APPROVED = at(11, 15), at(11, 13)  # 승인 뒤 2시간 — 모아 부르기 기다림(90분)을 넘겼다
DOOR, STEP, TERM = "common/synth-door", "process_step/synth-measure", "common/term-tong"
FACT, OTHER = "lahom/handoff-synth-a", "lahom/handoff-synth-b"
EVIDENCE = ["case:1", "case:2", "staff:mgr-1"]
TEXT = "합성 여닫이문은 문짝을 경첩으로 단다"
WHY = "합성 글이 그 문 이야기를 한다"
LISTS = cache.STORE_KEY


def proposed(admin, key, text, *, name=None, proposer=None, when=APPROVED):
    """배우기 에이전트(또는 ``proposer``)의 만들기 제안 하나(``when`` 에 냄)."""
    name = name or f"합성 배운 지식 {key[-1]}"
    values = _doc_values("fact", name, text, key.split("/", 1)[1], "2026-11-11")
    with agent_judge():
        return propose_create(db_session, key=key, brand="LAHOM", layer="common", item_type="fact", values=values, reason="합성",
                              proposer=proposer or Proposer.agent_named(AGENT), evidence=EVIDENCE, now=naive(when), known="")


def approved(admin, key, text=TEXT, *, when=APPROVED, name=None):
    """낮에 사람이 승인한 배우기 지식(승인 카드에서 직원이 [승인]을 누른 것)."""
    change = proposed(admin, key, text, name=name)
    apply_change(db_session, change.id, actor=admin, now=naive(when))
    db_session.commit()
    return current_object(db_session, key)


def auto_learned(admin, key, text=TEXT):
    """저절로 넣은 지식('배운 것 바로 반영' — 사람 승인 아님)."""
    change = proposed(admin, key, text)
    apply_change(db_session, change.id, actor=None, now=naive(APPROVED), auto=AutoLearn(admin.id))
    db_session.commit()
    return current_object(db_session, key)


def ln(kind, target, why=WHY):
    return {"kind": kind, "target": target, "why": why}


def answer(*items):
    return {"items": [{"key": key, "links": list(links), "same": [], "clash": []} for key, *links in items]}


def run(client, now=NOON):
    return day.run_link_day(db_session, now=now, client=client)


def filed():
    db_session.expire_all()
    return list(db_session.scalars(select(BrainChange).where(
        BrainChange.proposed_by == f"agent:{AGENT}", BrainChange.op == "link_add").order_by(BrainChange.id)))


def row(key):
    db_session.expire_all()
    return db_session.get(SystemSetting, key)


@pytest.fixture
def world(channel):  # noqa: F811
    """잇기 대상(제품 · 공정 단계 · 용어)이 있는 회사 지식 — 낮 걸음이 도는 시각은 한국 시각 15시(밤 창 밖)."""
    admin = person(db_session, "link-day-admin")
    into_brain(admin)
    create(db_session, admin, DOOR, name="합성 여닫이문")
    create(db_session, admin, STEP, item_type="process_step", name="합성 실측 방문", payload={"erp_stage": "MEASURE"})
    create(db_session, admin, TERM, item_type="term", name="합성 통 단위", text="합성 용어 글")
    db_session.commit()
    return admin


# ── 끔(처음 값) ──────────────────────────────────────────────────────────
def test_off_by_default_never_calls_the_model_nor_touches_the_row(world):
    assert read_settings(db_session, log=False).get(LINK_DAY_FIELD) is False
    approved(world, FACT)
    on()  # 넘긴 상담 배우기만 켬
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client) == {"off": "switch_off"}
    assert client.params == [] and row(day.STORE_KEY) is None and filed() == []
    assert learning_pass.run_learning(db_session, now=NOON, stop_check=lambda: None, client=client) is None  # 바퀴 요약에도 안 뜬다


# ── 양성 — 낮 승인 + 글자 맞춤 + AI 가 같은 대상 → AI 이름으로 바로 ─────────────
def test_a_daytime_approval_is_linked_the_same_day_shows_in_learned_and_twice_makes_one(world, caplog):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    caplog.set_level(logging.INFO, logger=day.logger.name)
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    counts = run(client)
    assert (counts["items"], counts["calls"], counts["ai"], counts["matched"], counts["auto"], counts["proposed"]) == (1, 1, 1, 1, 1, 0)
    assert (counts["dropped"], counts["halted"]) == ({}, None)
    (change,) = filed()
    assert (change.status, change.decided_action, change.decided_by, change.link_kind) == ("applied", "auto_learn", None, "applies_to")
    tied = current_link(db_session, "applies_to", FACT, DOOR)
    assert tied is not None and tied.created_by == f"agent:{AGENT}" and tied.human_approver_id is None
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("[CS 낮 붙이기]"))
    assert line == ("[CS 낮 붙이기] day=2026-11-11 items=1 calls=1 ai=1 matched=1 auto=1 proposed=0 dropped={} same=0 clash=0 "
                    "halted=None cache_read=0 cache_write=0 refused_lines=0")  # 숫자 · 코드만(키 · 글 없음)
    rows = learned.learned_list(db_session, viewer_of(world))["items"]
    assert [(r["id"], r["kind"], r["state"]) for r in rows if r["id"] == change.id] == [(change.id, "연결", "live")]
    assert run(client, now=at(11, 15, 15)) == {"off": "no_items"}  # 두 번째 바퀴 — 같은 판은 다시 안 묻는다
    assert len(client.params) == 1 and len(filed()) == 1
    assert row(day.STORE_KEY).setting_value["sent"] == [link._mark(current_object(db_session, FACT))]  # noqa: SLF001


def test_the_pass_runs_this_step_after_the_night_learning_and_reports_numbers_only(world):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    out = learning_pass.run_learning(db_session, now=NOON, stop_check=lambda: None,
                                     client=FakeAnthropic(answer((FACT, ln("applies_to", DOOR)))))
    assert out["handoff_link_day"]["auto"] == 1 and current_link(db_session, "applies_to", FACT, DOOR) is not None


# ── 음성 대조군 — 조건 하나씩 빠뜨리면 바로 넣지 않고 제안으로 ──────────────
def test_with_auto_apply_off_even_an_obvious_link_waits_for_the_owner(world):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True})  # '배운 것 바로 반영' 끔
    counts = run(FakeAnthropic(answer((FACT, ln("applies_to", DOOR)))))
    assert (counts["auto"], counts["proposed"]) == (0, 1) and filed()[0].status == "open"


def test_only_the_ai_saying_it_files_a_proposal_not_a_link(world):
    approved(world, FACT, "합성 문짝은 경첩으로 단다")  # 글에 상대 이름이 없다 — AI 말만
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    counts = run(FakeAnthropic(answer((FACT, ln("applies_to", DOOR)))))
    assert (counts["auto"], counts["proposed"]) == (0, 1)
    (change,) = filed()
    assert change.status == "open" and current_link(db_session, "applies_to", FACT, DOOR) is None


def test_a_glyph_match_alone_files_a_proposal_not_a_link(world):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    counts = run(FakeAnthropic({"items": []}))  # AI 는 아무 말도 안 함 — 글자 맞춤만
    assert (counts["ai"], counts["matched"], counts["auto"], counts["proposed"]) == (0, 1, 0, 1)
    assert [(c.link_kind, c.link_to, c.status) for c in filed()] == [("applies_to", DOOR, "open")]


def test_an_at_step_link_is_only_a_proposal(world):
    approved(world, FACT, "합성 여닫이문은 합성 실측 방문 때 단다")
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    counts = run(FakeAnthropic(answer((FACT, ln("at_step", STEP)))))
    assert counts["auto"] == 0 and [(c.link_kind, c.link_to, c.status) for c in filed() if c.link_kind == "at_step"] == [
        ("at_step", STEP, "open")]
    assert current_link(db_session, "at_step", FACT, STEP) is None


# ── 음성 대조군 — 이을 지식이 아님 · 때가 아님 ──────────────────────────────
def test_no_run_inside_the_night_window(world):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    for hour in (0, 3, 6):
        assert run(client, now=at(11, hour, 30)) == {"off": "night_window"}
    assert client.params == [] and row(day.STORE_KEY) is None and filed() == []


def test_knowledge_put_in_by_itself_is_left_to_the_night(world):
    auto_learned(world, FACT)
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client) == {"off": "no_items"} and client.params == []


def test_knowledge_not_made_by_the_learning_agent_is_left_alone(world):
    change = proposed(world, FACT, TEXT, proposer=Proposer.user(world.id))  # 직원이 직접 쓴 제안
    apply_change(db_session, change.id, actor=world, now=naive(APPROVED))
    db_session.commit()
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client) == {"off": "no_items"} and client.params == []


def test_an_approval_older_than_24_hours_is_left_to_the_night(world):
    approved(world, FACT, when=at(10, 12))  # 26시간 전
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client) == {"off": "no_items"} and client.params == []
    approved(world, OTHER, when=at(10, 16))  # 23시간 전 — 이쪽은 된다
    assert run(client)["items"] == 1


def test_knowledge_that_already_has_a_link_is_not_asked_about(world):
    approved(world, FACT)
    tie(db_session, world, "applies_to", FACT, DOOR)
    db_session.commit()
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client) == {"off": "no_items"} and client.params == []


# ── 하루 횟수 · 잠깐 잠금 · 돈 상한 ───────────────────────────────────────
def test_the_day_call_cap_holds_and_the_next_day_starts_over(world, monkeypatch):
    monkeypatch.setattr(day, "DAY_CALLS", 1)
    monkeypatch.setattr(link, "MAX_ITEMS", 1)
    approved(world, FACT)
    approved(world, OTHER, name="합성 다른 사실")
    on(**{LINK_DAY_FIELD: True})
    client = FakeAnthropic({"items": []})
    assert run(client)["calls"] == 1
    assert run(client, now=at(11, 15, 15)) == {"off": "day_done"} and len(client.params) == 1
    assert row(day.STORE_KEY).setting_value["calls"] == 1
    assert run(client, now=at(11, 23, 50)) == {"off": "day_done"} and len(client.params) == 1  # 같은 날이라 아직 막힘
    assert run(client, now=at(12, 12))["calls"] == 1 and len(client.params) == 2  # 다음 날 — 남은 한 개


def test_a_lease_from_another_run_blocks_this_one_until_it_expires(world):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True})
    client = FakeAnthropic({"items": []})
    db_session.add(SystemSetting(setting_key=day.STORE_KEY, setting_value={
        "day": DAY, "calls": 1, "lease": (NOON + datetime.timedelta(minutes=5)).isoformat(), "sent": []}, description="합성"))
    db_session.commit()
    assert run(client) == {"off": "busy"} and client.params == []
    assert run(client, now=NOON + datetime.timedelta(minutes=6))["calls"] == 2  # 잠금이 풀린 뒤


def test_the_spend_guard_stops_the_call_and_nothing_goes_in(world):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True, "learning_cap_usd_panel": "0"})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    counts = run(client)
    assert counts["halted"] == "daily_cap_reached" and client.params == [] and filed() == []
    stored = row(day.STORE_KEY).setting_value
    assert (stored["calls"], stored["sent"], stored["lease"]) == (1, [], None)  # 횟수만 남고 판 표지는 없다 — 돈이 풀리면 다시 본다
    assert orphans.asked_days(db_session, datetime.date(2026, 11, 11)) == {}


# ── 밤 걸음과 겹치지 않는다 ─────────────────────────────────────────────
def test_the_day_step_leaves_the_nights_frozen_lists_and_sent_row_alone(world):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True, CACHE_FIELD: True})  # 밤 '아껴 보내기'가 켜져 있어도
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client)["auto"] == 1
    assert row(LISTS) is None and row(link.STORE_KEY) is None  # 굳힌 목록 · 밤 보낸 판 표
    assert "cache_control" not in str(client.params[0])


def test_what_the_day_step_asked_is_not_asked_again_by_the_nights_orphan_fill(world):
    approved(world, FACT, "합성 문짝은 경첩으로 단다")  # 제안만 올라가 연결 없는 채로 남는다
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True, ORPHAN_FIELD: True})
    assert run(FakeAnthropic({"items": []}))["items"] == 1
    assert list(orphans.asked_days(db_session, datetime.date(2026, 11, 11))) == [FACT]
    cfg = read_settings(db_session, log=False)
    orphans.extend(db_session, "2026-11-12", [], cfg=cfg, sent=frozenset(), host=link)  # 그 밤 외톨이 채우기
    assert orphans.asked_days(db_session, datetime.date(2026, 11, 12))[FACT] == datetime.date(2026, 11, 11)  # 14일 안이라 다시 안 물었다


# ── 모아서 부르기 — 한두 건짜리 바퀴가 하루 3번을 먼저 쓰지 않게 ──────────────────
def test_one_fresh_approval_waits_and_costs_no_call_until_90_minutes_pass(world):
    approved(world, FACT)  # 13시 승인
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    for when in (at(11, 13, 15), at(11, 14, 0), at(11, 14, 30)):  # 90분까지는 기다린다(넘어야 부른다)
        assert run(client, now=when) == {"off": "gathering"}
    assert client.params == [] and row(day.STORE_KEY) is None and filed() == []  # 횟수 · 표 그대로
    assert run(client, now=at(11, 14, 31))["calls"] == 1 and len(client.params) == 1


def test_the_longest_waiter_decides_not_the_newest(world):
    approved(world, FACT, when=at(11, 13))
    approved(world, OTHER, when=at(11, 14, 20), name="합성 다른 사실")
    on(**{LINK_DAY_FIELD: True})
    client = FakeAnthropic({"items": []})
    assert run(client, now=at(11, 14, 30)) == {"off": "gathering"}
    assert run(client, now=at(11, 14, 31))["items"] == 2 and len(client.params) == 1  # 가장 오래된 것이 90분을 넘겼다


def test_a_full_batch_is_sent_at_once(world, monkeypatch):
    monkeypatch.setattr(link, "MAX_ITEMS", 2)
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True})
    client = FakeAnthropic({"items": []})
    assert run(client, now=at(11, 13, 20)) == {"off": "gathering"}  # 한 번 몫 둘에 하나 모자람
    approved(world, OTHER, name="합성 다른 사실")
    assert run(client, now=at(11, 13, 20))["items"] == 2 and len(client.params) == 1  # 가득 차면 기다리지 않는다


def test_after_22_hours_even_one_fresh_approval_is_sent(world):
    approved(world, FACT, when=at(11, 21, 50))
    on(**{LINK_DAY_FIELD: True})
    client = FakeAnthropic({"items": []})
    assert run(client, now=at(11, 21, 59)) == {"off": "gathering"} and client.params == []
    assert run(client, now=at(11, 22, 5))["items"] == 1 and len(client.params) == 1  # 자정을 넘기면 '그날'이 아니니 마지막 기회


# ── 응답이 끊기면 그날을 닫는다(밤처럼) ───────────────────────────────────────
def test_a_cut_off_answer_closes_the_day_so_the_same_batch_is_not_resent(world):
    approved(world, FACT)
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = Truncated(answer((FACT, ln("applies_to", DOOR))))
    counts = run(client)
    assert (counts["halted"], counts["calls"]) == ("incomplete", 1) and filed() == []
    stored = row(day.STORE_KEY).setting_value
    assert (stored["done"], stored["sent"], stored["lease"]) == (True, [], None)  # 판 표지 없이 닫음 · 물은 날도 안 남김
    assert orphans.asked_days(db_session, datetime.date(2026, 11, 11)) == {}
    assert run(client, now=at(11, 15, 15)) == {"off": "day_done"} and run(client, now=at(11, 22, 30)) == {"off": "day_done"}
    assert len(client.params) == 1  # 그날 남은 횟수(2번)를 다시 쓰지 않았다
    assert run(FakeAnthropic(answer((FACT, ln("applies_to", DOOR)))), now=at(12, 12))["auto"] == 1  # 다음 날은 새로 본다


# ── 밤이 같은 글로 이미 물은 지식은 건너뛴다 ──────────────────────────────────
def night_asked_the_card(key, night_day):
    """밤 잇기가 승인 대기 카드를 물었을 때 남기는 것 그대로(보낸 판 표지 · 물은 날) — 밤 코드를 그대로 불러 쓴다."""
    opened = link.open_sources(db_session, night_day, frozenset(), limit=10)
    assert [o.item_key for o in opened] == [key]
    orphans.remember(db_session, opened, night_day)
    link._finish(db_session, night_day, [link._mark(o) for o in opened], done=False)  # noqa: SLF001


def test_approving_a_card_the_night_already_asked_as_is_is_not_asked_again(world):
    change = proposed(world, FACT, TEXT, when=at(9, 20))
    night_asked_the_card(FACT, "2026-11-10")  # 어젯밤이 이 카드를 물었다(표는 그 밤 것이라 오늘은 비어 있다)
    apply_change(db_session, change.id, actor=world, now=naive(APPROVED))  # 글을 안 고치고 승인
    db_session.commit()
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client) == {"off": "no_items"} and client.params == [] and row(day.STORE_KEY) is None


def test_approving_a_card_with_the_text_edited_is_asked_again(world):
    change = proposed(world, FACT, TEXT, when=at(9, 20))
    night_asked_the_card(FACT, "2026-11-10")
    decide.apply_decision(db_session, change.id, actor=world, edits={"text": TEXT + " 그리고 문틀에 맞춘다"},
                          now=naive(APPROVED))  # 승인하면서 글을 고침 — 밤이 물은 글과 다르다
    db_session.commit()
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client)["items"] == 1 and len(client.params) == 1


def test_a_card_asked_in_the_night_window_today_and_approved_as_is_is_not_asked_again(world):
    change = proposed(world, FACT, TEXT, when=at(10, 20))
    night_asked_the_card(FACT, DAY)  # 오늘 새벽에 물음 — 오늘 표에 카드 표지가 있다
    apply_change(db_session, change.id, actor=world, now=naive(APPROVED))
    db_session.commit()
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((FACT, ln("applies_to", DOOR))))
    assert run(client) == {"off": "no_items"} and client.params == []


def test_an_approval_in_the_night_window_that_the_night_already_asked_is_not_asked_again(world):
    made = approved(world, FACT, when=at(11, 3))  # 새벽 3시 승인 — 밤 잇기가 그 판을 집어 물었다
    link._finish(db_session, DAY, [link._mark(made)], done=False)  # noqa: SLF001
    approved(world, OTHER, when=at(11, 3), name="합성 다른 사실")  # 밤이 안 물은 쪽은 낮이 묻는다
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic({"items": []})
    assert run(client)["items"] == 1 and len(client.params) == 1
    assert row(day.STORE_KEY).setting_value["sent"] == [link._mark(current_object(db_session, OTHER))]  # noqa: SLF001


def test_knowledge_the_night_only_asked_before_the_new_edited_version_is_asked_again(world):
    first = approved(world, FACT, when=at(9, 13))  # 옛 판은 외톨이로 밤이 물었다
    orphans.remember(db_session, [first], "2026-11-10")
    link._finish(db_session, "2026-11-10", [link._mark(first)], done=False)  # noqa: SLF001
    with agent_judge():
        change = propose_update(db_session, key=FACT, base_version=first.version, after={"text": "합성 문짝은 경첩으로 달고 문틀에 맞춘다"},
                                reason="합성", proposer=Proposer.agent_named(AGENT), evidence=EVIDENCE, now=naive(at(11, 12)), known="")
    apply_change(db_session, change.id, actor=world, now=naive(APPROVED))  # 사람이 낮에 승인한 새 판 — 밤이 모르는 글
    db_session.commit()
    on(**{LINK_DAY_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic({"items": []})
    assert run(client)["items"] == 1 and len(client.params) == 1
