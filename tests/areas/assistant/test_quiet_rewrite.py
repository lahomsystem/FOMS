"""다시 쓰기의 드문 갈래(꺼짐 · 읽기 실패 · 두뇌 거절 · 올리기 실패)를 옛 함수와 새 함수에 똑같이 태워 견준다.

데이터베이스 대신 부른 차례를 적는 가짜를 쓴다. 채널톡 · 두뇌는 부르지 않는다.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.areas.assistant.test_quiet_learning import NOW, boom, both, note

LINE = SimpleNamespace(meta=SimpleNamespace(message_id="memo1", is_private=True), text="메모 글")
ROW = SimpleNamespace(chat_id="chat1", rewrite_note_masked="더 짧게", memo_message_id="memo1", quote_lines=None,
                      brand="LAHOM", last_user_message_id="u1")


def _database(session, log, *, rowcount=0, ids=(), row=ROW):
    """부른 문장의 값만 적는 가짜 데이터베이스."""
    def execute(statement):
        values = {key: str(value) for key, value in statement.compile().params.items()}
        log.append(("execute", sorted(values.items())))
        return SimpleNamespace(rowcount=rowcount)

    session.execute, session.scalars, session.get = execute, lambda _stmt: list(ids), lambda *_a, **_k: row
    return session


# ── 요청을 차례대로 집기 ──────────────────────────────────────────────────
@pytest.mark.parametrize("ids, expired, claimed, fails", [
    ((), 0, True, False), ((), 2, True, False), ((7,), 0, False, False), ((7, 8), 1, True, False),
    ((7,), 0, True, True),
])
def test_run_rewrites_claims_counts_and_gives_up(monkeypatch, caplog, ids, expired, claimed, fails):
    logs = []

    def stubs(module, log):
        logs.append(log)
        one = boom(KeyError("x")) if fails else note(log, "one", "done")
        return {"_claim": note(log, "claim", claimed), "_one": one, "_give_up": note(log, "give_up", "failed"),
                "OpenApiReader": note(log, "reader", "읽개")}

    def run(module, session):
        _database(session, logs[-1], rowcount=expired, ids=ids)
        return module.run_rewrites(session, now=NOW, stop=SimpleNamespace(check=lambda: None, reader_sleep=None),
                                   reader=None, brain=None, poster=None)

    answer = both(monkeypatch, caplog, "rewrite", run, stubs)[0]
    assert answer[0] == ("오류" if fails else "답")


# ── 한 건 다시 쓰기 ───────────────────────────────────────────────────────
def _one_stubs(module, log, case):
    knowledge = SimpleNamespace(spoken_texts=lambda: ("10만 원",), same_values=lambda: (),
                                items=(SimpleNamespace(item_id="k1", text=module.HUMAN_ONLY_MARK),))
    result = SimpleNamespace(refused=case == "refused", handoff=False, staff_note="직원 쪽지", evidence_ids=("k1",),
                             draft="  " if case == "empty" else "새 초안")
    stubs = {"_switch_ready": lambda _s: case != "off", "load_approved": lambda *_a: "지식",
             "with_ontology": lambda *_a: "지식", "with_general_rule": lambda *_a: knowledge,
             "read_settings": lambda *_a, **_k: {}, "lines_from": lambda _v: (), "allowed_from": lambda _v: (),
             "read_lines": lambda *_a: [] if case == "no_memo" else [LINE], "read_medium": lambda *_a: "native",
             "freshness": lambda *_a: "stale_new_message" if case == "stale" else None,
             "memo_draft": lambda _t: "앞 초안", "conversation": lambda _l: (), "stored_photos": lambda *_a: (),
             "DraftRequest": note(log, "request", "요청"), "memo_snippets": lambda _l: (),
             "customer_texts": lambda _l: (),
             "check_draft": lambda *_a, **k: log.append(("check", k["human_only_amounts"]))
             or SimpleNamespace(ok=case != "bad_check"),
             "_give_up": note(log, "give_up", "failed"), "_post": note(log, "post", "done")}
    if case == "read_failed":
        stubs["read_lines"] = boom(module.ChannelReadError("x"))
    if case == "bad_request":
        stubs["DraftRequest"] = boom(ValueError("x"))

    def brain(*_a, **_k):
        if case == "not_ready":
            raise module.BrainNotReady("not_ready")
        if case == "mask":
            raise module.MaskLeak({"phone": 1})
        return result

    stubs["brain_for_test"] = brain
    return stubs


@pytest.mark.parametrize("case", ["off", "read_failed", "stale", "no_memo", "bad_request", "not_ready", "mask",
                                  "refused", "empty", "bad_check", "ok"])
def test_one_rewrite_takes_the_same_branch(monkeypatch, caplog, case):
    logs, brains = [], []

    def stubs(module, log):
        logs.append(log)
        patches = _one_stubs(module, log, case)
        brains.append(patches.pop("brain_for_test"))
        return patches

    def run(module, session):
        _database(session, logs[-1])
        return module._one(session, 7, now=NOW, stop=SimpleNamespace(check=lambda: None), reader="읽개",
                           brain=brains[-1], poster=None, daytime=True)

    assert both(monkeypatch, caplog, "rewrite", run, stubs)[0][0] == "답"


# ── 새 메모 올리기 ────────────────────────────────────────────────────────
def _sent(**changes):
    return SimpleNamespace(**{"posted": True, "outcome_unknown": False, "message_id": "msg_1", "verified": True,
                              "reason": None, **changes})


@pytest.mark.parametrize("sent, ready, leaks, done", [
    ({}, False, False, 1), ({"posted": False}, True, False, 1),
    ({"posted": False, "outcome_unknown": True}, True, False, 1), ({"message_id": 3}, True, True, 1),
    ({"verified": False, "reason": "not_private"}, True, False, 1),
    ({"verified": False, "reason": None}, True, False, 1), ({}, True, False, 0), ({}, True, False, 1),
])
def test_posting_the_new_memo_records_the_same(monkeypatch, caplog, sent, ready, leaks, done):
    logs = []

    def stubs(module, log):
        logs.append(log)
        if sent.get("reason") == "not_private":
            sent["reason"] = module.REASON_NOT_PRIVATE
        masked = boom(module.MaskLeak({"phone": 1})) if leaks else lambda text: text
        return {"_switch_ready": lambda _s: ready, "read_settings": lambda *_a, **_k: {"send_button_path": "/x"},
                "memo_text": lambda *_a: "메모", "memo_buttons": lambda *_a, **_k: [], "masked_or_none": masked,
                "set_draft_mode": note(log, "set_mode"), "_alert": note(log, "alert"),
                "_give_up": note(log, "give_up", "failed")}

    def run(module, session):
        _database(session, logs[-1], rowcount=done)
        result = SimpleNamespace(draft="새 초안", staff_note="")
        return module._post(session, 7, "chat1", result, now=NOW, reader="읽개",
                            poster=lambda *_a, **_k: _sent(**sent))

    assert both(monkeypatch, caplog, "rewrite", run, stubs)[0][0] == "답"
