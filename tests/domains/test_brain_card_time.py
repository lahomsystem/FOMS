"""카드 다듬기 1단계 — 결정 시간 재기(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 1단계 2 · 3 · 4 · 6).

- 한꺼번에 승인도 표 시간을 보낸다 → 줄마다 ``ms_share`` = 표 시간 ÷ 줄 수 · ``bulk`` 1(한 장 ``ms`` 와 따로). 시간이 없으면 칸도 없다.
- 0 은 '잼 없음'(감사 줄에 ``ms`` 를 쓰지 않고, 옛 0 줄도 결정 숫자에서 잰 줄로 세지 않는다).
- 감사 줄에 묶음 코드(``bin``) · 고른 것(``pick``) — 숫자 · 코드만.
- 결정 숫자를 묶음마다 · 측정 계정 결정은 뺀다.
합성 계정 · 합성 지식만(네트워크 0).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from db import db_session
from foms.services.brain.decide import apply_decision, bulk_apply, reject_decision
from foms.services.brain.link_pick import pick
from foms.services.brain.inbox import inbox
from foms.services.brain.metrics import bin_estimates, by_bin, clear_estimates, decision_metrics
from foms.services.brain.scope import viewer_of
from foms.services.brain.proposals import Proposer, propose_update
from foms.services.brain.review_rules import clamp_ms
from models import SecurityLog
from tests.support.brain_card_polish_support import LATER, RULE, SLIDE, STEP, SWING, POLICY, polish_world, rule_link
from tests.support.brain_support import NOW, REASON


@pytest.fixture
def world(app):
    out = polish_world(db_session)
    db_session.commit()
    return out


def _names_card(key: str, label: str, admin):
    return propose_update(db_session, key=key, base_version=1, after={"payload": {"pref_label": label}}, reason=REASON,
                          proposer=Proposer.user(admin.id), now=NOW, known="")


def _details(action: str = "BRAIN_APPLY") -> dict[int, dict]:
    return {t: d for t, d in db_session.execute(select(SecurityLog.target_id, SecurityLog.detail)
                                                 .where(SecurityLog.action == action))}


def test_bulk_apply_records_table_time_share(world):
    admin = world["admin"]
    one, two = _names_card(SLIDE, "합성 미닫이장", admin), _names_card(SWING, "합성 문 여는 장", admin)
    db_session.commit()
    out = bulk_apply(db_session, [one.id, two.id], actor=admin, now=LATER, view_ms=9000)
    db_session.commit()
    assert [row["id"] for row in out["applied"]] == [one.id, two.id] and not out["failed"]
    got = _details()
    for change in (one, two):
        assert got[change.id]["ms_share"] == 4500 and got[change.id]["bulk"] == 1 and "ms" not in got[change.id]
        assert got[change.id]["bin"] == "names"


def test_bulk_apply_without_time_writes_no_ms(world):
    admin = world["admin"]
    one = _names_card(SLIDE, "합성 미닫이장", admin)
    db_session.commit()
    bulk_apply(db_session, [one.id], actor=admin, now=LATER)
    db_session.commit()
    detail = _details()[one.id]
    assert "ms" not in detail and "ms_share" not in detail and detail["bulk"] == 1


def test_zero_ms_counts_as_not_measured(world):
    admin = world["admin"]
    one, two = _names_card(SLIDE, "합성 미닫이장", admin), _names_card(SWING, "합성 문 여는 장", admin)
    db_session.commit()
    before = decision_metrics(db_session, now=LATER)["decisions"]["apply"]  # 재료를 만든 반영 줄(시간 없음)
    apply_decision(db_session, one.id, actor=admin, base_version=1, view_ms=0, now=LATER)
    apply_decision(db_session, two.id, actor=admin, base_version=1, view_ms=2500, now=LATER)
    db_session.add(SecurityLog(user_id=admin.id, action="BRAIN_APPLY", target_type="brain_change", target_id=None,
                               timestamp=LATER, message="옛 줄", detail={"ms": 0, "action": "apply"}))  # 옛 화면이 남긴 0
    db_session.commit()
    assert clamp_ms(0) is None and clamp_ms(1) == 1 and clamp_ms(True) is None
    got = _details()
    assert "ms" not in got[one.id] and got[two.id]["ms"] == 2500
    numbers = decision_metrics(db_session, now=LATER)["decisions"]
    assert numbers["apply"] - before == 3 and numbers["timed"] == 1 and numbers["fast"] == 1  # 0 줄은 '5초 안'이 아니다


def test_timing_detail_has_bin_and_pick_codes(world):
    admin = world["admin"]
    link = rule_link(db_session, "applies_to", RULE, SLIDE)
    other = rule_link(db_session, "at_step", POLICY, STEP)
    db_session.commit()
    pick(db_session, link.id, actor=admin, pick="this", base_version=None, view_ms=3100, now=LATER)
    reject_decision(db_session, other.id, actor=admin, code="other", note="합성 실측 단계예요", view_ms=1800, now=LATER)
    db_session.commit()
    applied, rejected = _details()[link.id], _details("BRAIN_REJECT")[other.id]
    assert (applied["bin"], applied["pick"], applied["ms"]) == ("rules", "this", 3100)
    assert (rejected["bin"], rejected["noted"], rejected["ms"]) == ("rules", 1, 1800) and "note" not in rejected
    assert all(isinstance(v, (int, str)) for v in [*applied.values(), *rejected.values()])  # 숫자 · 코드만(글 없음)
    assert "합성" not in str(applied) + str(rejected)


def _row(action: str, bin_: str, user: int, **detail) -> None:
    db_session.add(SecurityLog(user_id=user, action=action, target_type="brain_change", target_id=None, timestamp=LATER,
                               message="합성", detail={"bin": bin_, "action": "apply", **detail}))


def test_metrics_by_bin_counts_median_fast_share(world):
    admin = world["admin"].id
    for ms in (1000, 3000, 9000):
        _row("BRAIN_APPLY", "rules", admin, ms=ms, pick="this")
    _row("BRAIN_APPLY", "rules", admin, ms=20000, pick="other")
    _row("BRAIN_REJECT", "rules", admin, ms=7000, noted=1)
    _row("BRAIN_REJECT", "content", admin, code="other")
    _row("BRAIN_APPLY", "names", admin, ms_share=400, bulk=1)
    db_session.commit()
    got = decision_metrics(db_session, now=LATER)["by_bin"]
    rules = got["rules"]
    assert (rules["decisions"], rules["apply"], rules["other"], rules["reject"], rules["reject_noted"]) == (5, 3, 1, 1, 1)
    assert rules["timed_share"] == 1.0 and rules["median_ms"] == 7000 and rules["fast_share"] == 0.4
    assert got["content"]["timed_share"] == 0.0 and got["content"]["median_ms"] is None and got["content"]["reject_noted"] == 0
    assert got["names"]["shared"] == 1 and got["names"]["timed_share"] == 0.0  # 한꺼번에 몫은 한 장 시간과 따로


def test_inbox_est_secs_uses_measured_median_after_enough_rows(world):
    """4단계 4 — 묶음 줄 '약 n분'은 30일 잰 줄이 열 줄 넘게 쌓인 묶음부터 잰 가운데 값(측정 계정 줄은 뺀다)."""
    admin, measure = world["admin"].id, world["measure"].id
    for _ in range(10):
        _row("BRAIN_APPLY", "rules", admin, ms=12000)
        _row("BRAIN_APPLY", "content", measure, ms=100)
    db_session.commit()
    clear_estimates()
    assert inbox(db_session, viewer_of(world["admin"]), now=LATER)["est_secs"] == {}  # 열 줄 — 아직 고정 초
    _row("BRAIN_APPLY", "rules", admin, ms=14000)
    db_session.commit()
    clear_estimates()
    assert bin_estimates(db_session, LATER) == {"rules": 12}
    clear_estimates()


def test_metrics_skip_measure_account(world):
    admin, measure = world["admin"].id, world["measure"].id
    before = decision_metrics(db_session, now=LATER)["decisions"]["apply"]  # 재료를 만든 반영 줄(시간 없음)
    _row("BRAIN_APPLY", "rules", admin, ms=4000)
    for _ in range(3):
        _row("BRAIN_APPLY", "rules", measure, ms=300)
    db_session.commit()
    got = decision_metrics(db_session, now=LATER)
    assert got["decisions"]["apply"] - before == 1 and got["decisions"]["timed"] == 1
    assert got["by_bin"]["rules"]["decisions"] == 1 and got["by_bin"]["rules"]["median_ms"] == 4000
    assert by_bin([("BRAIN_APPLY", {"ms": 10})]) == {}  # 묶음 코드 없는 옛 줄은 묶음 숫자에 들지 않는다
