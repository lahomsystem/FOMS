"""밤 쓸기(설계 글 ``docs/specs/2026-12-11-born-links_SPEC.md`` 4절) — 못 넣은 딸린 연결을 다시 넣고, 안 이어진 지식은 카드로 올린다.

- 미리 돌려 보기는 쓰기 0 · 다시 돌려도 같은 결과(겹치지 않음).
- 상대가 그 뒤에 생겨 못 들어간 딸린 연결(묶음 카드로 상대를 반영해 기다리던 줄 훑기가 못 넣은 것)을 다시 넣는다.
- 사람이 지운 연결 · 거절한 연결 · 닫은 연결 · 'AI 가 배운 것'에서 되돌린 연결은 다시 넣지 않는다(설계서 8절 1).
- 쓸기가 같은 카드를 밤마다 또 만들지 않는다 · 그 카드도 하루 상한 안에 센다(8절 2).
- 안 이어진 지식 카드는 하루 상한 안에서만 · 사장님이 보는 열린 카드로만 올라간다.
합성 지식만(네트워크 0).
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import pathlib

import pytest
from sqlalchemy import delete, func, select, update

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain.apply import AutoLearn, apply_change
from foms.services.brain.bundle_plan import propose_group
from foms.services.brain.constants import OP_LINK_REMOVE
from foms.services.brain.proposals import IMPORT_PROPOSER, Proposer, propose_create, propose_link, propose_update
from foms.services.brain.store import current_link, current_object
from tests.domains.test_brain_bundle_card import _calc_option
from tests.support.brain_support import NOW, REASON, TWO_SOURCES, agent_judge, create, person, values

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "brain_link_sweep.py"
GROUP, CHILD = "option/group-4", "option/4-9"
LATE = "lahom/sweep-late-product"
RULE = "lahom/sweep-rule"
SPEC, PRODUCT = "lahom/sweep-spec", "lahom/sweep-product"


def load_script():
    spec = importlib.util.spec_from_file_location("brain_link_sweep_ut", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _propose(admin, key, *, item_type, links=(), name=None, text=None, proposer=None, **vals):
    return propose_create(db_session, key=key, brand="COMMON", layer="common", item_type=item_type,
                          values=values(name or key.split("/")[-1], text=text, **vals), reason=REASON,
                          proposer=proposer or Proposer.user(admin.id), links=links, now=NOW, known="")


def _count(model):
    return db_session.execute(select(func.count()).select_from(model)).scalar()


def _applies(start, end):
    return db_session.execute(select(func.count()).select_from(BrainLink).where(
        BrainLink.kind == "applies_to", BrainLink.from_key == start, BrainLink.to_key == end,
        BrainLink.superseded_at.is_(None))).scalar()


def _broader():
    return db_session.execute(select(func.count()).select_from(BrainLink).where(
        BrainLink.kind == "broader", BrainLink.from_key == CHILD, BrainLink.to_key == GROUP,
        BrainLink.superseded_at.is_(None))).scalar()


@pytest.fixture
def missed(app):
    """쓸기가 넣을 거리 — 옵션이 묶음(아직 열린 만들기 제안)을 가리키는 줄과 함께 반영됐고, 그 뒤 묶음 카드가 반영됐는데
    묶음 카드는 기다리던 줄을 훑지 않고(설계서 8절 6) 계산기에 없는 이 옵션은 묶음 카드가 직접 잇지도 않아 연결이 비어 있다."""
    admin = person(db_session, "sweep_admin")
    _calc_option(admin, 1)
    card = propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    option = _propose(admin, CHILD, item_type="option", links=[("out", "broader", GROUP)],
                      payload={"category": "합성 묶음", "option_kind": "part"})
    assert f"link_to:broader:{GROUP}" in option.evidence
    apply_change(db_session, option.id, actor=admin, now=NOW)  # 묶음이 아직 없어 기다린다
    apply_change(db_session, card.id, actor=admin, now=NOW)  # 묶음 카드 반영 — 기다리던 줄 훑기를 하지 않는다
    db_session.commit()
    assert current_object(db_session, GROUP) is not None and _broader() == 0
    return admin


@pytest.fixture
def missed_touched(missed):
    """위와 같되 묶음이 그 뒤 고쳐져 더는 되돌릴 수 없는 상태 — 쓸기가 건너뛸 까닭이 없다."""
    group = current_object(db_session, GROUP)
    edit = propose_update(db_session, key=GROUP, base_version=group.version, after={"text": "합성 묶음 고침"}, reason=REASON,
                          proposer=Proposer.user(missed.id), now=NOW)
    apply_change(db_session, edit.id, actor=missed, now=NOW)
    db_session.commit()
    return missed


def test_dry_run_counts_but_writes_nothing_then_apply_puts_the_link_once(missed_touched):
    script = load_script()
    before = (_count(BrainLink), _count(BrainChange))
    dry = script.rerun_born(db_session, now=NOW, apply=False)
    db_session.rollback()
    assert dry["redone"] == 1 and dry["linked"] == 1
    assert (_count(BrainLink), _count(BrainChange)) == before and _broader() == 0
    done = script.rerun_born(db_session, now=NOW, apply=True)
    assert done["linked"] == 1 and _broader() == 1
    again = script.rerun_born(db_session, now=NOW, apply=True)  # 다시 돌려도 같은 결과
    assert again["redone"] == 0 and again["linked"] == 0 and _broader() == 1


def test_unlinked_items_become_open_cards_within_the_daily_cap_and_not_twice(app):
    script = load_script()
    admin = person(db_session, "sweep_orphan_admin")
    create(db_session, admin, PRODUCT, name="합성 쓸기 제품")
    create(db_session, admin, SPEC, item_type="spec", name="합성 쓸기 규격", text="합성 쓸기 제품 쪽 규격")
    db_session.commit()
    plan = script.orphan_plan(db_session)
    assert plan["orphans"] == 2 and [(ln["from"], ln["kind"], ln["to"], ln["sure"]) for ln in plan["links"]] == [
        (SPEC, "applies_to", PRODUCT, "mid")]
    capped = script.sweep(db_session, now=NOW, apply=True, max_per_day=0)
    assert capped["cards"]["ask_total"] == 0 and _count(BrainLink) == 0
    dry = script.sweep(db_session, now=NOW, apply=False, max_per_day=10)
    db_session.rollback()
    assert dry["cards"]["ask_total"] == 1 and _open_cards() == 0  # 미리 돌려 보기는 쓰기 0
    first = script.sweep(db_session, now=NOW, apply=True, max_per_day=10)
    assert first["cards"]["ask_total"] == 1 and _open_cards() == 1 and _count(BrainLink) == 0  # 바로 넣지 않는다
    second = script.sweep(db_session, now=NOW, apply=True, max_per_day=10)
    assert second["cards"]["ask_total"] == 0 and _open_cards() == 1  # 열린 같은 카드는 다시 안 올린다


def _open_cards():
    return db_session.execute(select(func.count()).select_from(BrainChange).where(
        BrainChange.op == "link_add", BrainChange.status == "open")).scalar()


def test_script_refuses_production_apply_without_owner_approval(missed, capsys, monkeypatch):
    script = load_script()
    monkeypatch.setattr(script, "resolve_environment", lambda: "production")
    code = script.run(["--apply"])
    printed = json.loads(capsys.readouterr().out)
    assert code == 1 and printed["error"] == "OWNER_APPROVAL_REQUIRED" and _broader() == 0
    monkeypatch.setattr(script, "resolve_environment", lambda: "local")
    assert script.run([]) == 0  # 미리 돌려 보기는 늘 된다
    assert json.loads(capsys.readouterr().out)["applied"] is False and _broader() == 0


def test_script_writes_nothing_when_another_sweep_holds_the_lock(missed, capsys, monkeypatch):
    script = load_script()
    monkeypatch.setattr(script, "resolve_environment", lambda: "local")

    @contextlib.contextmanager
    def busy(apply):
        yield False

    monkeypatch.setattr(script, "single_run", busy)
    assert script.run(["--apply"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["applied"] is False and "skipped" in printed and _broader() == 0


# ── 되살리지 않는다(설계서 8절 1) ─────────────────────────────────────────
def _linked_rule(admin, tag):
    """상대가 이미 있는 제작 조건 — 승인 때 딸린 연결이 바로 들어간 상태."""
    target = _propose(admin, f"lahom/rs-target-{tag}", item_type="product_line", proposer=IMPORT_PROPOSER)
    apply_change(db_session, target.id, actor=admin, now=NOW)
    rule = _propose(admin, f"lahom/rs-rule-{tag}", item_type="build_rule", links=[("out", "applies_to", target.item_key)])
    apply_change(db_session, rule.id, actor=admin, now=NOW)
    db_session.commit()
    assert current_link(db_session, "applies_to", rule.item_key, target.item_key) is not None
    return rule.item_key, target.item_key


def test_owner_removed_link_is_not_put_back_by_the_sweep(app):
    admin = person(db_session, "rs_admin")
    start, end = _linked_rule(admin, "a")
    gone = propose_link(db_session, op=OP_LINK_REMOVE, kind="applies_to", from_key=start, to_key=end, reason=REASON,
                        proposer=Proposer.user(admin.id), now=NOW, base_version=1)
    apply_change(db_session, gone.id, actor=admin, now=NOW)
    db_session.commit()
    assert current_link(db_session, "applies_to", start, end) is None
    out = load_script().rerun_born(db_session, now=NOW, apply=True)
    assert out["redone"] == 0 and current_link(db_session, "applies_to", start, end) is None


def test_closed_link_is_not_put_back_by_the_sweep(app):
    admin = person(db_session, "rs_closed_admin")
    start, end = _linked_rule(admin, "b")
    db_session.execute(update(BrainLink).where(BrainLink.kind == "applies_to", BrainLink.from_key == start,
                                               BrainLink.to_key == end).values(superseded_at=NOW))
    db_session.commit()
    out = load_script().rerun_born(db_session, now=NOW, apply=True)
    assert out["redone"] == 0 and current_link(db_session, "applies_to", start, end) is None


def test_rejected_and_undone_links_are_not_put_back(app):
    admin = person(db_session, "rs_rejected_admin")
    for tag, how in (("c", "rejected"), ("d", "undone")):
        start, end = _linked_rule(admin, tag)
        db_session.execute(update(BrainLink).where(BrainLink.from_key == start, BrainLink.to_key == end).values(
            superseded_at=NOW))
        made = db_session.execute(select(BrainChange).where(
            BrainChange.action == "born_link", BrainChange.link_from == start)).scalar_one()
        if how == "rejected":
            made.status = "rejected"
        else:
            made.decided_action = "auto_learn_undone"
    db_session.commit()
    out = load_script().rerun_born(db_session, now=NOW, apply=True)
    assert out["redone"] == 0 and _count(BrainLink) == sum(
        1 for _ in db_session.execute(select(BrainLink).where(BrainLink.superseded_at.is_not(None))).scalars())


# ── 같은 카드를 밤마다 또 만들지 않는다 · 하루 상한(설계서 8절 2) ───────────────
def _auto_narrow(admin):
    """사람 없이 반영된 규격 — 상대(비공개 제품)가 '모두 공개'가 아니라 사람 없는 길이 못 넣고 카드로 남긴다."""
    create(db_session, admin, "lahom/dup-wide", item_type="product_line", visibility="admin")
    db_session.commit()
    with agent_judge():
        made = propose_create(db_session, key="lahom/dup-narrow", brand="COMMON", layer="common", item_type="spec",
                              values=values("dup-narrow"), reason=REASON, proposer=Proposer.agent_named("cs_handoff_learning"),
                              evidence=TWO_SOURCES, links=[("out", "applies_to", "lahom/dup-wide")], now=NOW, known="")
    apply_change(db_session, made.id, actor=None, now=NOW, auto=AutoLearn(admin.id))
    db_session.commit()
    return made


def _born_cards():
    return db_session.execute(select(func.count()).select_from(BrainChange).where(
        BrainChange.link_from == "lahom/dup-narrow", BrainChange.link_kind == "applies_to",
        BrainChange.action == "born_link", BrainChange.status == "open")).scalar()


def test_sweep_does_not_make_duplicate_cards_each_night(app):
    admin = person(db_session, "dup_admin")
    _auto_narrow(admin)
    assert _born_cards() == 1  # 반영 때 남은 카드 한 장
    script = load_script()
    for _night in range(4):
        script.rerun_born(db_session, now=NOW, apply=True)
        assert _born_cards() <= 1


def test_sweep_cards_count_against_the_daily_cap(app):
    admin = person(db_session, "cap_admin")
    _auto_narrow(admin)
    db_session.execute(delete(BrainChange).where(BrainChange.action == "born_link"))  # 카드 흔적을 지워 쓸기가 새로 만들게 한다
    db_session.commit()
    script = load_script()
    assert script.born_cards_today(db_session, NOW) == 0
    capped = script.rerun_born(db_session, now=NOW, apply=True, max_cards=0)
    assert capped["capped"] == 1 and capped["cards"] == 0 and _born_cards() == 0
    first = script.rerun_born(db_session, now=NOW, apply=True, max_cards=1)
    assert first["cards"] == 1 and _born_cards() == 1 and script.born_cards_today(db_session, NOW) == 1
    again = script.rerun_born(db_session, now=NOW, apply=True, max_cards=1)  # 열린 같은 카드가 있다 — 또 만들지 않는다
    assert again["cards"] == 0 and _born_cards() == 1


# ── 묶음 카드가 일부러 미룬 줄은 건너뛴다(검토 결함 2) ─────────────────────────
def test_sweep_leaves_the_link_a_bundle_card_deferred_so_the_bundle_can_still_be_undone(missed):
    from foms.services.brain import apply as host
    from foms.services.brain.bundle_apply import undo_bundle
    card = db_session.execute(select(BrainChange).where(
        BrainChange.item_key == GROUP, BrainChange.op == "create", BrainChange.action == "propose_group")).scalar_one()
    out = load_script().rerun_born(db_session, now=NOW, apply=True)
    assert out["bundle_kept"] == 1 and out["redone"] == 0 and out["linked"] == 0 and _broader() == 0
    undone = undo_bundle(db_session, card.id, actor=missed, now=NOW, host=host)  # 되돌리기가 막히지 않는다
    assert undone["change_id"] == card.id


def test_sweep_puts_the_deferred_link_once_the_bundle_can_no_longer_be_undone(missed_touched):
    """묶음이 이미 되돌릴 수 없는 상태(그 뒤 바뀜)면 건너뛸 까닭이 없다 — 대조군."""
    out = load_script().rerun_born(db_session, now=NOW, apply=True)
    assert out["bundle_kept"] == 0 and out["linked"] == 1 and _broader() == 1


# ── 오래된 줄도 잡는다 · 그날 카드는 상태와 상관없이 센다(검토 결함 3 · 4) ───────────
def test_sweep_reads_past_the_scan_limit_to_find_old_fixable_lines(app, monkeypatch):
    admin = person(db_session, "old_admin")
    old_start, old_end = _linked_rule(admin, "old")
    db_session.execute(delete(BrainLink).where(BrainLink.from_key == old_start))  # 옛 줄 — 연결만 비었다
    db_session.commit()
    for i in range(2):
        _linked_rule(admin, f"new{i}")  # 그 뒤의 이미 이어진 줄들 — 고칠 거리 아님
    script = load_script()
    monkeypatch.setattr(script, "SCAN_LIMIT", 1)  # 한 번에 1건씩 끊어 읽는다 — 앞 1건만 보고 끝내면 옛 줄을 놓친다
    out = script.rerun_born(db_session, now=NOW, apply=True)
    assert out["scanned"] >= 3 and out["linked"] == 1
    assert current_link(db_session, "applies_to", old_start, old_end) is not None


def test_born_cards_today_counts_closed_cards_but_not_direct_links(app):
    admin = person(db_session, "cardcount_admin")
    _auto_narrow(admin)
    script = load_script()
    assert script.born_cards_today(db_session, NOW) == 1
    db_session.execute(update(BrainChange).where(BrainChange.action == "born_link").values(status="rejected"))
    db_session.commit()
    assert script.born_cards_today(db_session, NOW) == 1  # 거절돼도 그날 만든 카드다
    start, end = _linked_rule(admin, "cc")  # 바로 들어간 연결은 카드가 아니다
    assert script.born_cards_today(db_session, NOW) == 1 and current_link(db_session, "applies_to", start, end)
