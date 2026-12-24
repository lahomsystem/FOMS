"""태어날 때 잇기 2단계 — 계획 · 가져오기 길이 만들기 제안에 연결 줄을 싣는다(설계서 2026-12-11-born-links §5 '2').

합성 값만 쓴다. 승인 한 번에 딸린 연결이 실제로 들어가는지도 끝까지 본다(가져오기 제안자도 같다).
"""

from __future__ import annotations

from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain.apply import apply_change
from foms.services.brain.catalog_plan import catalog_plan
from foms.services.brain.external import catalog_source
from foms.services.brain.plan_proposals import file_plan
from tests.domains.test_brain_catalog_plan import CATALOG, synth
from tests.support.brain_support import NOW, create, person


def _file():
    with catalog_source(synth):
        out = file_plan(db_session, catalog_plan(CATALOG), brand="LAHOM", apply=True, now=NOW)
    db_session.commit()
    return out


def _open(key):
    return db_session.execute(select(BrainChange).where(
        BrainChange.status == "open", BrainChange.op == "create", BrainChange.item_key == key)).scalars().one()


def test_option_create_carries_group_broader_line_when_group_exists(app):
    admin = person(db_session, "born_plan_group_admin")
    create(db_session, admin, "option/group-3", item_type="option", name="합성 묶음 3")
    db_session.commit()
    _file()
    assert "link_to:broader:option/group-3" in (_open("option/3-5").evidence or [])


def test_option_broader_dropped_when_group_missing(app):
    out = _file()  # 묶음이 없고 만들기 제안도 없으면 줄을 싣지 않는다(1단계 거름)
    assert not [e for e in (_open("option/3-5").evidence or []) if e.startswith("link_to:broader:")]
    assert out["born_left"] == {"broader": 2}  # 싣지 못한 줄은 따로 센다(검토 결함 6)


def test_catalog_value_from_is_not_carried_but_waits_for_the_old_path(app):
    # 값 연결(value_from)은 사람 없이 넣어도 되는 종류가 아니다 — 만들기 제안에 싣지 않고 예전 길로 기다린다(설계서 8절 3)
    out = _file()
    assert out["deferred"] == {"awaiting_create": 4} and not out.get("born")
    assert not [e for e in (_open("option/3-5").evidence or []) if e.startswith("link_to:value_from:")]


def test_option_value_link_comes_as_card_after_approval(app):
    admin = person(db_session, "born_plan_admin")
    _file()
    with catalog_source(synth):
        for change in db_session.execute(select(BrainChange).where(BrainChange.status == "open")).scalars().all():
            apply_change(db_session, change.id, actor=admin, now=NOW)
    db_session.commit()
    assert not db_session.execute(select(BrainLink)).scalars().all()  # 딸려 들어가지 않는다
    out = _file()  # 상대가 생긴 뒤 다시 돌리면 예전 길로 카드가 된다
    assert out["filed"] == {"link_add:value_from": 4}
    cards = db_session.execute(select(BrainChange).where(
        BrainChange.status == "open", BrainChange.op == "link_add", BrainChange.item_key == "option/3-5")).scalars().all()
    assert len(cards) == 1
