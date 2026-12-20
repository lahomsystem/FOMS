"""셸 되감기 감시의 빈틈 시험(12-14 Fable 검토 3차) — 훅 쪽.

한 명령으로 닫고 card 파일을 열린 남의 카드로 바꾸기 · 이 창이 다시 연 카드를 셸이 놓기 · 대기 파일을 `[]` 로 덮기 ·
`_closed_since` 의 같은 초 경계 · flush 가 못 옮긴 줄을 남기는지 · 같은 초 경계(`_tamper_fields` · `_then`) · `_pruned`.
장치 · 도우미는 `test_orderkeep_edits.py` 와 `test_orderkeep_tamper_rewind_holes.py` 의 것을 쓴다.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path

from test_orderkeep_edits import OTHER, SID, card_name, close, do_write, edits, edits_bash, env, events, make_big, sess  # noqa: F401
from test_orderkeep_tamper_rewind_holes import _gate_path, _run, _tampers

import order_ledger as ol
import order_ledger_checks as chk
import task_card_items as tci
import task_card_state_load as tcsl
from orderkeep import edits_tamper as et

OLD = "0ld0ld00-aaaa-bbbb-cccc-000000000009"
PENDING = f"_sessions/{SID}/{tcsl.PENDING_NAME}"
CARD_FILE = f"_sessions/{SID}/card"
STARTS = {"owner": 1, "edits": 1, "state": 1}


def _other_open(name: str = "w-1214-otheropen") -> str:
    path = ol.tasks_root() / name / "events.jsonl"
    ol.append(path, "open", "test", base_commit="")
    ol.append(path, "attached", "test", session=OTHER, starts=STARTS)
    return name


def test_current_card_needs_this_window_attached(env):
    """card 파일이 열린 남의 카드를 가리키면 이 창의 카드가 아니다. 깨진 카드는 그대로 붙은 채로 본다."""
    card = make_big(env)
    other = _other_open()
    sess("card").write_text(other + "\n", encoding="utf-8")
    assert edits.current_card(SID) is None and edits.current_card(OTHER) is None  # OTHER 의 card 파일은 비었다
    sess("card", OTHER).parent.mkdir(parents=True, exist_ok=True)
    sess("card", OTHER).write_text(other + "\n", encoding="utf-8")
    assert edits.current_card(OTHER) == other  # 남의 창 번호로 불러도(`compact.prev_card`) 그 창이 붙었으면 낸다
    sess("card").write_text(card + "\n", encoding="utf-8")
    assert edits.current_card(SID) == card
    ol.head_path(ol.tasks_root() / card / "events.jsonl").unlink()
    assert edits.current_card(SID) == card


def test_close_and_swap_to_other_open_card_in_one_command_reopens_own(env):
    """한 명령으로 이 카드를 닫고 card 파일을 열린 남의 카드로 바꿔도, 다음 고치기는 남의 카드에 붙지 않고
    이 창의 카드를 다시 연다(같은 턴) — `reopened` 줄에 이 창 번호가 남는다."""
    card = make_big(env)
    other = _other_open()

    def shell():
        close()
        sess("card").write_text(other + "\n", encoding="utf-8")

    _run(env, "toolu_r3a", shell)
    assert edits.current_card(SID) is None
    do_write(env, "foms/x_after.py", tid="toolu_r3a_w")
    assert card_name() == card and events(card)[-1]["k"] == "reopened"
    assert [r.get("session") for r in events(card) if r["k"] == "reopened"] == [SID]
    assert [r["session"] for r in events(other) if r["k"] == "attached"] == [OTHER]


def test_shell_dropping_card_this_window_reopened_is_tamper(env):
    """이 창이 닫았다가 다시 연 카드(`reopened` 에 이 창 번호)를 셸이 놓으면 봐주지 않는다 — 되돌리고 tamper 를 적는다."""
    card = make_big(env)

    def shell():
        close()
        assert edits.ensure_card(SID, env["repo"]) == card  # 같은 턴의 다음 고치기가 다시 연다
        sess("card").write_text("", encoding="utf-8")

    _run(env, "toolu_r3b", shell)
    assert (CARD_FILE, "card") in _tampers(card) and card_name() == card


def test_other_window_reopen_with_session_is_not_tamper(env):
    """다른 창이 닫고 다시 연 것(`reopened` 에 그 창 번호)은 여전히 걸지 않는다."""
    card = make_big(env)

    def shell():
        close()
        ol.append(ol.tasks_root() / card / "events.jsonl", "reopened", "test", session=OTHER)

    _run(env, "toolu_r3c", shell)
    assert _tampers(card) == []


def _closed_ts(card: str) -> float:
    row = [r for r in events(card) if r["k"] == "closed"][-1]
    return datetime.fromisoformat(row["t"]).timestamp()


def test_closed_before_record_is_not_forgiven_same_second_is(env):
    """앞 기록보다 앞선 `closed` 는 봐주지 않고, 같은 초의 `closed` 는 봐준다(`>= int(start)`)."""
    card = make_big(env)
    close()
    ol.append(ol.tasks_root() / card / "events.jsonl", "reopened", "test")
    ts = _closed_ts(card)
    assert et.card_dropped(SID, {"card": card, "t": ts + 0.9}) is None
    assert et.card_dropped(SID, {"card": card, "t": ts + 1}) == card
    assert et.card_dropped(SID, {"card": card, "t": time.time() + 5}) == card


def _queue(card: str, *files: str) -> None:
    et._save(SID, [{"card": card, "file": f, "why": "q", "t": ol.now_kst()} for f in files])


def test_shell_emptying_pending_file_is_tamper(env):
    """대기 파일을 셸이 `[]` 로 덮으면(앞 기록의 줄 수보다 줄면) '셸이 장부를 건드림'이다."""
    card = make_big(env)
    _queue(card, "x/queued")
    _run(env, "toolu_r5", lambda: sess(tcsl.PENDING_NAME).write_text("[]", encoding="utf-8"))
    assert (PENDING, "card") in _tampers(card) and ("x/queued", "card") not in _tampers(card)


def test_shell_rewriting_pending_card_field_is_tamper(env):
    """줄 수는 그대로 두고 `card` 칸만 바꿔 줄을 버리게 해도(지문이 달라짐) '셸이 장부를 건드림'이다."""
    card = make_big(env)
    _queue(card, "x/queued")
    path = sess(tcsl.PENDING_NAME)

    def shell():
        rows = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps([{**rows[0], "card": "w-1214-nothere"}]), encoding="utf-8")

    _run(env, "toolu_r5c", shell)
    got = [r for r in events(card) if r["k"] == "tamper"]
    assert [(r["file"], r["why"]) for r in got] == [(PENDING, "아직 장부에 못 옮긴 tamper 기록이 바뀌었습니다")]


def test_pending_fingerprint_is_compared_only_with_a_mark(env):
    """앞 기록에 지문이 없거나(옛 기록) 뒤로 보낸 명령이면 견주지 않는다. 훅이 옮긴 뒤에는 지문을 새로 적는다."""
    card = make_big(env)
    et._save(SID, [])
    rec = {"card": card, "pending_n": 0, "pending_sig": et.pending_sig(SID)}
    assert et.flush(SID, card, rec) == [] and rec["pending_sig"] == et.pending_sig(SID)
    sess(tcsl.PENDING_NAME).write_text("[ ]", encoding="utf-8")
    assert [r["file"] for r in et.flush(SID, card, dict(rec))] == [PENDING]
    assert et.flush(SID, card, {**rec, "pending_sig": ""}) == []
    assert et.flush(SID, card, {**rec, "bg": True}) == []


def test_hook_flushing_pending_file_is_not_tamper(env):
    """훅이 옮기고 덜어 낸 것은(뒤 훅의 flush 두 번 — `bash_post` · `watch_ledgers`) 셸 탓이 아니다."""
    card = make_big(env)
    _queue(card, "x/queued")
    _run(env, "toolu_r5b", lambda: None)
    assert _tampers(card) == [("x/queued", "card")]


def test_background_record_skips_pending_count(env):
    """뒤로 보낸 명령의 앞 기록은 그 사이 다른 훅이 덜어 내므로 줄 수를 견주지 않는다."""
    card = make_big(env)
    et._save(SID, [])
    assert et.flush(SID, card, {"card": card, "pending_n": 3, "bg": True}) == []
    rec = {"card": card, "pending_n": 3}
    assert [r["file"] for r in et.flush(SID, card, rec)] == [PENDING] and rec["pending_n"] == 0


def test_flush_keeps_rows_it_could_not_write(env, monkeypatch):
    """옮기다 못 적은 줄은 버리지 않고 대기 파일에 남긴다."""
    card = make_big(env)
    _queue(card, "x/ok", "x/fail")
    real = et._write

    def write(sid, row):
        if row["file"] == "x/fail":
            raise ol.LedgerError("못 적음")
        return real(sid, row)

    monkeypatch.setattr(et, "_write", write)
    assert [r["file"] for r in et.flush(SID, card)] == ["x/ok"]
    assert [r["file"] for r in json.loads(sess(tcsl.PENDING_NAME).read_text(encoding="utf-8"))] == ["x/fail"]


def test_same_second_rows_count_as_after_the_question(env):
    """물음과 같은 초의 줄은 물음 뒤로 친다 — `upto` 에 넣지 않고(`<`), 그때의 카드에서도 뺀다."""
    seen = "2026-12-14T09:00:05+09:00"
    rows = [{"k": "tamper", "n": 3, "t": "2026-12-14T09:00:04+09:00"}, {"k": "tamper", "n": 4, "t": seen},
            {"k": "check", "n": 5, "t": seen}]
    data = tcsl.CardData(name="w-1214-x", repo_root=Path("."), window=3, events=rows,
                         gate_tampers=[{"k": "tamper", "t": seen}])
    assert tci._tamper_fields(data, seen)["upto"] == 3
    then = tci._then(data, seen)
    assert [r["n"] for r in then.events] == [3] and then.gate_tampers == []


def _old_folder(sid: str = OLD) -> Path:
    """60일 넘게 안 쓴 남의 창 폴더(창 장부 · 끝 표시 · 대기 파일)."""
    src = sess("edits.jsonl")
    dst = ol.tasks_root() / "_sessions" / sid / "edits.jsonl"
    dst.parent.mkdir(parents=True)
    shutil.copyfile(src, dst)
    head = ol.head_path(dst)
    head.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ol.head_path(src), head)
    (dst.parent / tcsl.PENDING_NAME).write_text("[]", encoding="utf-8")
    old = time.time() - 70 * 86400
    for p in [*dst.parent.rglob("*"), head]:
        if p.is_file():
            os.utime(p, (old, old))
    return dst


def test_real_prune_of_old_folder_during_bash_is_not_tamper(env):
    """셸 명령 사이에 진짜 `prune` 이 오래된 창 폴더를 치워도 tamper 를 걸지 않는다(`what` 은 폴더 이름뿐)."""
    card = make_big(env)
    dst = _old_folder()
    gone: list[str] = []
    _run(env, "toolu_r7", lambda: gone.extend(chk.prune(60)))
    assert gone == [OLD] and not dst.parent.exists()
    assert _tampers(card) == []


def test_prune_mark_does_not_cover_other_window_folder(env):
    """치운 폴더 이름과 정확히 같아야 한다 — 이름이 다른 창의 대기 파일을 지우면 그대로 건다."""
    card = make_big(env)
    et._save(SID, [])

    def shell():
        ol.append(_gate_path(), "pruned", "t", what=[SID[:8], f"x{SID}"])
        sess(tcsl.PENDING_NAME).unlink()

    _run(env, "toolu_r7b", shell)
    assert (PENDING, "card") in _tampers(card)


def test_card_commands_ignore_card_file_pointing_to_other_open_card(env):
    """카드 명령(`task_card_base._current`) · 카드 읽기(`task_card_read._card_name`)도 훅처럼, card 파일이 이 창이
    안 붙은 열린 카드를 가리키면 카드가 없는 것으로 본다. `--card` 로 고르면 그대로 읽고, 깨진 카드는 붙은 채로 본다."""
    import argparse

    import pytest
    import task_card_base as tcb
    import task_card_read as trc

    mine = argparse.Namespace(card=None)
    card = make_big(env)
    assert tcb._current(SID).name == card and trc._card_name(mine) == card
    other = _other_open()
    sess("card").write_text(other + "\n", encoding="utf-8")
    assert tcb._current(SID) is None
    with pytest.raises(ol.LedgerError):
        trc._card_name(mine)
    assert trc._card_name(argparse.Namespace(card=other)) == other
    ol.head_path(ol.tasks_root() / other / "events.jsonl").unlink()
    assert tcb._current(SID).name == other and trc._card_name(mine) == other
    assert edits.current_card(SID) == other
    sess("card").write_text("w-1214-gone\n", encoding="utf-8")
    assert trc._card_name(mine) == "w-1214-gone"  # 없는 카드는 읽는 쪽이 "없는 카드"로 알린다
