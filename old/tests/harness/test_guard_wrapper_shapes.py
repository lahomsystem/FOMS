"""안전장치가 앞말 · 셸 문법 · 명령 안의 명령으로 싼 push · 작업 폴더 만들기를 읽는가
(설계서 2026-12-09 guard-wrapper-and-ledger-attribution F1, 시험 목록 1~6번).

임시 git 저장소(원격 bare + 메인 클론)로 안전장치의 실제 판정을 본다. 진짜 push 는 하지 않는다.
메인에는 원장에 없는 커밋이 하나 있다 — 그래서 바른 답은 운영 push 묻기 · deploy push 묻기 · 작업 폴더 만들기 막기다.
"""
from __future__ import annotations

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HARNESS = REPO_ROOT / "tools" / "harness"
SID = "sess-wrapper-shapes"
ME = ("-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false")


def _load(name: str, path: Path):
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


GUARD = _load("guard_policy_wrapper_shapes_ut", HARNESS / "guard_policy.py")
LEDGER = _load("session_commit_ledger_wrapper_shapes_ut", HARNESS / "session_commit_ledger.py")


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *ME, *args], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name + "\n", encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", name)
    return _git(repo, "rev-parse", "HEAD")


def _make_repos(tmp: Path) -> dict[str, Path]:
    bare, main = tmp / "origin.git", tmp / "main"
    _git(tmp, "init", "-q", "--bare", str(bare))
    _git(tmp, "clone", "-q", str(bare), str(main))
    _git(main, "checkout", "-q", "-b", "deploy")
    _commit(main, "base.txt")
    _git(main, "push", "-q", "-u", "origin", "deploy")
    return {"tmp": tmp, "main": main}


@pytest.fixture(scope="module")
def foreign(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """원장에 없는 커밋이 하나 있는 저장소 — deploy push 는 물어야 한다."""
    repos = _make_repos(tmp_path_factory.mktemp("shape_foreign"))
    _commit(repos["main"], "unknown.txt")
    return repos


@pytest.fixture(scope="module")
def own(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """이 세션이 만든 커밋만 있는 저장소 — deploy push 는 통과해야 한다."""
    repos = _make_repos(tmp_path_factory.mktemp("shape_own"))
    sha = _commit(repos["main"], "mine.txt")
    LEDGER.append_commit(str(repos["main"]), SID, sha)
    return repos


def _verdict(command: str, repos: dict[str, Path]) -> tuple[str, str]:
    main = str(repos["main"])
    return GUARD.classify_command(command, project_root=main, session_id=SID, cwd=main)


def _insert_after_git(c: str, extra: str) -> str:
    return c.replace("git ", f"git {extra} ", 1)


# 이름 -> 명령 `c` 를 싸는 함수. 앞 열한 꼴은 고치기 전에도 걸리던 것, 나머지는 새던 것.
KNOWN_FORMS = {
    "bare": lambda c: c,
    "quoted_git": lambda c: c.replace("git ", '"git" ', 1),
    "git_dash_c": lambda c: _insert_after_git(c, "-c core.x=y"),
    "env": lambda c: f"env {c}",
    "env_assign": lambda c: f"GIT_TRACE=0 {c}",
    "true_semicolon": lambda c: f"true; {c}",
    "false_or": lambda c: f"false || {c}",
    "after_newline": lambda c: f"echo a\n{c}",
    "bash_c": lambda c: f'bash -c "{c}"',
    "subshell": lambda c: f"( {c} )",
    "timeout": lambda c: f"timeout 60 {c}",
}
LEAKY_FORMS = {
    "time": lambda c: f"time {c}",
    "time_p": lambda c: f"time -p {c}",
    "command": lambda c: f"command {c}",
    "exec": lambda c: f"exec {c}",
    "nice": lambda c: f"nice -n 10 {c}",
    "builtin_command": lambda c: f"builtin command {c}",
    "winpty": lambda c: f"winpty {c}",
    "stdbuf": lambda c: f"stdbuf -oL {c}",
    "cmd_c": lambda c: f"cmd //c {c}",
    "eval_bare": lambda c: f"eval {c}",
    "eval_quoted": lambda c: f'eval "{c}"',
    "bang": lambda c: f"! {c}",
    "braces": lambda c: f"{{ {c}; }}",
    "if_then": lambda c: f"if true; then {c}; fi",
    "if_cond": lambda c: f"if {c}; then echo ok; fi",
    "for_do": lambda c: f"for i in 1; do {c}; done",
    "while_do": lambda c: f"while true; do {c}; break; done",
    "function": lambda c: f"f() {{ {c}; }}; f",
    "background_sleep": lambda c: f"sleep 0 & {c}",
    "background_echo": lambda c: f"echo hi & {c}",
    "dollar_paren": lambda c: f'out=$({c} 2>&1); echo "$out"',
    "dollar_paren_in_quotes": lambda c: f'echo "$({c} 2>&1 | tail -3)"',
    "backtick": lambda c: f"out=`{c}`; echo $out",
    "leading_redirect": lambda c: f"2>/dev/null {c}",
    "powershell_if": lambda c: f"if ($true) {{ {c} }}",
    "sudo_net": lambda c: f"sudo -E {c}",
    "subshell_to_file": lambda c: f"({c}) > $D/log 2>&1",
    "cd_subshell_to_file": lambda c: f"(cd . && {c}) >> 'my log'",
    "if_subshell_to_file": lambda c: f"if ({c}) &> log; then echo ok; fi",
    "subshell_from_file": lambda c: f"({c}) < /dev/null",
}
ALL_FORMS = {**KNOWN_FORMS, **LEAKY_FORMS}

COMMANDS = {
    "prod_push": ("git push origin HEAD:production", "ask"),
    "deploy_push": ("git push origin HEAD:deploy", "ask"),
}


@pytest.mark.parametrize("form", sorted(ALL_FORMS))
@pytest.mark.parametrize("cmd", sorted(COMMANDS))
def test_push_shapes_are_asked(cmd: str, form: str, foreign) -> None:
    """운영 push · 남의 커밋이 섞인 deploy push 는 어떻게 싸도 묻는다."""
    command, expected = COMMANDS[cmd]
    decision, label = _verdict(ALL_FORMS[form](command), foreign)
    assert decision == expected, (form, command, decision, label)


@pytest.mark.parametrize("form", sorted(ALL_FORMS))
def test_worktree_add_shapes_are_denied(form: str, foreign) -> None:
    """직접 작업 폴더 만들기는 어떻게 싸도 막는다."""
    command = f"git worktree add --detach {foreign['tmp'].as_posix()}/x HEAD"
    decision, label = _verdict(ALL_FORMS[form](command), foreign)
    assert decision == "deny", (form, decision, label)
    assert "session_worktree.py create" in label


def test_cd_then_if_then_push_is_asked(foreign) -> None:
    main = foreign["main"].as_posix()
    cmd = f"cd {main} && if true; then git push origin HEAD:production; fi"
    assert _verdict(cmd, foreign)[0] == "ask"


# 4절 '막지 않을 예외' — 고치기 전과 판정이 같아야 한다(전부 통과).
PASS_COMMANDS = [
    "echo git push origin HEAD:production",
    'grep -rn "git push origin production" docs/',
    'git commit -m "fix: git push origin production 가드"',
    'gh pr create --title "git push 가드" --body "git worktree add 막기"',
    "echo '$(git push origin HEAD:production)'",
    "echo \\$(git push origin HEAD:production)",
    "git push --dry-run origin HEAD:deploy",
    "time git push --dry-run origin HEAD:deploy",
    "command -v git",
    "if true; then echo ok; fi",
    "for f in a b; do echo $f; done",
    "awk '{print $1}' x.txt",
    "python x.py > out.txt 2>&1 &",
    "git log -1 2>&1 | head -3",
    'echo "$(git log -1 --format=%h)"',
    'git commit -q -m "msg" && echo "git push 는 나중에"',
    "git status --short & git log -1",
    "git stash show stash@{0}",
    "find . -name '*.pyc' -exec rm {} \\;",
]


@pytest.mark.parametrize("command", PASS_COMMANDS)
def test_text_only_and_ordinary_commands_pass(command: str, foreign) -> None:
    assert _verdict(command, foreign) == ("allow", ""), command


# 내 커밋만 실은 deploy push — 앞말을 읽어 냈으니 맨몸과 같게 통과, 모르는 앞말(sudo)만 그물에 걸려 묻는다.
OWN_PASS_FORMS = ["bare", "time", "command", "env", "if_then", "braces", "dollar_paren", "powershell_if", "for_do", "subshell_to_file"]


@pytest.mark.parametrize("form", OWN_PASS_FORMS)
def test_own_commits_only_push_passes_in_known_wrappers(form: str, own) -> None:
    command = "git push origin HEAD:deploy"
    assert _verdict(ALL_FORMS[form](command), own) == ("allow", ""), form


def test_unknown_wrapper_net_asks_even_for_own_commits(own) -> None:
    decision, label = _verdict("sudo -E git push origin HEAD:deploy", own)
    assert decision == "ask", label


def test_net_dry_run_force_and_worktree_exceptions(own) -> None:
    tmp = own["tmp"].as_posix()
    assert _verdict("sudo -E git push --dry-run origin HEAD:deploy", own)[0] == "allow"
    assert _verdict("sudo git push --force origin HEAD:deploy", own)[0] == "deny"
    assert _verdict(f"sudo git worktree add -b promote/own-1 {tmp}/p origin/deploy", own)[0] == "allow"
    assert _verdict(f"time git worktree add -b promo/all-1 {tmp}/p origin/production", own)[0] == "allow"
    assert _verdict(f"for i in 1; do git worktree add -b promote/x {tmp}/p origin/deploy; done", own)[0] == "allow"
    assert _verdict('sudo echo "git push origin HEAD:production"', own)[0] == "allow"  # 따옴표 안은 그물이 열지 않는다
    assert _verdict("sudo cat notes-about-git-push.txt", own)[0] == "allow"


def test_wrapped_dangerous_commands_get_existing_rules(own) -> None:
    """반복문 · 조건문 안의 운영 서버 접속 · 파일 되돌리기에도 지금 있는 규칙이 걸린다."""
    assert _verdict("for s in web WORKER; do railway ssh -s $s -e production; done", own)[0] == "ask"
    assert _verdict('for f in a b; do git checkout --ours -- "$f"; done', own)[0] == "ask"
    assert _verdict("if true; then git reset --hard HEAD~1; fi", own)[0] == "ask"
    assert _verdict("for f in a; do rm -rf /; done", own)[0] == "deny"


def test_find_push_segments_sees_wrapped_pushes() -> None:
    wrapped = [
        "time git push origin deploy",
        "env FOO=1 git push origin deploy",
        "( git push origin deploy )",
        "FOO=1 git push origin deploy",
        "if true; then git push origin deploy; fi",
        "{ git push origin deploy; }",
        'out=$(git push origin deploy 2>&1); echo "$out"',
        "nice -n 10 git push origin deploy",
    ]
    for command in wrapped:
        found = GUARD.find_push_segments(command)
        assert len(found) == 1 and found[0]["kind"] == "git_push", (command, found)
        assert found[0]["targets"] == ["deploy"], (command, found)
    assert GUARD.find_push_segments("echo 'git push origin deploy'") == []
    assert GUARD.find_push_segments('grep "git push" docs') == []
    assert GUARD.find_push_segments("time git push --dry-run origin deploy")[0]["dry_run"] is True


# ---------------------------------------------------------------------------
# 검토 보강(2026-12-09) — 큰따옴표 안 이스케이프 · 줄 이음 · 하위 셸 옵션 · 지수 시간 · push 대상 읽기
# ---------------------------------------------------------------------------

def test_escaped_quote_inside_double_quotes_does_not_hide_next_commands(foreign) -> None:
    r"""큰따옴표 안 `\"` · `\` 는 따옴표를 닫지 않는다 — 뒤 명령이 글자로 묻히면 안 된다."""
    assert _verdict(r'echo "{\"a\": 1}" > f.json && git push -f origin HEAD:production && echo "ok"', foreign)[0] == "deny"
    assert _verdict(r'echo "a\\" && git push -f origin HEAD:production', foreign)[0] == "deny"
    plain = _verdict("git reset --hard origin/deploy", foreign)
    assert plain[0] != "allow"
    assert _verdict(r'grep -rn "\"success\"" foms/ | head -3; git reset --hard origin/deploy; echo "done"', foreign) == plain
    found = GUARD.find_push_segments(r'echo "\"x\""; git push origin deploy; echo "y"')
    assert [f["targets"] for f in found] == [["deploy"]], found
    assert GUARD._split_segments(r'echo "\"x\""; ls') == [r'echo "\"x\""', "ls"]
    assert GUARD._split_segments(r'echo "a\\" ; ls') == [r'echo "a\\"', "ls"]
    outer, inners = GUARD._extract_substitutions(r'echo "a\"b" <(cat x)')
    assert inners == ["cat x"], (outer, inners)


def test_unterminated_double_quote_still_splits_so_nothing_hides(foreign) -> None:
    """윈도 경로처럼 `\"` 로 끝나 따옴표가 안 닫혀도 뒤 push 를 놓치지 않는다."""
    assert _verdict(r'echo "C:\dir\" && git push origin HEAD:production', foreign)[0] == "ask"


def test_line_continuation_is_not_a_boundary(foreign) -> None:
    r"""따옴표 밖 `\` + 줄바꿈은 줄 이음이다 — 그 자리에서 자르면 push 인자가 사라진다."""
    assert _verdict("git push \\\n  origin HEAD:production", foreign)[0] == "ask"
    assert _verdict("git push \\\n --force \\\n origin HEAD:production", foreign)[0] == "deny"
    assert _verdict("echo ok \\\n && git push origin HEAD:production", foreign)[0] == "ask"
    found = GUARD.find_push_segments("git push \\\n origin deploy")
    assert [f["targets"] for f in found] == [["deploy"]], found
    # 홑따옴표 안은 그대로, 줄 이음 뒤 평범한 글은 판정이 바뀌지 않는다.
    assert GUARD._split_segments("echo 'a \\\nb'") == ["echo 'a \\\nb'"]
    assert _verdict("echo 'x \\\n y' && git status", foreign) == ("allow", "")
    assert _verdict("git log \\\n --oneline -1", foreign) == ("allow", "")


SHELL_C_PUSH = [
    'powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "git push origin HEAD:production"',
    "powershell -NoProfile -Command git push origin HEAD:production",
    'pwsh -NoLogo -c "git push origin HEAD:production"',
    "bash -ec 'git push origin HEAD:production'",
    "bash -xc 'git push origin HEAD:production'",
    "bash -o pipefail -c 'git push origin HEAD:production'",
    "bash -O extglob -c 'git push origin HEAD:production'",
    "bash --norc -c 'git push origin HEAD:production'",
    "sh -ec 'git push origin HEAD:production'",
    "bash -lc 'git push origin HEAD:production'",
]


@pytest.mark.parametrize("command", SHELL_C_PUSH)
def test_shell_c_with_options_before_command_flag_is_read(command: str, foreign) -> None:
    assert _verdict(command, foreign)[0] == "ask", command


@pytest.mark.parametrize(
    "command",
    [
        "bash script.sh -c 'git push origin production'",
        "bash -o pipefail script.sh --verbose",
        "powershell -File run.ps1 -Command 'git push origin production'",
    ],
)
def test_shell_c_does_not_open_past_a_script_name(command: str, foreign) -> None:
    assert _verdict(command, foreign) == ("allow", ""), command


def test_unmatched_substitution_openers_are_linear_time() -> None:
    """짝 없는 `$(` 가 많아도 판정이 지수 시간으로 늘지 않는다."""
    import time

    for count in (22, 200):
        command = "$( " * count + "git status"
        started = time.perf_counter()
        GUARD.classify_command(command)
        GUARD.find_push_segments(command)
        assert time.perf_counter() - started < 1.0, count


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("git push origin HEAD:$(echo production)", "ask"),
        ("git push origin HEAD:`echo production`", "ask"),
        ('git push origin "$BR"', "ask"),
        ("git push origin $BR", "ask"),
        ('git push origin HEAD:"production"', "ask"),
        ("git push origin HEAD:prod''uction", "ask"),
        ("git push origin HEAD:production>/dev/null", "ask"),
        ("git push origin HEAD:production 2>&1", "ask"),
        ('git push origin HEAD:"deploy"', "ask"),
        ("git push origin HEAD:deploy>/dev/null", "ask"),
    ],
)
def test_push_target_is_unquoted_and_unknown_targets_ask(command: str, expected: str, foreign) -> None:
    assert _verdict(command, foreign)[0] == expected, command


def test_push_target_reading_keeps_ordinary_pushes_quiet(own) -> None:
    assert _verdict("git push origin HEAD:deploy>/dev/null", own)[0] == "allow"
    assert _verdict('git push origin "HEAD:deploy"', own)[0] == "allow"
    assert _verdict('git push --dry-run origin "$BR"', own)[0] == "allow"
    assert _verdict("git push origin HEAD:production 2>&1", own)[0] == "ask"
    assert GUARD.find_push_segments('git push origin HEAD:"production"')[0]["targets"] == ["production"]
    assert GUARD.find_push_segments("git push origin HEAD:deploy>/dev/null")[0]["targets"] == ["deploy"]


# ---------------------------------------------------------------------------
# 따옴표 조각을 섞어 쓴 낱말(2026-12-09) — 셸은 한 낱말로 합쳐 읽는다, 안전장치도 같아야 한다
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ('git push origin "prod"uction', "ask"),
        ("git push origin 'prod'uction", "ask"),
        ('git push origin HEAD:"prod"uction', "ask"),
        ('git push origin HEAD:prod"uc"tion', "ask"),
        ('git push origin ""production', "ask"),
        ("git p''ush --force origin production", "deny"),
        ('g"it" push -f origin production', "deny"),
        ("git \"push\" -f origin production", "deny"),
        ('git push -"f" origin production', "deny"),
        ("git push --for''ce origin production", "deny"),
        ('git push origin +"production"', "deny"),
        ("git work\"\"tree add ../x", "deny"),
        ("git wor''ktree add ../x", "deny"),
        ('"git" work"tree" add ../x', "deny"),
        ("bash -c \"git p''ush origin production\"", "ask"),
        ("time g'it' push origin HEAD:\"prod\"uction", "ask"),
    ],
)
def test_quote_pieces_glued_into_one_word_are_read_like_the_shell(command: str, expected: str, foreign) -> None:
    decision, label = _verdict(command, foreign)
    assert decision == expected, (command, decision, label)


def test_tokenize_joins_quote_pieces_and_keeps_plain_words() -> None:
    tok = GUARD._tokenize
    assert tok('git push origin "prod"uction') == ["git", "push", "origin", "production"]
    assert tok("p''ush a") == ["push", "a"]
    assert tok("echo \"a b\" 'c d'") == ["echo", '"a b"', "'c d'"]  # 통째 따옴표 하나는 원문 그대로
    assert tok('-m"x y"') == ["'-mx y'"]  # 공백이 든 합친 값은 한 낱말로 다시 감싼다
    assert tok(r"C:\dir\f.txt 'a'b") == [r"C:\dir\f.txt", "ab"]
    assert tok("echo 'oops") == ["echo", "'oops"]  # 안 닫히면 공백 분해
    assert [GUARD._strip_quotes(t) for t in tok("x \"'a'\"'b'")] == ["x", "'a'b"]


@pytest.mark.parametrize(
    "command",
    [
        "echo \"it's git push origin production\"",
        'grep -n "git push" x',
        "git commit -F m.txt",
        'gh pr create --title "t" --body "git push origin production 와 git worktree add"',
        'echo "git p""ush origin production"',
        "echo 'g'\"it\" push origin production",
        'git commit -m "fix: g\\"it\\" push -f origin production"',
        "git status --short",
        'git log --format="%h %s" -3',
        'git push --dry-run origin "de"ploy',
    ],
)
def test_quote_piece_merging_keeps_text_only_commands_allowed(command: str, foreign) -> None:
    assert _verdict(command, foreign)[0] == "allow", command


def test_find_push_segments_reads_glued_quote_pieces() -> None:
    found = GUARD.find_push_segments("g\"it\" pu'sh' origin HEAD:\"prod\"uction")
    assert [f["targets"] for f in found] == [["production"]], found
    assert GUARD.find_push_segments('echo "g"it push origin production') == []


def test_size_ratchets_for_guard_and_shape_modules() -> None:
    """guard_policy.py 는 늘지 않고, 새 모듈은 500줄 · 함수 100줄 안이다."""
    guard = (HARNESS / "guard_policy.py").read_text(encoding="utf-8").splitlines()
    assert len(guard) <= 1183, len(guard)
    shape_path = HARNESS / "shell_shape.py"
    assert shape_path.exists()
    source = shape_path.read_text(encoding="utf-8")
    assert len(source.splitlines()) <= 500
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            assert node.end_lineno - node.lineno + 1 <= 100, node.name


# 넘겨쓰기 기호와 파일 이름은 명령이 받는 인자가 아니다(2026-12-25: `> $폴더/기록` 을 푸시할 곳으로 읽어 괜히 물었다).
REDIRECTS = ["> $D/log", "2> $D/e", ">> $D/log", "&> $D/log", ">$D/log", '> "$D/my log" 2>&1', "< $D/list", "{fd}> $D/log"]


@pytest.mark.parametrize("redirect", REDIRECTS)
def test_push_verdict_ignores_redirect_file_names(redirect: str, foreign) -> None:
    push = "git push origin HEAD:refs/heads/clean/x"
    assert _verdict(f"{push} {redirect}", foreign) == ("allow", "")
    for target in ("HEAD:production", "HEAD:deploy", "HEAD:$B", "--force HEAD:clean/x"):
        plain = f"git push origin {target}"
        decision, label = _verdict(plain, foreign)
        assert decision == "ask"
        assert _verdict(f"{plain} {redirect}", foreign) == (decision, label)
        assert _verdict(f"{redirect} {plain}", foreign)[0] == "ask"
    assert _verdict(f"git push --force origin HEAD:production {redirect}", foreign)[0] == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git push origin HEAD:deploy > /tmp/x",
        "git push origin HEAD:deploy>/tmp/x",
        "git push origin HEAD:deploy> /tmp/x",
        "git push origin > /tmp/x HEAD:production",
        "git push origin HEAD:clean/x > --force",
        "git push origin HEAD:clean/x > +HEAD:clean/x",
        "git push origin '>' $B",
        'git push origin "">"" $B',
        'git push origin HEAD:"a>b$B"',
        "git push origin HEAD:clean/x > $(git push origin HEAD:production)",
        "git reset --hard HEAD~1 > /tmp/x",
        "git checkout -- a.py > b.py",
        "git checkout -- a.py>b.py",
        "git add -f a.log > /tmp/x",
    ],
)
def test_redirects_never_hide_what_must_be_asked(command: str, foreign) -> None:
    assert _verdict(command, foreign)[0] == "ask", command


def test_checkout_in_session_folder_is_not_loosened_by_redirect(monkeypatch, foreign) -> None:
    """파일 이름을 적은 checkout 을 풀어 주는 규칙이 있어도, 다른 파일에 쓰는 꼴은 예전처럼 묻는다."""
    monkeypatch.setattr(GUARD, "is_named_file_checkout", lambda tokens, idx, **kw: all(">" not in t for t in tokens))
    assert _verdict("git checkout -- a.py", foreign)[0] == "allow"
    assert _verdict("git checkout -- a.py > b.py", foreign)[0] == "ask"
    assert _verdict("git checkout -- a.py>b.py", foreign)[0] == "ask"


def test_find_push_segments_ignores_redirect_file_names() -> None:
    found = GUARD.find_push_segments("git push origin HEAD:deploy > $D/log 2>&1")
    assert [f["targets"] for f in found] == [["deploy"]], found
