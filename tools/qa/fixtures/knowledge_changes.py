"""회사 지식 준비물의 제안 · 질문 · 문장으로 고치기 묶음. 이름과 글은 모두 지어낸 것이다.

제안을 만드는 차례가 곧 번호다. 주소 목록(`tools/qa/urls/knowledge_*.txt`)이 번호를 그대로 쓰므로, 새 제안은 맨 뒤에 넣는다.
서버가 뜰 때 이름과 번호를 로그에 적는다(`knowledge.seed`).
"""
from __future__ import annotations

import datetime
from typing import Any, Callable

from tools.qa.fixtures.knowledge_fakes import FakeClient, change_answer
from tools.qa.fixtures.knowledge_items import ASSIGN, DOOR, FACTS, FIT, HALL, OLD_RULE, REASON, SLIDE, Seeder

SOURCES = ("case:synth-a", "case:synth-b")
#: 기다리는 제안이 4주를 넘기면 저절로 닫힌다. 그 카드를 만들 날.
OVERDUE_DAYS = 40


def _agent(name: str = "cs_agent") -> Any:
    from foms.services.brain.proposals import Proposer

    return Proposer.agent_named(name)


def _update(seeder: Seeder, key: str, version: int, after: dict[str, str], days: int, proposer: Any = None) -> Any:
    from foms.services.brain.proposals import propose_update

    evidence = () if proposer else SOURCES
    return propose_update(seeder.db, key=key, base_version=version, after=after, reason=REASON,
                          proposer=proposer or _agent(), now=seeder.at(days), known="", evidence=evidence)


def _open_edits(seeder: Seeder) -> dict[str, Any]:
    """내용 고침 · 이름만 고침 · 새 항목 · 은퇴 · 지우기. 모두 결정을 기다린다."""
    from foms.services.brain.proposals import Proposer, propose_create, propose_retire

    person = Proposer.user(seeder.admin.id)
    made = {
        "edit": _update(seeder, FIT, 1, {"text": "문짝 틈은 위아래를 같게 두고 가운데를 다시 본다."}, 3),
        "name_only": _update(seeder, "cs/situation", 1, {"name": "처진 문짝 사진을 받음"}, 3),
        "by_person": _update(seeder, SLIDE, 1, {"text": "옆으로 밀어 여는 문짝이다. 앞 공간이 좁을 때 쓴다."}, 2, person),
        "cs_edit": _update(seeder, "cs/tone", 1, {"text": "짧고 또렷하게, 높임말로 답한다."}, 2),
        "drawing_edit": _update(seeder, "drawing/rule", 1, {"text": "문짝 도면에는 경첩 자리와 여는 쪽을 표시한다."}, 2),
        "new_item": propose_create(
            seeder.db, key="common/new-rule", brand="COMMON", layer="common", item_type="build_rule",
            values={"name": "새로 배운 문짝 규칙", "text": "문짝이 넓으면 경첩을 하나 더 단다.", "status": "active",
                    "confidence": "confirmed", "visibility": "all"},
            reason=REASON, proposer=_agent(), now=seeder.at(2), known="", evidence=SOURCES),
        "retire": propose_retire(seeder.db, key="common/fresh", base_version=1, reason=REASON, proposer=person,
                                 now=seeder.at(1)),
    }
    seeder.db.commit()
    return made


def _question_card(seeder: Seeder, key: str, about: str, version: int, item_type: str = "conflict") -> Any:
    """대표가 답할 엇갈림 카드. 근거에 다루는 지식을 적는다."""
    from foms.services.brain.proposals import Proposer, propose_create

    return propose_create(
        seeder.db, key=key, brand="COMMON", layer="common", item_type=item_type, reason=REASON,
        proposer=Proposer.user(seeder.admin.id), now=seeder.at(1), known="",
        values={"name": "문짝 안내가 서로 다름", "text": "승인된 지식과 다름\n상담에서는 다르게 안내했다.", "status": "active",
                "confidence": "confirmed", "visibility": "all", "payload": {"target": about, "target_version": version}},
        evidence=["plan:synth#c1", f"about:{about}"])


def _link_cards(seeder: Seeder) -> dict[str, Any]:
    """가져온 연결 제안. 같은 곳을 가리키는 석 장은 한 묶음으로 보인다."""
    from foms.services.brain.proposals import IMPORT_PROPOSER, propose_link

    made = {}
    for number, key in enumerate(FACTS[:3], start=1):
        made[f"group_{number}"] = propose_link(seeder.db, op="link_add", kind="applies_to", from_key=key, to_key=HALL,
                                               reason=REASON, proposer=IMPORT_PROPOSER, now=seeder.at(1))
    made["pick"] = propose_link(seeder.db, op="link_add", kind="applies_to", from_key="common/policy", to_key=DOOR,
                                reason=REASON, proposer=IMPORT_PROPOSER, now=seeder.at(1))
    seeder.db.commit()
    return made


def _wide_cards(seeder: Seeder) -> dict[str, Any]:
    """합치기 카드와 손잡이 묶음 카드."""
    from foms.services.brain.bundle_plan import propose_group
    from foms.services.brain.merge_plan import propose_merge

    merge = propose_merge(seeder.db, keep="common/spec-door", retire=["common/spec-door-old"],
                          text="문짝 높이는 천장 높이에 맞추고, 천장이 기울면 조금 낮게 한다.", reason=REASON, now=seeder.at(1))
    bundle = propose_group(seeder.db, calc_id=4, label="시험 손잡이 묶음", reason=REASON, now=seeder.at(1))
    seeder.db.commit()
    return {"merge": merge, "bundle": bundle}


def _closed(seeder: Seeder) -> dict[str, Any]:
    """거절한 것 · 기한이 지난 것 · 다시 볼 연결."""
    from foms.services.brain.decide import expire_ai_proposals, reject_decision
    from foms.services.brain.link_recheck import run_recheck
    from foms.services.brain.proposals import IMPORT_PROPOSER, propose_link

    rejected = _update(seeder, "common/term", 1, {"text": "문짝을 붙잡는 부품이다."}, 1)
    seeder.db.flush()
    reject_decision(seeder.db, rejected.id, actor=seeder.admin, code="other", note="뜻이 다름", now=seeder.at(0, -90))
    overdue = _update(seeder, "cs/template", 1, {"text": "사진을 보내 주세요."}, OVERDUE_DAYS)
    seeder.db.flush()
    expire_ai_proposals(seeder.db, now=seeder.at(0, -80))
    linked = propose_link(seeder.db, op="link_add", kind="applies_to", from_key=FACTS[3], to_key=HALL, reason=REASON,
                          proposer=IMPORT_PROPOSER, now=seeder.at(5))
    seeder.apply(linked, 5)
    seeder.db.commit()
    day = (seeder.at(5) + datetime.timedelta(hours=9)).date()
    run_recheck(seeder.db, now=seeder.at(0, -60), measure=[seeder.admin.id], apply=True, day=day)
    return {"rejected": rejected, "overdue": overdue, "linked": linked}


def _learned(seeder: Seeder) -> dict[str, Any]:
    """AI 가 상담에서 배워 바로 넣은 것 셋: 새 지식 · 고침 · 연결."""
    from foms.services.brain.apply import AutoLearn, apply_change
    from foms.services.brain.proposals import propose_create, propose_link

    auto = AutoLearn(seeder.admin.id)
    common = {"reason": REASON, "proposer": _agent("cs_handoff_learning"), "evidence": ["case:1", "staff:mgr-1"],
              "now": seeder.at(1)}
    made = propose_create(seeder.db, key="lahom/learned", brand="LAHOM", layer="cs", item_type="situation", known="",
                          values={"name": "문짝 소리 문의", "text": "문짝에서 소리가 난다는 말을 들으면 경첩 사진을 먼저 받는다.",
                                  "status": "active", "visibility": "all", "evidence_kind": "case"}, **common)
    apply_change(seeder.db, made.id, actor=None, now=seeder.at(1), auto=auto)
    from foms.services.brain.proposals import propose_update

    fixed = propose_update(seeder.db, key="common/spec-door", base_version=1, known="",
                           after={"text": "문짝 높이는 천장 높이에 맞추어 정한다."}, **common)
    apply_change(seeder.db, fixed.id, actor=None, now=seeder.at(1, 1), auto=auto)
    tied = propose_link(seeder.db, op="link_add", kind="applies_to", from_key="lahom/learned", to_key=DOOR, **common)
    apply_change(seeder.db, tied.id, actor=None, now=seeder.at(1, 2), auto=auto)
    seeder.db.commit()
    return {"learned_new": made, "learned_edit": fixed, "learned_link": tied}


def proposals(seeder: Seeder) -> dict[str, int]:
    """제안을 모두 심고 이름 → 번호를 돌려준다."""
    from foms.services.brain.ai_gates import judge_source

    made: dict[str, Any] = {}
    with judge_source(lambda *_texts: False):
        made.update(_learned(seeder))
        made.update(_open_edits(seeder))
        made["conflict"] = _question_card(seeder, "conflict/door-guide", DOOR, 3)
        made["conflict_two"] = _question_card(seeder, "conflict/fit-guide", FIT, 1)
        made["question"] = _question_card(seeder, "question/slide-guide", SLIDE, 1, "question")
        made.update(_link_cards(seeder))
        made.update(_wide_cards(seeder))
        made.update(_closed(seeder))
    seeder.db.commit()
    return {name: int(change.id) for name, change in made.items()}


def questions(seeder: Seeder, users: dict[str, Any]) -> dict[str, int]:
    """물어보기 기록: 답한 것 · 틀렸다고 알린 것 · 모름 · 주문 질문. 빈 지식 목록과 쓰임 수도 넣는다."""
    from foms.persistence.brain.models import BrainQuestion, BrainUsage, BrainWrongReport
    from foms.services.brain.chat_gaps import run_weekly_gaps

    admin, staff, manager = seeder.admin.id, users["staff"].id, users["cs_manager"].id
    rows = {
        "answered": BrainQuestion(asker_id=admin, masked_question="여닫이 문짝은 앞 공간이 얼마나 필요해?", layer="common",
                                  answer="앞에 문짝 폭만큼 공간이 있어야 한다.", evidence_keys=[DOOR], confidence="high"),
        "wrong": BrainQuestion(asker_id=staff, masked_question="문짝 틈은 어떻게 맞춰?", layer="common",
                               answer="문짝 틈은 위아래를 같게 둔다.", evidence_keys=[FIT], confidence="medium",
                               feedback="wrong", feedback_note="가운데도 봐야 함"),
        "unknown": BrainQuestion(asker_id=admin, masked_question="유리 문짝도 만들어?", unknown=True, ask_team="CS",
                                 layer="common"),
        "unknown_two": BrainQuestion(asker_id=manager, masked_question="유리 문짝 값은 누가 정해?", unknown=True,
                                     ask_team="CS", layer="common"),
        "staff_answered": BrainQuestion(asker_id=staff, masked_question="댐퍼가 뭐야?", layer="common", feedback="helpful",
                                        answer="문짝이 천천히 닫히게 하는 부품이다.", evidence_keys=["common/term"],
                                        confidence="high"),
    }
    for number, row in enumerate(rows.values()):
        row.asked_at, row.model = seeder.at(1, number * 10), "fixture"
        seeder.db.add(row)
        seeder.db.flush()
    seeder.db.add(BrainWrongReport(item_key=FIT, question_id=rows["wrong"].id, reporter_id=staff,
                                   note="가운데도 봐야 함", created_at=seeder.at(1, 30)))
    for key, reader, count in ((DOOR, "cs_brain", 9), (DOOR, "chatbot", 4), (FIT, "chatbot", 2)):
        seeder.db.add(BrainUsage(item_key=key, reader=reader, count=count, last_used_at=seeder.at(1)))
    unknown = [rows["unknown"].id, rows["unknown_two"].id]
    run_weekly_gaps(seeder.db, now=seeder.now.replace(tzinfo=datetime.timezone.utc), force=True,
                    clusterer=lambda *_a, **_k: [{"label": "유리 문짝", "layer": "common", "question_ids": unknown}])
    seeder.db.commit()
    return {name: int(row.id) for name, row in rows.items()}


def _edit_line(text: str) -> dict[str, Any]:
    return {"key": ASSIGN, "after": {"name": "", "text": text, "valid_from": "", "valid_to": ""}, "why": "문장대로 고침"}


def requests(seeder: Seeder, users: dict[str, Any]) -> dict[str, int]:
    """문장으로 고치기 묶음을 상태마다 하나씩 만든다. 분석은 가짜 AI 가 한다."""
    from foms.services.brain import change_request, change_request_apply
    from foms.services.brain.change_request_job import run_change_request

    db, admin, made = seeder.db, seeder.admin, {}

    def analyzed(name: str, sentence: str, minutes: int, user: Any = admin, **rows: Any) -> int:
        row = change_request.open_request(db, user, sentence, now=seeder.at(0, minutes))
        db.commit()
        run_change_request(db, row.id, client=FakeClient(change_answer(**rows)), now=seeder.at(0, minutes + 1))
        db.refresh(row)
        row.latency_ms = 1200  # 잰 시간은 돌릴 때마다 달라 견줄 수 없다
        db.commit()
        made[name] = int(row.id)
        return made[name]

    preview: dict[str, Any] = {
        "updates": [_edit_line("도면 담당은 도면팀이 스스로 정한다.")], "retires": [{"key": OLD_RULE, "why": "옛 규칙"}],
        "settings": [{"area": "ai_staff_levels", "name": "ops.assign_draftsman", "value": 0, "why": "사람이 직접 맡음"}],
        "needs_code": ["밤에 도는 규칙은 개발자가 끈다"], "also_look": [f"{DOOR} — 같이 볼 것"]}
    sentence = "도면 담당은 도면팀에서 스스로 정해"
    done = analyzed("applied", sentence, -240, updates=[_edit_line("도면 담당은 도면팀이 정한다.")])
    change_request_apply.apply(db, admin, done, now=seeder.at(0, -230))
    db.commit()
    back = analyzed("reverted", "도면 담당 이름을 바꿔", -200, updates=[_edit_line("도면 담당은 도면팀장이 정한다.")])
    change_request_apply.apply(db, admin, back, now=seeder.at(0, -190))
    db.commit()
    change_request_apply.revert(db, admin, back, now=seeder.at(0, -180))
    db.commit()
    analyzed("ready", sentence, -120, **preview)
    analyzed("asked", "문짝 규칙을 고쳐", -110, questions=["어느 문짝입니까?"])
    dropped = analyzed("discarded", "복도장 규칙을 지워", -100, questions=["어느 규칙입니까?"])
    change_request.discard(db, admin, dropped, now=seeder.at(0, -95))
    db.commit()
    analyzed("by_manager", "상담 말투를 고쳐", -90, users["cs_manager"], questions=["어떤 말투로 바꿉니까?"])
    made.update(_unfinished(seeder, change_request.open_request))
    return made


def _unfinished(seeder: Seeder, open_request: Callable[..., Any]) -> dict[str, int]:
    """분석이 끝나지 않은 것 셋: 지금 도는 것 · 실패한 것 · 열 분 넘게 멈춘 것."""
    running = open_request(seeder.db, seeder.admin, "미닫이 문짝 규칙을 더해", now=seeder.at(0))
    failed = open_request(seeder.db, seeder.admin, "댐퍼 규칙을 더해", now=seeder.at(0, -80))
    failed.status, failed.error_code = "failed", "unavailable"
    stuck = open_request(seeder.db, seeder.admin, "손잡이 규칙을 더해", now=seeder.at(0, -70))
    seeder.db.commit()
    return {"running": int(running.id), "failed": int(failed.id), "stuck": int(stuck.id)}
