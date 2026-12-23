"""'지시 지키기' 새 장치(`.claude/hooks/keep`) 시험이 함께 쓰는 준비물.

`env` 는 임시 장부 뿌리와 켜 둔 방식 파일을 준다. 진짜 장부 · 진짜 커밋 원장 · 깃허브에는 닿지 않는다.
훅은 예외를 삼키고 조용히 끝난다. 그래서 시험이 `faults()` 로 꺼내 보지 않은 고장이 `keep.log` 에 남아 있으면
`env` 가 그 시험을 떨어뜨린다. 그러지 않으면 엉뚱한 까닭으로 빈 글이 나와도 초록이 된다.
"""
from __future__ import annotations

import json
import os
import sys
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[2]
for _folder in (REPO / ".claude" / "hooks", REPO / "tools" / "harness"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

import keep  # noqa: E402
from keep import judge_run, merge_note, ol, words  # noqa: E402,F401 — 시험이 여기서 가져간다

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "keep"
SID, AGENT = "aaaa1111-0000", "a1b2c3d4e5f6a7b8c"  # 본보기에 적힌 창 번호와 일꾼 번호
ask_github = merge_note.state_on_github             # `env` 가 가짜로 바꾸기 전의 진짜 함수
_NEW = count(1)


@pytest.fixture
def env(tmp_path, monkeypatch):
    """임시 장부(`root`), 방식 파일(`gate`), 메인 폴더로 볼 빈 폴더(`main`). 깃허브는 답하지 않는 것으로 친다."""
    root, gate, main = tmp_path / "_order_tasks", tmp_path / "order_gate.json", tmp_path / "_main"
    main.mkdir()
    gate.write_text('{"mode": "log", "devices": {}}', encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(root))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)  # 깃 훅 안에서 시험을 돌려도 임시 저장소만 본다
    monkeypatch.setattr(ol, "main_root", lambda: main)
    monkeypatch.setattr(merge_note, "state_on_github", lambda pr, seconds: "")
    yield SimpleNamespace(root=root, gate=gate, main=main)
    left = faults()
    assert left == [], f"{left} 시험이 꺼내 보지 않은 훅 고장이 남았습니다"


def given(name: str, **more: Any) -> dict[str, Any]:
    """본보기 `fixtures/keep/<name>.json` 의 훅 입력. `more` 로 준 칸은 덮어쓴다."""
    text = (FIXTURES / f"{name}.json").read_text(encoding="utf-8")
    for mark, value in (("{SID}", SID), ("{REPO}", "C:/DEV/FOMS"), ("{SCRATCH}", "C:/tmp/scratch")):
        text = text.replace(mark, value)
    return {**json.loads(text), **more}


def say(text: str, sid: str = SID) -> None:
    """사장님이 글 하나를 치셨다."""
    words.record_prompt(given("prompt_owner", prompt=text, prompt_id=f"p-{next(_NEW)}", session_id=sid))


def asked(answers: Any, options: tuple[str, ...] = (), **more: Any) -> dict[str, Any]:
    """질문 창을 닫은 훅 입력. `answers` 는 {물음: 고른 글}."""
    boxes = [{"question": q, "options": [{"label": name, "description": "설명"} for name in options]} for q in answers]
    row = {"tool_use_id": f"toolu_ask_{next(_NEW)}", "tool_input": {"questions": boxes},
           "tool_response": {"questions": boxes, "answers": answers}, **more}
    return given("prompt_ask_post_picked", **row)


def answer(q: str, picked: Any, options: tuple[str, ...] = (), sid: str = SID) -> str:
    """질문 창에서 `picked` 를 고르셨다. 훅이 낸 글을 돌려준다."""
    return words.record_answer(asked({q: picked}, options, session_id=sid))


def rows(sid: str = SID) -> list[dict[str, Any]]:
    """말씀 장부의 줄들. 장부가 깨져 있으면 시험이 떨어진다."""
    found, problems = ol.read_checked(words.owner_file(sid))
    assert problems == []
    return found


def log_rows(event: str) -> list[dict[str, Any]]:
    """`keep.log` 에 남은 그 종류의 줄들."""
    return [row for row in keep.read_lines(keep.log_file()) if row.get("e") == event]


def faults() -> list[tuple[str, str]]:
    """훅이 삼킨 고장(자리, 까닭)을 꺼낸다. 꺼낸 줄은 `keep.log` 에서 뺀다."""
    if not keep.log_file().is_file():
        return []
    kept, found = [], []
    for line in keep.log_file().read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("e") == "error":
            found.append((row["where"], row["why"]))
        else:
            kept.append(line)
    keep.log_file().write_text("".join(line + "\n" for line in kept), encoding="utf-8", newline="\n")
    return found


def clock(monkeypatch, stamp: str) -> None:
    """장부와 기록에 적히는 시각을 `stamp` 로 고정한다."""
    monkeypatch.setattr(ol, "now_kst", lambda: stamp)
