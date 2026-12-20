"""기간 보고가 빠진 잣대 #15 · #21 · #22 · #23 대신 세는 셋(12-14 사장님 답 「일주일 기록에 셋 더하기」).

(가) 카드를 열기 전 옛 커밋이 새 창 커밋 줄에 섞인 수 · (나) html 이 아닌 파일로 생긴 시안 칸 수 ·
(다) 판정 일꾼 보고를 카드에 적으려다 실패한 수(설계대로 버린 줄은 숫자만). 하나라도 0 이 아니면 끝 코드 0 을 내지 않는다.
장치는 `test_order_report.py` 의 것을 그대로 쓴다.
"""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from test_order_report import env, fill_pairs, gate_row, raw_append, run  # noqa: F401 — env 는 pytest 장치

import order_ledger as ol
import order_report as rep


def _line(lines: list[str], head: str) -> str:
    return next(x for x in lines if x.startswith(head))


def test_clean_week_shows_three_zero_lines_and_passes(env):
    fill_pairs(3, 10)
    lines, code = rep.report(7, "log")
    assert code == 0
    for name, _ in rep.PROOFS:
        assert _line(lines, name) == f"{name} 0건 (기준 0건)"


def _judge_skip(card: str, why: str, device: str = "judge_stop", agent: str = "a1") -> None:
    """실제 판정 훅이 남기는 버림 줄 꼴 그대로(`judge.log_skip`) — `would` · `ms` 칸이 없다."""
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", "judge", device=device, rule="judge-skip",
              session="sess0001", card=card, reasons=[why], agent=agent)


# 실제 카드 폴더에서 12-12 ~ 12-14 에 나온 설계대로 버린 까닭 글(gate_log.jsonl 그대로)
DESIGNED = ("백그라운드로 불러 보고 글이 오지 않았습니다(async_launched)",
            "지시문이 표지 한 줄이 아니었습니다(tagged 가 거짓)",
            "지시문이 표지 한 줄이 아니었습니다. 판정 일꾼을 표지 한 줄로 다시 불러 주세요",
            "판정 일꾼에게 덧말을 보낸 뒤의 보고입니다",
            "이 판정 호출에 없던 항목의 판정입니다(#24)",
            "판정하는 동안 메인 폴더의 파일이 바뀌었습니다(바뀐 폴더: C:\\DEV\\FOMS). 다른 창에서 고쳤을 수도 있으니, "
            "그 창의 일이 끝난 뒤에 판정 일꾼을 다시 불러 주세요")
FAILED = ("카드 장부를 읽거나 쓰지 못했습니다(TimeoutError: 잠금)",
          "창 장부를 읽거나 쓰지 못했습니다(OSError: x)",
          "창 기록을 읽지 못해 이 보고가 어느 판정 호출의 것인지 맞추지 못했습니다(LedgerError: x)")


def test_designed_judge_drops_show_number_only(env):
    """훅이 설계대로 버린 줄(실제 줄 꼴 — would 없음)은 기준에 걸리지 않고 숫자로만 보인다."""
    fill_pairs(3, 10)
    for why in DESIGNED:
        _judge_skip("c0", why)
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", "judge", device="judge", rule="judge-dropped",
              session="sess0001", card="c0", agent="a2", written=True, items=[24],
              reasons=["이번 판정 호출에 없던 항목(#24)의 판정은 합격이든 불합격이든 적지 않았습니다."])
    lines, code = rep.report(7, "log")
    assert _line(lines, "판정 일꾼 보고를") == "판정 일꾼 보고를 카드에 적으려다 실패함 0건 (기준 0건)"
    assert _line(lines, "훅이 규칙대로 버린") .startswith("훅이 규칙대로 버린 판정 보고 7건")
    assert code == 0


def test_judge_write_failure_blocks_ok(env):
    """훅이 적으려다 실패한 줄과 버림 줄조차 못 쓴 판정 훅 고장 줄은 기준 0건에 걸린다."""
    fill_pairs(3, 10)
    for why in FAILED:
        _judge_skip("c1", why, device="judge")
    _judge_skip("c1", DESIGNED[0])
    lines, code = rep.report(7, "log")
    assert _line(lines, "판정 일꾼 보고를") == "판정 일꾼 보고를 카드에 적으려다 실패함 3건 (기준 0건)" and code == 1
    assert _line(lines, "훅이 규칙대로 버린").startswith("훅이 규칙대로 버린 판정 보고 1건")
    ol.log_error("judge", "Traceback: KeyError: 'card'", "sess0001")  # 버림 줄조차 못 쓴 판정 훅 고장
    ol.log_error("edit_pre", "다른 훅", "sess0001")
    assert _line(rep.report(7, "log")[0], "판정 일꾼 보고를").startswith("판정 일꾼 보고를 카드에 적으려다 실패함 4건")


def test_unknown_judge_skip_text_counts_as_failed(env):
    """목록에 없는 까닭 글은 실패로 센다 — 모르면 깨끗하다고 하지 않는다."""
    fill_pairs(3, 10)
    _judge_skip("c1", "처음 보는 까닭 글입니다")
    d = rep.gather(7)
    assert (d["judge_failed"], d["judge_dropped"]) == (1, 0)


def test_judge_error_after_write_is_not_failed(env):
    """판정을 이미 카드에 적었거나 적을 것이 없던 뒤의 고장 줄(알림 줄 · 0줄 표시 · 버림 기록 못 씀)은 실패가 아니다."""
    fill_pairs(3, 10)
    for err in ("뺀 항목 줄을 gate_log 에 못 적음(OSError: x)", ".empty 표시를 지우지 못했습니다(OSError: x)",
                "판정 줄이 없다는 기록을 남기지 못했습니다: OSError: x",
                "다시 보고를 옮겨 적었다는 기록을 남기지 못했습니다: OSError: x"):
        ol.log_error("judge" if err[0] in "뺀." else "judge_stop", err, "sess0001")
    assert rep.gather(7)["judge_failed"] == 0


def test_judge_tree_print_errors_are_not_failed(env):
    """판정 뒤 메인 지문 까닭 줄을 못 쓴 고장 · 작업 폴더 지문 고장은 판정을 막지 않으니 실패가 아니다.

    훅이 실제로 남기는 글을 그대로 뽑아 견준다(글 머리가 바뀌면 깨진다). 300자에서 잘려도 머리로 가른다."""
    import sys
    sys.path.insert(0, str(Path(rep.__file__).resolve().parents[2] / ".claude" / "hooks"))
    from orderkeep import judge, judge_tree, tree_print
    fill_pairs(3, 10)
    why = judge_tree.MSG_MAIN_MOVED.format(roots="C:/DEV/FOMS" * 40)
    from unittest import mock
    real = judge.ol.append

    def append(path, *a, **k):
        if Path(path).name == "gate_log.jsonl":
            raise OSError("x")
        return real(path, *a, **k)

    with mock.patch.object(judge.ol, "append", append):
        judge._note_tree("c1", [why], "sess0001")  # 판정을 적은 뒤의 알림 줄 — gate_log 를 못 씀
    tree_print._log("judge_stop", "지문을 뜨지 못함(C:/x): TimeoutExpired", "sess0001")
    tree_print._log("judge", "지문을 견주지 못함: OSError: x", "sess0001")
    errs = ol.read(env / "_log" / "hook_errors.jsonl")
    assert len(errs) == 3 and errs[0]["err"].startswith("메인 지문 까닭 줄을 gate_log 에 못 적음(OSError)")
    d = rep.gather(7)
    assert d["errors"] == 3 and d["judge_failed"] == 0


def test_judge_drop_text_with_unknown_tail_is_failed(env):
    """버림 글 뒤에 모르는 글이 붙으면 버림 글과 다 맞지 않으니 실패다(머리만 맞춰 보지 않는다)."""
    fill_pairs(3, 10)
    _judge_skip("c1", "같은 일꾼의 두 번째 보고입니다 — 그런데 장부를 쓰지 못했습니다")
    d = rep.gather(7)
    assert (d["judge_failed"], d["judge_dropped"]) == (1, 0)


def test_each_judge_template_is_classified(env):
    """글 틀마다 한 줄씩 — 버림 틀은 버림으로, 실패 틀은 실패로 센다(틀 하나를 목록에서 지우면 깨진다)."""
    fill_pairs(3, 10)
    fill = lambda t: t.replace("{}", "x")  # noqa: E731
    for t in rep.JUDGE_DROP_OK + rep.JUDGE_DROP_LEGACY:
        _judge_skip("c1", fill(t))
    d = rep.gather(7)
    assert (d["judge_failed"], d["judge_dropped"]) == (0, len(rep.JUDGE_DROP_OK) + len(rep.JUDGE_DROP_LEGACY))
    for t in rep.JUDGE_WRITE_FAILED:
        _judge_skip("c1", fill(t))
    assert rep.gather(7)["judge_failed"] == len(rep.JUDGE_WRITE_FAILED)


def _hook_templates() -> tuple[set[str], set[str]]:
    """판정 훅 소스에서 버림 까닭 글 틀(`Skip` · `TreeSkip` · `log_skip` · `_skip`)과 고장 글 틀(`log_error` ·
    작업 폴더 지문 고장 `tree_print._log`)을 뽑는다.

    상수 · 다른 훅 모듈 상수 · 지역 대입 · 조건식 양쪽 · `.format` · f-string 을 풀고, 풀 수 없는 자리는 `{}` 로 둔다.
    잡은 `Skip` 을 그대로 넘기는 자리(틀 전체가 `{}`)는 처음 낸 곳에서 이미 뽑았으니 뺀다."""
    import ast
    import re
    hooks = Path(rep.__file__).resolve().parents[2] / ".claude" / "hooks" / "orderkeep"
    trees = {f: ast.parse((hooks / f"{f}.py").read_text(encoding="utf-8")) for f in
             ("judge", "judge_plan", "judge_tree", "judge_stop", "tree_print", "tree_wait")}
    names: dict[str, dict[str, list[ast.expr]]] = {}
    for f, tree in trees.items():
        found: dict[str, list[ast.expr]] = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                found.setdefault(n.targets[0].id, []).append(n.value)
        names[f] = found

    def texts(node: ast.expr, mod: str, depth: int = 0) -> set[str]:
        if depth > 8:
            return {"{}"}
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return {node.value}
        if isinstance(node, ast.JoinedStr):
            out = {""}
            for v in node.values:
                part = {v.value} if isinstance(v, ast.Constant) else (
                    texts(v.value, mod, depth + 1) if isinstance(v.value, (ast.Name, ast.Attribute)) else {"{}"})
                out = {a + b for a in out for b in part}
            return out
        if isinstance(node, ast.Name) and node.id in names[mod]:
            return set().union(*(texts(v, mod, depth + 1) for v in names[mod][node.id]))
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in names \
                and node.attr in names[node.value.id]:
            return set().union(*(texts(v, node.value.id, depth + 1) for v in names[node.value.id][node.attr]))
        if isinstance(node, ast.IfExp):
            return texts(node.body, mod, depth + 1) | texts(node.orelse, mod, depth + 1)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
            return {re.sub(r"\{[^{}]*\}", "{}", t) for t in texts(node.func.value, mod, depth + 1)}
        if isinstance(node, ast.Subscript):
            return texts(node.value, mod, depth + 1)
        return {"{}"}

    skips: set[str] = set()
    errors: set[str] = set()
    for f, tree in trees.items():
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            fn = n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else ""
            if fn in ("Skip", "TreeSkip") and n.args:
                skips |= texts(n.args[0], f)
            elif fn in ("log_skip", "_skip") and len(n.args) >= 3:
                skips |= texts(n.args[2], f)
            elif fn == "log_error" and len(n.args) >= 2 and f != "tree_print":
                errors |= texts(n.args[1], f)
            elif fn == "_log" and len(n.args) >= 2 and (f != "tree_print" or (
                    isinstance(n.args[0], ast.Name) and n.args[0].id == "device")):
                # 작업 폴더 지문 고장 줄 — 판정 훅이 `tree_print._log(DEVICE, …)` 로 남기거나, `tree_print` 가 판정 훅이
                # 넘긴 이름(`device`)으로 남긴다. 이름을 박아 둔 `tree_print` 자기 줄은 판정 훅 줄이 아니다.
                errors |= texts(n.args[1], f)
    return skips - {"{}"}, errors


def test_judge_lists_match_hook_messages():
    """버림 · 실패 목록이 판정 훅의 실제 까닭 글과 하나도 빠짐 · 남음 없이 맞는다 — 훅에 새 까닭이 생기면 깨진다."""
    skips, errors = _hook_templates()
    ok, failed = set(rep.JUDGE_DROP_OK), set(rep.JUDGE_WRITE_FAILED)
    assert len(ok) == len(rep.JUDGE_DROP_OK) and len(failed) == len(rep.JUDGE_WRITE_FAILED) and not ok & failed
    assert skips == ok | failed, (sorted(skips - ok - failed), sorted((ok | failed) - skips))
    # 판정 훅의 고장 글 가운데 판정을 막지 않는 것(이미 적었거나 적을 것이 없음)만 빼고, 나머지 고장은 실패다.
    # 판정 훅이 `log_error` 로 남기는 고장 글은 모두 판정을 이미 적었거나 적을 것이 없던 뒤의 것이다 — 새 고장 글이
    # 생기면 여기서 깨져, 판정을 막는 고장(실패로 셈)인지 뒤의 고장(뺌)인지 정하게 된다.
    assert {e.split("{}")[0] for e in errors} == set(rep.JUDGE_ERR_AFTER_WRITE)
    import sys
    sys.path.insert(0, str(Path(rep.__file__).resolve().parents[2] / ".claude" / "hooks"))
    from orderkeep import judge, judge_stop
    assert {judge_stop.ERR_NOTHING + ": ", judge_stop.ERR_RECORDED + ": "} <= set(rep.JUDGE_ERR_AFTER_WRITE)
    assert set(rep.JUDGE_DEVICES) == {judge.DEVICE, judge_stop.VIA}


def test_legacy_and_real_designed_texts_are_drops_not_failures(env):
    """예전 훅 글은 지금 훅 틀에 맞지 않고(지금은 안 쓴다), 실제 카드의 버림 글은 모두 버림으로 센다."""
    for legacy in rep.JUDGE_DROP_LEGACY:
        assert not rep._template_re(rep.JUDGE_DROP_OK + rep.JUDGE_WRITE_FAILED).fullmatch(legacy)
    fill_pairs(3, 10)
    for why in DESIGNED:
        _judge_skip("c0", why)
    assert (rep.gather(7)["judge_failed"], rep.gather(7)["judge_dropped"]) == (0, len(DESIGNED))


def test_non_html_cover_blocks_ok(env):
    fill_pairs(3, 10)
    ev = env / "w-1214-aaaa0000" / "events.jsonl"
    ol.append(ev, "cover", "t", mockup="docs/mockups/a.HTML", lines="1-5", state="s", viewport="v", data="d",
              sha="x", anchor="a")
    ol.append(ev, "cover", "t", mockup="docs/mockups/b.htm", lines="1-5", state="s", viewport="v", data="d",
              sha="x", anchor="a")
    assert run() == 0
    ol.append(ev, "cover", "t", mockup="docs/specs/a.md", lines="1-5", state="s", viewport="v", data="d",
              sha="x", anchor="a")
    lines, code = rep.report(7, "log")
    assert _line(lines, "html 이 아닌") == "html 이 아닌 파일로 생긴 시안 칸 1건 (기준 0건)" and code == 1


def test_non_html_cover_outside_period_is_not_counted(env):
    """기간(7일) 밖에 생긴 html 아닌 시안 칸은 세지 않는다."""
    from unittest import mock
    fill_pairs(3, 10)
    ev = env / "w-1201-aaaa0000" / "events.jsonl"
    with mock.patch.object(ol, "now_kst", lambda: "2026-11-01T09:00:00+09:00"):
        ol.append(ev, "cover", "t", mockup="docs/specs/a.md", lines="1-5", state="s", viewport="v", data="d",
                  sha="x", anchor="a")
    assert rep.gather(7)["non_html"] == 0 and run() == 0


def test_compare_row_with_mockup_is_not_a_cover(env):
    """비교 보고서 줄(`compare`)에도 `mockup` 칸이 있다 — 시안 칸 줄(`cover`)만 센다."""
    fill_pairs(3, 10)
    ol.append(env / "w-1214-aaaa0000" / "events.jsonl", "compare", "t", report="r.md", sha="x", cover=1, code=0,
              mode="m", total=1, covered=1, mockup="docs/specs/a.md")
    assert rep.gather(7)["non_html"] == 0


def _repo(tmp: Path) -> tuple[str, str, str]:
    """옛 커밋 하나 · 지금 커밋 하나를 가진 저장소."""
    def git(*a: str, date: str | None = None) -> str:
        e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                 GIT_COMMITTER_EMAIL="t@t")
        if date:
            e.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        return subprocess.run(["git", "-C", str(tmp), *a], env=e, capture_output=True, text=True, check=True).stdout.strip()
    tmp.mkdir()
    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "old", date="2020-01-01T00:00:00+09:00")
    old = git("rev-parse", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "new")
    return str(tmp), old, git("rev-parse", "HEAD")


def _at(when: datetime, fn, *a, **kw):
    """`fn` 이 적는 줄의 시각을 `when` 으로 둔다."""
    from unittest import mock
    with mock.patch.object(ol, "now_kst", lambda: when.isoformat(timespec="seconds")):
        return fn(*a, **kw)


def _card_with_commits(env: Path, root: str, shas: list[str], caught: datetime | None = None,
                       starts_edits: int = 1, sid: str = "sess0001") -> None:
    """창이 `caught` 에 처음 잡히고(사장님 글 장부 첫 줄) 지금 커밋 줄을 적은 뒤 카드가 열리고 창이 붙는다."""
    caught = caught or datetime.now().astimezone() - timedelta(hours=1)
    _at(caught, ol.append, env / "_sessions" / sid / "owner.jsonl", "prompt", "t", prompt_id="p", text="일")
    edits = env / "_sessions" / sid / "edits.jsonl"
    for i, (r, sha) in enumerate(_pairs(root, shas)):
        raw_append(edits, "shell-commit", path=f"f{i}.py", root=r, sha="s", commit=sha, existed=True,
                   tool_use_id=f"u{i}")
    ev = env / f"w-1214-{sid}" / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="x")
    ol.append(ev, "attached", "t", session=sid, starts={"owner": 1, "edits": starts_edits, "state": 1})


def _pairs(root: str, shas: list) -> list[tuple[str, str]]:
    return [x if isinstance(x, tuple) else (root, x) for x in shas]


def _git_at(repo: str, when: datetime) -> str:
    e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
             GIT_COMMITTER_EMAIL="t@t", GIT_AUTHOR_DATE=when.isoformat(timespec="seconds"),
             GIT_COMMITTER_DATE=when.isoformat(timespec="seconds"))
    subprocess.run(["git", "-C", repo, "commit", "-q", "--allow-empty", "-m", "c"], env=e, check=True)
    return subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


def test_fresh_commit_only_passes(env, tmp_path):
    fill_pairs(3, 10)
    root, _, new = _repo(tmp_path / "repo")
    _card_with_commits(env, root, [new, new])
    assert run() == 0


def test_commit_after_caught_before_card_is_not_old(env, tmp_path):
    """카드는 Bash 가 끝난 뒤 열려 첫 커밋보다 늦는 일이 흔하다 — 잣대는 창이 처음 잡힌 때(세 장부 첫 줄 가운데 가장 이른 것)다."""
    fill_pairs(3, 10)
    root, _, _ = _repo(tmp_path / "repo")
    now = datetime.now().astimezone()
    mid = _git_at(root, now - timedelta(minutes=30))
    _at(now - timedelta(minutes=10), raw_append, env / "_sessions" / "sess0001" / "state.jsonl", "judge_call", card="c")
    _card_with_commits(env, root, [mid], caught=now - timedelta(hours=1))
    assert rep.gather(7)["old_commits"] == 0 and run() == 0


def test_commit_before_caught_is_old(env, tmp_path):
    """창이 잡히기 2분 전 커밋도 옛 커밋이다(여유를 두지 않는다 — 커밋 옮기기 `_before` 와 같은 잣대)."""
    fill_pairs(3, 10)
    root, _, _ = _repo(tmp_path / "repo")
    now = datetime.now().astimezone()
    before = _git_at(root, now - timedelta(minutes=12))
    _card_with_commits(env, root, [before], caught=now - timedelta(minutes=10))
    assert rep.gather(7)["old_commits"] == 1 and run() == 1


def test_commit_row_with_unreadable_time_is_still_counted(env, tmp_path):
    """적힌 시각을 못 읽는 커밋 줄도 센다 — 고치기 전 줄이라고 빼지 않는다(모르면 깨끗하다고 하지 않는다)."""
    fill_pairs(3, 10)
    root, _, _ = _repo(tmp_path / "repo")
    now = datetime.now().astimezone()
    before = _git_at(root, now - timedelta(minutes=12))
    _at(now - timedelta(minutes=10), ol.append, env / "_sessions" / "sess0001" / "owner.jsonl", "prompt", "t",
        prompt_id="p", text="일")
    raw_append(env / "_sessions" / "sess0001" / "edits.jsonl", "shell-commit", t="시각 아님", path="f.py", root=root,
               sha="s", commit=before, existed=True, tool_use_id="u0")
    ev = env / "w-1214-sess0001" / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="x")
    ol.append(ev, "attached", "t", session="sess0001", starts={"owner": 1, "edits": 1, "state": 1})
    assert rep.gather(7)["old_commits"] == 1 and run() == 1


def test_old_commit_in_shell_commit_rows_blocks_ok(env, tmp_path):
    """옛 커밋이 섞이면 센다 — 같은 커밋이 두 줄이어도 한 번, 못 읽는 커밋도 센다."""
    fill_pairs(3, 10)
    root, old, new = _repo(tmp_path / "repo")
    _card_with_commits(env, root, [old, old, new, "0" * 40])
    lines, code = rep.report(7, "log")
    assert _line(lines, "카드를 열기 전") == "카드를 열기 전 옛 커밋이 새 창 커밋 줄에 섞임 2건 (기준 0건)"
    assert code == 1


def test_rows_outside_card_range_are_not_counted(env, tmp_path):
    """창이 붙기 전 줄(카드 범위 밖)의 옛 커밋은 세지 않는다."""
    fill_pairs(3, 10)
    root, old, new = _repo(tmp_path / "repo")
    _card_with_commits(env, root, [old, old, new], starts_edits=3)
    assert rep.gather(7)["old_commits"] == 0


def test_gone_worktree_asks_tool_repo_and_counts_once(env, tmp_path, monkeypatch):
    """줄에 적힌 작업 폴더가 없어졌으면 이 도구가 든 체크아웃에 다시 묻는다. 같은 커밋이 폴더 둘로 적혀도 한 번만 센다."""
    fill_pairs(3, 10)
    root, old, new = _repo(tmp_path / "repo")
    monkeypatch.setattr(rep, "TOOL_REPO", root)
    rep._COMMIT_TIMES.clear()
    gone = str(tmp_path / "gone-worktree")
    _card_with_commits(env, root, [(gone, new), (gone, old), (root, old)])
    assert rep.gather(7)["old_commits"] == 1


def test_rows_written_before_fix_commit_are_not_counted(env, tmp_path, monkeypatch):
    """12-12 사고를 고친 커밋(d36e01b1f)보다 앞서 적힌 커밋 줄은 세지 않는다."""
    fill_pairs(3, 10)
    root, old, _ = _repo(tmp_path / "repo")
    _card_with_commits(env, root, [old])
    assert rep.gather(7)["old_commits"] == 1
    monkeypatch.setattr(rep, "OLD_COMMIT_FIX_AT", datetime.now().astimezone() + timedelta(hours=1))
    assert rep.gather(7)["old_commits"] == 0


def test_card_opened_before_fix_still_counts_rows_written_after(env, tmp_path, monkeypatch):
    """사고 전에 연 카드라도 고친 뒤에 적힌 커밋 줄은 센다 — 카드째 빼면 고친 뒤 새 사고를 놓친다."""
    fill_pairs(3, 10)
    root, old, _ = _repo(tmp_path / "repo")
    now = datetime.now().astimezone()
    _at(now - timedelta(hours=3), _card_with_commits, env, root, [], caught=now - timedelta(hours=3))
    monkeypatch.setattr(rep, "OLD_COMMIT_FIX_AT", now - timedelta(hours=1))
    raw_append(env / "_sessions" / "sess0001" / "edits.jsonl", "shell-commit", path="g.py", root=root, sha="s",
               commit=old, existed=True, tool_use_id="g")
    assert rep.gather(7)["old_commits"] == 1


def test_same_commit_old_in_any_window_counts_once_whatever_the_order(env, tmp_path):
    """같은 커밋이 깨끗한 창과 옛 커밋으로 잡힌 창에 함께 적혀도, 읽는 순서와 상관없이 한 번 센다."""
    fill_pairs(3, 10)
    root, _, _ = _repo(tmp_path / "repo")
    now = datetime.now().astimezone()
    # 카드 폴더는 이름 순으로 읽는다 — 첫 짝은 깨끗한 창을 먼저, 둘째 짝은 옛 커밋으로 잡힌 창을 먼저 읽는다.
    for count, (clean, late) in enumerate((("sess0001", "sess0002"), ("sess0004", "sess0003")), start=1):
        mid = _git_at(root, now - timedelta(minutes=30 + count))
        _card_with_commits(env, root, [mid], caught=now - timedelta(hours=1), sid=clean)
        _card_with_commits(env, root, [mid], caught=now - timedelta(minutes=10), sid=late)
        assert rep.gather(7)["old_commits"] == count


def test_window_first_caught_by_commit_sync_uses_same_just_now_rule(env, tmp_path):
    """장부가 없던 창을 커밋 옮기기가 처음 잡으면 '지금 − 5분' 안 커밋은 옮긴다 — 보고도 같은 잣대로 옛 커밋이 아니다."""
    import order_commits as oc
    fill_pairs(3, 10)
    root, _, _ = _repo(tmp_path / "repo")
    now = datetime.now().astimezone()
    just = _git_at(root, now - timedelta(minutes=3))
    stale = _git_at(root, now - timedelta(minutes=8))
    edits = env / "_sessions" / "sess0001" / "edits.jsonl"
    for i, sha in enumerate((just, stale)):
        raw_append(edits, "shell-commit", path=f"f{i}.py", root=root, sha="s", commit=sha, existed=True,
                   tool_use_id=f"u{i}")
    ev = env / "w-1214-sess0001" / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="x")
    ol.append(ev, "attached", "t", session="sess0001", starts={"owner": 1, "edits": 1, "state": 1})
    first = datetime.fromisoformat(ol.read(edits)[0]["t"])
    assert oc.report_start("sess0001") == first - timedelta(seconds=oc.JUST_NOW_SECONDS)
    assert oc.session_start("sess0001") == ol.read(edits)[0]["t"]  # 훅 잣대는 그대로(첫 줄 시각)
    assert rep.gather(7)["old_commits"] == 1  # 5분보다 앞선 커밋만
    _at(now - timedelta(hours=1), ol.append, env / "_sessions" / "sess0001" / "owner.jsonl", "prompt", "t",
        prompt_id="p", text="일")
    assert oc.session_start("sess0001") == (now - timedelta(hours=1)).isoformat(timespec="seconds")


def test_proofs_do_not_hide_sample_short(env):
    """표본이 모자라면 셋이 0 이 아니어도 끝 코드는 2(표본 모자람)다."""
    fill_pairs(3, 9)
    _judge_skip("c0", FAILED[0])
    assert run() == 2


def test_clean_report_says_ask_owner_before_enforce(env):
    """끝 코드 0 이어도 바로 켜지 말고 사장님께 여쭤 승인을 받으라고 적는다(12-14 사장님 답 「바꾸기 전에 여쭙기」)."""
    fill_pairs(3, 10)
    lines, code = rep.report(7, "log")
    assert code == 0 and any("사장님께 여쭙고 승인을 받으세요" in x for x in lines)
    _judge_skip("c0", FAILED[0])
    assert not any("사장님께 여쭙고" in x for x in rep.report(7, "log")[0])


def test_judge_rows_do_not_count_as_big_cards(env):
    """판정 일꾼 줄(`judge-*`)만 있는 카드는 큰 일 카드로 세지 않는다 — 표본이 부풀면 안 된다."""
    fill_pairs(2, 12)
    gate_row("c9", "judge_stop", "judge-recorded", reasons=("판정 보고를 카드 c9 에 옮겨 적었습니다",))
    assert "c9" not in rep.gather(7)["big"] and run() == 2
