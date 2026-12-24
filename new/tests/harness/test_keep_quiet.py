"""훅은 무엇이 들어와도 조용히 끝난다. 훅이 죽으면 하던 일이 멈추고, 훅이 무거우면 명령마다 느려진다."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from collections.abc import Callable, Iterator
from typing import Any

import pytest

from keep_support import (  # noqa: F401 — env 는 시험 준비물
    REPO, SID, env, faults, given, judge_run, keep, merge_note, ol, rows, say, words,
)

MERGED = {"tool_input": {"command": "gh pr merge 12 --merge"}, "tool_response": {"stdout": "MERGED", "stderr": "", "interrupted": False}}
HOOKS: dict[str, tuple[Callable[[Any], Any], dict[str, Any]]] = {
    "말씀 적기": (words.record_prompt, given("prompt_owner")),
    "답 적기": (words.record_answer, given("prompt_ask_post_picked")),
    "압축 뒤 말씀": (words.inject, given("compact_main")),
    "고치는 일꾼의 말씀": (words.inject, given("agent_start", agent_type="fixer")),
    "판정 시작": (judge_run.start_context, given("agent_start", agent_type=judge_run.JUDGE)),
    "판정 중 압축": (judge_run.start_context, given("compact_worker", agent_type=judge_run.JUDGE)),
    "판정 끝": (judge_run.finish, given("judge_stop_items")),
    "병합 뒤": (merge_note.note, given("edit_bash_post", **MERGED)),
}
ODD = [None, True, 5, -1.5, "", "글", "\ud800", "가\x00나", [], ["글", None, 5, ["\ud800"]], {}, {"questions": 5}, {"answers": {"물음": {}}}]


def spots(value: Any, path: tuple = ()) -> Iterator[tuple]:
    """훅 입력 안의 모든 자리."""
    inside = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, one in inside:
        yield (*path, key)
        yield from spots(one, (*path, key))


def with_odd(payload: dict[str, Any], path: tuple, odd: Any) -> dict[str, Any]:
    """`payload` 의 한 자리만 `odd` 로 바꾼 사본."""
    changed = copy.deepcopy(payload)
    at = changed
    for key in path[:-1]:
        at = at[key]
    at[path[-1]] = odd
    return changed


def check(name: str, out: Any) -> None:
    """돌려준 값이 약속한 모양이고, 훅이 그대로 찍을 수 있는 글인가."""
    if name == "말씀 적기":
        assert out is None
    elif name == "판정 끝":
        assert out is None or out == {"decision": "block", "reason": judge_run.SEND_BACK}
    else:
        assert isinstance(out, str) and len(out) <= 10_000
    json.dumps(out, ensure_ascii=False).encode("utf-8")


@pytest.mark.parametrize("name", HOOKS)
def test_any_part_of_the_input_may_be_odd(env, name, tmp_path):
    """입력의 한 자리씩을 이상한 값으로 바꿔 모두 넣어 본다. 장부는 성하고, 장부 폴더 밖에는 아무것도 생기지 않는다."""
    hook, payload = HOOKS[name]
    say("단추는 오른쪽에 두세요")
    before = {p.name for p in tmp_path.iterdir()}
    for path in spots(payload):
        for odd in ODD:
            check(name, hook(with_odd(payload, path, odd)))
    assert rows()[0]["text"] == "단추는 오른쪽에 두세요"
    assert {p.name for p in tmp_path.iterdir()} == before and {p.name for p in env.root.iterdir()} <= {"_sessions", "_heads", "_log"}
    # 이상한 값 때문에 삼킨 고장은 하나뿐이다. 질문 창 결과의 모양을 모르면 답이 없었다고 하지 않고 고장으로 적는다.
    assert set(faults()) == ({("record_answer", "ValueError: 질문 창 결과에 answers 칸이 없습니다")} if name == "답 적기" else set())


@pytest.mark.parametrize("payload", [None, True, 5, "글", "\ud800", [], [{}], {}, {"session_id": None}, {"session_id": 5}, {"session_id": ""},
                                     {"session_id": "../../밖"}, {"session_id": "a/b"}, {"session_id": "a\\b"}, {"session_id": "C:"}, {"session_id": ".."},
                                     {"session_id": "a" * 81}, {"session_id": "a\n"}, {"session_id": [SID]}])
def test_without_a_window_nothing_is_written(env, payload):
    """창 번호가 없거나 폴더 이름으로 쓸 수 없으면 아무것도 하지 않는다."""
    for name, (hook, good) in HOOKS.items():
        full = {**good, **payload} if isinstance(payload, dict) and payload else payload
        assert hook(full) in (None, ""), name
    assert not env.root.exists()


def test_a_root_that_is_not_a_folder(env):
    """장부를 둘 수 없어도 하던 일은 이어진다. 못 적은 판정을 되돌리지 않고, 못 적은 병합을 알리지 않는다."""
    env.root.write_text("폴더 자리에 있는 파일", encoding="utf-8")
    for name, (hook, payload) in HOOKS.items():
        check(name, hook(payload))
    assert words.inject(HOOKS["압축 뒤 말씀"][1]) == merge_note.note(HOOKS["병합 뒤"][1]) == ""
    assert judge_run.finish({**HOOKS["판정 끝"][1], "last_assistant_message": "결과 덩어리가 없는 보고"}) is None
    assert env.root.read_text(encoding="utf-8") == "폴더 자리에 있는 파일"


def test_ledgers_that_cannot_be_opened(env):
    """장부 자리에 폴더가 있어 열 수 없으면 까닭을 적고 조용히 끝난다."""
    for path in (words.owner_file(SID), judge_run.judge_file(SID)):
        path.mkdir(parents=True)
    for name, (hook, payload) in HOOKS.items():
        check(name, hook(payload))
    assert {where for where, _ in faults()} == {"record_prompt", "record_answer", "inject", "judge_start", "start_context", "finish", "merge_note"}


def test_a_deeply_nested_transcript_and_result(env, tmp_path):
    """끝없이 겹친 글은 푸는 중에 `RecursionError` 가 난다. 그 줄만 건너뛴다."""
    deep = "[" * 200_000
    chat = tmp_path / "agent.jsonl"
    chat.write_text(f'{deep}\n{{"type":"assistant","message":{{"content":{deep}\n', encoding="utf-8")
    stop = given("judge_stop_items", last_assistant_message=f'```judge-json\n{{"items": {deep}\n```', agent_transcript_path=str(chat))
    assert judge_run.finish(stop) == {"decision": "block", "reason": judge_run.SEND_BACK}
    assert words.record_answer(given("prompt_ask_post_picked", tool_response=deep)) == ""
    assert [where for where, _ in faults()] == ["record_answer"]


def test_the_hooks_stay_light():
    """셸 명령마다 뜨는 훅이라, 무거운 모듈은 쓸 때만 불러온다. 맨 위로 올리면 여기서 떨어진다."""
    heavy = ("tempfile", "argparse", "dataclasses", "_hashlib", "subprocess", "shutil", "guard_policy", "session_commit_ledger", "push_followup",
             "order_ledger_keep", "keep_report")
    code = (f"import sys\nsys.path[:0] = [{str(REPO / '.claude' / 'hooks')!r}, {str(REPO / 'tools' / 'harness')!r}]\n"
            "from keep import judge_run, merge_note, words\n"
            f"print(','.join(name for name in {heavy!r} if name in sys.modules))\n")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, encoding="utf-8", timeout=60)
    assert (done.returncode, done.stdout.strip(), done.stderr) == (0, "", "")


def test_the_log_cannot_break_a_hook(env, monkeypatch):
    """고장을 적다가 또 고장이 나도 밖으로 나오지 않는다."""
    def full(*_: Any) -> None:
        raise OSError("디스크가 가득 찼습니다")

    monkeypatch.setattr(keep, "append_line", full)
    monkeypatch.setattr(ol, "append_planned", full)
    for name, (hook, payload) in HOOKS.items():
        check(name, hook(payload))
    assert not keep.log_file().exists()
