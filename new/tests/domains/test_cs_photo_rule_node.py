"""사진 신호 규칙(지시문 13번)을 회사 지식 노드로 — 노드가 없으면 지시문이 바이트까지 예전과 같다 · 승인 · 반영된 노드가 있으면 그 글을
쓴다(지금 판 · 반영 · 범위 · 유효 기간 · [내부] 뺌) · 올리기 스크립트는 미리 보기에서 아무것도 쓰지 않고 제안만 만든다(반영 없음).

합성 노드 · 합성 계정만(네트워크 0). 손님 글 · 금액 없음.
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import pathlib

import pytest
from sqlalchemy import func, select

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain.constants import CS_TYPES, TYPE_LAYERS
from foms.services.cs_agent import brain_prompt as bp
from foms.services.cs_agent import photo_rule_node as prn
from foms.services.cs_agent.brain_photos import PHOTO_RULE, with_rule
from foms.services.cs_agent.knowledge_doc import ApprovedKnowledge
from foms.services.cs_agent.ontology import with_ontology
from foms.services.brain.apply import apply_change
from foms.services.brain.store import current_object
from tests.support.brain_support import NOW, create, person

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "brain_photo_rule_node.py"
TODAY = datetime.date(2026, 12, 8)
NODE_BODY = "합성 규칙: 사진 칸에 합성 신호가 있으면 합성 지식을 따른다."


def base():
    return ApprovedKnowledge("LAHOM", 1, (), None)


def old_with_rule(instructions: str) -> str:
    """바뀌기 전 :func:`with_rule` 그대로(바이트 대조용 사본)."""
    head, sep, tail = instructions.partition("\n\n상담 글 읽는 법")
    return f"{head}\n{PHOTO_RULE}{sep}{tail}" if sep else f"{instructions}\n{PHOTO_RULE}"


def node_row(*, text=NODE_BODY, brand="COMMON", status="active", visibility="all", superseded=False, valid_to=None,
             valid_from=None, key=prn.NODE_KEY):
    db_session.add(BrainObject(item_key=key, version=1, brand=brand, layer="cs", item_type="image_read_rule", name="합성",
                               text=text, status=status, visibility=visibility, payload={}, confidence="confirmed",
                               created_by="import", valid_to=valid_to, valid_from=valid_from,
                               superseded_at=datetime.datetime(2026, 11, 1) if superseded else None))
    db_session.commit()


def test_without_a_node_the_instructions_are_byte_for_byte_the_old_ones(app):
    plain = bp.instructions("LAHOM")
    assert bp.instructions("LAHOM", photos=True) == old_with_rule(plain)
    knowledge = base()
    assert with_ontology(db_session, knowledge) is knowledge and knowledge.photo_rule is None  # 노드 없음 — 같은 객체
    assert bp.instructions("LAHOM", photos=True, knowledge=with_ontology(db_session, knowledge)) == old_with_rule(plain)
    assert with_rule("앞 글") == old_with_rule("앞 글")
    assert bp.instructions("LAHOM", photos=False, knowledge=knowledge) == plain  # 사진 끔 — 규칙 없음


def test_the_node_text_is_the_old_rule_minus_its_number():
    assert prn.RULE_TEXT == PHOTO_RULE[len("13. "):] and PHOTO_RULE.startswith("13. ")
    assert with_rule("앞 글\n\n상담 글 읽는 법 뒤", prn.RULE_TEXT) == old_with_rule("앞 글\n\n상담 글 읽는 법 뒤")  # 같은 글이면 같은 바이트


def test_an_approved_node_text_becomes_the_rule(app):
    node_row()
    knowledge = with_ontology(db_session, base())
    assert knowledge.photo_rule == NODE_BODY
    text = bp.instructions("LAHOM", photos=True, knowledge=knowledge)
    assert f"\n13. {NODE_BODY}" in text and PHOTO_RULE not in text
    assert bp.instructions("LAHOM", photos=False, knowledge=knowledge) == bp.instructions("LAHOM")


@pytest.mark.parametrize("kwargs", [
    {"status": "draft"}, {"visibility": "internal"}, {"superseded": True}, {"valid_to": datetime.date(2026, 12, 1)},
    {"valid_from": datetime.date(2027, 1, 1)}, {"brand": "HAUD"}, {"text": f"[내부] {NODE_BODY}"}, {"text": "  "},
    {"key": "image_read_rule/other"},
])
def test_a_node_that_is_not_in_force_is_ignored(app, kwargs):
    node_row(**kwargs)
    assert prn.load_photo_rule(db_session, "LAHOM", today=TODAY) is None
    knowledge = base()
    assert with_ontology(db_session, knowledge) is knowledge


def test_a_node_of_another_brand_is_not_read(app):
    node_row(text="라홈 글", brand="LAHOM")
    assert prn.load_photo_rule(db_session, "LAHOM", today=TODAY) == "라홈 글"
    assert prn.load_photo_rule(db_session, "OTHER", today=TODAY) is None


def test_a_failed_read_falls_back_to_the_code_text(app, monkeypatch):
    monkeypatch.setattr(prn, "load_photo_rule", lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("synth")))
    knowledge = base()
    assert prn.with_photo_rule(db_session, knowledge) is knowledge


def test_no_new_node_kind_is_needed():
    assert prn.NODE_TYPE in CS_TYPES and TYPE_LAYERS[prn.NODE_TYPE] == frozenset({"cs"})


# ── 올리기 스크립트 ────────────────────────────────────────────────────────
def load_script():
    spec = importlib.util.spec_from_file_location("brain_photo_rule_node_ut", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def written():
    return tuple(db_session.scalar(select(func.count()).select_from(model)) for model in (BrainObject, BrainChange, BrainLink))


@pytest.fixture
def admin(app):
    admin = person(db_session, "photo_rule_admin")
    create(db_session, admin, "product_line/synth-corner", item_type="product_line", name="합성 코너 제품")
    db_session.commit()
    return admin


def run_script(script, capsys, *argv):
    code = script.run(list(argv))
    out = capsys.readouterr().out
    assert prn.RULE_TEXT not in out  # 글은 화면에 내지 않는다
    return code, json.loads(out)


def test_script_preview_writes_nothing(admin, capsys):
    script = load_script()
    before = written()
    code, out = run_script(script, capsys, "--product-key", "product_line/synth-corner")
    assert code == 0 and out["applied"] is False and out["mode"] == "preview" and written() == before
    assert out["plan"]["would_file_node"] is True
    assert out["plan"]["links"] == [{"to": "product_line/synth-corner", "state": "wait_node_approval"}]


def test_script_apply_needs_an_actor_and_owner_approval_remotely(admin, capsys, monkeypatch):
    script = load_script()
    before = written()
    assert run_script(script, capsys, "--apply")[1]["error"] == "ACTOR_REQUIRED"
    monkeypatch.setattr(script, "resolve_environment", lambda: "production")
    code, out = run_script(script, capsys, "--apply", "--actor", "photo_rule_admin")
    assert (code, out["error"]) == (1, "OWNER_APPROVAL_REQUIRED") and written() == before


def test_script_files_one_open_node_proposal_without_approving_it(admin, capsys):
    script = load_script()
    before = written()
    code, out = run_script(script, capsys, "--apply", "--actor", "photo_rule_admin", "--product-key",
                           "product_line/synth-corner")
    assert code == 0 and out["applied"] is True and out["filed"]["node"] == "filed", out
    after = written()
    assert (after[0], after[1], after[2]) == (before[0], before[1] + 1, before[2])  # 반영 없음 — 노드 · 링크 0, 열린 제안 1
    change = db_session.scalars(select(BrainChange).order_by(BrainChange.id.desc())).first()
    assert (change.item_key, change.item_type, change.status, change.op) == (prn.NODE_KEY, "image_read_rule", "open", "create")
    assert current_object(db_session, prn.NODE_KEY) is None
    assert out["filed"]["links"] == [{"to": "product_line/synth-corner", "result": "wait_node_approval"}]
    code, again = run_script(script, capsys, "--apply", "--actor", "photo_rule_admin")  # 멱등
    assert again["filed"]["node"] == "skipped" and written() == after


def test_after_the_node_is_approved_a_rerun_files_the_applies_to_link(admin, capsys):
    admin_id = admin.id
    script = load_script()
    run_script(script, capsys, "--apply", "--actor", "photo_rule_admin")
    change = db_session.scalars(select(BrainChange).where(BrainChange.item_key == prn.NODE_KEY)).one()
    apply_change(db_session, change.id, actor=db_session.get(type(admin), admin_id), now=NOW)
    db_session.commit()
    assert prn.load_photo_rule(db_session, "LAHOM", today=TODAY) == prn.RULE_TEXT
    before = written()
    code, out = run_script(script, capsys, "--product-key", "product_line/synth-corner")
    assert out["plan"]["links"] == [{"to": "product_line/synth-corner", "state": "would_file"}] and written() == before
    code, out = run_script(script, capsys, "--apply", "--actor", "photo_rule_admin", "--product-key",
                           "product_line/synth-corner", "--product-key", "product_line/none")
    assert out["filed"]["links"] == [{"to": "product_line/synth-corner", "result": "filed"},
                                     {"to": "product_line/none", "result": "target_missing"}]
    link_change = db_session.scalars(select(BrainChange).where(BrainChange.link_to == "product_line/synth-corner")).one()
    assert (link_change.link_kind, link_change.status) == ("applies_to", "open")
    assert db_session.scalar(select(func.count()).select_from(BrainLink)) == before[2]  # 연결은 아직 없다
    code, out = run_script(script, capsys, "--product-key", "product_line/synth-corner")
    assert out["plan"]["links"][0]["state"] == "open_proposal"
