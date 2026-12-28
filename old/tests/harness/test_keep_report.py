"""장치를 쓰면서 보는 값을 찍는 보고서(`tools/harness/keep_report.py`)와, 그 재료인 훅에 걸린 시간 기록(`hook_timing.py`)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from itertools import count
from pathlib import Path

import pytest

from keep_support import (  # noqa: F401 — env 는 시험 준비물
    REPO, SID, clock, env, faults, judge_run, keep, merge_note, ol, say, words,
)

import hook_timing
import keep_report

OTHER = "bbbb2222-0000"
WEEK = keep_report.Span(keep.moment("2026-12-20T00:00:00+09:00"), keep.moment("2026-12-27T00:00:00+09:00"))
_NEW = count(1)


@pytest.fixture
def book(env, monkeypatch):
    """12월 20일부터 26일까지의 일을 장부와 대화 기록에 적는 붓."""
    return Book(monkeypatch)


class Book:
    def __init__(self, monkeypatch) -> None:
        self.patch = monkeypatch
        self.chats = Path(os.environ["FOMS_CLAUDE_PROJECTS_DIR"]) / "c--DEV-FOMS"
        self.chats.mkdir(parents=True)

    def say(self, stamp: str, text: str = "단추는 오른쪽에 두세요", sid: str = SID) -> None:
        clock(self.patch, at(stamp))
        say(text, sid)

    def merged(self, stamp: str, pr: str, sid: str = SID) -> None:
        """운영 병합이 확인돼 장부에 적혔다."""
        clock(self.patch, at(stamp))
        words.append(sid, merge_note.BY, lambda rows: [("promoted", {"pr": pr, "upto": 1, "bg": False, "tool_use_id": f"toolu_{next(_NEW)}"})])

    def log(self, stamp: str, event: str, sid: str = SID, **fields) -> None:
        clock(self.patch, at(stamp))
        keep.log(sid, event, **fields)

    def kept(self, stamp: str, sid: str = SID, **fields) -> None:
        """압축 뒤에 말씀을 넣었다."""
        self.log(stamp, "inject", sid, **{"who": "main", "when": "compact", "words": 1, "chars": 300, **fields})

    def judge(self, stamp: str, agent: str, *states: str, sid: str = SID) -> None:
        """판정 일꾼 하나가 남긴 줄들. `states` 는 start · again · ok · none."""
        clock(self.patch, at(stamp))
        for state in states:
            ends = {"k": "end", "state": state} if state in ("ok", "none") else {"k": state}
            keep.append_line(judge_run.judge_file(sid), {"agent": agent, **ends})

    def took(self, stamp: str, *ms: float) -> None:
        """훅 하나마다 걸린 시간."""
        rows = [{"t": at(stamp), "session": SID, "hook": "bash_pre", "ms": one, "run_ms": one, "whole": True} for one in ms]
        write(ol.tasks_root() / "_log" / hook_timing.FILE_NAME, rows)

    def folded(self, stamp: str, sid: str = SID, **more) -> None:
        """대화가 압축됐다."""
        write(self.chats / f"{sid}.jsonl", [{"type": "system", "subtype": "compact_boundary", "isSidechain": False, "content": "Conversation compacted",
                                             "timestamp": utc(stamp), **more}])

    def wrote(self, stamp: str, text: str, sid: str = SID, stop: str = "end_turn", **more) -> None:
        """총괄이 글을 썼다. `stop` 이 end_turn 이면 차례를 마치는 글이고, tool_use 면 도구를 부르기 전의 글이다."""
        tool = [{"type": "tool_use", "name": "Bash", "input": {"command": "echo 허락"}}] if stop == "tool_use" else []
        message = {"role": "assistant", "content": [{"type": "text", "text": text}, *tool], "stop_reason": stop}
        write(self.chats / f"{sid}.jsonl", [{"type": "assistant", "isSidechain": False, "timestamp": utc(stamp), "message": message, **more}])


def at(stamp: str) -> str:
    """`12-24 07:11` 이나 `12-24 07:11:05` → 장부에 적히는 꼴의 한국 시간."""
    return f"2026-{stamp.replace(' ', 'T')}{':00' if stamp.count(':') == 1 else ''}+09:00"


def utc(stamp: str) -> str:
    """대화 기록에 적히는 꼴. 세계 표준시다."""
    return (datetime.fromisoformat(at(stamp)) - timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)


def lines(title: str, span: keep_report.Span = WEEK) -> list[str]:
    """보고서에서 `title` 로 시작하는 줄과, 거기 딸린 들여 쓴 줄들."""
    found: list[str] = []
    for line in keep_report.report(span):
        if line.startswith(title) or (found and line.startswith("  ")):
            found.append(line)
        elif found:
            break
    return found


# ---------------------------------------------------------------- 보고서 전체

def test_before_anything_is_written(env):
    """장부 폴더가 아직 없어도 찍는다. 못 잰 것을 0% 나 100% 로 적지 않는다."""
    assert keep_report.report(WEEK) == [
        "2026-12-20 00:00 ~ 2026-12-27 00:00(한국 시간)",
        "압축 뒤 말씀이 들어간 비율: 장치가 남긴 기록이 없습니다",
        "버려진 판정: 판정이 없었습니다",
        "허락 말씀 없이 올린 병합: 0개(병합 0개 가운데) — 목표 0",
        "허락 이야기를 보고에 적지 않은 병합: 0개(병합 0개 가운데) — 목표 0",
        "훅 고장: 0번",
        "훅에 걸린 시간: 잰 것이 없습니다",
    ]
    assert not env.root.exists()


def test_the_whole_report(book):
    book.say("12-21 09:00")
    book.kept("12-21 10:00")
    book.folded("12-21 10:00")
    book.folded("12-22 10:00")
    book.judge("12-22 11:00", "a1", "start", "ok")
    book.judge("12-22 11:00", "a2", "start", "again", "none")
    book.judge("12-22 11:00", "a3", "start")
    book.merged("12-23 09:00", "12")
    book.wrote("12-23 09:10", "올렸습니다. 허락하신 말씀은 [1] 단추는 오른쪽에 두세요 입니다.")
    book.merged("12-23 10:00", "13")
    book.wrote("12-23 10:10", "허락 말씀 없이 올렸습니다.")
    book.merged("12-24 14:03", "14")
    book.wrote("12-24 14:10", "올렸습니다.")
    book.log("12-24 15:00", "merge", state="wait", pr="15", upto=1, bg=True)
    book.log("12-24 16:00", "error", where="inject", why="OSError: 장부를 열 수 없습니다")
    book.log("12-24 16:30", "broken", why="지문이 맞지 않습니다")
    book.took("12-21 09:00", 100_000, 150_000)
    book.took("12-24 09:00", 1_000_000, 750_000)
    assert keep_report.report(WEEK) == [
        "2026-12-20 00:00 ~ 2026-12-27 00:00(한국 시간)",
        "압축 뒤 말씀이 들어간 비율: 50%(2번 가운데 1번) — 목표 95% 위",
        "버려진 판정: 67%(3개 가운데 2개) — 목표 5% 아래",
        "  - 결과 없이 끝남 1개 · 끝난 기록이 없음(아직 돌고 있거나 중간에 멈춤) 1개",
        "허락 말씀 없이 올린 병합: 1개(병합 3개 가운데) — 목표 0",
        "  - #13 12-23 10:00 창 aaaa1111",
        "허락 이야기를 보고에 적지 않은 병합: 1개(병합 3개 가운데) — 목표 0",
        "  - #14 12-24 14:03 창 aaaa1111",
        "됐는지 확인하지 못한 병합: 1개 — #15(창 aaaa1111)",
        "훅 고장: 1번(inject 1)",
        "  - 가장 최근: 12-24 16:00 inject · OSError: 장부를 열 수 없습니다",
        "깨져서 다시 만든 말씀 장부: 1개",
        "훅에 걸린 시간: 가장 바쁜 날 1,750초(12-24) · 하루 평균 1,000초 · 95%가 1000.00초 안(4번) — 목표 하루 1,800초 아래",
    ]
    assert len(faults()) == 1


# ---------------------------------------------------------------- 압축 뒤 말씀이 들어간 비율

KEPT = "압축 뒤 말씀이 들어간 비율"


def test_every_compaction_counts(book):
    """압축마다 그때 넣은 기록이 있는지 본다. 다른 때나 다른 창에 넣은 것으로 메워지지 않는다."""
    book.say("12-20 09:00")
    book.say("12-20 09:00", sid=OTHER)
    book.kept("12-21 09:59:58")         # 넣은 기록이 압축 줄보다 조금 먼저 적힌다
    book.kept("12-21 09:59:58")         # 훅이 두 번 돌아도
    book.folded("12-21 10:00")
    book.folded("12-21 10:00", OTHER)   # 다른 창의 압축이나
    book.folded("12-21 10:01")          # 뒤의 압축에 넣은 것이 되지는 않는다
    book.folded("12-22 10:00")
    book.kept("12-22 10:01")
    assert lines(KEPT) == [f"{KEPT}: 25%(4번 가운데 1번) — 목표 95% 위"]


@pytest.mark.parametrize("fields", [{"chars": 0}, {"who": "judge"}, {"who": "fixer"}, {"when": "start"}])
def test_what_does_not_count_as_kept(book, fields):
    """빈 글을 냈거나 일꾼에게 넣은 것은 총괄에게 말씀이 들어간 것이 아니다."""
    book.say("12-20 09:00")
    book.kept("12-20 09:30", **fields)
    book.folded("12-20 10:00")
    book.kept("12-20 10:00", **fields)
    assert lines(KEPT) == [f"{KEPT}: 0%(1번 가운데 0번) — 목표 95% 위"]


def test_compactions_that_are_not_ours_to_count(book):
    """장치가 첫 기록을 남기기 전, 첫 말씀이 있기 전, 일꾼 대화, 장부가 없는 창, 기간 밖의 압축은 세지 않는다."""
    book.say("12-21 09:00")
    book.say("12-23 09:00", sid=OTHER)
    book.log("12-22 09:00", "inject", who="fixer", when="start", words=1, chars=300)
    book.folded("12-22 08:59")
    book.folded("12-23 08:59", OTHER)
    book.folded("12-23 10:00", isSidechain=True)
    book.folded("12-23 10:00", "cccc3333-0000")
    book.folded("12-27 00:00")
    assert lines(KEPT) == [f"{KEPT}: 압축이 없었습니다"]
    book.folded("12-22 09:01")
    book.folded("12-23 09:01", OTHER)
    assert lines(KEPT) == [f"{KEPT}: 0%(2번 가운데 0번) — 목표 95% 위"]


def test_the_first_record_is_the_earliest_not_the_topmost(book):
    """두 훅이 함께 적으면 늦은 때의 줄이 먼저 놓이기도 한다."""
    book.say("12-21 09:00")
    book.log("12-21 10:05", "inject", who="fixer", when="start", words=1, chars=300)
    book.kept("12-21 10:00")
    book.folded("12-21 10:00")
    assert lines(KEPT) == [f"{KEPT}: 100%(1번 가운데 1번) — 목표 95% 위"]


def test_rows_without_a_time_are_passed_over(book):
    book.say("12-21 09:00")
    book.log("12-21 10:00", "inject", who="main", when="compact", words=1, chars=300, t=None)
    book.kept("12-21 10:00")
    book.folded("12-21 10:00")
    book.merged("12-21 11:00", "12")
    book.wrote("12-21 11:05", "허락하신 말씀은 [1] 입니다.", timestamp=None)
    assert lines(KEPT) == [f"{KEPT}: 100%(1번 가운데 1번) — 목표 95% 위"] and len(lines(NO_TALK)) == 2


def test_text_that_only_mentions_a_compaction(book):
    """대화 글이나 다른 줄에 `compact_boundary` 라는 낱말이 있어도 압축이 아니다. 깨진 줄은 건너뛴다."""
    book.say("12-21 09:00")
    book.kept("12-21 09:00")
    book.wrote("12-21 10:00", '"compact_boundary" 줄을 셉니다.')
    book.folded("12-21 10:00", type="user")
    with open(book.chats / f"{SID}.jsonl", "a", encoding="utf-8") as fh:
        fh.write('["compact_boundary"]\n{"type":"system","subtype":"compact_boundary","timest\n')
    assert lines(KEPT) == [f"{KEPT}: 압축이 없었습니다"]


# ---------------------------------------------------------------- 버려진 판정

LOST = "버려진 판정"


def test_judges_that_left_a_result(book):
    book.judge("12-22 11:00", "a1", "start", "ok")
    book.judge("12-22 11:00", "a2", "start", "again", "ok")            # 한 번 되돌린 뒤 냈다
    book.judge("12-22 11:00", "a3", "start", "again", "none", "ok")    # 되살려서 냈다
    book.judge("12-22 11:00", "a1", "start", "ok", sid=OTHER)
    assert lines(LOST) == [f"{LOST}: 0%(4개 가운데 0개) — 목표 5% 아래"]


def test_judges_that_left_nothing(book):
    book.judge("12-22 11:00", "a1", "start", "ok")
    book.judge("12-22 11:00", "a1", "start", "again", "none", sid=OTHER)   # 일꾼 번호가 같아도 창이 다르면 다른 판정이다
    book.judge("12-22 11:00", "a2", "start")
    book.judge("12-22 11:00", "a3", "start", "again")
    book.judge("12-19 23:59", "a4", "start")
    assert lines(LOST) == [f"{LOST}: 75%(4개 가운데 3개) — 목표 5% 아래",
                           "  - 결과 없이 끝남 1개 · 끝난 기록이 없음(아직 돌고 있거나 중간에 멈춤) 2개"]


# ---------------------------------------------------------------- 병합 뒤 보고

NO_WORD, NO_TALK = "허락 말씀 없이 올린 병합", "허락 이야기를 보고에 적지 않은 병합"


def told(book: Book, *texts: str) -> tuple[int, int]:
    """#12 를 올린 뒤 `texts` 를 차례로 썼을 때 (허락 말씀 없이 올림, 이야기가 없음)의 수."""
    book.say("12-22 09:00")
    book.merged("12-22 10:00", "12")
    for i, text in enumerate(texts):
        book.wrote(f"12-22 10:{i + 10}", text, stop="tool_use" if i < len(texts) - 1 else "end_turn")
    return len(lines(NO_WORD)) - 1, len(lines(NO_TALK)) - 1


@pytest.mark.parametrize("texts, counted", [
    (["올렸습니다. 허락하신 말씀: [1] 단추는 오른쪽에 두세요"], (0, 0)),
    (["올렸습니다.", "허락하신 말씀은 [1] 입니다."], (0, 0)),             # 여러 글로 나눠 썼다
    (["허락 말씀 없이 올렸습니다."], (1, 0)),
    (["허락\n말씀  없이 올렸습니다"], (1, 0)),                            # 빈칸과 줄바꿈은 보지 않는다
    (["허락하신 말씀을 찾는 중입니다.", "허락 말씀 없이 올렸습니다."], (1, 0)),
    (["올렸습니다."], (0, 1)),
    ([], (0, 1)),
])
def test_what_the_report_after_a_merge_says(book, texts, counted):
    assert told(book, *texts) == counted


def test_only_what_the_manager_wrote_after_the_merge(book):
    """올리기 전의 글, 일꾼의 글, 사장님 말씀, 다른 창의 글에 든 '허락'은 이 병합의 보고가 아니다."""
    book.say("12-22 09:00")
    book.merged("12-22 10:00", "12")
    book.wrote("12-22 09:59", "허락하신 말씀은 [1] 입니다.")
    book.wrote("12-22 10:05", "허락하신 말씀은 [1] 입니다.", isSidechain=True)
    book.wrote("12-22 10:05", "허락하신 말씀은 [1] 입니다.", type="user")
    book.wrote("12-22 10:05", "허락하신 말씀은 [1] 입니다.", sid=OTHER)
    book.wrote("12-22 10:06", "올렸습니다.")
    assert (lines(NO_WORD), lines(NO_TALK)) == (
        [f"{NO_WORD}: 0개(병합 1개 가운데) — 목표 0"],
        [f"{NO_TALK}: 1개(병합 1개 가운데) — 목표 0", "  - #12 12-22 10:00 창 aaaa1111"])


def test_a_report_covers_the_merges_since_the_last_report(book):
    """잇달아 올리고 한 번에 알린 병합들은 그 글을 함께 본다. 보고를 마친 뒤의 병합은 제 보고가 따로 있어야 한다."""
    book.say("12-22 09:00")
    book.merged("12-22 10:00", "12")
    book.wrote("12-22 10:01", "하나 더 올립니다.", stop="tool_use")
    book.merged("12-22 10:02", "13")
    book.wrote("12-22 10:10", "둘 다 올렸습니다. 허락하신 말씀은 [1] 입니다.")
    book.merged("12-22 11:00", "14")
    book.wrote("12-22 11:10", "올렸습니다.")
    book.merged("12-22 12:00", "15")
    book.wrote("12-22 12:10", "허락하신 말씀은 [1] 입니다.")
    assert lines(NO_TALK) == [f"{NO_TALK}: 1개(병합 4개 가운데) — 목표 0", "  - #14 12-22 11:00 창 aaaa1111"]
    assert len(lines(NO_WORD)) == 1


def test_a_period_that_cuts_between_merges(book):
    """기간 밖의 병합은 세지 않지만, 보고가 어느 병합의 것인지 가릴 때는 그 병합도 본다."""
    book.say("12-22 09:00")
    book.merged("12-26 23:00", "12")
    book.wrote("12-26 23:10", "올렸습니다.")
    book.merged("12-27 09:00", "13")
    book.wrote("12-27 09:10", "허락하신 말씀은 [1] 입니다.")
    assert lines(NO_TALK) == [f"{NO_TALK}: 1개(병합 1개 가운데) — 목표 0", "  - #12 12-26 23:00 창 aaaa1111"]


def test_a_long_list_of_merges(book):
    """새것부터 스무 개만 하나씩 적고 나머지는 개수로 적는다. 번호를 모르는 병합도 센다."""
    book.say("12-22 09:00")
    for i in range(21):
        book.merged(f"12-22 10:{i:02}", str(100 + i))
    book.merged("12-23 10:00", "", sid=OTHER)
    found = lines(NO_TALK)
    assert found[:3] == [f"{NO_TALK}: 22개(병합 22개 가운데) — 목표 0", "  - 번호 모름 12-23 10:00 창 bbbb2222", "  - #120 12-22 10:20 창 aaaa1111"]
    assert len(found) == 1 + keep_report.SHOWN + 1 and found[-1] == "  - 그 밖에 2개"


def test_merges_never_confirmed(book):
    """기다리던 병합이 나중에 확인됐거나, 운영이 아닌 곳으로 간 것으로 밝혀졌으면 뺀다. 확인은 창마다 따로다."""
    book.say("12-22 09:00")
    book.say("12-22 09:00", sid=OTHER)
    for pr in ("12", "13", "14", ""):
        book.log("12-22 10:00", "merge", state="wait", pr=pr, upto=1, bg=True)
    book.log("12-22 10:30", "merge", state="other", pr="14", upto=1, bg=True)
    book.log("12-22 10:00", "merge", sid=OTHER, state="wait", pr="12", upto=1, bg=False)
    book.log("12-19 10:00", "merge", state="wait", pr="9", upto=1, bg=False)
    book.merged("12-22 11:00", "12")
    assert lines("됐는지 확인하지 못한 병합") == [
        "됐는지 확인하지 못한 병합: 3개 — 번호 모름(창 aaaa1111) · #13(창 aaaa1111) · #12(창 bbbb2222)"]


# ---------------------------------------------------------------- 훅 고장

def test_faults_from_both_logs(book):
    """새 장치가 삼킨 것과 옛 훅이 적은 것을 함께 센다. 많은 것부터 적고, 가장 최근 것은 까닭까지 적는다."""
    book.log("12-22 10:00", "error", where="inject", why="OSError: 하나")
    clock(book.patch, at("12-22 12:00"))
    ol.log_error("edits", "ValueError: 셋", SID)
    book.log("12-23 09:00", "error", where="merge_note", why="OSError: 둘")
    book.log("12-22 11:00", "error", where="inject", why="OSError: 넷")
    book.log("12-19 11:00", "error", where="inject", why="OSError: 지난주")
    assert lines("훅 고장") == ["훅 고장: 4번(inject 2 · edits 1 · merge_note 1)", "  - 가장 최근: 12-23 09:00 merge_note · OSError: 둘"]
    assert len(faults()) == 4


def test_ledgers_made_again(book):
    for when in ("12-19 10:00", "12-22 10:00", "12-23 10:00"):
        book.log(when, "broken", why="지문이 맞지 않습니다")
    assert lines("깨져서") == ["깨져서 다시 만든 말씀 장부: 2개"]


# ---------------------------------------------------------------- 훅에 걸린 시간

def test_hook_time_by_day(book):
    """하루 합은 한국 날짜로 묶는다. 95% 는 100번 가운데 아흔다섯 번째로 빠른 값이다."""
    book.took("12-21 23:59", *[200] * 50)
    book.took("12-22 00:00", *[400] * 45, *[2_000] * 5)
    book.took("12-19 23:59", 9_000_000)
    book.took("12-27 00:00", 9_000_000)
    assert lines("훅에") == ["훅에 걸린 시간: 가장 바쁜 날 28초(12-22) · 하루 평균 19초 · 95%가 0.40초 안(100번) — 목표 하루 1,800초 아래"]


# ---------------------------------------------------------------- 명령줄

def test_the_last_week_by_default(book, capsys):
    now = datetime.now(ol.KST)
    for days in (6, 8):
        keep.append_line(judge_run.judge_file(SID), {"t": (now - timedelta(days=days)).isoformat(), "k": "start", "agent": f"a{days}"})
    assert keep_report.main([]) == 0
    assert "버려진 판정: 100%(1개 가운데 1개)" in capsys.readouterr().out
    assert keep_report.main(["--days", "9"]) == 0
    assert "버려진 판정: 100%(2개 가운데 2개)" in capsys.readouterr().out


def test_two_days_are_both_counted(book, capsys):
    for when in ("12-20 23:59", "12-21 00:00", "12-22 23:59", "12-23 00:00"):
        book.judge(when, f"a{when}", "start")
    assert keep_report.main(["--from", "2026-12-21", "--to", "2026-12-22"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("2026-12-21 00:00 ~ 2026-12-23 00:00(한국 시간)\n") and "(2개 가운데 2개)" in out
    assert keep_report.main(["--from", "2026-12-21", "--to", "2026-12-21"]) == 0
    assert "(1개 가운데 1개)" in capsys.readouterr().out
    assert keep_report.main(["--to", "2026-12-22", "--days", "1"]) == 0
    assert capsys.readouterr().out.startswith("2026-12-22 00:00 ~ 2026-12-23 00:00(한국 시간)\n")


@pytest.mark.parametrize("argv", [["--from", "2026-12-22", "--to", "2026-12-20"], ["--days", "0"], ["--from", "12-22"], ["--days", "일주일"]])
def test_wrong_use(env, argv, capsys):
    with pytest.raises(SystemExit) as stop:
        keep_report.main(argv)
    assert stop.value.code == 2 and capsys.readouterr().out == ""


def test_it_runs_on_its_own(book, tmp_path):
    """명령으로 띄워도 제 폴더의 모듈을 찾고 한글을 UTF-8 로 찍는다. 장부에는 아무것도 적지 않는다."""
    book.say("12-22 09:00")
    before = sorted((p, p.read_bytes()) for p in ol.tasks_root().rglob("*") if p.is_file())
    plain = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    done = subprocess.run([sys.executable, str(REPO / "tools" / "harness" / "keep_report.py"), "--from", "2026-12-20", "--to", "2026-12-26"],
                          cwd=tmp_path, capture_output=True, encoding="utf-8", env=plain)
    assert (done.returncode, done.stderr) == (0, "") and done.stdout.splitlines() == keep_report.report(WEEK)
    assert sorted((p, p.read_bytes()) for p in ol.tasks_root().rglob("*") if p.is_file()) == before


# ---------------------------------------------------------------- 훅에 걸린 시간 기록(옛 `test_order_report_hook_timing.py` 에서 옮김)

def test_process_age_counts_from_process_start():
    age = hook_timing.process_age_ms()
    assert age is not None and age > 0


def test_prune_drops_old_rows_and_broken_lines(book):
    log, now = ol.tasks_root() / "_log", datetime.now(ol.KST)
    write(log / hook_timing.FILE_NAME, [{"t": (now - timedelta(days=days)).isoformat(timespec="seconds"), "hook": "bash_pre", "ms": ms} for days, ms in ((61, 100), (0, 120))])
    with open(log / hook_timing.FILE_NAME, "a", encoding="utf-8") as fh:
        fh.write('{"t": "잘린 줄\n')
    hook_timing.prune(log, 60)
    assert [row["ms"] for row in hook_timing.read(log)] == [120] and "잘린 줄" not in (log / hook_timing.FILE_NAME).read_text(encoding="utf-8")


def test_git_verbs_reads_subcommands_in_order():
    assert hook_timing.git_verbs("cd x && git -C /c/a rebase -q origin/deploy && git push") == ["rebase", "push"]
    assert hook_timing.git_verbs("git --no-pager log -1; git status; git log") == ["log", "status"]
    assert hook_timing.git_verbs("grep -rn gitignore .") == []
    assert hook_timing.git_verbs(None) == []
