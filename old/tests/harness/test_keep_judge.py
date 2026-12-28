"""판정 일꾼(`mockup-judge`) — 시작할 때 볼 것을 넣고, 끝날 때 결과를 적는다(`keep/judge_run.py`)."""
from __future__ import annotations

import json
import os
import subprocess

import pytest

from keep_support import (  # noqa: F401 — env 는 시험 준비물
    AGENT, FIXTURES, SID, answer, clock, env, faults, given, judge_run, keep, log_rows, ol, say, words,
)

from session_commit_ledger import append_commit  # keep_support 가 하네스 폴더를 찾는 길에 넣어 둔다

OTHER = "b9b9b9b9b9b9b9b9b"
WANTED = [{"n": 1, "result": "됐다", "said": "단추는 오른쪽에 두세요", "why": "오른쪽 끝에 있습니다", "where": "templates/demo/a.html:12",
           "shot": "C:/tmp/a.png"},
          {"n": 2, "result": "안 됐다", "said": "글자는 크게", "why": "그대로 13px 입니다", "where": "static/css/demo.css:40"}]


def start(agent: str = AGENT, **more) -> str:
    """판정 일꾼이 시작했다. 들어간 글을 낸다."""
    return judge_run.start_context(given("agent_start", **{"agent_type": judge_run.JUDGE, "agent_id": agent, **more}))


def report(*items: tuple, broken: tuple[str, ...] = ()) -> str:
    """보고 글. `items` 는 (번호, 말씀, 결과)들, `broken` 은 고장들."""
    block = {"items": [{"n": n, "said": said, "result": result, "why": "까닭"} for n, said, result in items],
             "broken": [{"what": what, "where": "a.js:3", "how": "단추를 두 번 누름"} for what in broken], "looked": ["/demo"]}
    return f"본 것을 적습니다.\n\n```judge-json\n{json.dumps(block, ensure_ascii=False, indent=1)}\n```"


def stop(text: str = "", agent: str = AGENT, **more):
    """판정 일꾼이 `text` 를 마지막 글로 끝났다. 훅이 낸 것을 돌려준다."""
    return judge_run.finish(given("judge_stop_items", **{"last_assistant_message": text, "agent_id": agent, **more}))


def record() -> list[dict]:
    return [{k: v for k, v in row.items() if k != "t"} for row in keep.read_lines(judge_run.judge_file(SID))]


def bad() -> list[tuple]:
    return [(one.get("n"), one.get("said") or one.get("what")) for one in judge_run.open_failures(SID)]


def _git(root, *args: str, at: str = "") -> str:
    dates = {"GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at} if at else {}
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=root,
                          env={**os.environ, **dates}, capture_output=True, encoding="utf-8", check=True)
    return done.stdout.strip()


def commit(env, title: str, at: str, *files: str) -> str:
    """이 창이 `files` 를 고쳐 커밋했다. 커밋 원장에도 적히고, 줄인 번호를 낸다."""
    if not (env.main / ".git").exists():
        _git(env.main, "init", "-q")
    for name in files:
        (env.main / name).parent.mkdir(parents=True, exist_ok=True)
        (env.main / name).write_text(title, encoding="utf-8")
    _git(env.main, "add", "--", *files)
    _git(env.main, "commit", "-q", "-m", title, at=at)
    sha, brief = _git(env.main, "log", "-1", "--format=%H %h").split()
    append_commit(str(env.main), SID, sha)
    return brief


def merged(upto: int, pr: str = "12") -> None:
    ol.append(words.owner_file(SID), "promoted", "t", upto=upto, pr=pr, bg=False, tool_use_id=f"t{pr}")


# ---------------------------------------------------------------- 시작할 때

def test_the_whole_text_the_judge_gets(env, monkeypatch):
    """말씀 → 이 창이 만든 것 → 지난번 '안 됐다'. 부르는 글과 상관없이 늘 이 글이 들어간다."""
    clock(monkeypatch, "2026-12-24T07:11:00+09:00")
    say("단추는 오른쪽에 두세요")
    say("글자는 크게")
    one = commit(env, "단추를 옮긴다", "2026-12-24T07:30:00+09:00", "templates/demo/a.html", "foms/web/demo.py", "docs/가이드.md")
    two = commit(env, "글자를 키운다", "2026-12-24T08:00:00+09:00", "static/css/demo.css", "templates/demo/a.html")
    assert stop(given("judge_stop_items")["last_assistant_message"]) is None
    out = start()
    assert out == f"""[판정할 것] 이 창에서 사장님이 하신 말씀과, 이 창이 만든 것입니다. 말씀마다 앞의 번호로 매기십시오.
- '답'의 물음은 총괄이 쓴 글이고, 사장님 말씀은 화살표 뒤입니다.

[1] 12-24 07:11  단추는 오른쪽에 두세요
[2] 12-24 07:11  글자는 크게

고친 화면 파일 2개:
- static/css/demo.css
- templates/demo/a.html
고친 서버 파일 1개:
- foms/web/demo.py
그 밖에 고친 파일 1개
이 창이 만든 커밋 2개:
- {two} 12-24 08:00 글자를 키운다
- {one} 12-24 07:30 단추를 옮긴다

{judge_run.STILL_BAD}
- [2] 글자는 크게 — 그대로 13px 입니다 (static/css/demo.css:40)"""
    assert start(prompt="[판정 w-1211-aaaa1111]", description="아무 글") == out
    assert [(r["who"], r["when"], r["words"], r["chars"]) for r in log_rows("inject")] == [("judge", "start", 2, len(out))] * 2


def test_an_empty_window_says_so(env):
    """말씀도 커밋도 없으면 없다고 적고 어디를 볼지 알린다."""
    assert start().endswith(f"\n\n{judge_run.NO_WORDS}\n\n{judge_run.NO_COMMIT}")


def test_words_before_the_last_merge_come_along_up_to_twenty(env):
    """운영에 올린 뒤의 말씀은 모두, 그 앞은 스무 개까지 금과 함께 보인다. 더 앞은 몇 개를 뺐는지와 자리를 적는다."""
    for i in range(1, 31):
        say(f"{i}번째 말씀")
    merged(30)
    for i in range(32, 60):
        say(f"{i}번째 말씀")
    out = start()
    shown = [line for line in out.split("\n") if line.startswith(("[", "──")) and "[판정할 것]" not in line]
    assert [line.split("  ")[-1] for line in shown if line[0] == "["] == [f"{i}번째 말씀" for i in [*range(11, 31), *range(32, 60)]]
    assert shown[20].startswith("── 여기까지 운영에 올렸습니다(") and shown[20].endswith(", #12) ──")
    assert judge_run.HEAD_AFTER in out
    assert judge_run.HEAD_SKIPPED.format(count=10, path=words.owner_file(SID).as_posix()) in out


def test_few_words_before_the_merge_need_no_note(env):
    """뺀 말씀이 없으면 뺐다는 줄도 없다. 올린 적이 없으면 금 이야기도 하지 않는다."""
    say("단추를 옮겨 주세요")
    assert "운영에 올" not in start()
    merged(1)
    say("계속 해")
    out = start()
    assert "[1]" in out and "[3]" in out and judge_run.HEAD_AFTER in out and "뺐습니다" not in out


def test_the_place_of_a_pasted_text_is_told(env):
    """붙여 넣으신 글은 글자 수만 보이므로, 원문이 어디 있는지 판정 일꾼에게도 알린다."""
    words.record_prompt(given("prompt_pasted"))
    note = words.pasted_note(words.load(SID), words.owner_file(SID).as_posix())
    assert note and note in start()


def test_commits_after_the_merge_come_first(env, monkeypatch):
    """마지막으로 운영에 올린 뒤에 만든 커밋과 그 파일만 자세히 보인다. 뒤에 만든 것이 없으면 그 앞 묶음을 보인다."""
    clock(monkeypatch, "2026-12-24T07:00:00+09:00")
    say("단추를 옮겨 주세요")
    one = commit(env, "첫째", "2026-12-24T07:10:00+09:00", "templates/a.html")
    clock(monkeypatch, "2026-12-24T07:20:00+09:00")
    merged(1, "11")
    two = commit(env, "둘째", "2026-12-24T07:30:00+09:00", "templates/b.html")
    clock(monkeypatch, "2026-12-24T07:40:00+09:00")
    merged(1, "12")
    out = start()
    assert (f"고친 화면 파일 1개:\n- templates/b.html\n마지막으로 운영에 올린 뒤에 만든 커밋은 없습니다. 그 앞에 만든 커밋 1개:\n"
            f"- {two} 12-24 07:30 둘째\n그보다 먼저 만든 커밋 1개: {one} 첫째") in out
    three = commit(env, "셋째", "2026-12-24T07:50:00+09:00", "templates/c.html")
    out = start()
    assert (f"고친 화면 파일 1개:\n- templates/c.html\n마지막으로 운영에 올린 뒤에 만든 커밋 1개:\n- {three} 12-24 07:50 셋째\n"
            f"그보다 먼저 만든 커밋 2개: {two} 둘째 · {one} 첫째") in out


def test_a_commit_stacked_again_is_shown_once(env):
    """다시 쌓아 번호만 바뀐 커밋은 마지막 하나만 보인다. 제목만 같은 커밋은 저마다 보인다.

    사라진 번호가 원장에 있어도 나머지는 보인다.
    """
    base = commit(env, "바탕", "2026-12-24T07:00:00+09:00", "a.txt")
    old = commit(env, "단추를 옮긴다", "2026-12-24T07:10:00+09:00", "templates/a.html")
    _git(env.main, "checkout", "-q", "-b", "other", base)
    commit(env, "그 사이 일", "2026-12-24T07:20:00+09:00", "b.txt")
    commit(env, "그 사이 일", "2026-12-24T07:25:00+09:00", "c.txt")
    _git(env.main, "cherry-pick", old, at="2026-12-24T07:30:00+09:00")
    append_commit(str(env.main), SID, _git(env.main, "rev-parse", "HEAD"))
    append_commit(str(env.main), SID, "0123456789abcdef0123456789abcdef01234567")
    new, out = _git(env.main, "log", "-1", "--format=%h"), start()
    assert new != old and f"- {new} " in out and old not in out
    assert "이 창이 만든 커밋 4개:" in out and out.count("단추를 옮긴다") == 1 and out.count("그 사이 일") == 2


def test_commits_of_one_second_are_shown_from_the_newest(env):
    """여러 커밋을 한꺼번에 옮기면 만든 때가 모두 같다. 그래도 나중 것이 위에 온다."""
    made = [commit(env, name, "2026-12-24T07:00:00+09:00", f"{i}.txt") for i, name in enumerate(("첫째", "둘째", "셋째"))]
    assert "\n".join(f"- {sha} 12-24 07:00 {name}" for sha, name in zip(made[::-1], ("셋째", "둘째", "첫째"))) in start()


def test_only_recent_commits_are_looked_up(env, monkeypatch):
    """커밋이 많은 창에서는 최근 것만 깃에 묻는다. 운영에 올리기 전 커밋은 다섯 개까지만 제목을 적는다."""
    monkeypatch.setattr(judge_run, "COMMITS", 8)
    made = []
    for i in range(9):
        if i == 8:
            clock(monkeypatch, "2026-12-24T07:07:30+09:00")
            merged(0)
        made.append(commit(env, f"{i}째 커밋", f"2026-12-24T07:0{i}:00+09:00", "a.txt"))
    assert "그보다 먼저 만든 커밋 7개: " + " · ".join(f"{made[i]} {i}째 커밋" for i in (7, 6, 5, 4, 3)) + " …" in start()


def test_commit_titles_and_file_names_come_through_whole(env):
    """깃의 글자 설정이 어떻든 한글 제목과 파일 이름이 깨지지 않는다. 제목에 칸을 나누는 글자가 들어 있어도 읽는다."""
    _git(env.main, "init", "-q")
    _git(env.main, "config", "i18n.logOutputEncoding", "cp949")
    sha, out = commit(env, "안내\x1f그림을 바꾼다", "2026-12-24T07:00:00+09:00", "templates/안내.html"), start()
    assert "고친 화면 파일 1개:\n- templates/안내.html\n" in out and f"- {sha} 12-24 07:00 안내 그림을 바꾼다" in out


def test_a_failing_git_does_not_take_the_words_away(env):
    """커밋을 못 읽어도 말씀은 들어간다. 못 읽은 까닭은 고장으로 남는다."""
    say("단추를 옮겨 주세요")
    append_commit(str(env.main), SID, "0123456789abcdef0123456789abcdef01234567")   # 메인 폴더가 깃 저장소가 아니다
    out = start()
    assert "단추를 옮겨 주세요" in out and out.endswith(judge_run.NO_COMMIT)
    assert [where for where, _ in faults()] == ["commits"]


def test_a_slow_git_is_not_waited_for(env, monkeypatch):
    """깃이 5초 안에 답하지 않으면 커밋 없이 넣는다. 판정 일꾼이 시작을 못 하고 서 있으면 안 된다."""
    say("단추를 옮겨 주세요")
    commit(env, "단추를 옮긴다", "2026-12-24T07:00:00+09:00", "a.txt")

    def never_answers(args, **more):
        raise subprocess.TimeoutExpired(args, more["timeout"])

    monkeypatch.setattr(subprocess, "run", never_answers)
    out = start()
    assert "단추를 옮겨 주세요" in out and out.endswith(judge_run.NO_COMMIT)
    assert [(where, why.split(":")[0]) for where, why in faults()] == [("commits", "TimeoutExpired")]


def test_words_are_kept_whole_before_the_list_of_files(env):
    """한도가 모자라면 말씀보다 커밋과 파일 목록을 먼저 줄인다."""
    say("가" * 7_500)
    files = [f"foms/api/very/long/folder/name/number_{i:03d}.py" for i in range(60)]
    for i in range(6):
        commit(env, f"{i}번째 커밋 " + "긴 제목 " * 40, f"2026-12-24T07:{i:02d}:00+09:00", *files[i * 10:i * 10 + 10])
    out = start()
    assert len(out) <= 9_000 and "가" * 7_500 in out
    assert "고친 서버 파일 60개:\n" in out and "- 그 밖에 50개" in out       # 40개까지 적다가 10개로 줄었다
    assert "이 창이 만든 커밋 6개:\n" in out and "- 그 밖에 3개" in out      # 30개까지 적다가 3개로 줄었다


def test_the_text_never_passes_the_limit(env):
    """말씀 · 파일 · 남은 것이 모두 많아도 9,000자를 넘지 않고, 저마다 개수는 남는다."""
    for i in range(120):
        say(f"{i}번째 " + "긴 말씀 " * 40)
    commit(env, "큰 커밋", "2026-12-24T07:00:00+09:00", *(f"static/js/long/folder/name/file_{i:03d}.js" for i in range(200)))
    stop(report(*((i, f"{i}번째 " + "긴 말씀 " * 40, "안 됐다") for i in range(1, 100))))
    out = start()
    assert 8_500 < len(out) <= 9_000
    assert "(앞의 " in out and "고친 화면 파일 200개:" in out and "이 창이 만든 커밋 1개\n" in out
    assert judge_run.STILL_BAD in out and "- 그 밖에 " in out.split(judge_run.STILL_BAD)[1]


def test_only_the_judge_gets_it(env):
    """다른 일꾼과 총괄에게는 넣지 않는다. 판정 일꾼이 도는 도중 압축되면 다시 넣되, 새로 시작한 것으로 적지 않는다."""
    say("단추를 옮겨 주세요")
    assert start(agent_type="fixer") == start(agent_type="reviewer") == ""
    assert judge_run.start_context(given("compact_main", agent_type=judge_run.JUDGE)) == ""     # 판정 일꾼 이름으로 연 총괄 창
    assert judge_run.start_context(given("compact_worker")) == ""
    assert judge_run.start_context(given("compact_worker", agent_type=judge_run.JUDGE, source="resume")) == ""
    assert record() == [] and log_rows("inject") == []
    again = judge_run.start_context(given("compact_worker", agent_type=judge_run.JUDGE))
    assert "단추를 옮겨 주세요" in again and record() == []
    assert [r["when"] for r in log_rows("inject")] == ["compact"]
    assert start() == again and record() == [{"k": "start", "agent": AGENT}]


# ---------------------------------------------------------------- 끝날 때

def test_a_result_is_written_as_one_line(env):
    assert judge_run.finish(given("judge_stop_items")) is None
    assert record() == [{"k": "end", "agent": AGENT, "state": "ok", "items": WANTED, "broken": [], "looked": ["http://127.0.0.1:5000/demo"]}]


@pytest.mark.parametrize("text", [
    "다 봤습니다. 고칠 것이 없습니다.", "", given("judge_stop_background")["last_assistant_message"],   # 덩어리 없음 · 옛 모양의 덩어리
    '```judge-json\n{"items": [{"n": 1, "result": "됐다",\n```', '```judge-json\n{"items": [], "broken": [], "looked": ["/demo"]}\n```'])
def test_a_report_without_results_is_sent_back_once(env, text):
    """읽을 결과가 없으면 한 번 되돌려 보낸다. 또 없으면 결과 없음으로 적고 끝낸다. 끝없이 되돌리지 않는다."""
    assert stop(text) == {"decision": "block", "reason": judge_run.SEND_BACK}
    assert stop(text) is None
    assert record() == [{"k": "again", "agent": AGENT}, {"k": "end", "agent": AGENT, "state": "none"}]
    assert stop(text, agent=OTHER, stop_hook_active=True) is None        # 이미 되돌아온 일꾼이라고 알려 오면 되묻지 않는다
    assert record()[2:] == [{"k": "end", "agent": OTHER, "state": "none"}]


def test_the_report_after_being_sent_back_counts(env):
    assert stop("다 봤습니다") is not None
    assert stop(report((1, "단추", "됐다")), stop_hook_active=True) is None
    assert [(r["k"], r.get("state")) for r in record()] == [("again", None), ("end", "ok")]


def test_a_send_back_that_could_not_be_written_is_not_sent(env, monkeypatch):
    """되돌려 보낸 것을 적지 못했는데 되돌리면, 다음번에 또 되돌리게 된다."""
    write = keep.append_line
    monkeypatch.setattr(keep, "append_line", lambda path, row: write(path, row) if path == keep.log_file() else 1 / 0)
    assert stop("다 봤습니다") is None
    assert [where for where, _ in faults()] == ["finish"]


def test_the_report_inside_a_handback_call_is_read(env):
    """권한 방식이 auto 인 창에서는 보고가 `SubagentHandback` 부름 안에만 있다. 끝 훅의 마지막 글에는 결과가 없다."""
    for last in ("보고를 보냈습니다", "", None):
        assert stop(last, agent_transcript_path=str(FIXTURES / "judge_handback.jsonl")) is None
    assert [(r["state"], r["items"]) for r in record()] == [("ok", WANTED)] * 3


def test_a_revived_judge_is_read_from_its_new_report(env, tmp_path):
    """덧말로 되살린 판정은 그 덧말 뒤의 보고만 읽는다. 새 보고가 없으면 앞 보고를 새 결과로 적지 않고 되묻는다."""
    path = FIXTURES / "judge_revived.jsonl"
    assert stop("", agent_transcript_path=str(path)) is None
    assert [(i["n"], i["result"], i["why"]) for i in record()[0]["items"]] == [(2, "됐다", "16px 로 커졌습니다")]
    cut = tmp_path / "cut.jsonl"
    cut.write_text("\n".join(path.read_text(encoding="utf-8").splitlines()[:-1]), encoding="utf-8")
    assert stop("", agent=OTHER, agent_transcript_path=str(cut))["decision"] == "block"
    typed = {"type": "user", "message": {"role": "user", "content": "한 번 더 봐 주세요"}}      # 일꾼 창에 직접 쓴 부탁
    cut.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n" + json.dumps(typed), encoding="utf-8")
    assert stop("", agent="c1", agent_transcript_path=str(cut))["decision"] == "block"


def test_odd_lines_in_the_transcript_are_passed_over(env, tmp_path):
    """대화 기록에 깨진 줄이나 모르는 모양이 섞여도 보고를 찾는다. 답이 아닌 줄에 든 덩어리는 결과로 읽지 않는다."""
    other = [{"type": "text", "text": report((9, "다른 글", "안 됐다"))}]
    odd = [{"type": "assistant"}, {"type": "assistant", "message": "글"}, {"type": "assistant", "message": {"content": "글"}},
           {"type": "assistant", "message": {"content": [5, "글", None, {"type": "tool_use", "name": "SubagentHandback", "input": "글"}]}},
           {"type": "user", "isMeta": True, "origin": "글", "message": {"content": other}}, {"type": "system", "message": {"content": other}}]
    path = tmp_path / "odd.jsonl"
    path.write_text((FIXTURES / "judge_handback.jsonl").read_text(encoding="utf-8")
                    + "\n".join(["{깨진", "5", "[]", "[" * 100_000, *map(json.dumps, odd)]), encoding="utf-8")
    assert stop("", agent_transcript_path=str(path)) is None
    assert record()[0]["items"] == WANTED


def test_the_newest_answer_wins(env, tmp_path):
    """한 부탁에 보고를 두 번 냈으면 나중 것을 읽는다. 한 줄에 글이 둘이어도 같다."""
    first, second = ({"type": "text", "text": report((1, "단추", said))} for said in ("안 됐다", "됐다"))
    for i, lines in enumerate(([[first], [second]], [[first, second]])):
        path = tmp_path / f"{i}.jsonl"
        path.write_text("\n".join(json.dumps({"type": "assistant", "message": {"content": one}}) for one in lines), encoding="utf-8")
        assert stop("", agent_transcript_path=str(path)) is None
    assert [r["items"][0]["result"] for r in record()] == ["됐다", "됐다"]


def test_only_the_end_of_a_long_transcript_is_read(env, tmp_path, monkeypatch):
    """대화 기록은 10MB 를 넘기도 한다. 끝부분만 읽는다."""
    monkeypatch.setattr(judge_run, "TAIL_BYTES", 5_000)
    lines = [json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}, ensure_ascii=False)
             for text in (report((1, "단추", "됐다")), *["보는 중입니다"] * 100)]
    path = tmp_path / "long.jsonl"
    path.write_text("\n".join(lines), encoding="utf-8")
    assert stop("", agent_transcript_path=str(path))["decision"] == "block"
    path.write_text("\n".join(lines[::-1]), encoding="utf-8")
    assert stop("", agent=OTHER, agent_transcript_path=str(path)) is None


def test_an_unreadable_transcript_still_asks_again(env, tmp_path):
    for i, path in enumerate((str(tmp_path / "없음.jsonl"), str(tmp_path), "\0", None, 5)):
        assert stop("다 봤습니다", agent=f"agent{i}", agent_transcript_path=path)["decision"] == "block"


def test_the_last_readable_block_is_used(env):
    """보고에 다른 코드 조각이나 옛 덩어리가 섞여 있어도 마지막 결과를 읽는다. 표지를 빼먹은 덩어리와 줄바꿈이 든 글도 읽는다."""
    first, second = report((1, "단추", "안 됐다")), report((1, "단추", "됐다"))
    code = '```json\n{"items": "이건 화면이 받는 자료입니다"}\n```\n'
    bare = second.replace("```judge-json", "").replace("```", "")
    broken = f'{second}\n```judge-json\n{{"items": [{{'
    for text in (f"{first}\n{second}\n이상입니다.", f"{second}\n{code}", bare, second.replace("까닭", "까\n닭"), broken):
        assert stop(text) is None
    assert [[i["result"] for i in r["items"]] for r in record()] == [["됐다"]] * 5


@pytest.mark.parametrize("said, want", [
    ("안 됐다", "안 됐다"), ("안됐음", "안 됐다"), ("안 됨", "안 됐다"), ("안 돼 있습니다", "안 됐다"), ("안 되어 있음", "안 됐다"),
    ("됐다", "됐다"), ("됐습니다", "됐다"), ("됨", "됐다"), ("못 봤다", "못 봤다"), ("모르겠음", "못 봤다"), ("", "못 봤다"), (None, "못 봤다"), (1, "못 봤다")])
def test_how_the_result_word_is_read(env, said, want):
    """모르는 말은 '못 봤다'다. '됐다'로도 '안 됐다'로도 치지 않는다."""
    stop(report((1, "단추", said)))
    assert record()[0]["items"][0]["result"] == want


@pytest.mark.parametrize("n, want", [(3, 3), ("3", 3), ("[12]번", 12), (None, None), (True, None), ("없음", None), ([3], None)])
def test_how_the_number_is_read(env, n, want):
    stop(report((n, "단추", "안 됐다")))
    assert record()[0]["items"][0].get("n") == want


def test_long_or_odd_cells_are_tidied(env):
    """칸마다 길이를 자르고, 글이 아닌 칸은 뺀다. 이상한 줄이 섞여도 나머지는 적는다."""
    block = {"items": ["글", {"n": 1, "said": "말" * 900, "result": "됐다", "why": ["목록"], "where": "a\n b", "shot": None}],
             "broken": ["화면이 하얗게 나옵니다", {"where": "a.js"}, None, ""], "looked": [5, None, *(f"/{i}" for i in range(60))]}
    stop(f"```judge-json\n{json.dumps(block, ensure_ascii=False)}\n```")
    row = record()[0]
    assert row["items"] == [{"n": 1, "result": "됐다", "said": "말" * 199 + "…", "where": "a b"}]
    assert row["broken"] == [{"what": "화면이 하얗게 나옵니다"}, {"what": "(무엇이 고장인지 적지 않았습니다)", "where": "a.js"}]
    assert row["looked"] == [f"/{i}" for i in range(50)]


def test_other_agents_and_the_off_switch_leave_nothing(env, monkeypatch):
    assert stop("다 봤습니다", agent_type="reviewer") is None and stop("다 봤습니다", agent_type=None) is None
    monkeypatch.setenv("FOMS_ORDER_GATE", "words,merge")
    assert stop("다 봤습니다") is None and stop(report((1, "단추", "안 됐다"))) is None and start() == ""
    assert record() == [] and log_rows("inject") == []


# ---------------------------------------------------------------- 남은 '안 됐다'

def test_two_judges_side_by_side_do_not_overwrite_each_other(env):
    """판정 둘이 나란히 돌아도 저마다 제 줄에 적힌다. 남은 것은 둘을 합친 것이다."""
    start()
    start(OTHER)
    stop(report((2, "글자는 크게", "안 됐다"), broken=("저장이 안 됩니다",)), agent=OTHER)
    stop(report((1, "단추는 오른쪽", "안 됐다"), broken=("목록이 비어 나옵니다",)))
    assert [(r["k"], r["agent"]) for r in record()] == [("start", AGENT), ("start", OTHER), ("end", OTHER), ("end", AGENT)]
    assert bad() == [(2, "글자는 크게"), (1, "단추는 오른쪽"), (None, "저장이 안 됩니다"), (None, "목록이 비어 나옵니다")]


def test_a_later_good_clears_an_earlier_bad(env):
    """나중 '됐다'가 앞 '안 됐다'를 지운다. '못 봤다'와 결과 없는 판정은 아무것도 바꾸지 않는다."""
    stop(report((1, "단추는 오른쪽", "안 됐다"), (2, "글자는 크게", "안 됐다")))
    stop(report((1, "단추는 오른쪽", "못 봤다"), (2, "글자는 크게", "못 봤다")), agent=OTHER)
    stop("다 봤습니다", agent="c1", stop_hook_active=True)
    assert bad() == [(1, "단추는 오른쪽"), (2, "글자는 크게")]
    stop(report((1, "단추는 오른쪽", "됐다")), agent="c2")
    assert bad() == [(2, "글자는 크게")]
    stop(report((1, "단추는 오른쪽", "안 됐다")), agent="c3")          # 다시 나빠졌다
    assert bad() == [(2, "글자는 크게"), (1, "단추는 오른쪽")]


def test_words_with_a_number_are_matched_by_it(env):
    """번호가 있으면 번호로 견준다. 글을 다르게 줄여 적어도 같은 말씀이고, 글이 같아도 번호가 다르면 다른 말씀이다."""
    stop(report((1, "다시 고쳐 주세요", "안 됐다"), (2, "글자는 크게", "안 됐다")))
    stop(report((2, "글자 크기", "됐다"), (5, "다시 고쳐 주세요", "됐다")), agent=OTHER)
    assert bad() == [(1, "다시 고쳐 주세요")]


def test_words_without_a_number_are_matched_by_their_text(env):
    """번호를 빼먹은 판정은 말씀 글로 견준다. 판정마다 띄어쓰기나 글을 자른 길이가 달라도 같은 말씀으로 본다."""
    stop(report((None, "저장 단추를 화면 맨 아래에 두세요", "안 됐다"), (None, "단추", "안 됐다")))
    stop(report((4, "저장단추를 화면 맨 아래…", "됐다"), (5, "단추를 옮겨 주세요", "됐다")), agent=OTHER)
    assert bad() == [(None, "단추")]                                    # 짧은 글은 앞부분만 같다고 같은 말씀으로 보지 않는다


def test_rows_with_neither_number_nor_words_are_not_matched(env):
    """번호도 말씀도 안 적은 줄은 무엇을 매긴 것인지 모른다. 그런 '됐다'가 그런 '안 됐다'를 지우지 않는다."""
    stop(report((None, "", "안 됐다")))
    stop(report((None, "", "됐다")), agent=OTHER)
    assert judge_run.failure_lines(SID) == ["- (말씀을 적지 않았습니다) — 까닭"]


def test_a_narrow_second_report_does_not_hide_a_fault(env):
    """덧말로 되살린 판정은 그 덧말만 본다. 앞서 찾은 고장을 다시 안 적었다고 고쳐진 것이 아니다."""
    start()
    stop(report((1, "단추", "안 됐다"), broken=("저장이 안 됩니다",)))
    stop(report((1, "단추", "됐다")))
    assert bad() == [(None, "저장이 안 됩니다")]


def test_a_new_judge_decides_which_faults_remain(env):
    """남은 고장은 새로 시작한 판정에게 그대로 들어간다. 그 판정이 끝나면 다시 적은 것만 남는다."""
    start()
    stop(report(broken=("저장이 안 됩니다", "목록이 비어 나옵니다")))
    assert "- 고장: 저장이 안 됩니다 (a.js:3) · 되살리는 순서: 단추를 두 번 누름" in start(OTHER)
    assert len(bad()) == 2                                              # 아직 안 끝났다
    stop(report((1, "단추", "됐다"), broken=("목록이 비어 나옵니다. 새로 고쳐도 같습니다",)), agent=OTHER)
    assert bad() == [(None, "목록이 비어 나옵니다. 새로 고쳐도 같습니다")]


def test_a_judge_that_never_heard_of_a_fault_does_not_clear_it(env):
    """고장이 적히기 전에 시작한 판정은 그 고장을 듣지 못했으니 지우지 않는다. 나란히 돈 둘이 같은 고장을 적었으면 하나로 친다."""
    start()
    stop(report(broken=("저장이 안 됩니다", "목록이 비어 나옵니다")), agent="c1")
    start(OTHER)
    stop(report(broken=("목록이 비어 나옵니다. 새로 고쳐도 같습니다",)))
    assert bad() == [(None, "저장이 안 됩니다"), (None, "목록이 비어 나옵니다. 새로 고쳐도 같습니다")]
    stop(report((1, "단추", "됐다")), agent=OTHER)
    assert bad() == [(None, "목록이 비어 나옵니다. 새로 고쳐도 같습니다")]


def test_what_is_left_is_listed_from_the_newest_and_stays_short(env):
    stop(report(*((i, f"{i}번째 말씀 " + "가" * 60, "안 됐다") for i in range(1, 80))))
    lines = judge_run.failure_lines(SID)
    assert lines[0].startswith("- [79] 79번째 말씀 가") and lines[0].endswith("… — 까닭")
    assert sum(map(len, lines[:-1])) <= judge_run.FAILURE_CHARS
    assert lines[-1] == f"- 그 밖에 {79 - (len(lines) - 1)}개({judge_run.judge_file(SID).as_posix()})"
    assert judge_run.failure_lines("no-such-window") == []


def test_a_damaged_record_still_reads(env):
    """판정 기록에 깨진 줄이나 모르는 줄이 섞여도 나머지는 읽는다."""
    stop(report((1, "단추", "안 됐다")))
    with open(judge_run.judge_file(SID), "ab") as fh:
        fh.write(b'\xff\n[]\n{"k":"end","state":"ok","items":"x","broken":[1]}\n{"k":"end","state":"ok","items":[1,{"n":2}]}\n{"k":"e')
    stop(report((3, "글자", "안 됐다")), agent=OTHER)
    assert bad() == [(1, "단추"), (3, "글자")]
