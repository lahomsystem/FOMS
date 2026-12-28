# smoke-select: doc-guard
"""일꾼 정의 넷(`.claude/agents`)이 '지시 지키기' 장치와 맞물리는지 본다."""
from __future__ import annotations

import json
import re

import pytest

from keep_support import REPO, judge_run

KOREAN = ("한글로 내보내는 글은 전부(대화 답 · 질문 창 · 화면 글 · 알림 · 문서) 한글을 가장 잘 쓰는 한국 원어민(한글 마스터)의 말로 쓴다. "
          "한국 사람이 평소에 하는 말인지 소리 내어 읽어 보고, 번역 투 · 토막 난 말 · 만든 사람만 아는 낱말이 있으면 다시 쓴다.")
SCREEN = re.compile(r"코드 주석(?:이나| ·) 설계서 낱말을 화면 글로 옮기지 않는다\. 화면 글은 `ui_words\.json` 과 직원이 쓰는 말로 쓴다\.")
FOUR = ("fixer", "reviewer", "planner", "mockup-judge")


def text(name: str) -> str:
    return (REPO / ".claude" / "agents" / f"{name}.md").read_text(encoding="utf-8")


def front(name: str) -> dict[str, str]:
    pairs = (line.partition(":") for line in text(name).split("---", 2)[1].strip().splitlines())
    return {key.strip(): value.strip() for key, _, value in pairs}


@pytest.mark.parametrize("name", FOUR)
def test_the_lines_every_worker_has(name):
    assert KOREAN in text(name)
    assert SCREEN.search(text(name))
    assert not re.search("[\u4e00-\u9fff]", text(name))


@pytest.mark.parametrize("name", FOUR)
def test_nothing_of_the_old_device_is_left(name):
    assert not re.search(r"작업 카드|task_card|label-json|\[판정 <", text(name))


@pytest.mark.parametrize("name", ("fixer", "reviewer", "planner"))
def test_workers_keep_the_words_and_open_the_mockup_first(name):
    assert "맡은 일에 해당하는 말씀을 글자 그대로 지키고" in text(name)
    assert "시안 경로가 있으면 그 파일부터 연다" in text(name)


def test_one_screen_goes_to_one_worker():
    assert "한 화면은 한 일꾼에게 준다" in text("planner")


def test_the_judge_cannot_change_files():
    head = front("mockup-judge")
    assert head["name"] == judge_run.JUDGE  # 훅은 이 이름으로 판정 일꾼을 알아본다
    assert {tool.strip() for tool in head["tools"].split(",")} == {"Read", "Grep", "Glob", "Bash"}
    assert "사진과 임시 파일은 scratchpad 에만 둔다" in text("mockup-judge")


def test_the_shape_the_judge_is_told_is_the_shape_the_hook_reads():
    shown = re.search(r"```judge-json\n(.*?)```", text("mockup-judge"), re.S)
    assert shown
    block = json.loads(shown.group(1))
    assert set(block) == {"items", "broken", "looked"}
    assert set(block["items"][0]) >= {"n", "said", "result", "why", "where"}
    assert set(block["broken"][0]) >= {"what", "where", "how"}
    assert block["items"][0]["result"].split("|") == [judge_run.GOOD, judge_run.BAD, judge_run.UNSEEN]
    assert "[판정할 것]" in text("mockup-judge") and judge_run.HEAD.startswith("[판정할 것]")
