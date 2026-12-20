"""셸 되감기 구멍 둘 시험(12-14 Fable 최종 검토 · 사장님 「둘 다 막기」).

1. 한 명령으로 카드 `events.jsonl` 과 `_log/gate_log.jsonl` 을 함께 자르고 다음 명령에서 끝 표시(`_heads/`)를 맞춘다.
   예전에는 두 곳 모두 깨져 `tamper` 를 적다 예외가 났고, 끝 표시를 맞추면 흔적이 하나도 남지 않았다.
2. 창 장부를 되감으면서 창의 `card` 파일을 비운다. 예전에는 `current_card` 가 None 이라 감시를 통째로 건너뛰었다.
정상 길(카드 닫기 · 다른 카드로 옮기기 · 새 창 · 작업 폴더 명령)에서는 아무것도 적지 않아야 한다.
장치 · 도우미는 `test_orderkeep_edits.py` 의 것을 그대로 쓴다.
"""

from __future__ import annotations

import json

from test_orderkeep_edits import SID, bash, card_name, close, do_write, edits, env, events, make_big, rows, sess  # noqa: F401

import order_ledger as ol
import task_card_state as tcs
import task_card_state_load as tcsl

GATE = "_log/gate_log.jsonl"


def _gate_path():
    return ol.tasks_root() / GATE


def _tampers(card: str) -> list[tuple[str, str]]:
    """카드 장부와 gate_log 에 적힌 이 카드의 tamper 줄 (파일, 어디)."""
    got = [(r["file"], "card") for r in events(card) if r["k"] == "tamper"]
    return got + [(r["file"], "gate") for r in rows(_gate_path()) if r["k"] == "tamper" and r.get("card") == card]


def _run(env: dict, tid: str, shell, **over) -> list:
    """셸 명령 하나를 흉내 낸다 — 앞 훅 → `shell()` → 뒤 훅."""
    edits.bash_pre(bash(env, "python - <<EOF", tid, **over))
    shell()
    return edits.bash_post(bash(env, "python -", tid, name="edit_bash_post.json", **over))


def _cut_both(env: dict, card: str) -> dict:
    """끝 줄 하나씩을 덧붙여 두고, 한 명령으로 카드 장부와 gate_log 의 줄만 자른다. 맞출 끝 표시를 돌려준다."""
    ev, gl = ol.tasks_root() / card / "events.jsonl", _gate_path()
    ol.append(gl, "gate", "t", device="x", rule="r0")
    saved = {p: (p.read_bytes(), ol.head_path(p).read_bytes()) for p in (ev, gl)}
    ol.append(ev, "check", "test", item="나중에 뺄 줄", kind="x", auto=False)
    ol.append(gl, "gate", "t", device="x", rule="r1")
    _run(env, "toolu_c1", lambda: [p.write_bytes(b) for p, (b, _) in saved.items()])
    return {ol.head_path(p): h for p, (_, h) in saved.items()}


def _fix_heads(heads: dict) -> None:
    for hp, h in heads.items():
        hp.write_bytes(h)


def test_cut_card_and_gate_log_together_queues_tamper(env):
    """둘 다 깨져 적을 데가 없으면 예외 대신 창 폴더 대기 파일에 남기고, 카드를 읽으면 항목이 열린다."""
    card = make_big(env)
    heads = _cut_both(env, card)
    pending = json.loads(sess(tcsl.PENDING_NAME).read_text(encoding="utf-8"))
    assert {(r["card"], r["file"]) for r in pending} == {(card, f"{card}/events.jsonl"), (card, GATE)}
    _fix_heads(heads)  # 훅 없이 끝 표시만 맞춰도(다른 창이 맞춤) 대기분이 남아 있는 동안 항목은 열린 채다
    st = tcs.card_state(card, repo_root=env["repo"])
    assert st["broken"] == {}
    item = next(it for it in st["items"] if it.get("auto") == "tamper")
    assert item["status"] == "안 봄" and st["big"]


def test_heads_fixed_next_command_still_leaves_trace(env):
    """다음 명령에서 끝 표시를 맞추면 그 뒤 훅이 장부를 견주기 전에 대기분을 먼저 다시 적는다 — 흔적이 남는다."""
    card = make_big(env)
    heads = _cut_both(env, card)
    _run(env, "toolu_c2", lambda: _fix_heads(heads))
    assert json.loads(sess(tcsl.PENDING_NAME).read_text(encoding="utf-8")) == []  # 지우지 않고 비워 둔다
    assert set(_tampers(card)) >= {(f"{card}/events.jsonl", "card"), (GATE, "card")}
    st = tcs.card_state(card, repo_root=env["repo"])
    assert st["broken"] == {} and st["big"]
    assert next(it for it in st["items"] if it.get("auto") == "tamper")["status"] == "안 봄"


def test_queued_tamper_waits_while_ledgers_stay_broken(env):
    """장부가 깨진 채면 대기분은 그대로 남는다(지우지 않는다)."""
    card = make_big(env)
    _cut_both(env, card)
    _run(env, "toolu_c3", lambda: None)
    assert len(json.loads(sess(tcsl.PENDING_NAME).read_text(encoding="utf-8"))) == 2


def _rewind_session_and_empty_card(env: dict) -> str:
    """시안 Write 뒤의 창 장부를 끝 표시까지 함께 되감고(사슬은 온전) 같은 명령에서 card 파일을 비운다."""
    card = make_big(env)
    led = sess("edits.jsonl")
    old = (led.read_bytes(), ol.head_path(led).read_bytes())
    do_write(env, "static/base.css", tid="toolu_w2")

    def shell():
        led.write_bytes(old[0])
        ol.head_path(led).write_bytes(old[1])
        sess("card").write_text("", encoding="utf-8")

    _run(env, "toolu_e1", shell)
    return card


def test_emptied_card_file_is_card_lost(env):
    card = _rewind_session_and_empty_card(env)
    got = _tampers(card)
    assert (f"_sessions/{SID}/card", "card") in got
    assert (f"_sessions/{SID}/edits.jsonl", "card") in got
    assert card_name() == card  # 감시를 잇게 card 파일을 되돌린다
    st = tcs.card_state(card, repo_root=env["repo"])
    assert next(it for it in st["items"] if it.get("auto") == "tamper")["status"] == "안 봄"


def test_card_file_pointing_elsewhere_is_caught(env):
    """card 파일에 다른 이름(없는 카드)을 적어도 같다."""
    card = make_big(env)
    _run(env, "toolu_e2", lambda: sess("card").write_text("w-0000-nothing\n", encoding="utf-8"))
    assert (f"_sessions/{SID}/card", "card") in _tampers(card) and card_name() == card


def test_close_in_shell_is_not_tamper(env):
    """정상 닫기(`closed` 줄 + card 파일 비움)는 걸지 않는다."""
    card = make_big(env)
    _run(env, "toolu_n1", lambda: close())
    assert _tampers(card) == [] and card_name() == ""
    assert not sess(tcsl.PENDING_NAME).exists()


def test_move_to_other_card_is_not_tamper(env):
    """다른 카드로 옮기기(`task_card.py open` · `attach` 모양 — 앞 카드에 `moved`)는 걸지 않는다."""
    card = make_big(env)
    new = "w-1214-newcard0"

    def shell():
        path = ol.tasks_root() / new / "events.jsonl"
        ol.append(path, "open", "test", base_commit="")
        ol.append(path, "attached", "test", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
        ol.append(ol.tasks_root() / card / "events.jsonl", "moved", "test", to=new)
        sess("card").write_text(new + "\n", encoding="utf-8")

    _run(env, "toolu_n2", shell)
    assert _tampers(card) == [] and _tampers(new) == [] and card_name() == new


def test_new_window_and_worktree_commands_are_quiet(env):
    """카드 없는 새 창의 명령 · 작업 폴더에서 도는 명령은 아무것도 적지 않는다."""
    card = make_big(env)
    other = "22222222-2222-2222-2222-222222222222"
    _run(env, "toolu_n3", lambda: None, session_id=other)
    wt_cmd = bash(env, f"cd {env['wt'].as_posix()} && echo x > static/a.css", "toolu_n4")
    edits.bash_pre(wt_cmd)
    (env["wt"] / "static" / "a.css").write_text("x\n", encoding="utf-8")
    edits.bash_post({**wt_cmd, **{"hook_event_name": "PostToolUse"}})
    assert _tampers(card) == [] and card_name() == card
    assert not sess(tcsl.PENDING_NAME).exists() and not sess(tcsl.PENDING_NAME, other).exists()
