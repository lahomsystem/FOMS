"""말씀 장부 — 잠금, 깨졌을 때 다시 만들기, 오래된 것 치우기(`order_ledger` · `order_ledger_keep` · `keep/__init__.py`)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from keep_support import (  # noqa: F401 — env 는 시험 준비물
    REPO, SID, answer, env, faults, given, keep, log_rows, merge_note, ol, rows, say, words,
)

import order_ledger_keep as okl  # keep_support 가 하네스 폴더를 찾는 길에 넣어 둔다

FOLDERS = [str(REPO / ".claude" / "hooks"), str(REPO / "tools" / "harness")]
FORGED = '{"n":0,"h":"0","to_n":999999,"to_h":"x"}\n'


def _asides(path: Path) -> list[Path]:
    return sorted(path.parent.glob("owner.broken-*.txt"))


def _kinds() -> list[tuple]:
    return [(r["n"], r["k"], r.get("text", "")) for r in rows()]


# ---------------------------------------------------------------- 깨진 장부

def test_a_broken_ledger_is_set_aside_and_the_new_word_is_still_written(env):
    """못 읽는 줄이 있어도 새 말씀을 잃지 않는다. 읽히는 줄은 번호 그대로 옮기고, 옛 파일은 바이트 그대로 옆에 둔다."""
    for i in range(1, 6):
        say(f"{i}번째 말씀")
    path = words.owner_file(SID)
    lines = path.read_bytes().splitlines(keepends=True)
    lines[1], lines[3] = b'{"n":2,"p":"\xff\xfe\n', b"[1, 2]\n"   # 깨진 바이트 · 사전이 아닌 줄
    path.write_bytes(b"".join(lines))
    say("깨진 뒤에 하신 말씀")
    assert _kinds() == [
        (1, "prompt", "1번째 말씀"), (2, "lost", ""), (3, "prompt", "3번째 말씀"), (4, "lost", ""),
        (5, "prompt", "5번째 말씀"), (6, "prompt", "깨진 뒤에 하신 말씀")]
    assert [aside.read_bytes() for aside in _asides(path)] == [b"".join(lines)]
    assert [r["why"] for r in log_rows("broken")] == [
        f"읽지 못했습니다(UnicodeDecodeError) → 읽힌 줄 3개를 옮기고 옛 파일은 {_asides(path)[0].name} 로 두었습니다"]
    assert [w.n for w in words.load(SID)] == [1, 3, 5, 6]


@pytest.mark.parametrize("harm, want", [
    (lambda lines: lines[:1] + lines[2:], ["1번째 말씀", "lost", "3번째 말씀"]),              # 가운데 줄이 사라짐
    (lambda lines: lines[:2] + [lines[2][:20]], ["1번째 말씀", "2번째 말씀", "lost"]),       # 마지막 줄을 쓰다 멈춤
    (lambda lines: lines[:2], ["1번째 말씀", "2번째 말씀"]),                                 # 끝 줄이 잘려 나감
    (lambda lines: [lines[0].replace("1번째", "딴")] + lines[1:], ["딴 말씀", "2번째 말씀", "3번째 말씀"]),
    (lambda lines: [lines[0], lines[1].replace('"k":"prompt"', '"k":"모르는 종류"'), lines[2]], ["1번째 말씀", "lost", "3번째 말씀"]),
    (lambda lines: [lines[0], lines[1].replace('"k":"prompt"', '"k":["prompt"]'), lines[2]], ["1번째 말씀", "lost", "3번째 말씀"]),
    (lambda lines: [lines[0], "[" * 100_000 + "\n", lines[2]], ["1번째 말씀", "lost", "3번째 말씀"]),                  # 끝없이 겹친 줄
    (lambda lines: [lines[0], lines[1].replace('"n":2', '"n":"둘"'), lines[2]], ["1번째 말씀", "2번째 말씀", "3번째 말씀"]),
    (lambda lines: [lines[0], lines[1].replace("2번째", r"\ud83d번째"), lines[2]], ["1번째 말씀", "?번째 말씀", "3번째 말씀"]),    # 반쪽 글자
    (lambda lines: ["", *lines[:2], lines[2].replace('"n":3', '"n":99999')], ["1번째 말씀", "2번째 말씀", "3번째 말씀"])])
def test_every_kind_of_damage_is_repaired(env, harm, want):
    for i in range(1, 4):
        say(f"{i}번째 말씀")
    path = words.owner_file(SID)
    path.write_text("".join(harm(path.read_text(encoding="utf-8").splitlines(keepends=True))), encoding="utf-8", newline="")
    say("새 말씀")
    assert [text or kind for _, kind, text in _kinds()] == [*want, "새 말씀"]
    assert len(_asides(path)) == len(log_rows("broken")) == 1


def test_a_ledger_with_only_its_end_mark_left_starts_again(env):
    """장부 파일만 사라지고 끝 표시가 남으면 옛 장치는 그 창에 아무것도 못 적었다."""
    say("사라질 말씀")
    path = words.owner_file(SID)
    path.unlink()
    say("새 말씀")
    assert _kinds() == [(1, "prompt", "새 말씀")]
    assert [r["why"] for r in log_rows("broken")] == ["장부 파일이 통째로 없어졌습니다 → 새 장부로 다시 시작했습니다"]
    assert _asides(path) == []


@pytest.mark.parametrize("head", [FORGED, "깨진 끝 표시", "[1]", None])
def test_a_forged_or_broken_end_mark_cannot_empty_the_ledger(env, head):
    """끝 표시를 꾸며 넣거나 지워도 장부는 줄지 않는다. 읽는 쪽은 깨졌다고 하고, 다음 말씀은 뒤에 이어진다."""
    say("하나")
    say("둘")
    path = words.owner_file(SID)
    before, mark = path.read_bytes(), ol.head_path(path)
    mark.unlink() if head is None else mark.write_text(head, encoding="utf-8")
    assert okl.verify() != {}
    assert path.read_bytes() == before
    say("셋")
    assert [text for _, _, text in _kinds()] == ["하나", "둘", "셋"]
    assert okl.verify() == {}


def test_start_over_leaves_a_healthy_ledger_alone(env):
    say("멀쩡한 말씀")
    path = words.owner_file(SID)
    before = path.read_bytes(), path.stat().st_mtime_ns
    assert okl.start_over(path) == ""
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before and _asides(path) == []


def test_a_ledger_that_does_not_open_is_not_a_broken_one(env, monkeypatch):
    """다른 프로그램이 잠깐 쥐고 있어 안 열리는 장부를 깨진 것으로 보고 새로 만들지 않는다."""
    say("하나")
    path = words.owner_file(SID)
    before = path.read_bytes()

    def shut(_path):
        raise PermissionError("다른 프로그램이 쥐고 있음")

    monkeypatch.setattr(ol, "_load", shut)
    with pytest.raises(PermissionError):
        okl.start_over(path)
    assert path.read_bytes() == before and _asides(path) == []


def test_two_set_aside_files_in_one_second_do_not_overwrite(env, monkeypatch):
    say("하나")
    path = words.owner_file(SID)
    moment = datetime(2026, 12, 24, 7, 11, 5, tzinfo=ol.KST)
    monkeypatch.setattr(okl, "datetime", type("Fixed", (datetime,), {"now": classmethod(lambda cls, tz=None: moment)}))
    for text in ("둘", "셋"):
        path.write_bytes(path.read_bytes() + b"[]\n")
        say(text)
    assert [p.name for p in _asides(path)] == ["owner.broken-20261224-071105-2.txt", "owner.broken-20261224-071105.txt"]


def test_a_hook_that_comes_second_to_a_broken_ledger_keeps_its_word(env, monkeypatch):
    """두 훅이 함께 깨진 장부를 보면 뒤에 온 쪽은 고칠 것이 없다. 그때도 말씀은 적는다."""
    say("하나")
    path, repair = words.owner_file(SID), okl.start_over
    path.write_bytes(path.read_bytes() + b"[]\n")
    monkeypatch.setattr(okl, "start_over", lambda p: (repair(p), repair(p))[1])   # 다른 훅이 먼저 고쳐 놓았다
    say("둘")
    assert [text or kind for _, kind, text in _kinds()] == ["하나", "lost", "둘"]


def test_reading_a_damaged_ledger_still_gives_the_words(env):
    """넣는 쪽은 장부를 고치지 않고 읽기만 한다. 번호가 없거나 엉뚱한 줄이 섞여 있어도 읽히는 말씀은 넣는다."""
    say("하나")
    with open(words.owner_file(SID), "ab") as fh:
        fh.write('{"k":"prompt","text":"둘"}\n{"n":"3","k":"promoted","pr":12,"upto":"둘"}\n{"k":"promoted"}\n'.encode())
    assert [(w.n, w.kind, w.text, w.upto) for w in words.load(SID)] == [
        (1, "prompt", "하나", 0), (2, "prompt", "둘", 0), (3, "promoted", "12", 3), (4, "promoted", "", 4)]
    assert "[2] 때 모름  둘" in words.inject(given("compact_main"))


# ---------------------------------------------------------------- 잠금

def test_a_held_lock_ends_in_time_and_the_hook_goes_on(env, monkeypatch):
    """다른 훅이 잠금을 놓지 않으면 정한 시간만 기다린다. 훅은 조용히 끝나고 고장으로 남는다. 읽어서 넣는 일은 기다리지 않는다."""
    say("먼저 하신 말씀")
    clock = [0.0]   # 가짜 시계. 쉬면 그만큼 바로 지나간다. 진짜로 재면 바쁜 PC 에서 몇 초씩 밀려 고장과 가릴 수 없다
    monkeypatch.setattr(ol, "time", SimpleNamespace(
        monotonic=lambda: clock[-1], sleep=lambda sec: clock.append(clock[-1] + sec)))
    monkeypatch.setattr(ol, "LOCK_WAIT_SEC", 0.3)
    monkeypatch.setattr(okl, "start_over", None)          # 못 잡은 것을 깨진 것으로 보고 다시 만들려 들면 다른 고장이 남는다
    path = words.owner_file(SID)
    with ol._Lock(path):
        with pytest.raises(TimeoutError):
            with ol._Lock(path):
                pass
        assert 0.3 <= clock[-1] < 0.4
        say("잠겨서 못 적은 말씀")
        assert "먼저 하신 말씀" in words.inject(given("compact_main"))
    assert [(where, why.split(":")[0]) for where, why in faults()] == [("record_prompt", "TimeoutError")]
    say("다시 적힌 말씀")
    assert [text for _, _, text in _kinds()] == ["먼저 하신 말씀", "다시 적힌 말씀"]


def test_everything_that_writes_waits_for_the_lock(env, monkeypatch):
    """다른 훅이 쥐고 있는 파일에는 손대지 않는다. 깨진 장부를 다시 만드는 일도, 기록 한 줄도 마찬가지다."""
    say("하나")
    path, log = words.owner_file(SID), keep.session_dir(SID) / "judge.jsonl"
    path.write_bytes(path.read_bytes() + b"[]\n")
    before = path.read_bytes()
    monkeypatch.setattr(ol, "LOCK_WAIT_SEC", 0.1)
    with ol._Lock(path), pytest.raises(TimeoutError):
        okl.start_over(path)
    with ol._Lock(log), pytest.raises(TimeoutError):
        keep.append_line(log, {"k": "end"})
    assert path.read_bytes() == before and _asides(path) == [] and not log.exists()


@pytest.mark.skipif(os.name != "nt", reason="빈 파일이 잠기고 쓰기까지 막히는 것은 Windows 뿐이다")
def test_opening_a_new_ledger_waits_for_the_one_who_locked_it_first(env, tmp_path):
    """새 장부를 둘이 함께 열면 진 쪽도 기다렸다가 적는다. 전에는 잠그기 전에 한 글자를 쓰다가 바로 죽었다."""
    import msvcrt

    path, ready = words.owner_file(SID), tmp_path / "ready"
    path.parent.mkdir(parents=True)
    fd = os.open(f"{path}.lock", os.O_RDWR | os.O_CREAT)
    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    code = ("import sys; sys.path[:0] = sys.argv[1:3]; import order_ledger as ol; ol.LOCK_WAIT_SEC = 60; open(sys.argv[4], 'w').close(); "
            "ol.append(sys.argv[3], 'prompt', 't', text='x')")
    child = subprocess.Popen([sys.executable, "-c", code, *FOLDERS, str(path), str(ready)], stderr=subprocess.PIPE)
    try:
        while not ready.exists() and child.poll() is None:
            time.sleep(0.05)
        time.sleep(0.5)
        assert child.poll() is None, child.stderr.read().decode("utf-8", "replace")
    finally:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        os.close(fd)
    assert child.wait(60) == 0
    assert _kinds() == [(1, "prompt", "x")]


def _race(script: str, meet: Path, count: int) -> list[int | None]:
    """프로세스 둘에 같은 일을 함께 시키고 끝 코드를 낸다. 하나가 죽으면 나머지도 바로 끝낸다."""
    names = ("first", "second")
    children = [subprocess.Popen([sys.executable, "-c", script, *FOLDERS, str(meet), me, other, str(count)])
                for me, other in (names, names[::-1])]
    while None in (codes := [child.poll() for child in children]) and not any(codes):
        time.sleep(0.05)
    for child in children:
        child.kill()
        child.wait()
    return codes


# 두 경주는 줄이 다 남는지를 본다. 잠금을 기다리는 시간은 넉넉히 둔다. 바쁜 PC 에서는 상대에게 밀려 3초를 넘기도 한다.
RACER = """
import sys, time
from pathlib import Path
sys.path[:0] = sys.argv[1:3]
from keep import ol, words
ol.LOCK_WAIT_SEC = 60
meet, me, other, rounds = Path(sys.argv[3]), sys.argv[4], sys.argv[5], int(sys.argv[6])
end = time.monotonic() + 240
for i in range(rounds):
    (meet / f"{me}-{i}").touch()
    while not (meet / f"{other}-{i}").exists():
        if time.monotonic() > end:
            sys.exit(3)
    words.record_prompt({"session_id": f"s{i}", "prompt": me, "prompt_id": me})
"""


@pytest.mark.parametrize("broken", [False, True])
def test_two_real_processes_open_the_same_ledger_at_once(env, tmp_path, broken):
    """프로세스 둘이 같은 때 새 장부(또는 깨진 장부)를 처음 연다. 서른 번 모두 두 말씀이 다 남아야 한다."""
    rounds = 30
    if broken:
        for i in range(rounds):
            say("전에 하신 말씀", sid=f"s{i}")
            with open(words.owner_file(f"s{i}"), "ab") as fh:
                fh.write(b"[]\n")
    assert _race(RACER, tmp_path, rounds) == [0, 0]
    head = ["전에 하신 말씀", "lost"] if broken else []
    for i in range(rounds):
        found = [r.get("text") or r["k"] for r in rows(f"s{i}")]
        assert found[:len(head)] == head and sorted(found[len(head):]) == ["first", "second"], i


WRITER = """
import sys, time
from pathlib import Path
sys.path[:0] = sys.argv[1:3]
import keep
keep.ol.LOCK_WAIT_SEC = 60
meet, me, other, many = Path(sys.argv[3]), sys.argv[4], sys.argv[5], int(sys.argv[6])
end = time.monotonic() + 240
(meet / me).touch()
while not (meet / other).exists():
    if time.monotonic() > end:
        sys.exit(3)
for i in range(many):
    keep.append_line(meet / "judge.jsonl", {"k": me, "i": i, "said": "가" * 200})
"""


def test_two_real_processes_append_to_the_same_log(tmp_path):
    """판정 둘이 나란히 끝나거나 창 둘이 함께 적어도 줄이 빠지거나 섞이지 않는다."""
    assert _race(WRITER, tmp_path, 100) == [0, 0]
    assert sorted((r["k"], r["i"]) for r in keep.read_lines(tmp_path / "judge.jsonl")) == [
        (me, i) for me in ("first", "second") for i in range(100)]


# ---------------------------------------------------------------- 창마다 장부 한 곳

def test_a_window_keeps_one_ledger_when_it_moves_to_another_repository(tmp_path, monkeypatch):
    """창의 작업 폴더가 다른 저장소로 옮겨 가도 말씀과 기록은 처음 잡은 저장소의 장부에 이어서 적힌다."""
    for name in ("FOMS_ORDER_TASKS_ROOT", "FOMS_ORDER_GATE_FILE", "FOMS_ORDER_GATE", "CLAUDE_PROJECT_DIR",
                 "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    first, second = tmp_path / "first", tmp_path / "second"
    for folder in (first, second):
        (folder / ".git").mkdir(parents=True)
    monkeypatch.chdir(first)
    say("처음 저장소에서 하신 말씀")
    monkeypatch.chdir(second)
    say("옮겨 간 뒤에 하신 말씀")
    keep.log(SID, "inject")
    assert not (second / "docs").exists()
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(first / ol.RUNTIME_REL))
    assert [r["text"] for r in rows()] == ["처음 저장소에서 하신 말씀", "옮겨 간 뒤에 하신 말씀"]
    assert len(log_rows("inject")) == 1


# ---------------------------------------------------------------- 줄의 종류와 칸

def test_every_line_uses_the_kinds_and_columns_of_the_table(env):
    """적는 줄의 종류와 칸 이름은 `LINE_KINDS` 한 표에 모두 있어야 한다."""
    say("단추를 옮겨 주세요")
    answer("올릴까요?", "1", ("올리기",))
    answer("색을 바꿀까요?", None)
    merge_note.note(given("edit_bash_post", tool_use_id="t9", tool_input={"command": "gh pr merge 12 --merge"},
                          tool_response={"stdout": "MERGED"}))
    with open(words.owner_file(SID), "ab") as fh:
        fh.write(b"[]\n")
    say("깨진 뒤에 하신 말씀")
    found, table = rows(), ol.LINE_KINDS["owner.jsonl"]
    assert [r["k"] for r in found] == ["prompt", "answer", "no-answer", "promoted", "lost", "prompt"]
    for row in found:
        assert set(row) == {*ol.COMMON_FIELDS, *table[row["k"]]}, row["k"]


# ---------------------------------------------------------------- 지문 사슬이 없는 기록(judge.jsonl · keep.log)

def test_a_log_line_after_a_torn_line_starts_on_its_own_line(env):
    path = keep.session_dir(SID) / "judge.jsonl"
    keep.append_line(path, {"k": "하나"})
    with open(path, "ab") as fh:
        fh.write(b'\xff\n[1]\n"text"\n' + b"[" * 100_000 + b'\n{"k": "\xec')   # 끝없이 겹친 줄은 푸는 쪽이 못 견딘다
    keep.append_line(path, {"k": "둘"})
    assert [r["k"] for r in keep.read_lines(path)] == ["하나", "둘"]
    assert keep.read_lines(env.root / "없는 파일") == []


def test_a_fault_is_logged_whatever_its_text(env):
    """예외 글에는 반쪽 글자가 섞여 오기도 하고 아주 길기도 하다. 그것 때문에 기록을 잃거나 기록이 불어나지 않는다."""
    for text in ("이름 \ud83d.txt", "가" * 1_000):
        with keep.quiet(SID, "시험"):
            raise ValueError(text)
    assert faults() == [("시험", "ValueError: 이름 ?.txt"), ("시험", ("ValueError: " + "가" * 1_000)[:300])]


@pytest.mark.parametrize("stamp, want", [
    ("2026-12-24T07:11:05+09:00", "2026-12-24T07:11:05+09:00"),
    ("2026-12-23T22:11:05Z", "2026-12-24T07:11:05+09:00"),           # 대화 기록에는 세계 표준시로 적힌다
    ("2026-12-24T07:11:05", "2026-12-24T07:11:05+09:00"),            # 시간대가 없으면 한국 시간으로 본다
    ("0001-01-01T00:00:00+10:00", None), ("내일", None), ("", None), (None, None), (5, None)])
def test_a_stamp_is_read_as_korean_time(stamp, want):
    at = keep.moment(stamp)
    assert (at and at.isoformat()) == want


def test_reading_waits_out_a_file_that_is_being_replaced(env, monkeypatch):
    """Windows 에서 다른 훅이 파일을 막 바꿔 넣는 틈에는 잠깐 열리지 않는다."""
    say("단추를 옮겨 주세요")
    read, left = Path.read_bytes, [3]

    def busy(self):
        left[0] -= 1
        if left[0] >= 0:
            raise PermissionError("바꿔 넣는 중")
        return read(self)

    monkeypatch.setattr(Path, "read_bytes", busy)
    assert [w.text for w in words.load(SID)] == ["단추를 옮겨 주세요"]
    left[0] = 99
    with pytest.raises(PermissionError):
        words.load(SID)


# ---------------------------------------------------------------- 치우기 · 확인

def _age(folder: Path, days: int) -> None:
    then = time.time() - days * 86_400
    for path in [*folder.rglob("*"), folder]:
        os.utime(path, (then, then))


def test_prune_clears_only_windows_nobody_used(env):
    """예순 날 넘게 손대지 않은 창 폴더와 그 끝 표시만 치운다. 옛 카드가 열린 창 · 카드 폴더 · 요즘 창 · 창 폴더가 아닌 파일은 남는다."""
    for sid in ("old", "closed", "open-card", "used", "young"):
        say("말씀", sid=sid)
    (keep.session_dir("closed") / "card").write_text(" \n", encoding="utf-8")
    (keep.session_dir("open-card") / "card").write_text("w-1211-aaaa1111", encoding="utf-8")
    (env.root / "w-1211-aaaa1111").mkdir()
    for folder in (*map(keep.session_dir, ("old", "closed", "open-card", "used")), env.root / "w-1211-aaaa1111"):
        _age(folder, 61)
    _age(keep.session_dir("young"), 59)
    os.utime(words.owner_file("used"))
    keep.session_dir("just-made").mkdir()          # 훅이 막 만들고 아직 아무것도 안 적었다
    memo = env.root / "_sessions" / "memo.txt"
    memo.write_text("창 폴더가 아니다", encoding="utf-8")
    os.utime(memo, (0, 0))
    assert okl.prune(60) == ["closed", "old"]
    left = {"open-card", "used", "young"}
    assert {p.name for p in (env.root / "_sessions").iterdir()} == {*left, "just-made", "memo.txt"}
    assert {p.name for p in (env.root / "_heads" / "_sessions").iterdir()} == left
    assert (env.root / "w-1211-aaaa1111").is_dir()
    say("다시 연 창의 말씀", sid="old")          # 끝 표시까지 치웠으니 깨졌다고 하지 않는다
    assert [r["n"] for r in rows("old")] == [1] and log_rows("broken") == []


def test_prune_drops_old_and_broken_log_lines(env, monkeypatch):
    now = datetime.now(ol.KST)
    old, new = ({"t": (now - timedelta(days=d)).isoformat(timespec="seconds"), "e": "inject", "s": str(d)} for d in (61, 59))
    keep.log_file().parent.mkdir(parents=True)
    text = "\n".join([json.dumps(old), '{"t": "잘린 줄', "[1]", json.dumps(new)]) + "\n"
    keep.log_file().write_text(text, encoding="utf-8", newline="")
    monkeypatch.setattr(ol, "LOCK_WAIT_SEC", 0.1)
    with ol._Lock(keep.log_file()), pytest.raises(TimeoutError):   # 다른 훅이 적는 사이에 바꿔 넣으면 그 줄을 잃는다
        okl.prune(60)
    assert okl.prune(60) == []
    assert keep.log_file().read_text(encoding="utf-8") == json.dumps(new) + "\n"
    before = keep.log_file().stat().st_mtime_ns
    okl.prune(60)
    assert keep.log_file().stat().st_mtime_ns == before          # 걷을 줄이 없으면 손대지 않는다


def test_prune_on_an_empty_root_does_nothing(env):
    assert okl.prune() == [] and okl.verify() == {} and not env.root.exists()


def test_verify_tells_which_ledger_is_broken(env, capsys):
    for sid in ("fine", "cut", "gone", "bytes"):
        say("하나", sid=sid)
        say("둘", sid=sid)
    cut = words.owner_file("cut")
    cut.write_bytes(cut.read_bytes().splitlines(keepends=True)[0])
    words.owner_file("gone").unlink()
    words.owner_file("bytes").write_bytes(b"\xff\n")
    assert okl.verify() == {
        "_sessions/bytes/owner.jsonl": ["읽지 못했습니다(UnicodeDecodeError)"],
        "_sessions/cut/owner.jsonl": ["끝이 어긋납니다(.head 2번 · 실제 1번)"],
        "_sessions/gone/owner.jsonl": ["장부 파일이 통째로 없어졌습니다"]}
    assert okl.main(["verify"]) == 1
    assert capsys.readouterr().out.splitlines()[1:] == [
        "_sessions/cut/owner.jsonl: 끝이 어긋납니다(.head 2번 · 실제 1번)",
        "_sessions/gone/owner.jsonl: 장부 파일이 통째로 없어졌습니다", "깨진 장부 3개"]
    for sid in ("cut", "gone", "bytes"):
        say("셋", sid=sid)
    assert okl.main(["verify"]) == 0 and capsys.readouterr().out == "깨진 장부가 없습니다\n"
    _age(keep.session_dir("cut"), 61)
    _age(keep.session_dir("gone"), 31)
    assert okl.main(["prune"]) == 0 and capsys.readouterr().out == "치운 창 폴더 1개\n"
    assert okl.main(["prune", "--days", "30"]) == 0 and capsys.readouterr().out == "치운 창 폴더 1개\n"
    assert okl.main(["prune", "--days", "0"]) == 0 and "0개" in capsys.readouterr().out   # 오늘 쓴 창은 언제나 남는다
