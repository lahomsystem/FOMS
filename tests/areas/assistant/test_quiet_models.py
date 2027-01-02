"""새 모델 찾기 · 학습 호출 · 감시 스위치 · 지식 재료 · 주문 되묻기의 드문 갈래를 옛 함수와 새 함수에 똑같이 태워 견준다.

돌려준 값 · 부른 차례 · 남긴 기록(단계와 글)이 같아야 한다.
"""

from __future__ import annotations

import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import SQLAlchemyError

from tests.areas.assistant.test_quiet_learning import NOW, boom, both, note


def _is_new(module):
    return module.__name__.startswith("foms.areas")


def _closing(log):
    return SimpleNamespace(close=lambda: log.append("닫았다"))


def test_새_모델을_못_바꾸면_새_모델_없음(monkeypatch, caplog):
    def stubs(module, log):
        return {"candidates": lambda *_a: ["합성-모델"], "_trial_params": lambda *_a: {},
                "call_learning": note(log, "불렀다", SimpleNamespace(response="ok")), "_passed": lambda _r: True,
                "latest_models": SimpleNamespace(current=lambda *_a: SimpleNamespace(model="앞"), blocked=lambda *_a: [],
                                                 adopt=note(log, "바꿈", False))}

    answer = both(monkeypatch, caplog, "latest_model_check",
                  lambda module, session: module._renew(session, "opus", [], cfg={}, now=NOW, client=None), stubs)[0]
    assert answer == ("답", "no_new_model")


@pytest.mark.parametrize("error", ["SpendCapReached", "BrainNotReady"])
def test_돈이나_키_문제면_다음_종류를_보지_않고_연결을_닫는다(monkeypatch, caplog, error):
    def stubs(module, log):
        api = _closing(log)
        return {"off_reason": lambda *_a: (None, {}), "kst_now": lambda now: now,
                "brain": SimpleNamespace(_check_environment=lambda **_k: None, _default_client=lambda: api),
                "latest_models": SimpleNamespace(claim_day=note(log, "오늘 몫", True)),
                "_list_models": lambda _api: [], "_renew": boom(getattr(module, error)("code_x"))}

    log = both(monkeypatch, caplog, "latest_model_check",
               lambda module, session: module.run_latest_models(session, now=NOW), stubs)[1]
    assert "닫았다" in log


def _history_stubs(*, locked, pick):
    def stubs(module, log):
        row = type("줄", (), {})()
        row.value, row.setting_value, row.version = {}, {}, 1
        return {"parse_model": lambda name: ("opus",) if name.startswith("합성") else None,
                "_locked": boom(SQLAlchemyError("x")) if locked == "down" else lambda _s: row,
                "_pick": lambda *_a: pick, "_put": note(log, "적음"), "_switched": note(log, "바뀜")}
    return stubs


@pytest.mark.parametrize("model, locked, pick", [
    ("남의-모델", "ok", None),
    ("합성-모델", "ok", SimpleNamespace(model="다른-모델", previous="앞", strikes=0)),
    ("합성-모델", "ok", SimpleNamespace(model="합성-모델", previous=None, strikes=0)),
    ("합성-모델", "down", None),
])
def test_실패_수를_적지_않는_갈래(monkeypatch, caplog, model, locked, pick):
    log = both(monkeypatch, caplog, "latest_models",
               lambda module, session: module._note(session, model, failed=True),
               _history_stubs(locked=locked, pick=pick))[1]
    assert "commit" not in log


@pytest.mark.parametrize("error", ["BrainNotReady", "SpendCapReached"])
@pytest.mark.parametrize("client", [None, "받은 연결"])
def test_보내지_못하면_잡아_둔_돈을_돌려놓는다(monkeypatch, caplog, error, client):
    def stubs(module, log):
        api = _closing(log)
        brain = SimpleNamespace(BrainError=module.brain.BrainError, _check_environment=lambda **_k: None,
                                _default_client=lambda: api, _send=boom(getattr(module, error)("code_x")))
        return {"brain": brain, "learning_cap": lambda _cfg: Decimal("1"), "daily_cap_usd": lambda: Decimal("2"),
                "check_budget": lambda *_a, **_k: None, "reserve_spend": note(log, "잡음"),
                "settle_spend": note(log, "돌림"), "_limited": lambda *_a: {},
                "prompt": SimpleNamespace(worst_case_cost=lambda _p: Decimal("0.5")),
                "latest_models": SimpleNamespace(resolve=lambda *_a: SimpleNamespace(model="합성-모델"))}

    cfg = SimpleNamespace(daily_cap=lambda value: value)
    answer, log, _ = both(monkeypatch, caplog, "learning_brain",
                          lambda module, session: module.call_learning(session, {"model": "m"}, cfg=cfg, now=NOW,
                                                                       timeout_s=1.0, client=client), stubs)
    assert answer[0] == "오류" and ("닫았다" in log) == (client is None)


def test_스위치_판이_계속_바뀌면_쓰지_않는다(monkeypatch, caplog):
    def stubs(module, log):
        if _is_new(module):
            return {"locked_setting": lambda *_a: SimpleNamespace(value={}, version=1),
                    "write_setting": boom(module.SettingConflictError(2))}
        return {}

    def run(module, session):
        session.get = lambda *_a, **_k: SimpleNamespace(setting_value={}, version=1)
        session.execute = lambda *_a, **_k: SimpleNamespace(rowcount=0)
        return module.set_switch(session, on=False, now=NOW)

    answer, log, records = both(monkeypatch, caplog, "loop", run, stubs)
    assert answer[1] == "SwitchConflict" and log == ["rollback"] and records


def test_바꿔_묻기_재료를_못_읽으면_예전_재료(monkeypatch, caplog):
    stubs = lambda module, log: {"read_settings": boom(RuntimeError("x"))}  # noqa: E731
    answer, log, records = both(monkeypatch, caplog, "ontology",
                                lambda module, session: module._with_onto(session, "예전 재료"), stubs)
    assert answer == ("답", "예전 재료") and log == ["rollback"] and len(records) == 1


def test_시각이_틀린_되묻기_줄은_건너뛴다(monkeypatch, caplog):
    rows = [{"chat": "c1", "at": "틀린 시각"}, {"chat": "c2", "at": "2026-11-02T03:00:00"},
            {"chat": "c1", "at": "2026-11-02T03:00:00"}, {"chat": "c1", "at": "2020-01-01T00:00:00"}]

    def stubs(module, log):
        return {"_log_rows": lambda _s: rows if _is_new(module) else (None, rows)}

    now = datetime.datetime(2026, 11, 2, 3, 0)
    answer = both(monkeypatch, caplog, "order_step",
                  lambda module, session: module._recent(session, "c1", now), stubs)[0]
    assert answer == ("답", ("list", [rows[2]]))
