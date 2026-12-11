"""카드 명령 읽는 쪽과 닫기(task_card_read) 시험 — 설계서 [A] 명령표 · [E3] · [Q] · [C], §7 U2c."""

from __future__ import annotations

import hashlib
import itertools
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import task_card_read as trc  # noqa: E402

SID = "aaaa1111-0000"
NAME = "w-1211-aaaa1111"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 뿌리 · log 방식 · 1초씩 늘어나는 시계 · 이 창 번호 · sync_commits 가짜."""
    root = tmp_path / "tasks"
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(root))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    base = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST)
    tick = itertools.count()
    monkeypatch.setattr(ol, "now_kst",
                        lambda: (base + timedelta(seconds=next(tick))).isoformat(timespec="seconds"))
    (tmp_path / "repo").mkdir()
    monkeypatch.setattr(trc, "PROJECT_ROOT", tmp_path / "repo")
    calls: list[tuple] = []
    monkeypatch.setattr(trc.oc, "sync_commits", lambda r, s: calls.append((str(r), s)) or [])
    return type("Env", (), {"path": tmp_path, "gate": gate, "calls": calls})()


def set_mode(env, mode: str) -> None:
    env.gate.write_text(json.dumps({"mode": mode, "mockup_window": 3}), encoding="utf-8")


class Card:
    """시험용 카드 짓기 — 장부 줄은 모두 `order_ledger.append()` 로 적고, 창의 card 파일을 맞춘다."""

    def __init__(self, name: str = NAME, sid: str = SID) -> None:
        self.name, self.sid = name, sid
        self.ev("open", base_commit="abc")
        self.ev("attached", session=sid, starts={f: self._count(f) + 1 for f in ("owner", "edits", "state")})
        self.card_file.parent.mkdir(parents=True, exist_ok=True)
        self.card_file.write_text(name + "\n", encoding="utf-8")

    @property
    def card_file(self) -> Path:
        return ol.tasks_root() / "_sessions" / self.sid / "card"

    def _path(self, f: str) -> Path:
        return ol.tasks_root() / "_sessions" / self.sid / f"{f}.jsonl"

    def _count(self, f: str) -> int:
        return len(ol.read(self._path(f))) if self._path(f).is_file() else 0

    def ev(self, kind: str, /, **fields) -> dict:
        return ol.append(ol.tasks_root() / self.name / "events.jsonl", kind, "test", **fields)

    def events(self) -> list[dict]:
        return ol.read(ol.tasks_root() / self.name / "events.jsonl")

    def prompt(self, text: str = "계속") -> dict:
        return ol.append(self._path("owner"), "prompt", "test", prompt_id="p", text=text)

    def edit(self, path: str, existed: bool = True) -> None:
        ol.append(self._path("edits"), "edit", "test", path=path, root="C:/DEV/FOMS", sha="s1",
                  tool_use_id="tu", existed=existed, tool="Edit", agent_type=None)

    def make_big(self) -> None:
        for i in range(4):  # 화면 파일 4개 = 큰 일 사유 `screens`
            self.edit(f"static/css/a{i}.css")

    def ask_answer(self, tag: str, picked: str = "닫아 주세요", tid: str = "t1") -> str:
        """표지가 든 질문 창과 그 답을 사장님 글 장부에 적고, `--pick` 에 줄 번호를 돌려준다."""
        ol.append(self._path("owner"), "ask", "test", tool_use_id=tid, qs=[{"q": f"닫을까요? {tag}"}], tag=tag)
        row = ol.append(self._path("owner"), "answer", "test", tool_use_id=tid, q=0, picked=picked)
        return f"{self.sid[:8]}:{row['n']}"


def run(capsys, *argv: str) -> tuple[int, str, str]:
    code = trc.main(list(argv))
    cap = capsys.readouterr()
    return code, cap.out, cap.err


def state(card: Card) -> dict:
    return trc.tcs.card_state(card.name, trc.PROJECT_ROOT)


def gate_rows() -> list[dict]:
    p = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return ol.read(p) if p.is_file() else []


# ---------------------------------------------------------------- 닫기 [E3]

def test_close_enforce_refuses_when_items_remain(env, capsys):
    set_mode(env, "enforce")
    c = Card()
    c.make_big()
    c.ev("no-mockup", reason="시안 없는 일이라 봄")
    code, out, _ = run(capsys, "close")
    assert code == 1
    assert "남은 항목" in out and "원문 올리기" in out
    assert "총괄이 풀어 준 줄" in out and "시안 없는 일이라 봄" in out  # 종류와 까닭
    assert not [r for r in c.events() if r["k"] == "closed"]
    assert c.card_file.read_text(encoding="utf-8").strip() == NAME
    assert [r.get("did") for r in gate_rows()] == ["deny"]


def test_close_log_closes_with_would_once(env, capsys):
    c = Card()
    c.make_big()
    code, out, err = run(capsys, "close")
    assert code == 0
    assert "경고" in err and "남은 항목" in err
    assert [r["k"] for r in c.events()][-1] == "closed"
    would = [r for r in gate_rows() if r.get("would") == "deny"]
    assert len(would) == 1 and would[0]["card"] == NAME
    # 다시 열어 또 닫아도 같은 짝은 한 번만 적는다
    c.ev("reopened")
    assert run(capsys, "close", "--card", NAME)[0] == 0
    assert len([r for r in gate_rows() if r.get("would") == "deny"]) == 1
    assert (ol.tasks_root() / NAME / "would" / "E3-close-remaining").is_file()


def test_close_off_mode_does_not_log(env, capsys):
    set_mode(env, "off")
    c = Card()
    c.make_big()
    assert run(capsys, "close")[0] == 0
    assert gate_rows() == []


def test_force_needs_every_remaining_number(env, capsys):
    set_mode(env, "enforce")
    c = Card()
    c.make_big()
    remaining = state(c)["remaining"]
    assert len(remaining) >= 2
    short = c.ask_answer(trc.tcs.ask_tag(NAME, remaining[:-1], "닫기"), tid="t1")
    code, _, err = run(capsys, "close", "--force", "--pick", short)
    assert code == 3 and "표지" in err
    assert not [r for r in c.events() if r["k"] in ("force", "closed")]
    full = c.ask_answer(trc.tcs.ask_tag(NAME, remaining, "닫기"), tid="t2")
    code, out, _ = run(capsys, "close", "--force", "--pick", full)
    assert code == 0
    rows = c.events()
    force = [r for r in rows if r["k"] == "force"][0]
    assert force["items"] == remaining and force["pick"] == full
    assert rows[-1]["k"] == "closed"


def test_force_rejects_keep_as_is_answer_and_wrong_tag_kind(env, capsys):
    set_mode(env, "enforce")
    c = Card()
    c.make_big()
    remaining = state(c)["remaining"]
    tag = trc.tcs.ask_tag(NAME, remaining, "닫기")
    assert run(capsys, "close", "--force", "--pick", c.ask_answer(tag, "그대로 두기", "t1"))[0] == 3
    promote = trc.tcs.ask_tag(NAME, remaining, "올리기")
    assert run(capsys, "close", "--force", "--pick", c.ask_answer(promote, "올려 주세요", "t2"))[0] == 3
    assert not [r for r in c.events() if r["k"] == "closed"]


def test_force_and_pick_go_together(env, capsys):
    Card()
    assert run(capsys, "close", "--force")[0] == 2
    assert run(capsys, "close", "--pick", "aaaa1111:1")[0] == 2


def test_light_card_status_and_close_are_zero(env, capsys):
    set_mode(env, "enforce")
    c = Card()
    c.edit("foms/a.py")
    code, out, _ = run(capsys, "status")
    assert code == 0 and "가벼운 카드" in out and out.splitlines()[-1] == "남은 항목 없음"
    code, out, _ = run(capsys, "close")
    assert code == 0 and out.strip() == f"카드 {NAME} 을 닫았습니다"
    assert gate_rows() == []


def test_close_writes_end_numbers_and_empties_card_file(env, capsys):
    c = Card()
    c.prompt("하나")
    c.prompt("둘")
    c.edit("foms/a.py")
    assert run(capsys, "close")[0] == 0
    closed = [r for r in c.events() if r["k"] == "closed"][0]
    assert closed["ends"] == {"owner": 2, "edits": 1, "state": 0}
    assert c.card_file.read_text(encoding="utf-8") == ""
    # 닫은 뒤 새 글은 이 카드의 범위 밖이다
    c.prompt("셋")
    assert trc.tcs.load_card(NAME, trc.PROJECT_ROOT).status == "closed"
    assert len(trc.tcs.load_card(NAME, trc.PROJECT_ROOT).owner) == 2


def test_close_with_two_sessions_writes_one_row_per_session(env, capsys):
    c = Card()
    c.prompt("하나")
    other = "bbbb2222-0000"
    ol.append(ol.tasks_root() / "_sessions" / other / "owner.jsonl", "prompt", "test", prompt_id="p", text="남의 글")
    c.ev("attached", session=other, starts={"owner": 1, "edits": 1, "state": 1})
    assert run(capsys, "close")[0] == 0
    ends = [r for r in c.events() if r["k"] == "closed"][0]["ends"]
    assert ends[SID]["owner"] == 1 and ends[other]["owner"] == 1


def test_close_twice_or_unknown_card_is_usage_error(env, capsys):
    Card()
    assert run(capsys, "close")[0] == 0
    code, _, err = run(capsys, "close", "--card", NAME)
    assert code == 2 and "이미 닫힌" in err
    assert run(capsys, "close", "--card", "없는-카드")[0] == 2


def test_no_session_and_no_card_name_is_two(env, capsys, monkeypatch):
    Card()
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    code, _, err = run(capsys, "status")
    assert code == 2 and "--card" in err
    assert run(capsys, "status", "--card", NAME)[0] == 0  # 이름을 주면 창 없이도 읽는다


def test_window_without_open_card_is_two(env, capsys):
    c = Card()
    c.card_file.write_text("", encoding="utf-8")
    code, _, err = run(capsys, "status")
    assert code == 2 and "열린 카드가 없습니다" in err


# ---------------------------------------------------------------- 상태 · sync_commits

def test_status_lists_items_released_lines_and_json(env, capsys):
    c = Card()
    c.make_big()
    c.ev("no-mockup", reason="화면이 아니라 서버 일")
    code, out, _ = run(capsys, "status")
    assert code == 1
    assert "큰 일 사유: 고친 화면 파일이 3개를 넘음" in out
    assert "[안 봄]" in out and "원문 올리기" in out
    assert 'no-mockup "화면이 아니라 서버 일"' in out
    code, out, _ = run(capsys, "status", "--json")
    data = json.loads(out)
    assert code == 1 and data["card"] == NAME and data["remaining"] and data["released"][0]["kind"] == "no-mockup"


@pytest.mark.parametrize("cmd", ["status", "close", "summary"])
def test_sync_commits_runs_first_and_once(env, capsys, monkeypatch, cmd):
    c = Card()

    def fake_sync(root, session):
        env.calls.append((str(root), session))
        c.make_big()  # 맨 앞에서 불렸다면 이 줄이 상태 계산에 들어간다
        return []

    monkeypatch.setattr(trc.oc, "sync_commits", fake_sync)
    code, out, _ = run(capsys, cmd)
    assert env.calls == [(str(trc.PROJECT_ROOT), SID)]
    if cmd == "status":
        assert code == 1 and "원문 올리기" in out
    if cmd == "summary":
        assert "큰 일 사유: 고친 화면 파일이 3개를 넘음" in out
    if cmd == "close":  # log 방식이라 닫히지만, 센 줄이 들어와 경고가 나온 것을 장부가 보여 준다
        assert [r for r in gate_rows() if r.get("would") == "deny"]


def test_read_only_commands_do_not_sync(env, capsys):
    c = Card()
    c.make_big()
    for argv in (["owner"], ["clause", "list"], ["ask-tag", "1"], ["brief-head"], ["judge-brief"]):
        run(capsys, *argv)
    assert env.calls == []


def test_sync_failure_is_only_a_warning(env, capsys, monkeypatch):
    Card()
    monkeypatch.setattr(trc.oc, "sync_commits", lambda r, s: (_ for _ in ()).throw(RuntimeError("git 없음")))
    code, _, err = run(capsys, "status")
    assert code == 0 and "커밋을 장부로 옮기지 못했습니다" in err


# ---------------------------------------------------------------- 표지 · 읽기

def test_judge_brief_first_line_variants(env, capsys):
    c = Card()
    c.make_big()
    code, out, _ = run(capsys, "judge-brief", "--goals")
    assert code == 0 and out.splitlines()[0] == f"[판정 {NAME} 목표]"
    assert run(capsys, "judge-brief")[1].splitlines()[0] == f"[판정 {NAME} 전부]"
    assert run(capsys, "judge-brief", "--items", "2,1")[1].splitlines()[0] == f"[판정 {NAME} #1 #2]"
    assert run(capsys, "judge-brief", "--items", "1", "--goals")[0] == 2
    assert run(capsys, "judge-brief", "--items", "99")[0] == 2


def test_ask_tag_forms(env, capsys):
    c = Card()
    c.make_big()
    remaining = state(c)["remaining"]
    assert len(remaining) >= 2
    assert run(capsys, "ask-tag", "2,1")[1].strip() == f"[카드 {NAME} #1 #2]"
    every = " ".join(f"#{n}" for n in remaining)
    assert run(capsys, "ask-tag", "--close")[1].strip() == f"[카드 {NAME} 닫기 {every}]"
    assert run(capsys, "ask-tag", "--promote")[1].strip() == f"[카드 {NAME} 올리기 {every}]"
    assert run(capsys, "ask-tag", "99")[0] == 2
    assert run(capsys, "ask-tag")[0] == 2
    assert run(capsys, "ask-tag", "1", "--close")[0] == 2


def test_ask_tag_close_without_remaining_is_two(env, capsys):
    Card()  # 가벼운 카드라 남은 항목이 없다
    code, _, err = run(capsys, "ask-tag", "--close")
    assert code == 2 and "남은 항목이 없어" in err


def test_brief_head_first_line(env, capsys):
    c = Card()
    c.ev("order", pick="aaaa1111:1", text="시안대로 해 주세요", part="시안대로 해 주세요")
    code, out, _ = run(capsys, "brief-head")
    assert code == 0 and out.splitlines()[0] == f"[작업 카드 머리 {NAME}]" and "시안대로 해 주세요" in out


def test_owner_shows_numbers_and_last(env, capsys):
    c = Card()
    c.prompt("첫째 글")
    c.prompt("둘째 글")
    c.ask_answer(f"[카드 {NAME} #1]", "고른 말")
    code, out, _ = run(capsys, "owner")
    lines = out.splitlines()
    assert code == 0 and len(lines) == 4
    assert lines[0].startswith("aaaa1111:1 ") and "첫째 글" in lines[0]
    assert "고르신 답" in lines[3] and "고른 말" in lines[3]
    last = run(capsys, "owner", "--last", "1")[1].splitlines()
    assert len(last) == 1 and last[0].startswith("aaaa1111:4 ")
    assert run(capsys, "owner", "--last", "0")[0] == 2


def test_clause_list(env, capsys):
    c = Card()
    assert "아직 없습니다" in run(capsys, "clause", "list")[1]
    c.ev("order", pick="aaaa1111:1", text="가. 나.", part="가. 나.")
    c.ev("clause", order=1, index=1, text="가.")
    c.ev("clause", order=1, index=2, text="나.")
    code, out, _ = run(capsys, "clause", "list")
    lines = out.splitlines()
    assert code == 0 and len(lines) == 2
    assert lines[0].startswith("#1 [안 봄] 원문 조각: 가.") and "원문 1 · 조각 2" in lines[1]
    assert run(capsys, "clause", "split")[0] == 2  # 나누기 · 합치기는 적는 쪽 몫이다


# ---------------------------------------------------------------- 카드 요약 [Q]

def judge_report(c: Card, agent: str, unclear: list[str]) -> None:
    vdir = ol.tasks_root() / c.name / "verdicts"
    vdir.mkdir(parents=True, exist_ok=True)
    body = "보고\n```judge-json\n" + json.dumps({"card": c.name, "unclear_words": unclear}, ensure_ascii=False) + "\n```\n"
    (vdir / f"{agent}.md").write_text(body, encoding="utf-8")
    sha = hashlib.sha256((vdir / f"{agent}.md").read_bytes()).hexdigest()
    c.ev("verdict", item=1, result="pass", agent=agent, report=sha)


def test_summary_has_every_part(env, capsys):
    c = Card()
    c.make_big()
    c.ev("order", pick="aaaa1111:1", text="목록에 담당 칸을 넣어 주세요. 색은 그대로.",
         part="목록에 담당 칸을 넣어 주세요.")
    c.ev("clause", order=1, index=1, text="목록에 담당 칸을 넣어 주세요.")
    c.ev("goal", criterion="담당 칸이 보인다", cmd="pytest -q", **{"for": [1]}, watch=[])
    c.ev("no-mockup", reason="목록 글만 바꾸는 일")
    c.ev("wording", text="담당", meaning="맡은 사람", basis="직원 채팅 3회")
    c.ev("cover", mockup="docs/design/mockups/list.html", lines="10-40", state="기본", viewport="1280",
         data="", sha="x", anchor="")
    tag = trc.tcs.ask_tag(NAME, [1], "")
    c.ask_answer(tag, "이대로 해 주세요", "t1")
    c.ask_answer(f"[카드 다른-카드 #1]", "예", "t2")  # 다른 카드의 표지는 세지 않는다
    ol.append(c._path("owner"), "ask", "test", tool_use_id="t3", qs=[{"q": "표지 없는 물음"}], tag="")
    judge_report(c, "ag1", ["주문 연결", "보류"])
    code, out, _ = run(capsys, "summary")
    assert code == 0
    for want in (f"[카드 요약 {NAME}]", "큰 일 사유: 고친 화면 파일이 3개를 넘음", "원문: 1건 — 첫 원문 「목록에 담당 칸을 넣어 주세요.」",
                 "시안 칸 1개:", "시안의 글자 덩어리 중 시안 칸이 덮는 수: 안 잼 (docs/design/mockups/list.html)",
                 "원문 조각 1개:", "목표 기준 1개:", "목표를 재는지 판정: 아직 없음", "항목 ", "남은 항목",
                 "승인: 없음", "총괄 주장:", "시안 없는 일이라고 함: 목록 글만 바꾸는 일",
                 "판정 일꾼의 합격이 아직 없음", "이번에 잡힌 낱말과 바꾼 말:", "「담당」 = 맡은 사람 (근거 직원 채팅 3회)",
                 "「주문 연결」", "「보류」", "이 카드에서 띄운 표지 든 질문 창: 1개", "총괄이 풀어 준 줄"):
        assert want in out, want


def test_summary_coverage_and_approvals(env, capsys):
    c = Card()
    c.make_big()
    mock = "docs/design/mockups/list.html"
    c.ev("cover", mockup=mock, lines="10-40", state="기본", viewport="1280", data="", sha="x", anchor="")
    c.ev("compare", report="r", sha="s", cover=0, code=0, mode="coverage", mockup=mock, total=12, covered=9)
    remaining = state(c)["remaining"]
    pick = c.ask_answer(trc.tcs.ask_tag(NAME, remaining, "닫기"), "닫아 주세요")
    c.ev("force", items=remaining, pick=pick)
    out = run(capsys, "summary")[1]
    assert f"시안의 글자 덩어리 12개 중 시안 칸이 덮는 9개 ({mock})" in out
    assert f"승인 1건:" in out and f"장부 {pick} — 고르신 글 「닫아 주세요」" in out


def test_summary_coverage_reads_each_mockup_line_by_mode(env, capsys):
    """적는 쪽(code=0, mode=coverage)과 읽는 쪽이 맞는다 — 시안 파일마다 자기 줄의 수를 보인다."""
    c = Card()
    c.make_big()
    for mock, total, covered in (("docs/design/mockups/a.html", 12, 9), ("docs/design/mockups/b.html", 5, 1)):
        c.ev("cover", mockup=mock, lines="1-9", state="기본", viewport="1280", data="", sha="x", anchor="")
        c.ev("compare", report="r", sha="s", cover=0, code=0, mode="coverage", mockup=mock, total=total,
             covered=covered)
    c.ev("compare", report="r", sha="s", cover=1, code=0)  # 일반 견주기 줄은 덮는 수로 읽지 않는다
    out = run(capsys, "summary")[1]
    assert "시안의 글자 덩어리 12개 중 시안 칸이 덮는 9개 (docs/design/mockups/a.html)" in out
    assert "시안의 글자 덩어리 5개 중 시안 칸이 덮는 1개 (docs/design/mockups/b.html)" in out
    assert "안 잼" not in out


def test_gate_line_keeps_big_reasons_apart_from_remaining(env, capsys):
    """gate 줄 `reasons` 는 큰 일 사유 그대로(보고가 읽는다), 남은 항목 번호는 `remaining` 칸."""
    c = Card()
    c.make_big()
    assert run(capsys, "close")[0] == 0
    row = [r for r in gate_rows() if r.get("would") == "deny"][0]
    assert row["reasons"] == state(c)["reasons"] == ["screens"]
    assert row["remaining"] == state(c)["remaining"] and row["remaining"]


def test_judge_meta_is_rechecked_through_session_subagents_dir(env, capsys, monkeypatch):
    """카드의 창 번호로 `<projects>/*/<창>/subagents` 를 찾아 판정 일꾼 meta.json 을 다시 본다."""
    c = Card()
    c.make_big()
    c.ev("check", item="저장 단추가 동작", kind="화면", auto="")
    judge_report(c, "ag1", [])
    proj = env.path / "projects"
    sub = proj / "proj-x" / SID / "subagents"
    sub.mkdir(parents=True)
    monkeypatch.setenv("FOMS_CLAUDE_PROJECTS_DIR", str(proj))
    ns = type("A", (), {"card": NAME})()
    pick = lambda: [it for it in trc._load(ns)[1]["items"] if it["no"] == 1][0]["status"]  # noqa: E731
    assert pick() == "합격"  # meta.json 이 없으면 따지지 않는다
    (sub / "agent-ag1.meta.json").write_text('{"agentType": "fixer"}', encoding="utf-8")
    assert pick() != "합격"
    out = run(capsys, "summary")[1]
    assert "목표를 재는지 판정" not in out  # 요약도 같은 폴더를 받아 길을 막지 않는다
    (sub / "agent-ag1.meta.json").write_text('{"agentType": "mockup-judge"}', encoding="utf-8")
    assert pick() == "합격"


def test_summary_light_card_and_empty_parts(env, capsys):
    Card().edit("foms/a.py")
    code, out, _ = run(capsys, "summary")
    assert code == 0
    for want in ("큰 일 사유: 없음(가벼운 카드", "원문: 아직 올리지 않음", "시안 칸: 없음", "원문 조각: 아직 없음",
                 "목표 기준: 아직 없음", "항목: 없음", "총괄 주장: 없음", "헷갈릴 글(처음 보는 직원 눈): 없음",
                 "표지 든 질문 창: 0개"):
        assert want in out, want


def test_summary_text_has_no_hanja(env, capsys):
    c = Card()
    c.make_big()
    out = run(capsys, "summary")[1] + run(capsys, "status")[1]
    assert not [ch for ch in out if "\u4e00" <= ch <= "\u9fff"]


def test_main_without_command_is_usage_error(env, capsys):
    assert run(capsys)[0] == 2
    assert run(capsys, "nothing")[0] == 2
    assert set(trc.COMMANDS) >= {"owner", "clause", "ask-tag", "brief-head", "judge-brief", "summary",
                                 "status", "close"}
