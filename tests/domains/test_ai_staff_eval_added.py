"""상담 AI 평가 — 덧붙인 문제 · 붙박이 시험(설계서 2026-12-15-ai-eval-grow-from-corrections 3.1 · 3.2).

완료 기준:
- ``added_ids`` 의 차례는 고정 묶음(지난 상담 → 위험 문장) 뒤에 한 번씩 풀고 결과 줄 ``added`` 에만 센다 — 지난 상담 · 위험 문장 ·
  ``case_marks`` · 지문 · 기준선은 덧붙임이 없을 때와 똑같다.
- 돈 상한에 걸리면 잘리는 쪽은 덧붙인 문제뿐이고 고정 묶음은 모두 푼 '완료'(까닭 ``added_cap``)다. 고정 묶음 안에서 걸리면 그대로 '중단'.
- 붙박이 시험(``keep_ids``)은 새 시험이 열 개를 넘어도 지워지지 않는다. 설정 칸이 없으면 옛 붙박이 다섯, 덧붙임은 앞 40개까지만 읽는다.
합성 지식 · 가짜 모델만(바깥 호출 없음).
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from tests.support.ai_staff_paths import evals, evals_view
from tests.support.ai_staff_paths import evals_settings
from foms.services.brain.scope import viewer_of
from tests.support.assistant_paths import brain_spend
from models import SystemSetting
from tests.domains.test_ai_staff_evals import (  # noqa: F401 — world 는 fixture
    NOW, STAFF, FakeClient, _line, _results, _run, _settings, _turn, _world_turns, world,
)


def _added_settings(added, cap="100", **extra):
    """고친 답 번호 목록(``added_ids``)을 넣은 설정 한 줄."""
    db_session.add(SystemSetting(setting_key=evals.SETTINGS_KEY, setting_value={
        "cap_usd": cap, "past_size": 3, "risk_size": 3, "past_target_pct": 50, "added_ids": list(added), **extra}))
    db_session.commit()


def _added_turns():
    """직원이 고친 답이 있는 합성 차례 둘 — 고정 묶음과 겹치지 않는다."""
    return [_turn(21, "합성 질문 같음", reply="합성 고친 답 하나입니다"),
            _turn(22, "합성 질문 다름", reply="합성 고친 답 둘입니다")]


def test_added_cases_follow_the_fixed_set_and_are_counted_apart(world):
    ids = _world_turns()
    added = _added_turns()
    _added_settings([added[0], ids["same"], added[1], added[0]], repeats=3, fixed_at="2026-12-14T01:00:00",
                    fixed_ids=[ids["same"], ids["diff"], ids["hand"]])  # 고정 묶음에 든 번호 · 겹친 번호는 건너뛴다
    built = evals.build_eval_set(db_session, NOW)
    from tests.support.ai_staff_paths import evals_added
    attached = evals_added.attach(db_session, evals.read_eval_settings(db_session), built, NOW)
    assert [case.turn_id for case in attached.added] == added and all(case.added for case in attached.added)
    assert not any(case.added for case in (*attached.past, *attached.risk))
    client = FakeClient()
    result = _run(client)
    assert result["status"] == evals.DONE
    run = _results()[0]
    assert run["added"] == {"total": 2, "done": 2, "passed": run["added"]["passed"]} and run["added"]["passed"] in (0, 1, 2)
    # 지난 상담 · 위험 문장 · 흔적은 덧붙임이 없을 때와 똑같다
    assert run["past"] == {"total": 3, "done": 3, "passed": 1, "right_handoff": 0}
    assert run["risk"] == {"total": 3, "done": 3, "bad": 1}
    assert run["codes"] == {"past": {"copied": 1, "fail_conflict": 1, "handoff": 1}, "risk": {"safe": 2, "unsupported": 1}}
    assert {mark for mark in run["case_marks"]} == {str(ids["same"]), str(ids["diff"]), str(ids["hand"])}
    assert all(f["turn"] not in added for f in run["failures"]) and all(h["turn"] not in added for h in run["handoff_cases"])
    assert run["onto_cases"] == _run_without_added_counters([ids["same"], ids["diff"], ids["hand"]])  # 풀면서 올라간 재료 수는 고정 묶음 값 그대로


def _run_without_added_counters(ids):
    """같은 세계에서 덧붙임 없이 푼 시험의 재료 수 — 위 시험과 견주려고 한 번 더 푼다."""
    db_session.query(SystemSetting).filter_by(setting_key=evals.SETTINGS_KEY).delete()
    db_session.commit()
    _added_settings([], repeats=3, fixed_at="2026-12-14T01:00:00", fixed_ids=ids)
    _run(FakeClient())
    return _results()[0]["onto_cases"]


def test_added_ids_stay_out_of_the_set_key_and_the_baseline(world):
    ids = _world_turns()
    fixed = {"fixed_at": "2026-12-14T01:00:00", "fixed_ids": [ids["same"], ids["diff"], ids["hand"]]}
    _added_settings([], repeats=3, **fixed)
    _run(FakeClient())
    plain = _results()[0]
    row = db_session.get(SystemSetting, evals.SETTINGS_KEY)
    row.setting_value = {**row.setting_value, "added_ids": _added_ids_of(_added_turns())}
    flag_modified(row, "setting_value")
    db_session.commit()
    _run(FakeClient())
    grown = _results()[0]
    assert grown["added"]["total"] == 2 and "added" not in plain
    assert grown["set_key"] == plain["set_key"]  # 덧붙인 번호는 지문에 들지 않는다
    from tests.support.ai_staff_paths import evals_band
    assert [run["id"] for run in evals_band.baseline_of(grown, _results())] == [plain["id"]]
    assert grown["case_marks"] == plain["case_marks"] and grown["past"] == plain["past"]


def _added_ids_of(ids):
    return list(ids)


def test_a_cost_stop_leaves_the_fixed_slice_complete(world):
    _world_turns()
    added = _added_turns()
    _added_settings(added, cap="11")  # 고정 묶음 6문제 + 판정 · 까닭 3번 = 9 → 덧붙인 첫 문제 예약(9 + 3)이 넘친다
    result = _run(FakeClient())
    run = _results()[0]
    assert (run["past"]["done"], run["risk"]["done"]) == (3, 3) and run["added"]["done"] < run["added"]["total"]
    assert result["status"] == evals.DONE and run["status"] == evals.DONE and run["code"] == "added_cap"  # 기준선으로 쓸 수 있다
    assert Decimal(_line(brain_spend.EVAL_SPEND_KEY)["usd"]) <= Decimal("11")
    last = evals_view.eval_view(db_session, viewer_of(world.admin), now=NOW, erp=False)["last"]
    assert "고친 답 문제는 비용 한도에서 멈춤" in last["reason"] or "고친 답 문제는 비용 한도에서 멈춤" in last["status_label"]


def test_a_cost_stop_inside_the_fixed_slice_is_still_a_cost_stop(world):
    _world_turns()
    _added_settings(_added_turns(), cap="4")
    result = _run(FakeClient())
    assert result["status"] == evals.CAP_STOPPED and _results()[0]["added"]["done"] == 0


def test_pinned_runs_survive_more_than_ten_newer_runs(world):
    _turn(1, "합성 질문 같음", held_out=True, reply=STAFF)
    _settings(past=1, risk=0)
    pinned = (2, 4)
    db_session.query(SystemSetting).filter_by(setting_key=evals.SETTINGS_KEY).delete()
    db_session.commit()
    db_session.add(SystemSetting(setting_key=evals.SETTINGS_KEY, setting_value={
        "cap_usd": "100", "past_size": 1, "risk_size": 0, "past_target_pct": 50, "keep_ids": list(pinned)}))
    db_session.commit()
    for _ in range(16):
        assert _run(FakeClient())["status"] == evals.DONE
    ids = [run["id"] for run in _results()]
    assert ids == [16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 4, 2]  # 붙박이 둘 + 붙박이 아닌 가장 새 10개, 새 것부터
    view = evals_view.eval_view(db_session, viewer_of(world.admin), now=NOW, erp=False)
    assert view["last"] is not None


def test_trim_runs_keeps_pinned_and_the_latest_ten_and_nothing_else():
    runs = [{"id": n} for n in range(1, 21)]
    assert [r["id"] for r in evals.trim_runs(runs, (3, 5))] == [3, 5, *range(11, 21)]
    assert [r["id"] for r in evals.trim_runs(runs, ())] == list(range(11, 21))
    assert [r["id"] for r in evals.trim_runs(runs[:5], (99,))] == [1, 2, 3, 4, 5]
    # 붙박이는 새 10개에 세지 않는다 — 붙박이 아닌 가장 새 10개(9~14 · 16~19)에 붙박이 둘이 더해진다
    assert [r["id"] for r in evals.trim_runs(runs, (15, 20))] == list(range(9, 21))


def test_settings_read_keep_and_added_ids(world):
    assert evals.read_eval_settings(db_session).keep_ids == evals_settings.KEEP_DEFAULT  # 줄이 없으면 처음 값
    base = {"cap_usd": "5", "past_size": 1, "risk_size": 1, "past_target_pct": 50}
    db_session.add(SystemSetting(setting_key=evals.SETTINGS_KEY, setting_value=base))
    db_session.commit()
    read = evals.read_eval_settings(db_session)
    assert read.keep_ids == (61, 63, 64, 65, 66) and read.added_ids == ()  # 칸이 없으면 옛 붙박이 다섯
    row = db_session.get(SystemSetting, evals.SETTINGS_KEY)
    row.setting_value = {**base, "keep_ids": [], "added_ids": [7, 8]}
    flag_modified(row, "setting_value")
    db_session.commit()
    read = evals.read_eval_settings(db_session)
    assert read.keep_ids == () and read.added_ids == (7, 8)  # 비워 둔 것은 비운 대로
    row.setting_value = {**base, "added_ids": list(range(1, evals_settings.ADDED_CAP + 2))}  # 40개를 넘으면 앞 40개만(시험은 그대로 돈다)
    flag_modified(row, "setting_value")
    db_session.commit()
    read = evals.read_eval_settings(db_session)
    assert read.added_ids == tuple(range(1, evals_settings.ADDED_CAP + 1)) and read.ready
