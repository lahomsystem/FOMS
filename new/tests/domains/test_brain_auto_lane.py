"""제안함 저절로 넣기 넓히기(설계 글 ``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` 일 5 · D360 ~ D364).

- 밤 스크립트: 미리 보기는 쓰기 0 · ``--apply`` 는 저절로 카드만 넣고 상한을 지킨다 · 운영은 승인 표시 없이 안 쓴다.
- 위험한 종류(금액 · 수량 · 필요 · 제외 · 사장님 결정 · 답 틀)는 가르기가 한 장씩으로 보내 한 번도 안 넣는다.
- 넣은 줄: 사람 승인자 · 결정한 사람 없음 · '왜 넣었나' 한 줄이 제안 줄 · 감사 줄 · AI 가 배운 것 목록에 남는다.
- 한 주 다시 확인: 지난 7일 5장을 올린다 · 같은 종류에서 '아니요'가 2장 넘으면 끈다(설정 표에 남음) · 끈 종류는 묶음.
합성 계정 · 합성 지식만(네트워크 0).
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.apply import AutoLearn, apply_change
from foms.services.brain.auto_lane import plan, run_auto, why_line
from foms.services.brain.auto_recheck import WEEK_PICKS, picks, run_weekly, wrong_counts
from foms.services.brain.auto_switch import KEY, off_kinds, turn_on
from foms.services.brain.inbox import inbox
from foms.services.brain.errors import BrainPermissionError
from foms.services.brain.learned import learned_list
from foms.services.brain.link_pick import pick
from foms.services.brain.link_recheck import report
from foms.services.brain.proposals import IMPORT_PROPOSER, Proposer, propose_link, propose_update
from foms.services.brain.scope import viewer_of
from foms.services.brain.unsure import mark_unsure
from foms.services.brain.sure import AUTO, GROUP, SINGLE, lane_of
from models import SecurityLog, SystemSetting
from tests.support.brain_screen_support import people
from tests.support.brain_support import NOW, REASON, create

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "brain_auto_lane.py"
LATER = NOW.replace(minute=5)
DAY2 = NOW.replace(day=NOW.day + 1)
DOC = {"approved_by": "합성", "approved_at": "2026-10-20"}
PRODUCT = "lahom/al-product"


def _fact(session, admin, key, text="합성 라홈 붙박이장에 맞는 말입니다."):
    return create(session, admin, key, item_type="fact", brand="LAHOM", name=f"합성 {key[-4:]}", text=text,
                  payload={"doc_id": key.rsplit("/", 1)[-1].replace("-", "_"), **DOC})


def _open(kind, start, end=PRODUCT):
    return propose_link(db_session, op="link_add", kind=kind, from_key=start, to_key=end, reason=REASON,
                        proposer=IMPORT_PROPOSER, now=NOW)


@pytest.fixture
def world(app):
    """라홈 제품 하나 + 글에 그 이름이 나오는 라홈 사실 8개 — 사실마다 '적용' 연결 더하기 제안이 열려 있다(저절로 가를 카드 8장)."""
    admin = people(db_session)["admin"]
    create(db_session, admin, PRODUCT, name="합성 라홈 붙박이장", brand="LAHOM")
    facts = []
    for n in range(8):
        key = f"lahom/al-fact-{n:02d}"
        _fact(db_session, admin, key)
        facts.append(key)
    made = [_open("applies_to", key).id for key in facts]
    db_session.commit()
    return {"admin": admin, "facts": facts, "made": made}


def _status(change_id):
    db_session.expire_all()
    return db_session.get(BrainChange, change_id)


def _load():
    spec = importlib.util.spec_from_file_location("brain_auto_lane_ut", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ── 밤 스크립트 ───────────────────────────────────────────────────────────
def test_preview_writes_nothing(world):
    logs = db_session.scalar(select(func.count(SecurityLog.id)))
    out = run_auto(db_session, now=LATER, apply=False)
    assert (out["applied"], out["auto_cards"], out["put"]) == (False, 8, 8)  # 넣어 보면 8장이 다 들어가지만
    db_session.commit()
    assert {_status(i).status for i in world["made"]} == {"open"}  # 되돌렸다
    assert db_session.scalar(select(func.count(SecurityLog.id))) == logs  # 감사 줄도 안 남는다


def test_apply_puts_in_only_auto_with_why_line(world):
    out = run_auto(db_session, now=LATER, apply=True)
    assert (out["put"], out["skipped"], out["left"], out["by_kind"]) == (8, 0, 0, {"applies_to": 8})
    for change_id in world["made"]:
        row = _status(change_id)
        assert (row.status, row.decided_action, row.decided_by) == ("applied", "auto_learn", None)
        assert row.gates["auto_why"] == "같은 브랜드 안에서 지식 글에 이름이 나와 바로 넣었습니다."
    audit = db_session.scalars(select(SecurityLog.detail).where(SecurityLog.action == "BRAIN_APPLY",
                                                                SecurityLog.target_id == world["made"][0])).one()
    assert audit["why"].endswith("바로 넣었습니다.") and audit["action"] == "auto_learn"
    shown = learned_list(db_session, viewer_of(world["admin"]))
    assert {r["why"] for r in shown["items"]} == {"같은 브랜드 안에서 지식 글에 이름이 나와 바로 넣었습니다."}
    assert run_auto(db_session, now=LATER, apply=True)["put"] == 0  # 다시 돌려도 더 넣을 것이 없다


def test_limit_is_kept(world):
    out = run_auto(db_session, now=LATER, limit=3, apply=True)
    assert (out["put"], out["left"]) == (3, 5)
    assert sum(1 for i in world["made"] if _status(i).status == "applied") == 3


def test_dangerous_kinds_are_never_put_in(world):
    """금액 · 수량 · 필요 · 제외 · 가격 규칙 · 사장님 결정 · 답 틀 — 가르기가 한 장씩으로 보내 한 장도 안 넣는다."""
    admin = world["admin"]
    risky = []
    create(db_session, admin, "lahom/al-option", item_type="option", brand="LAHOM", name="합성 옵션")
    create(db_session, admin, "common/al-spec", item_type="spec", name="합성 깊이", payload={"value": 1, "unit": "mm"})
    risky.append(_open("requires", PRODUCT, "lahom/al-option").id)
    risky.append(_open("excludes", PRODUCT, "common/al-spec").id)
    create(db_session, admin, "cs/al-lesson", item_type="lesson", layer="cs", name="합성 배운 점")
    special = (
        ("price_rule", "lahom/al-price", {"checked_at": "2026-10-20", "visibility": "price",
                                         "payload": {"doc_id": "al_price", **DOC}}),
        ("owner_decision", "lahom/al-owner", {"checked_at": "2026-10-20",
                                              "payload": {"doc_id": "al_owner", "decision_no": "D1", **DOC}}),
        ("template", "lahom/al-tpl", {"layer": "cs", "checked_at": "2026-10-20",
                                      "payload": {"doc_id": "al_tpl", "intents": ["size"], **DOC}}),
    )
    for item_type, key, extra in special:
        create(db_session, admin, key, item_type=item_type, brand="LAHOM", name=f"합성 {item_type}", **extra)
        if item_type == "owner_decision":
            risky.append(_open("decided_by", world["facts"][0], key).id)
        elif item_type == "price_rule":
            risky.append(_open("refines", world["facts"][0], key).id)
        else:  # 답 틀 — 배운 점이 다듬은 것
            risky.append(_open("refines", "cs/al-lesson", key).id)
    edit = propose_update(db_session, key="lahom/al-tpl", base_version=1, after={"text": "합성 라홈 붙박이장 답 틀 새 글입니다."}, reason=REASON,
                          proposer=Proposer.user(admin.id), now=NOW)
    risky.append(edit.id)
    db_session.commit()
    run_auto(db_session, now=LATER, apply=True)
    assert [_status(i).status for i in risky] == ["open"] * len(risky) and len(risky) >= 5
    assert sum(1 for i in world["made"] if _status(i).status == "applied") == 8  # 보통 카드는 들어갔다(대조군)


def test_lane_of_sends_danger_to_single_even_with_proof():
    base = {"proof": {"from": "case", "text": "합성"}, "choices": [], "start_type": "fact", "end_type": "product_line",
            "start_brand": "LAHOM", "end_brand": "LAHOM", "rejected_before": False}

    def change(kind="applies_to"):
        return SimpleNamespace(op="link_add", action="propose_link", link_kind=kind, item_type="fact",
                               fields={"payload": {"before": None, "after": {}}}, proposed_by="import", link_from="lahom/a",
                               link_to="lahom/b")

    assert lane_of(change(), base) == AUTO
    for kind in ("amount", "quantity", "requires", "excludes", "supersedes", "value_from", "quantity_from"):
        assert lane_of(change(kind), base) == SINGLE, kind
    for kind_type in ("price_rule", "owner_decision", "template"):
        assert lane_of(change(), {**base, "start_type": kind_type}) == SINGLE
        assert lane_of(change(), {**base, "end_type": kind_type}) == SINGLE
    for side in ("start_type", "end_type"):  # 정책은 12-08 사장님 결정으로 저절로 길에 든다
        assert lane_of(change(), {**base, side: "policy"}) == AUTO
    assert lane_of(change(), {**base, "auto_off": frozenset({"applies_to"})}) == GROUP  # 끈 종류는 묶음


def test_why_line_words():
    same = {"start_brand": "LAHOM", "end_brand": "LAHOM", "proof": {"from": "case"}}
    assert why_line(same) == "같은 브랜드 안에서 상담 사례에 이름이 나와 바로 넣었습니다."
    assert why_line({**same, "end_brand": "COMMON", "proof": {"from": "item"}}) == "한쪽이 공통 지식이라 지식 글에 이름이 나와 바로 넣었습니다."


def test_script_modes_and_production_block(world, capsys, monkeypatch):
    module = _load()
    assert module.run([]) == 0 and json.loads(capsys.readouterr().out)["put"] == 8
    assert _status(world["made"][0]).status == "open"
    monkeypatch.setattr(module, "resolve_environment", lambda: "production")
    assert module.run(["--apply"]) == 1 and json.loads(capsys.readouterr().out)["error"] == "OWNER_APPROVAL_REQUIRED"
    assert _status(world["made"][0]).status == "open"
    monkeypatch.setattr(module, "resolve_environment", lambda: "local")
    assert module.run(["--apply", "--limit", "2"]) == 0 and json.loads(capsys.readouterr().out)["put"] == 2


def test_unsure_card_is_not_put_in_at_night(world):
    """[모르겠음] 누른 카드는 밤에 저절로 넣지 않는다(D363) — 나머지는 그대로 들어간다."""
    mark_unsure(db_session, world["made"][0], actor=world["admin"], now=LATER)
    db_session.commit()
    viewer = viewer_of(world["admin"])
    assert world["made"][0] not in {c.id for c, _why in plan(db_session, viewer, LATER)}
    out = run_auto(db_session, now=LATER, apply=True)
    assert out["put"] == 7 and _status(world["made"][0]).status == "open"


def test_card_whose_text_has_no_name_is_group_not_auto(world):
    """두 글이 다 있어도 글에 제품 이름이 없으면 저절로는 안 가고 묶음으로 간다 — 두 글 머리를 나란히 보고 판단(12-10 '걸러 낸 뒤 묶기')."""
    _fact(db_session, world["admin"], "lahom/al-fact-zz", text="합성 이름이 전혀 없는 말입니다.")
    odd = _open("applies_to", "lahom/al-fact-zz").id
    db_session.commit()
    cards = {c["id"]: c for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"]}
    assert cards[odd]["lane"] == GROUP
    assert cards[odd]["main"]["glance"]["from"] and cards[odd]["main"]["glance"]["to"]
    assert odd not in {c.id for c, _why in plan(db_session, viewer_of(world["admin"]), LATER)}


def test_lane_path_also_holds_price_rule_end_and_marks_audit(world):
    """자동 길은 가격 규칙 끝도 한 번 더 막고, 넣은 감사 줄에는 lane 표시가 붙는다."""
    admin = world["admin"]
    create(db_session, admin, "lahom/al-price2", item_type="price_rule", brand="LAHOM", name="합성 가격",
           checked_at="2026-10-20", visibility="price", payload={"doc_id": "al_price2", **DOC})
    held = _open("refines", world["facts"][0], "lahom/al-price2").id
    db_session.commit()
    with pytest.raises(BrainPermissionError):
        apply_change(db_session, held, actor=None, now=LATER, auto=AutoLearn(admin.id, lane=True))
    db_session.rollback()
    run_auto(db_session, now=LATER, limit=1, apply=True)
    detail = db_session.scalars(select(SecurityLog.detail).where(SecurityLog.action == "BRAIN_APPLY")
                                .order_by(SecurityLog.id.desc())).first()
    assert detail["lane"] == 1 and detail["action"] == "auto_learn"


def test_night_run_turns_kind_off_without_waiting_for_the_week(world):
    run_auto(db_session, now=LATER, limit=3, apply=True)
    run_weekly(db_session, now=DAY2, apply=True)
    for card in _week_cards()[:3]:
        _answer_no(world, card, DAY2.replace(hour=5))
    assert off_kinds(db_session) == frozenset()
    assert run_auto(db_session, now=DAY2.replace(hour=6), apply=True)["put"] == 0  # 주 작업 없이 밤 작업만으로
    assert off_kinds(db_session) == frozenset({"applies_to"})


# ── 한 주 다시 확인 ───────────────────────────────────────────────────────
def _answer_no(world, card, now):
    pick(db_session, card.id, actor=world["admin"], pick="drop", base_version=card.base_version, note="합성 틀린 연결입니다", now=now)
    db_session.commit()


def _week_cards():
    db_session.expire_all()
    return db_session.scalars(select(BrainChange).where(BrainChange.action == "link_recheck").order_by(BrainChange.id)).all()


def test_weekly_posts_five_auto_cards_only_once(world):
    run_auto(db_session, now=LATER, apply=True)
    out = run_weekly(db_session, now=DAY2, apply=False)
    assert (out["picked"], out["made"]) == (WEEK_PICKS, WEEK_PICKS) and _week_cards() == []  # 미리 보기는 쓰기 0
    out = run_weekly(db_session, now=DAY2, apply=True)
    cards = _week_cards()
    assert (out["picked"], out["made"], len(cards)) == (5, 5, 5)
    assert all("auto_lane" in c.evidence and c.reason.startswith("AI가 사람 확인 없이") for c in cards)
    assert len({c.evidence[0] for c in cards}) == 5  # 서로 다른 연결
    assert run_weekly(db_session, now=DAY2, apply=True)["made"] == 3  # 남은 3장만(같은 연결은 두 번 안 묻는다)
    assert report(db_session)["decided"] == 0  # 11-13 표본 숫자에는 안 섞인다


def test_weekly_skips_cards_older_than_seven_days(world):
    run_auto(db_session, now=LATER, apply=True)
    late = LATER.replace(day=LATER.day + 8)
    assert picks(db_session, late) == [] and run_weekly(db_session, now=late, apply=True)["made"] == 0


def test_more_than_two_wrong_turn_the_kind_off(world):
    run_auto(db_session, now=LATER, apply=True)
    run_weekly(db_session, now=DAY2, apply=True)
    cards = _week_cards()
    for card in cards[:2]:
        _answer_no(world, card, DAY2.replace(hour=5))
    assert wrong_counts(db_session) == {"applies_to": 2}
    assert run_weekly(db_session, now=DAY2.replace(day=DAY2.day + 1), apply=True)["turned_off"] == {}  # 2장은 아직
    assert off_kinds(db_session) == frozenset()
    _answer_no(world, cards[2], DAY2.replace(hour=6))
    out = run_weekly(db_session, now=DAY2.replace(day=DAY2.day + 2), apply=True)
    assert out["turned_off"] == {"applies_to": 3} and off_kinds(db_session) == frozenset({"applies_to"})
    stored = db_session.get(SystemSetting, KEY).setting_value["kinds"]["applies_to"]
    assert stored["off"] is True and stored["wrong"] == 3
    log = db_session.scalars(select(SecurityLog).where(SecurityLog.action == "BRAIN_AUTO_LANE_OFF")).one()
    assert log.detail["kind"] == "applies_to"
    assert run_weekly(db_session, now=DAY2.replace(day=DAY2.day + 3), apply=True)["turned_off"] == {}  # 이미 꺼진 것은 또 안 끈다


def test_off_kind_becomes_group_and_turn_on_counts_again(world):
    admin, viewer = world["admin"], viewer_of(world["admin"])
    run_auto(db_session, now=LATER, limit=3, apply=True)
    run_weekly(db_session, now=DAY2, apply=True)
    for card in _week_cards()[:3]:
        _answer_no(world, card, DAY2.replace(hour=5))
    run_weekly(db_session, now=DAY2.replace(day=DAY2.day + 1), apply=True)
    assert off_kinds(db_session) == frozenset({"applies_to"})
    lanes = {c["lane"] for c in inbox(db_session, viewer, now=DAY2.replace(day=DAY2.day + 2))["cards"]}
    assert AUTO not in lanes and plan(db_session, viewer, DAY2) == []  # 남은 열린 카드는 더 이상 저절로가 아니다
    assert run_auto(db_session, now=DAY2, apply=True)["put"] == 0
    turn_on(db_session, "applies_to", now=DAY2.replace(day=DAY2.day + 3))
    db_session.commit()
    assert off_kinds(db_session) == frozenset() and wrong_counts(db_session) == {}  # 켠 뒤 답만 센다
    assert run_auto(db_session, now=DAY2, apply=True)["put"] == 5 and admin is not None


def test_policy_link_is_put_in_at_night_but_policy_edit_is_not(world):
    """정책 연결 더하기는 밤에 들어가고(권한 확인 없이 — 자동 길은 켜진 ADMIN 대신), 정책 내용 고치기는 자동 길이 받지 않는다."""
    admin = world["admin"]
    create(db_session, admin, "lahom/al-policy", item_type="policy", brand="LAHOM", name="합성 라홈 정책",
           text="합성 라홈 붙박이장 정책 글입니다.", payload={"doc_id": "al_policy", **DOC})
    _fact(db_session, admin, "lahom/al-fact-pol", text="합성 라홈 정책에 따라 처리합니다.")  # 글에 정책 이름이 나온다(근거)
    link = _open("refines", "lahom/al-fact-pol", "lahom/al-policy").id
    edit = propose_update(db_session, key="lahom/al-policy", base_version=1, after={"text": "합성 고친 정책 글입니다."}, reason=REASON,
                          proposer=IMPORT_PROPOSER, now=NOW).id
    db_session.commit()
    todo = {c.id for c, _why in plan(db_session, viewer_of(world["admin"]), LATER)}
    assert link in todo and edit not in todo
    run_auto(db_session, now=LATER, apply=True)
    assert _status(link).status == "applied" and _status(link).decided_action == "auto_learn"
    assert _status(edit).status == "open"
    with pytest.raises(BrainPermissionError):
        apply_change(db_session, edit, actor=None, now=LATER, auto=AutoLearn(admin.id, lane=True))
    db_session.rollback()


def test_only_weekday_skips_other_days_without_touching_anything(world, capsys, monkeypatch):
    """밤 러너의 주 1회용 --only-weekday: 한국 요일이 다르면 쓰기 0 · 정상 종료, 맞으면 평소대로 돈다."""
    module = _load()
    monkeypatch.setattr(module, "get_today_kst", lambda: __import__("datetime").date(2026, 12, 9))  # 수요일
    assert module.run(["--weekly", "--apply", "--only-weekday", "0"]) == 0
    assert json.loads(capsys.readouterr().out)["skipped"] == "weekday"
    monkeypatch.setattr(module, "get_today_kst", lambda: __import__("datetime").date(2026, 12, 7))  # 월요일
    assert module.run(["--weekly", "--only-weekday", "0"]) == 0
    assert "skipped" not in json.loads(capsys.readouterr().out)
