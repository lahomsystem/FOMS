"""카드 다듬기 4단계 — 거절 까닭을 밤 배우기 재료로(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 4단계 1 ~ 3).

- 밤 이어 붙이기 요청의 사용자 글 맨 끝(캐시 앞부분 밖)에 "[사장님이 거절한 잇기와 까닭]" + 그 밤 이을 지식에 닿는 줄.
  ``system`` (굳힌 앞부분)은 그대로다.
- 놓을 자리 판정자의 '사장님이 이미 정한 것'에 그 후보 지식 고침 거절 까닭(자리 상한 안).
- 밤 로그 한 줄에 ``refused_lines=n``.
합성 지식 · 가짜 학습 모델만(네트워크 0 — 모델 API 는 부르지 않는다).
"""

from __future__ import annotations

import json
import logging

from db import db_session
from foms.services.brain.decide import reject_decision
from foms.services.brain.proposals import Proposer, propose_link, propose_update
from foms.services.brain.reject_notes import note_lines, notes_about
from foms.services.cs_agent import handoff_learning_link as link
from foms.services.cs_agent import handoff_learning_link_prompt as lp
from foms.services.cs_agent.handoff_learn_settings import LINK_FIELD
from foms.services.cs_agent.handoff_learning_cache import NightLists
from foms.services.cs_agent.handoff_learning_place import MAX_DECIDED, decided_lines
from foms.services.cs_agent.settings import read_settings
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture(승인 지식 · 두뇌 env · 진짜 SDK 막기)
from tests.domains.test_cs_handoff_learning import on
from tests.domains.test_cs_learn_link import DOOR, FACT, answer, learned_item, night, user_text, world  # noqa: F401
from tests.support.brain_card_polish_support import LATER, SLIDE, polish_world
from tests.support.brain_support import NOW, REASON
from tests.support.cs_agent_fakes import FakeAnthropic, keys, naive  # noqa: F401 — keys 는 fixture

LINE = "- [lahom/a] → [common/b] (applies_to) 까닭: 합성 여닫이에만 걸려요"
NOTE = "합성 여닫이문에는 안 걸려요"


def test_link_prompt_tail_has_refused_lines(app):
    cfg = read_settings(db_session, log=False)
    plain = lp.build_params(["[lahom/a] 사실 합성: 글"], [], model="m", effort="low", cfg=cfg)
    got = lp.build_params(["[lahom/a] 사실 합성: 글"], [], model="m", effort="low", cfg=cfg, refused=[LINE])
    lines = user_text(got).split("\n")
    assert lines[-2:] == [lp.REFUSED_HEAD, LINE] and lines[:-2] == user_text(plain).split("\n")  # 꼬리에만 더한다
    assert lp.REFUSED_HEAD not in user_text(plain)  # 없으면 머리도 없다(예전 글 그대로)


def test_refused_lines_not_in_cached_prefix(app):
    cfg = read_settings(db_session, log=False)
    frozen = NightLists(knowledge=("[lahom/k] 사실 합성 지식: 글",), ontology=())
    plain = lp.build_params(["[lahom/a] 사실 합성: 글"], [], model="m", effort="low", cfg=cfg, frozen=frozen)
    got = lp.build_params(["[lahom/a] 사실 합성: 글"], [], model="m", effort="low", cfg=cfg, frozen=frozen, refused=[LINE])
    assert json.dumps(got["system"], ensure_ascii=False) == json.dumps(plain["system"], ensure_ascii=False)  # 앞부분 그대로
    assert LINE not in json.dumps(got["system"], ensure_ascii=False) and user_text(got).endswith(LINE)
    assert "cache_control" not in json.dumps(got, ensure_ascii=False)


def test_place_judge_gets_item_reject_notes(app):
    world = polish_world(db_session)
    admin = world["admin"]
    change = propose_update(db_session, key=SLIDE, base_version=1, after={"text": "합성 슬라이딩장은 문이 둘이에요"},
                            reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="")
    db_session.commit()
    reject_decision(db_session, change.id, actor=admin, code="not_policy", note="합성 문 수는 집마다 달라요", now=LATER)
    db_session.commit()
    lines = decided_lines(db_session, [SLIDE], LATER)
    assert lines == [f"- [{SLIDE}] 고침 거절 까닭: 합성 문 수는 집마다 달라요"] and len(lines) <= MAX_DECIDED
    assert decided_lines(db_session, ["lahom/none"], LATER) == []  # 대조군 — 다른 후보에는 없다
    assert note_lines(notes_about(db_session, [SLIDE], links=True)) == []  # 연결만 고르면 고침 까닭은 빠진다


def test_night_log_counts_refused_lines(world, caplog):  # noqa: F811
    learned_item(world, FACT, "합성 여닫이문은 문짝을 경첩으로 단다")
    asked = propose_link(db_session, op="link_add", kind="applies_to", from_key=FACT, to_key=DOOR, reason=REASON,
                         proposer=Proposer.user(world.id), now=naive(LATER))
    db_session.commit()
    reject_decision(db_session, asked.id, actor=world, code="other", note=NOTE, now=naive(LATER))
    db_session.commit()
    on(**{LINK_FIELD: True})
    caplog.set_level(logging.INFO, logger=link.logger.name)
    client = FakeAnthropic(answer())
    out = night(client)
    assert out["link"]["refused_lines"] == 1
    text = user_text(client.params[0])
    assert text.endswith(f"{lp.REFUSED_HEAD}\n- [{FACT}] → [{DOOR}] (applies_to) 까닭: {NOTE}")
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("[CS 붙이기]"))
    assert " refused_lines=1 " in line + " " and NOTE not in line  # 로그에는 수만(뒤에 밤 뒷길 수가 붙는다)
