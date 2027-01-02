"""사진 설명 · 사진 학습 · 견적 · 읽기 한도 · 빠른 길 · 실행기의 드문 갈래를 옛 함수와 새 함수에 똑같이 태운다.

돌려준 값 · 부른 차례 · 남긴 기록(단계와 글)이 같아야 한다.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest
from redis.exceptions import RedisError

from db import db_session
from models import SecurityLog, SystemSetting
from tests.areas.assistant.old_and_new import outcome, plain
from tests.areas.assistant.test_quiet_learning import NOW, boom, both, note, sides
from tests.areas.assistant.test_routes import answer, ask, sign_in  # noqa: F401 — ask · sign_in 은 fixture
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_send import ready  # noqa: F401 — fixture
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture


def _error(module, called):
    return boom(module.MaskLeak({"phone": 1}) if called == "MaskLeak" else getattr(module, called)("code_x"))


# ── 사진 설명 ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("build, call", [("MaskLeak", None), (None, "BrainError")])
def test_사진_설명이_안_되면_같은_표시를_남긴다(monkeypatch, caplog, build, call):
    def stubs(module, log):
        return {"_prepare": note(log, "준비", (None, (b"j", "why", "d"))),
                "build_params": _error(module, build) if build else note(log, "요청 만들기", {}),
                "call_learning": _error(module, call) if call else note(log, "불렀다"),
                "_mark": note(log, "표시")}
    both(monkeypatch, caplog, "photo_desc",
         lambda module, session: module._describe(session, 7, cfg={}, now=NOW, store="s", client=None), stubs)


def test_그사이_사라진_사진은_손대지_않는다(monkeypatch, caplog):
    def stubs(module, log):
        return {"_prepare": note(log, "준비", ("gone", None)), "_mark": note(log, "표시")}
    both(monkeypatch, caplog, "photo_desc",
         lambda module, session: module._describe(session, 7, cfg={}, now=NOW, store="s", client=None), stubs)


def test_읽을_그림이_하나도_안_남으면_건너뛴_까닭만_돌려준다(monkeypatch, caplog):
    def stubs(module, log):
        def nothing_left(job, refs):
            log.append(("거르기", len(refs)))
            job.codes.append("skipped_format")
            return []
        return {"_prechecked": nothing_left}
    both(monkeypatch, caplog, "image_read",
         lambda module, session: module.read_batch(
             session, reader=None, brand="LAHOM", chat_id="pair-chat-7", refs=["그림"], turns=[], cfg={}, now=NOW,
             owner="시험", deadline_s=1.0, still_on=lambda: True, clock=lambda: 0.0), stubs)


@pytest.mark.parametrize("answers", [[(None, {}), ("disabled", None)], [(None, {}), (None, {}), (None, {})]])
def test_사진_설명_바퀴가_중간에_꺼져도_같다(monkeypatch, caplog, answers):
    def stubs(module, log):
        switches = iter(answers)
        return {"off_reason": lambda *_a, **_k: next(switches), "_done_today": note(log, "오늘 한 수", 0),
                "_pending_ids": note(log, "대기 목록", [1, 2]), "get_storage": note(log, "저장소", "store"),
                "_describe": note(log, "설명", "done")}
    both(monkeypatch, caplog, "photo_desc",
         lambda module, session: module.run_photo_desc(session, now=NOW, clock=lambda: 0.0), stubs)


# ── 사진 학습 ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("build, call", [("MaskLeak", None), (None, "BrainError")])
def test_사진_학습이_멈추는_까닭이_같다(monkeypatch, caplog, build, call):
    def stubs(module, log):
        return {"in_window": lambda *_: True, "off_reason": note(log, "스위치", (None, {})),
                "week_id": lambda *_: "2026-W45", "claim_week": note(log, "주 잡기", True), "talk_on": lambda *_: False,
                "collect_photo_groups": note(log, "묶음", [SimpleNamespace(cases=[1])]), "evidence_ok": lambda *_: True,
                "knowledge_rows": lambda *_: [], "knowledge_lines": lambda *_: "",
                "build_params": _error(module, build) if build else note(log, "요청 만들기", {}),
                "call_learning": _error(module, call) if call else note(log, "불렀다")}
    both(monkeypatch, caplog, "photo_learning",
         lambda module, session: module.run_photo_learning(session, now=NOW), stubs)


# ── 견적 뽑기 ─────────────────────────────────────────────────────────────
def _quote_stubs(module, log):
    api = SimpleNamespace(close=lambda: log.append("닫음"))
    brain = SimpleNamespace(_check_ready=lambda _request, need_key: log.append(("준비", need_key)),
                            _default_client=lambda: api, _send=lambda *_a, **_k: ("응답", 5, Decimal("0")))
    prompt = SimpleNamespace(render_conversation=lambda *_: "대화",
                             usage_cost=lambda *_a, **_k: (SimpleNamespace(input=1, output=2), Decimal("0.5")))
    return {"brain": brain, "prompt": prompt, "kst_now": lambda now: now, "daily_cap_usd": lambda: Decimal("1"),
            "read_settings": lambda *_a, **_k: SimpleNamespace(daily_cap=lambda usd: usd),
            "check_budget": lambda *_a, **_k: log.append("돈 확인"), "require_masked": lambda *_: None,
            "_params": lambda *_: {"model": "m"}, "_capped": lambda cfg, _realtime: cfg,
            "settle_spend": lambda _session, reserved, cost, **_k: log.append(("정산", str(cost))),
            "_ask_of": lambda response, _catalog, **kw: (response, kw["latency_ms"], str(kw["cost"])),
            "call_with_masked": lambda texts, call, **_k: call(texts)}


@pytest.mark.parametrize("client", [None, "받은 클라이언트"])
def test_견적_뽑기가_클라이언트를_닫는_때가_같다(monkeypatch, caplog, client):
    request = SimpleNamespace(messages=[("user", "문의 글")], realtime=False, customer_names=(), staff_names=(),
                              chat_id="c1")
    both(monkeypatch, caplog, "quote_brain",
         lambda module, session: module.extract_quote(request, None, client=client, session=session, now=NOW),
         _quote_stubs)


# ── 계산기 값 확인 ────────────────────────────────────────────────────────
@pytest.mark.parametrize("seen", [None, "a" * 64, "d" * 64])
def test_계산기_값_확인이_같은_기록을_남긴다(app, monkeypatch, seen):
    got = []
    for module in sides("quote_check"):
        monkeypatch.setattr(module, "fingerprint", lambda _catalog: "d" * 64)
        db_session.query(SystemSetting).delete()
        db_session.query(SecurityLog).delete()
        if seen:
            db_session.add(SystemSetting(setting_key=module.KEY, setting_value={"fingerprint": seen}))
        db_session.commit()
        answer = outcome(lambda: module.confirm(db_session, SimpleNamespace(from_seed=False), actor_user_id=1,
                                                now=NOW))
        db_session.commit()
        db_session.expire_all()
        got.append((answer, db_session.get(SystemSetting, module.KEY).setting_value,
                    [(row.action, row.message, row.detail) for row in db_session.query(SecurityLog)]))
    assert got[0] == got[1]
    assert got[0][1]["checked_by"] == 1


@pytest.mark.parametrize("value", [None, {"hinge_min_mm": "글자"}, {"hinge_min_mm": 800}, [1]])
def test_규칙_설정을_읽는_결과와_경고가_같다(app, caplog, value):
    caplog.set_level("WARNING")
    got = []
    for module in sides("rule_settings"):
        db_session.query(SystemSetting).delete()
        if value is not None:
            db_session.add(SystemSetting(setting_key=module.QUOTE_RULES_KEY, setting_value=value))
        db_session.commit()
        caplog.clear()
        answer = outcome(module._stored, db_session, module.QUOTE_RULES_KEY)
        got.append((answer, [(one.levelno, one.getMessage()) for one in caplog.records]))
    assert got[0] == got[1]


# ── 읽기 한도 ─────────────────────────────────────────────────────────────
def test_Redis_가_살아나면_같은_한_줄을_남긴다(monkeypatch, caplog):
    def run(module, _session):
        broken = iter([RedisError("down"), 0, 0])

        def pttl(_key):
            value = next(broken)
            if isinstance(value, Exception):
                raise value
            return value

        pipe = SimpleNamespace(incr=lambda *_: None, pexpire=lambda *_: None, execute=lambda: [1])
        budget = module.RedisChannelBudget(SimpleNamespace(pttl=pttl, pipeline=lambda **_k: pipe),
                                           clock=lambda: 100.0)
        return [budget.acquire("LAHOM", "messages") for _ in range(3)]

    both(monkeypatch, caplog, "read_budget", run)


# ── 빠른 길 ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize("found", [False, True])
def test_앞_차례를_못_바꾸면_넘어가는_것이_같다(monkeypatch, caplog, found):
    def run(module, session):
        turn = SimpleNamespace(message_id="m1", state=module.STATE_POSTED, message_at=None, id=1,
                               memo_message_id="memo")
        session.get = lambda *_a, **_k: SimpleNamespace() if found else None
        removed = []
        module._supersede(session, module.TickResult(outcome="ran"),
                          {"c1": SimpleNamespace(last_user_message_id="m2", last_answer_at=None)}, {"c1": [turn]},
                          now=NOW, stop=SimpleNamespace(check=lambda: None),
                          memo_remover=lambda *a: removed.append(a))
        return removed

    both(monkeypatch, caplog, "realtime", run,
         lambda module, log: {"_write_one": lambda _session, _write, _result, counter: log.append(counter)})


@pytest.mark.parametrize("code", ["SKIP_STALE", "SKIP_HUMAN_REPLIED"])
def test_닫을_때_가림이_새면_초안_없이_닫는다(monkeypatch, caplog, code):
    def run(module, session):
        turn_pass = module._RealtimePass.__new__(module._RealtimePass)
        closed = []

        def close(_row, why, masked, codes):
            closed.append((why == getattr(module, code), masked, list(codes)))
            if masked is not None:
                raise module.MaskLeak({"phone": 1})

        summary = SimpleNamespace(superseded=0, staff_replied=0)
        turn_pass.__dict__.update(stop=SimpleNamespace(check=lambda: None), session=session, summary=summary,
                                  _close=close)
        answer = turn_pass.skip(SimpleNamespace(chat_id="c1"), getattr(module, code), codes=("k",), masked="가린 글")
        return [answer, closed, summary.superseded, summary.staff_replied]

    both(monkeypatch, caplog, "realtime", run)


# ── 실행기 ────────────────────────────────────────────────────────────────
def test_실행기_처음_준비가_같다(monkeypatch, caplog):
    def run(module, _session):
        seen = []
        monkeypatch.setattr(module, "add_global_event_processor", lambda fn: seen.append(fn.__name__))
        module.install_sentry_privacy()
        monkeypatch.setattr(module, "signal", SimpleNamespace(SIGINT=2, signal=lambda sig, _fn: seen.append(sig)))
        module.install_signal_handlers(lambda *_: None)
        return plain(seen)

    both(monkeypatch, caplog, "runner_support", run)


def test_신호를_못_걸면_같은_글을_남긴다(monkeypatch, caplog):
    def run(module, _session):
        monkeypatch.setattr(module, "signal", SimpleNamespace(SIGTERM=15, signal=boom(ValueError("안 됨"))))
        module.install_signal_handlers(lambda *_: None)

    both(monkeypatch, caplog, "runner_support", run)


# ── 관리 판 ───────────────────────────────────────────────────────────────
_PANEL_NEW = "foms.areas.assistant.routes.panel_api"
_BROKEN = [
    ("save_settings", "POST", "/api/admin/cs-agent/settings", {"json": {"values": {}, "expected_version": 0}}),
    ("missing_products", "GET", "/api/admin/cs-agent/missing-products", {}),
]


@pytest.mark.parametrize("name, method, path, extra", _BROKEN, ids=[row[0] for row in _BROKEN])
def test_관리_판이_저장소_오류에_같은_답을_준다(ask, sign_in, monkeypatch, caplog, name, method, path, extra):
    import importlib

    from sqlalchemy.exc import OperationalError

    sign_in(("ADMIN", None))
    for module_name in ("foms.api.admin.cs_agent", _PANEL_NEW):
        module = importlib.import_module(module_name)
        monkeypatch.setattr(module, "read_catalog", lambda: SimpleNamespace(products=[]))
        monkeypatch.setattr(module, name, boom(OperationalError("select", {}, Exception("down"))))
    got = []
    for side in ("old", "new"):
        caplog.clear()
        response = answer(ask(side, method, path, **dict(extra)))
        got.append((response, [one.getMessage() for one in caplog.records if one.getMessage().startswith("[CS 관리]")]))
    assert got[0] == got[1]
    assert got[1][0][0] == 500 and got[1][1]
