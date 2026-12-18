"""카드 명령 — 적는 쪽(task_card) 시험. 설계서 [A] 명령 표 · 원문 대조 규칙 · [H8], §7 U2b."""

from __future__ import annotations

import itertools
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import task_card as tc  # noqa: E402
import task_card_base as tcb  # noqa: E402
import task_card_state_load as tcsl  # noqa: E402
from task_card_state_items import build_items  # noqa: E402

SID = "aaaa1111-0000-4000-8000-000000000001"
SID_B = "bbbb2222-0000-4000-8000-000000000002"
PICK = "aaaa1111"
MOCK = "docs/design/mockups/x.html"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 뿌리 · 임시 저장소 · 창 번호 · 1초씩 늘어나는 시계."""
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    base = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST)
    tick = itertools.count()
    monkeypatch.setattr(ol, "now_kst",
                        lambda: (base + timedelta(seconds=next(tick))).isoformat(timespec="seconds"))
    repo = tmp_path / "repo"
    (repo / "docs" / "design" / "mockups").mkdir(parents=True)
    (repo / MOCK).write_text("\n".join(f"<p>{i}</p>" for i in range(1, 60)) + "\n", encoding="utf-8")
    monkeypatch.setattr(tcb, "_repo_root", lambda: repo)
    monkeypatch.setattr(tcb, "_work_root", lambda: repo)
    monkeypatch.setattr(tcb, "_head_commit", lambda: "abc123")
    return tmp_path


def run(*argv: str) -> int:
    return tc.main(list(argv))


def sess(sid: str = SID, f: str = "owner") -> Path:
    return ol.tasks_root() / "_sessions" / sid / f"{f}.jsonl"


def prompt(text: str, sid: str = SID) -> str:
    row = ol.append(sess(sid), "prompt", "t", prompt_id="p", text=text)
    return f"{sid[:8]}:{row['n']}"


def answer(picked: str, ask_text: str, sid: str = SID) -> str:
    tid = f"tu{len(ol.read(sess(sid))) if sess(sid).is_file() else 0}"
    ol.append(sess(sid), "ask", "t", tool_use_id=tid, qs=[{"q": ask_text}], tag="")
    row = ol.append(sess(sid), "answer", "t", tool_use_id=tid, q=ask_text, picked=picked)
    return f"{sid[:8]}:{row['n']}"


def events(name: str) -> list[dict]:
    return ol.read(ol.tasks_root() / name / "events.jsonl")


def kinds(name: str) -> list[str]:
    return [r["k"] for r in events(name)]


def card_name(sid: str = SID) -> str:
    return (ol.tasks_root() / "_sessions" / sid / "card").read_text(encoding="utf-8").strip()


def edit(path: str, sid: str = SID) -> None:
    ol.append(sess(sid, "edits"), "edit", "t", path=path, root="C:/DEV/FOMS", tool="Edit",
              agent_type=None, sha="s", existed=True, tool_use_id="te")


def start(name: str = "work") -> str:
    assert run("open", name) == 0
    return name


# ---------------------------------------------------------------- 필수 사례(U2b)

def test_record_commands_need_session_env(env, monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    assert run("open", "work") == 2
    assert run("add-check", "x", "--kind", "기타") == 2
    assert not (ol.tasks_root() / "work").exists()


def test_unknown_pick_number_exits_3(env):
    start()
    prompt("첫 글입니다.")
    assert run("order", "--pick", f"{PICK}:99") == 3
    assert run("order", "--pick", "zzzz9999:1") == 3
    assert run("order", "--pick", "엉터리") == 3
    assert "order" not in kinds("work")


def test_allow_without_tag_exits_3(env):
    start()
    prompt("시안대로 해 주세요.")
    run("order", "--pick", f"{PICK}:1")
    pick = answer("예", "이대로 가도 될까요?")
    assert run("allow", "1", "--pick", pick) == 3
    assert "allow" not in kinds("work")


def test_allow_tag_item_mismatch_exits_3(env):
    start()
    prompt("시안대로 해 주세요. 단추는 둘입니다.")
    run("order", "--pick", f"{PICK}:1")
    pick = answer("예", "다르게 해도 됩니까? [카드 work #2]")
    assert run("allow", "1", "--pick", pick) == 3
    assert "allow" not in kinds("work")


def test_allow_tag_card_mismatch_exits_3(env):
    start()
    prompt("시안대로 해 주세요.")
    run("order", "--pick", f"{PICK}:1")
    pick = answer("예", "다르게 해도 됩니까? [카드 other #1]")
    assert run("allow", "1", "--pick", pick) == 3


def test_allow_and_short_with_right_tag_pass(env):
    start()
    prompt("시안대로 해 주세요. 단추는 둘입니다.")
    run("order", "--pick", f"{PICK}:1")
    pick = answer("예", "다르게 해도 됩니까? [카드 work #1 #2]")
    assert run("allow", "1", "--pick", pick) == 0
    assert run("short", "2", "--pick", pick) == 0
    rows = [r for r in events("work") if r["k"] in ("allow", "short")]
    assert [(r["k"], r["item"], r["pick"]) for r in rows] == [("allow", 1, pick), ("short", 2, pick)]


def _tamper_no(name: str) -> int:
    import task_card_state as tcs
    st = tcs.card_state(name, repo_root=ol.tasks_root().parent / "repo")
    return next(it["no"] for it in st["items"] if it["auto"] == "tamper")


def _item_status(name: str, no: int) -> str:
    import task_card_state as tcs
    st = tcs.card_state(name, repo_root=ol.tasks_root().parent / "repo")
    return next(it["status"] for it in st["items"] if it["no"] == no)


def test_short_takes_tamper_virtual_item_and_sticks_by_auto(env):
    """판정으로 못 닫는 '셸이 장부를 건드림'은 표지 단 답으로 `short` 해 뺀다. 승인 줄은 `auto` · `upto` 로 붙어
    항목이 늘어 번호가 밀려도 따라가고, 새 장부 항목에는 붙지 않으며, 승인 뒤 새 tamper 줄이 생기면 다시 열린다."""
    start()
    prompt("시안대로 해 주세요.")
    run("order", "--pick", f"{PICK}:1")
    t = ol.append(ol.tasks_root() / "work" / "events.jsonl", "tamper", "t", file="_sessions/x/edits.jsonl", why="x")
    no = _tamper_no("work")
    assert run("allow", str(no), "--pick", answer("예", f"빼도 됩니까? [카드 work #{no}]")) == 2  # allow 는 받지 않는다
    assert run("short", str(no), "--pick", answer("예", "빼도 됩니까? [카드 work #1]")) == 3  # 표지 규칙은 그대로
    assert run("short", str(no), "--pick", answer("예", f"빼도 됩니까? [카드 work #{no}]")) == 0
    row = [r for r in events("work") if r["k"] == "short"][-1]
    assert (row["item"], row["auto"], row["upto"]) == (no, "tamper", t["n"])
    assert _item_status("work", no) == "승인됨"
    assert run("add-check", "나중 일", "--kind", "기타") == 0
    assert _tamper_no("work") == no + 1 and _item_status("work", no + 1) == "승인됨"
    assert _item_status("work", no) != "승인됨"  # 번호를 차지한 새 장부 항목에는 붙지 않는다
    ol.append(ol.tasks_root() / "work" / "events.jsonl", "tamper", "t", file="_log/x.jsonl", why="x")
    assert _item_status("work", no + 1) == "안 봄"


def test_keep_both_answer_cannot_approve(env):
    start()
    prompt("시안대로 해 주세요.")
    run("order", "--pick", f"{PICK}:1")
    pick = answer("그대로 두기", "다르게 해도 됩니까? [카드 work #1]")
    assert run("allow", "1", "--pick", pick) == 3


def test_approve_missing_item_exits_2(env):
    start()
    prompt("시안대로 해 주세요.")
    run("order", "--pick", f"{PICK}:1")
    pick = answer("예", "다르게 해도 됩니까? [카드 work #9]")
    assert run("allow", "9", "--pick", pick) == 2


def test_order_md_has_original_letter_for_letter(env):
    start()
    text = "  시안  대로   만들어 주세요!\n\n그 외에는 `그대로` 두세요.  Done?  끝."
    prompt(text)
    assert run("order", "--pick", f"{PICK}:1") == 0
    md = (ol.tasks_root() / "work" / "ORDER.md").read_text(encoding="utf-8")
    assert text in md
    assert [r["text"] for r in events("work") if r["k"] == "order"] == [text]


def test_order_part_stores_original_slice(env):
    start()
    text = "앞 문장입니다.  가운데   문장 입니다.  끝 문장입니다."
    prompt(text)
    assert run("order", "--pick", f"{PICK}:1", "--part", "가운데문장입니다.") == 0
    order = next(r for r in events("work") if r["k"] == "order")
    assert order["part"] == "가운데   문장 입니다."
    clauses = [r for r in events("work") if r["k"] == "clause"]
    assert [c["text"] for c in clauses] == ["가운데   문장 입니다."]
    assert clauses[0]["order"] == order["n"] and clauses[0]["index"] == 1
    md = (ol.tasks_root() / "work" / "ORDER.md").read_text(encoding="utf-8")
    assert "가운데   문장 입니다." in md and "앞 문장입니다." not in md


def test_order_part_not_in_text_exits_3(env):
    start()
    prompt("앞 문장입니다. 뒷 문장입니다.")
    assert run("order", "--pick", f"{PICK}:1", "--part", "없는 문장입니다.") == 3
    assert "order" not in kinds("work")


def test_order_splits_clauses_and_is_idempotent(env):
    start()
    prompt("하나입니다. 둘입니다?\n셋입니다!")
    assert run("order", "--pick", f"{PICK}:1") == 0
    assert run("order", "--pick", f"{PICK}:1") == 0
    assert kinds("work").count("order") == 1
    assert [r["text"] for r in events("work") if r["k"] == "clause"] == ["하나입니다.", "둘입니다?", "셋입니다!"]


def test_order_rejects_other_windows_text(env):
    start()
    other = prompt("딴 창의 글입니다.", sid=SID_B)
    assert run("order", "--pick", other) == 3


def test_order_rejects_machine_text(env):
    start()
    prompt("<task-notification>일꾼 보고</task-notification>")
    assert run("order", "--pick", f"{PICK}:1") == 3


def test_open_on_card_with_items_exits_2(env):
    start("first")
    assert run("add-check", "할 일", "--kind", "기타") == 0
    assert run("open", "second") == 2
    assert not (ol.tasks_root() / "second").exists()
    assert card_name() == "first"


def test_open_on_card_with_order_only_exits_2(env):
    start("first")
    prompt("글입니다")
    run("order", "--pick", f"{PICK}:1")
    assert run("open", "second") == 2


def test_open_on_empty_auto_card_leaves_moved_line(env):
    auto = "w-1211-aaaa1111"
    ol.append(ol.tasks_root() / auto / "events.jsonl", "open", "t", base_commit="x")
    ol.append(ol.tasks_root() / auto / "events.jsonl", "attached", "t", session=SID,
              starts={"owner": 1, "edits": 1, "state": 1})
    (ol.tasks_root() / "_sessions" / SID).mkdir(parents=True)
    (ol.tasks_root() / "_sessions" / SID / "card").write_text(auto + "\n", encoding="utf-8")
    prompt("글")
    assert run("open", "named") == 0
    assert kinds(auto)[-1] == "moved"
    assert events(auto)[-1]["to"] == "named"
    assert card_name() == "named"
    new = events("named")
    assert [r["k"] for r in new] == ["open", "attached"]
    assert new[1]["starts"] == {"owner": 1, "edits": 1, "state": 1}
    assert new[0]["base_commit"] == "abc123"
    assert tcsl.load_card(auto, repo_root=env / "repo").status == "moved"


def test_open_rules(env):
    assert run("open", "Bad Name") == 2
    assert run("open", "한글") == 2
    start("good-1")
    assert run("open", "good-1") == 0  # 이미 이 창의 카드
    ol.append(ol.tasks_root() / "taken" / "events.jsonl", "open", "t", base_commit="x")
    assert run("open", "taken") == 2


def test_open_after_close_starts_after_old_end(env):
    start("first")
    prompt("글 하나")
    prompt("글 둘")
    edit("foms/a.py")
    ol.append(ol.tasks_root() / "first" / "events.jsonl", "closed", "t",
              ends={SID: {"owner": 2, "edits": 1, "state": 0}})
    (ol.tasks_root() / "_sessions" / SID / "card").write_text("\n", encoding="utf-8")
    assert run("open", "second") == 0
    assert events("second")[1]["starts"] == {"owner": 3, "edits": 2, "state": 1}


def test_no_mockup_after_mockup_edit_exits_2(env):
    start()
    edit("foms/a.py")
    assert run("no-mockup", "시안 없는 일입니다") == 0
    edit(MOCK)
    n = kinds("work").count("no-mockup")
    assert run("no-mockup", "또 시안 없는 일입니다") == 2
    assert kinds("work").count("no-mockup") == n


def test_no_mockup_needs_reason(env):
    start()
    assert run("no-mockup", "  ") == 2


def test_attach_to_closed_card_exits_2(env):
    start("old")
    ol.append(ol.tasks_root() / "old" / "events.jsonl", "closed", "t",
              ends={SID: {"owner": 0, "edits": 0, "state": 0}})
    (ol.tasks_root() / "_sessions" / SID / "card").write_text("\n", encoding="utf-8")
    assert run("attach", "old") == 2
    assert card_name() == ""


def test_attach_missing_card_exits_2(env):
    assert run("attach", "nothing") == 2


def test_attach_joins_other_window_card(env, monkeypatch):
    start("shared")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID_B)
    prompt("나중 창의 글", sid=SID_B)
    assert run("attach", "shared") == 0
    attached = [r for r in events("shared") if r["k"] == "attached"]
    assert [r["session"] for r in attached] == [SID, SID_B]
    assert card_name(SID_B) == "shared"
    assert run("attach", "shared") == 0
    assert len([r for r in events("shared") if r["k"] == "attached"]) == 2


def test_attach_from_empty_card_leaves_moved(env):
    ol.append(ol.tasks_root() / "target" / "events.jsonl", "open", "t", base_commit="x")
    ol.append(ol.tasks_root() / "target" / "events.jsonl", "attached", "t", session=SID_B,
              starts={"owner": 1, "edits": 1, "state": 1})
    start("mine")
    assert run("attach", "target") == 0
    assert kinds("mine")[-1] == "moved"
    assert card_name() == "target"


def test_attach_blocked_when_current_card_has_items(env):
    ol.append(ol.tasks_root() / "target" / "events.jsonl", "open", "t", base_commit="x")
    start("mine")
    run("add-check", "할 일", "--kind", "기타")
    assert run("attach", "target") == 2


# ---------------------------------------------------------------- 나머지 명령

def test_cover_records_sha_and_numbers_item(env):
    start()
    assert run("cover", f"{MOCK}:10-20", "--state", "주문 > 저장", "--viewport", "pc",
               "--data", "주문 3건", "--anchor", "저장") == 0
    row = next(r for r in events("work") if r["k"] == "cover")
    assert row["mockup"] == MOCK and row["lines"] == "10-20" and row["viewport"] == "pc"
    assert row["sha"] == tcsl.sha256_file(env / "repo" / MOCK)
    assert build_items(tcsl.load_card("work", repo_root=env / "repo"))[0]["kind"] == "cover"


def test_cover_records_url_scope_real_state_login(env):
    start()
    base = ("--state", "주문 > 저장", "--viewport", "phone", "--anchor", "저장")
    assert run("cover", f"{MOCK}:10-20", *base, "--url", "erp/x", "--scope", ".week",
               "--real-state", "주 달력", "--login", "installer") == 0
    row = next(r for r in events("work") if r["k"] == "cover")
    assert (row["url"], row["scope"], row["real_state"], row["login"]) == ("erp/x", ".week", "주 달력", "installer")
    with pytest.raises(SystemExit):  # 모르는 이름표는 못 적는다
        run("cover", f"{MOCK}:10-20", *base, "--login", "root")


def test_cover_bad_input_exits_2(env):
    start()
    base = ["--state", "a > b", "--viewport", "pc", "--anchor", "x"]
    assert run("cover", f"{MOCK}:50-999", *base) == 2
    assert run("cover", "docs/design/mockups/none.html:1-2", *base) == 2
    assert run("cover", MOCK, *base) == 2
    assert "cover" not in kinds("work")


def test_uncover_needs_tagged_answer(env):
    start()
    run("cover", f"{MOCK}:1-5", "--state", "a > b", "--viewport", "phone", "--anchor", "x")
    bad = answer("예", "뺄까요?")
    assert run("uncover", "1", "--pick", bad) == 3
    good = answer("예", "뺄까요? [카드 work #1]")
    assert run("uncover", "1", "--pick", good) == 0
    assert build_items(tcsl.load_card("work", repo_root=env / "repo")) == []
    assert run("uncover", "1", "--pick", good) == 2


def test_small_only_new_screen_files(env):
    start()
    assert run("small", "foms/x.py", "작음") == 2
    assert run("small", "templates/partials/_a.html", "작음") == 2
    assert run("small", "templates/orders/new_page.html", "작은 화면입니다") == 0
    row = next(r for r in events("work") if r["k"] == "small")
    assert row["file"] == "templates/orders/new_page.html"


def test_clause_split_and_merge_only_add(env):
    start()
    prompt("가나다 라마바. 사아자.")
    run("order", "--pick", f"{PICK}:1")
    assert run("clause", "split", "1", "--at", "라마바") == 0
    texts = [r["text"] for r in events("work") if r["k"] == "clause"]
    assert texts[:2] == ["가나다 라마바.", "사아자."] and texts[2:] == ["가나다", "라마바."]
    assert run("clause", "split", "1", "--at", "없는글") == 2
    assert run("clause", "merge", "2", "1") == 0
    assert [r["text"] for r in events("work") if r["k"] == "clause"][-1] == "가나다 라마바. 사아자."
    assert run("clause", "merge", "1", "1") == 2
    assert run("clause", "merge", "1", "99") == 2
    idx = [r["index"] for r in events("work") if r["k"] == "clause"]
    assert idx == sorted(set(idx))


def test_goal_add_check_research_wording_already(env):
    start()
    prompt("하나입니다. 둘입니다.")
    run("order", "--pick", f"{PICK}:1")
    assert run("goal", "저장이 1초 안", "--cmd", "pytest -q t.py", "--for", "1,2",
               "--watch", "t.py", "foms/a.py") == 0
    goal = next(r for r in events("work") if r["k"] == "goal")
    assert goal["for"] == [1, 2] and goal["watch"] == ["t.py", "foms/a.py"]
    assert run("goal", "x", "--cmd", "c", "--for", "9") == 2
    assert run("goal", "x", "--cmd", "c", "--for", "가") == 2
    assert run("add-check", "돈 셈 확인", "--kind", "돈") == 0
    with pytest.raises(SystemExit):
        run("add-check", "x", "--kind", "엉터리")
    assert run("research", "add", "docs/a.md", "조사 한 줄") == 0
    assert run("wording", "add", "미정", "아직 안 정함", "--basis", "직원이 쓰는 말") == 0
    assert run("already", "이미 있음", "--evidence", "foms/a.py:10", "--for", "1") == 0
    assert run("already", "이미 있음", "--evidence", "foms/a.py", "--for", "1") == 2
    got = kinds("work")
    for k in ("goal", "check", "research", "wording", "already"):
        assert k in got


def test_forwarding_to_read_module(env, monkeypatch):
    calls: list[list[str]] = []

    class Fake:
        @staticmethod
        def main(argv):
            calls.append(argv)
            return 7

    monkeypatch.setitem(sys.modules, "task_card_read", Fake)
    assert run("owner", "--last", "3") == 7
    assert run("clause", "list") == 7
    assert run("close") == 7
    assert calls == [["owner", "--last", "3"], ["clause", "list"], ["close"]]


def test_forward_without_read_module_exits_2(env, monkeypatch):
    monkeypatch.setitem(sys.modules, "task_card_read", None)
    assert run("status") == 2


def test_extract_part_keeps_original_spacing():
    assert tc.extract_part("가 나.  다   라 마.", "다라마.") == "다   라 마."
    assert tc.extract_part("가 나. 다 라.", "가나. 다라.") == "가 나. 다 라."
    assert tc.extract_part("가 나. 다 라.", "나.") is None
    assert tc.extract_part("가 나.", "") is None


def test_screen_shas_read_file_at_edit_row_root_not_card_repo(env):
    """다른 작업 폴더에서 고친 화면은 그 폴더의 파일로 지문을 잰다(카드 읽는 폴더 파일이 아니다)."""
    import hashlib
    from types import SimpleNamespace

    sys.path.insert(0, str(REPO))
    from tools.qa import mockup_compare as mc

    work = env / "other_work"
    (work / "templates").mkdir(parents=True)
    (work / "templates" / "a.html").write_text("고친 화면", encoding="utf-8")
    card_repo = env / "card_repo"
    (card_repo / "templates").mkdir(parents=True)
    (card_repo / "templates" / "a.html").write_text("카드 폴더의 옛 화면", encoding="utf-8")
    want = hashlib.sha256("고친 화면".encode("utf-8")).hexdigest()
    row = {"k": "edit", "path": "templates/a.html", "root": str(work), "sha": want}
    data = SimpleNamespace(edits=[row], repo_root=card_repo)
    assert mc.screen_shas(data) == {"templates/a.html": want}
