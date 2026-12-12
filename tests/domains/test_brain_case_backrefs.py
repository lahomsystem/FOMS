"""지식 카드 '받침 상담' · '기다리는 말' 거꾸로 읽기(설계 글 2026-12-07-link-cases-held-photos-design 1 · 2절). 합성 자료만."""

from __future__ import annotations

import datetime
import shutil
import subprocess
from pathlib import Path

import pytest

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.case_backrefs import backing_cases, waiting_near
from models import CsAgentLearnHeld, CsAgentTurn

KEY = "cs/lesson/backref-a"
OTHER = "cs/lesson/backref-b"
ROOT = Path(__file__).resolve().parents[2]


def _turn(day: int) -> int:
    row = CsAgentTurn(brand="A", chat_id=f"c{day}", last_user_message_id=f"m{day}", state="stored",
                      created_at=datetime.datetime(2026, 11, day, 1, 0))
    db_session.add(row)
    db_session.flush()
    return row.id


def _change(key, evidence, status="applied"):
    db_session.add(BrainChange(op="update", item_key=key, grade="B", status=status, proposed_by="agent:cs",
                               evidence=evidence))


def _held(evidence, state="waiting"):
    now = datetime.datetime(2026, 12, 1)
    db_session.add(CsAgentLearnHeld(brand="A", title="t", text="x", chat_ids=[], turn_ids=[], evidence=evidence,
                                    state=state, first_seen=now, last_seen=now))


def test_backing_cases_reads_turns_back_from_applied_changes(app):
    first, second, third = _turn(2), _turn(9), _turn(20)
    _change(KEY, [f"case:{first}", f"case:{second}", "staff:x"])
    _change(KEY, [f"case:{second}", f"case:{third}"])  # 겹친 차례는 한 번만
    _change(KEY, [f"case:{_turn(25)}"], status="rejected")  # 반영 안 된 제안은 뺀다
    _change(OTHER, ["staff:x"])
    db_session.commit()
    got = backing_cases(db_session, [KEY, OTHER])
    assert got == {KEY: {"count": 3, "deleted": 0, "first": "2026-11-02", "last": "2026-11-20"}}
    assert backing_cases(db_session, []) == {}


def test_backing_cases_counts_deleted_turns(app):
    kept = _turn(5)
    _change(KEY, [f"case:{kept}", "case:999999"])
    _change(OTHER, ["case:999998"])
    db_session.commit()
    got = backing_cases(db_session, [KEY, OTHER])
    assert got[KEY] == {"count": 2, "deleted": 1, "first": "2026-11-05", "last": "2026-11-05"}
    assert got[OTHER] == {"count": 1, "deleted": 1, "first": None, "last": None}


def _linked(day: int, key, conf) -> int:
    row = CsAgentTurn(brand="A", chat_id=f"l{day}{conf}", last_user_message_id=f"lm{day}{conf}", state="stored",
                      created_at=datetime.datetime(2026, 11, day, 1, 0),
                      knowledge_link=None if key is None else {"v": 1, "key": key, "conf": conf, "at": "x", "topic": "t"})
    db_session.add(row)
    db_session.flush()
    return row.id


def test_backing_cases_adds_knowledge_link_turns_without_double_count(app):
    both = _turn(10)
    _change(KEY, [f"case:{both}"])
    # 같은 차례가 두 길로 잡혀도 한 번만
    row = db_session.get(CsAgentTurn, both)
    row.knowledge_link = {"v": 1, "key": KEY, "conf": "high", "at": "x", "topic": "t"}
    _linked(3, KEY, "mid")  # 키는 남지만 안 센다(12-13 high 만)
    _linked(28, KEY, "high")
    _linked(1, KEY, "low")  # 안 센다
    _linked(2, None, "high")  # 키 없음 — 안 센다
    _linked(4, OTHER, "low")
    db_session.commit()
    got = backing_cases(db_session, [KEY, OTHER])
    assert got == {KEY: {"count": 2, "deleted": 0, "first": "2026-11-10", "last": "2026-11-28"}}


def test_backing_cases_link_only_key(app):
    _linked(6, KEY, "high")
    db_session.commit()
    assert backing_cases(db_session, [KEY]) == {KEY: {"count": 1, "deleted": 0, "first": "2026-11-06",
                                                       "last": "2026-11-06"}}


def test_waiting_near_counts_only_live_rows_with_item_ref(app):
    _held([f"item:{KEY}", "case:1"])
    _held([f"item:{KEY}", f"item:{OTHER}"])
    _held([f"item:{KEY}"], state="dropped")
    _held([f"item:{KEY}"], state="promoted")
    _held(["case:2"])
    db_session.commit()
    assert waiting_near(db_session, [KEY, OTHER, "cs/lesson/none"]) == {KEY: 2, OTHER: 1}  # 없는 키는 싣지 않는다
    assert waiting_near(db_session, []) == {}


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_card_lines_hide_when_empty():
    script = (f"global.window = global; require({str(ROOT / 'static/js/brain/brain-review-view.js')!r});"
              "const r = window.FomsBrainReview || window.BrainReview || Object.values(window).find("
              "v => v && v.backingText); "
              "console.log(JSON.stringify([r.backingText({count:0}), r.waitingText(0), "
              "r.backingText({count:3,deleted:1,first:'2026-11-02',last:'2026-11-20'}), r.waitingText(2)]));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert out.strip() == ('["","","받침 상담 3건 · 처음 2026-11-02 · 마지막 2026-11-20 (지워진 상담 1건 포함)",'
                           '"이 지식 근처에서 기다리는 말 2개"]')
