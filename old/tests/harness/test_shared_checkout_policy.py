"""메인 폴더에서만 새로 묻는 꼴과, 세션 폴더에서도 묻는 stash 지우기(설계서 2026-12-22 push-ledger-guard-fixes 2.4절).

임시 저장소에 메인 폴더와 세션 폴더(`foms-s-…` worktree)를 만들고 가드의 실제 판정을 본다.
판정할 글만 넣는다 — 여기 적힌 git 명령은 하나도 실행하지 않는다.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
SID = "sess-shared-checkout"


def _load(name: str):
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    spec = importlib.util.spec_from_file_location(f"{name}_shared_ut", HARNESS / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GUARD = _load("guard_policy")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True,
    )


@pytest.fixture(scope="module")
def dirs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    tmp = tmp_path_factory.mktemp("shared")
    main, session, other = tmp / "FOMS", tmp / "foms-s-one", tmp / "other"
    for repo in (main, other):
        (repo / "tools").mkdir(parents=True)
        _git(repo, "init", "-q", "-b", "deploy")
        (repo / "a.txt").write_text("a", encoding="utf-8")
        (repo / "tools" / "b.txt").write_text("b", encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "commit", "-q", "-m", "a")
    _git(main, "worktree", "add", "-q", "-b", "session/one", str(session))
    (tmp / "plain").mkdir()
    return {"tmp": tmp, "main": main, "session": session, "other": other, "plain": tmp / "plain"}


@pytest.fixture(autouse=True)
def _no_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE"):
        monkeypatch.delenv(name, raising=False)


def _verdict(command: str, dirs, where: str = "main") -> tuple[str, str]:
    return GUARD.classify_command(
        command, project_root=str(dirs["main"]), session_id=SID, cwd=str(dirs[where])
    )


# 치워 둔 작업 — 메인과 모든 세션 폴더가 한 stash 를 함께 쓴다
STASH_ASKS = [
    "git stash drop",
    "git stash drop stash@{2}",
    "git stash drop -q 'stash@{0}'",
    "git stash clear",
]

NEW_ASKS = [
    # 가지를 옮기는 reset
    "git reset origin/deploy",
    "git reset HEAD~1",
    "git reset HEAD^",
    "git reset -q HEAD~1",
    "git reset --soft HEAD~1",
    "git reset --mixed HEAD~2",
    "git reset --keep origin/deploy",
    "git reset --merge ORIG_HEAD",
    "git reset --merge",
    "git reset 6c317bab6",
    "git reset deploy",
    "git reset 'HEAD@{1}'",
    "git reset :/고침",
    "git reset HEAD~1 --",
    "git reset HEAD~1 -- $FILES",
    "git reset $BASE",
    'git reset "$(git merge-base HEAD origin/deploy)"',
    "git reset HEAD~1 > /dev/null",
    "git reset HEAD~1 >/dev/null 2>&1",
    "git reset HEAD~1>/dev/null",
    "git reset HEAD~1 # 마지막 커밋 풀기",
    # 강제로 옮기기
    "git checkout -B deploy origin/deploy",
    "git checkout -Bdeploy",
    "git checkout -f",
    "git checkout -qf deploy",
    "git checkout --force deploy",
    "git switch -C deploy origin/deploy",
    "git switch -f deploy",
    "git switch --force deploy",
    "git switch --force-create deploy",
    "git switch --discard-changes deploy",
    # 폴더 전체 되돌리기
    "git checkout .",
    "git checkout ./",
    "git checkout HEAD .",
    "git checkout origin/deploy .",
    "git checkout :/",
    "git checkout '*'",
    "git restore .",
    "git restore ./",
    "git restore -- .",
    "git restore :/",
    "git restore *",
    "git restore ':(top)'",
    "git restore -s HEAD~1 .",
    "git restore --source=HEAD .",
    "git restore --staged --worktree .",
    "git restore -SW .",
]

STILL_PASS = [
    "git reset",
    "git reset -q",
    "git reset HEAD",
    "git reset -q HEAD",
    "git reset HEAD a.txt",
    "git reset -- a.txt",
    "git reset HEAD -- a.txt",
    'git reset -q HEAD -- "$f"',
    "git reset a.txt",
    "git reset .",
    "git reset origin/deploy -- a.txt",
    "git reset > /dev/null",
    "git reset # 올릴 목록 비우기",
    "git restore --staged a.txt",
    "git restore --staged .",
    "git restore -S .",
    "git restore a.txt",
    "git restore --source=HEAD a.txt",
    "git stash",
    'git stash push -u -m "drop"',
    "git stash push -m clear",
    "git stash list",
    "git stash show stash@{0}",
    "git stash apply",
    "git stash pop",
    "git checkout deploy",
    "git checkout -b feature/force",
    "git checkout -bfix",
    "git checkout a.txt",
    "git switch deploy",
    "git switch -c feature/f",
    "git status --short",
    "echo git stash drop",
    "grep -rn 'git reset --soft HEAD~1' docs",
    'git commit -m "git stash drop 을 묻게 함"',
    "cat > memo.md <<'MD'\ngit stash drop\ngit reset HEAD~1\nMD",
]


@pytest.mark.parametrize("command", NEW_ASKS)
def test_메인이면_묻고_세션_폴더와_다른_저장소면_통과(command: str, dirs) -> None:
    decision, label = _verdict(command, dirs)
    assert decision == "ask", (command, label)
    assert "사라질 수 있습니다" in label or "되돌아갈 수 있습니다" in label, label
    assert _verdict(command, dirs, "session") == ("allow", ""), command
    assert _verdict(command, dirs, "other") == ("allow", ""), command


@pytest.mark.parametrize("command", STASH_ASKS)
def test_stash_지우기는_세션_폴더에서도_묻고_다른_저장소면_통과(command: str, dirs) -> None:
    for where in ("main", "session"):
        decision, label = _verdict(command, dirs, where)
        assert decision == "ask", (command, where)
        assert "모든 작업 폴더가 함께 쓰므로" in label, label
    below = GUARD.classify_command(
        command, project_root=str(dirs["session"]), session_id=SID, cwd=str(dirs["session"] / "tools"))
    assert below[0] == "ask"
    assert _verdict(command, dirs, "other") == ("allow", ""), command


@pytest.mark.parametrize("command", ["git stash pop", "git stash apply", "git stash list", "git stash push -u -m x"])
def test_세션_폴더에서_stash_를_꺼내거나_보는_것은_통과(command: str, dirs) -> None:
    assert _verdict(command, dirs, "session") == ("allow", ""), command


@pytest.mark.parametrize("command", STILL_PASS)
def test_파일이_사라지지_않는_꼴은_메인에서도_통과(command: str, dirs) -> None:
    assert _verdict(command, dirs) == ("allow", ""), command


# 이름 -> (명령 c 를 폴더 d 에서 돌리는 글). 감싸는 꼴마다 훅이 준 폴더와 반대쪽으로 들어가 본다.
WRAPS = {
    "cd_and": lambda c, d: f"cd {d} && {c}",
    "cd_세미콜론": lambda c, d: f"cd {d}; {c}",
    "cd_줄바꿈": lambda c, d: f"cd {d}\n{c}",
    "cd_따옴표": lambda c, d: f'cd "{d}" && {c}',
    "cd_아래_폴더": lambda c, d: f"cd {d}/tools && {c}",
    "cd_두_번": lambda c, d: f"cd {d} && cd tools && {c}",
    "dash_C": lambda c, d: c.replace("git ", f"git -C {d} ", 1),
    "dash_C_따옴표": lambda c, d: c.replace("git ", f'git -C "{d}" ', 1),
    "dash_C_두_번": lambda c, d: c.replace("git ", f"git -C {d} -C tools ", 1),
    "if_then": lambda c, d: f"if cd {d}; then {c}; fi",
    "for_do": lambda c, d: f"for i in 1; do cd {d}; {c}; done",
    "bash_c": lambda c, d: f"bash -c 'cd {d} && {c}'",
    "bash_c_밖_cd": lambda c, d: f"cd {d} && bash -lc '{c}'",
    "괄호": lambda c, d: f"(cd {d} && {c})",
    "괄호_띄움": lambda c, d: f"( cd {d}; {c} ) 2>&1 | tail -3",
    "중괄호": lambda c, d: f"{{ cd {d}; {c}; }}",
    "치환": lambda c, d: f'out=$(cd {d} && {c} 2>&1); echo "$out"',
    "eval": lambda c, d: f'eval "cd {d}"; {c}',
    "pushd": lambda c, d: f"pushd {d} >/dev/null && {c}",
    "앞말": lambda c, d: f"cd {d} && time {c}",
    "환경변수": lambda c, d: f"cd {d} && LC_ALL=C {c}",
    "모르는_앞말": lambda c, d: f"cd {d} && sudo {c}",
    "xargs": lambda c, d: f"cd {d} && echo x | xargs -n1 {c}",
    "뒤에_더": lambda c, d: f"cd {d} && git status && {c} && git log -1",
}


@pytest.mark.parametrize("wrap", sorted(WRAPS))
@pytest.mark.parametrize("command", ["git reset --soft HEAD~1", "git checkout -f", "git restore ."])
def test_감싸거나_묶어도_명령이_도는_폴더로_가른다(command: str, wrap: str, dirs) -> None:
    to_main = WRAPS[wrap](command, dirs["main"].as_posix())
    to_session = WRAPS[wrap](command, dirs["session"].as_posix())
    assert _verdict(to_main, dirs, "session")[0] == "ask", to_main
    assert _verdict(to_session, dirs, "main") == ("allow", ""), to_session


@pytest.mark.parametrize("wrap", sorted(WRAPS))
def test_감싸거나_묶어도_stash_지우기는_세션_폴더에서_묻는다(wrap: str, dirs) -> None:
    assert _verdict(WRAPS[wrap]("git stash drop", dirs["session"].as_posix()), dirs, "other")[0] == "ask"
    assert _verdict(WRAPS[wrap]("git stash drop", dirs["other"].as_posix()), dirs, "session") == ("allow", "")


def test_괄호와_하위_셸_안의_cd_는_바깥으로_새지_않는다(dirs) -> None:
    session, main = dirs["session"].as_posix(), dirs["main"].as_posix()
    assert _verdict(f"(cd {session} && git status); git reset HEAD~1", dirs)[0] == "ask"
    assert _verdict(f"bash -c 'cd {session}'; git reset HEAD~1", dirs)[0] == "ask"
    assert _verdict(f"(cd {main} && git status); git reset HEAD~1", dirs, "session")[0] == "allow"


def test_되돌아온_폴더를_따라간다(dirs) -> None:
    main, session = dirs["main"].as_posix(), dirs["session"].as_posix()
    assert _verdict(f"cd {session} && git status && cd - && git reset HEAD~1", dirs)[0] == "ask"
    assert _verdict(f"pushd {session} && git reset HEAD~1 && popd", dirs)[0] == "allow"
    assert _verdict(f"pushd {session} && git status && popd && git reset HEAD~1", dirs)[0] == "ask"
    assert _verdict(f"cd {session}/../FOMS && git reset HEAD~1", dirs)[0] == "ask"
    assert _verdict(f'cmd /c "cd /d {main} && git reset HEAD~1"', dirs, "session")[0] == "ask"
    assert _verdict(f'cmd /c "cd /d {session} && git reset HEAD~1"', dirs)[0] == "allow"


@pytest.mark.parametrize(
    "command",
    [
        'cd "$WT" && git stash drop',
        'git -C "$WT" reset --soft HEAD~1',
        "cd `pwd` && git checkout -f",
        "cd ~/no-such-folder-xyz && git stash drop",
        "git --git-dir=/x/.git stash drop",
        "git --work-tree /x --git-dir /x/.git checkout -f",
        "GIT_DIR=/x/.git git stash drop",
        "export GIT_WORK_TREE=/x; git restore .",
    ],
)
def test_어느_폴더인지_모르면_묻는다(command: str, dirs) -> None:
    for where in ("main", "session"):
        decision, label = _verdict(command, dirs, where)
        assert decision == "ask", (command, where)
        assert "알 수 없" in label, label


def test_방금_만드는_폴더는_메인이_아니면_통과(dirs) -> None:
    new = (dirs["tmp"] / "new-repo").as_posix()
    assert _verdict(f"mkdir -p {new} && cd {new} && git init -q && git reset HEAD~1", dirs)[0] == "allow"
    inside = (dirs["main"] / "new-dir").as_posix()
    assert _verdict(f"mkdir -p {inside} && cd {inside} && git stash drop", dirs)[0] == "ask"


def test_저장소가_아닌_폴더는_통과하고_메인_아래_폴더는_묻는다(dirs) -> None:
    assert _verdict("git stash drop", dirs, "plain")[0] == "allow"
    decision, _ = GUARD.classify_command(
        "git stash drop", project_root=str(dirs["main"]), session_id=SID, cwd=str(dirs["main"] / "tools"))
    assert decision == "ask"


def test_훅이_폴더를_안_주면_프로젝트_폴더로_본다(dirs) -> None:
    ask = GUARD.classify_command("git stash drop", project_root=str(dirs["main"]), session_id=SID)
    assert ask[0] == "ask"
    assert GUARD.classify_command("git stash drop")[0] == "ask"  # 아무 것도 모르면 묻는다


def test_세션_폴더에서_연_창도_메인을_알아본다(dirs) -> None:
    session, main = str(dirs["session"]), dirs["main"].as_posix()
    ask = GUARD.classify_command(f"cd {main} && git reset HEAD~1", project_root=session, session_id=SID, cwd=session)
    assert ask[0] == "ask"
    assert GUARD.classify_command("git reset HEAD~1", project_root=session, session_id=SID, cwd=session)[0] == "allow"


def test_세션_폴더에서_연_창이_다른_저장소를_다루면_통과(dirs) -> None:
    session, other = str(dirs["session"]), dirs["other"].as_posix()
    for risky in ("git reset HEAD~1", "git stash drop"):
        got = GUARD.classify_command(f"cd {other} && {risky}", project_root=session, session_id=SID, cwd=session)
        assert got == ("allow", ""), risky


def test_원래_막거나_묻던_판정은_그대로다(dirs) -> None:
    for where in ("main", "session"):
        assert _verdict("git reset --hard origin/deploy", dirs, where) == (
            "deny", "reset --hard origin(로컬 커밋 파괴)")
        assert _verdict("git reset --hard", dirs, where) == ("ask", "reset --hard(로컬 변경 폐기)")
        assert _verdict("git clean -fd", dirs, where)[0] == "deny"
        assert _verdict("git stash drop && git reset --hard origin/deploy", dirs, where)[0] == "deny"
    assert _verdict("git checkout -- .", dirs) == ("ask", "checkout -- (작업 변경 폐기)")


def test_git_을_띄우지_않는다(dirs, monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_args, **_kwargs):
        raise AssertionError("git 을 띄웠다")

    monkeypatch.setattr(subprocess, "run", _boom)
    monkeypatch.setattr(subprocess, "Popen", _boom)
    assert _verdict("git stash drop", dirs)[0] == "ask"
    assert _verdict("git stash drop", dirs, "session")[0] == "ask"
    assert _verdict("git reset HEAD~1", dirs, "session")[0] == "allow"


# --- 검토 지적 라-2 ~ 라-6 · 라-11 ---------------------------------------------------------------
# `{s}` 는 세션 폴더, `{m}` 은 메인 폴더, `{gone}` 은 없는 폴더다.

def _filled(command: str, dirs) -> str:
    paths = {key: dirs[name].as_posix() for key, name in (("{s}", "session"), ("{m}", "main"))}
    for key, path in {**paths, "{gone}": (dirs["tmp"] / "foms-s-gone").as_posix()}.items():
        command = command.replace(key, path)
    return command


@pytest.mark.parametrize("command", [
    "pwsh -WorkingDirectory {m} -c 'git stash drop'",
    "pwsh -NoProfile -WD {m} -Command \"git stash drop\"",
    "powershell.exe -workingdirectory {m} -c 'git reset HEAD~1'",
    "PowerShell -WorkingDirectory:{m} -c 'git stash drop'",
    "pwsh -wd $MAIN -c 'git stash drop'",
    "env -C {m} git stash drop",
    "sudo -D {m} git stash drop",
])
def test_폴더를_바꿔_주는_프로그램을_따라간다(command: str, dirs) -> None:
    assert _verdict(_filled(command, dirs), dirs, "session")[0] == "ask"


def test_메인에서_세션_폴더로_옮겨_돌리는_pwsh_는_통과한다(dirs) -> None:
    for option in ("-WorkingDirectory", "-wd"):
        command = f"pwsh {option} {{s}} -c 'git reset HEAD~1'"
        assert _verdict(_filled(command, dirs), dirs)[0] == "allow"
        assert _verdict(f"pwsh {option} tools -c 'git reset HEAD~1'", dirs)[0] == "ask"


@pytest.mark.parametrize("before", [
    # 없는 폴더로 가는 cd 는 실패하고, 뒤 명령은 메인에서 돈다
    "git worktree remove {gone}; cd {gone};",
    "git worktree list\ncd {gone}\n",
    "mkdir -p {gone}-2; cd {gone};",
    "git worktree prune; cd {gone} &&",
    "cd {gone} || true;",
    "false && mkdir -p {gone}; cd {gone};",
    # 있던 폴더를 지우고 들어간다(`rm -rf /…` 는 리눅스에서 따로 막히므로 `-r` 로 본다)
    "rm -r {s}; cd {s};",
    "git worktree remove --force {s}; cd {s};",
    "mkdir -p {gone}; rm -r {gone}; cd {gone};",
    # 지금 셸에 남지 않는 cd
    "cd {s} | cat;",
    "cd {s} &",
    "{ cd {s}; } | cat;",
    "(cd {s});",
    "bash -c 'cd {s}';",
    "env cd {s};",
    "pushd {s}; popd;",
    # 돌지 않았을 수도 있는 cd
    "false && cd {s};",
    "[ -d {gone} ] && cd {s};",
    "false && { cd {s}; };",
    "if [ -d {gone} ]; then cd {s}; fi;",
    "for i in; do cd {s}; done;",
    "while false; do cd {s}; done;",
    "case x in y) cd {s};; esac;",
    "f() { cd {s}; };",
    "function f { cd {s}; }\n",
    "f()\n{\n  cd {s}\n}\n",
])
def test_옮겨_갔다고_장담할_수_없으면_메인으로_본다(before: str, dirs) -> None:
    for risky in ("git stash drop", "git reset HEAD~1"):
        assert _verdict(f"{_filled(before, dirs)} {risky}", dirs)[0] == "ask", before


@pytest.mark.parametrize("command", [
    "if x; then cd {s}; else git stash drop; fi",
    "case x in y) cd {s};; z) git stash drop;; esac",
    "cd {s} && ls || cd {m}; git stash drop",
])
def test_다른_갈래의_cd_는_이_갈래에_남지_않는다(command: str, dirs) -> None:
    assert _verdict(_filled(command, dirs), dirs)[0] == "ask"


@pytest.mark.parametrize("before", [
    "cd {s} &&",
    "cd {s};",
    "cd {s}\n",
    "cd {s} && ls;",
    "cd {s} && git log | head -3;",
    "cd {s} 2>/dev/null;",
    "cd {s} || exit 1;",
    "cd {s} || { echo 없음; exit 1; };",
    "echo 시작 && cd {s};",
    "set -e; export A=1; cd {s};",
    "ls && cd {s} &&",
    "eval 'cd {s}';",
    "command cd {s};",
    "{ cd {s}; };",
    "cd {s}; for f in a b; do echo $f; done;",
    "cd {s}\nif [ -f x ]; then echo a; else echo b; fi\n",
    "mkdir -p {gone}; cd {gone}; git init -q;",
    "mkdir -p {gone} && cd {gone} && git init -q &&",
])
def test_분명히_옮겨_갔으면_지금처럼_통과한다(before: str, dirs) -> None:
    for risky in ("git reset HEAD~1", "git reset --soft HEAD~1"):
        assert _verdict(f"{_filled(before, dirs)} {risky}", dirs)[0] == "allow", before


@pytest.mark.parametrize("command", [
    "git checkout './**'", "git checkout '*.*'", "git checkout '[a-z]*'", "git checkout ':(glob)**'",
    "git checkout --pathspec-from-file=list.txt", "git restore '*.*'", "git restore 'too?s'",
    "git restore ':(glob)**'", "git restore ':(top)'", "git restore --pathspec-from-file list.txt",
])
def test_폴더_전체를_가리키는_다른_표기도_메인에서만_묻는다(command: str, dirs) -> None:
    assert _verdict(command, dirs)[0] == "ask"
    assert _verdict(command, dirs, "session")[0] == "allow"
    assert _verdict(command.replace("restore", "restore --staged"), dirs)[0] == ("allow" if "restore" in command else "ask")


@pytest.mark.parametrize("command", [
    "# git stash drop 은 하지 않는다\ngit status",
    "# don't git stash drop\ngit status",
    "git status # git stash drop",
    "git status;# git stash drop",
    "(git status) # git stash drop",
    "cd tools\n  # git reset HEAD~1\ngit log -3",
])
def test_주석은_명령으로_읽지_않는다(command: str, dirs) -> None:
    assert _verdict(command, dirs)[0] == "allow"


@pytest.mark.parametrize("before", [
    "# 메모\n", "ls # 메모 \\\n", "echo a#b;", "echo $#;", "echo ${#x};", "echo ${x:- # };", "echo '#';", 'echo "a # b";',
    "echo \\#;", "echo $'a\\' #';", "echo a\\\n#b;", "echo $((16#ff));",
])
def test_주석이_아닌_우물_정자_뒤는_그대로_읽는다(before: str, dirs) -> None:
    assert _verdict(f"{before} git stash drop", dirs)[0] == "ask"


@pytest.mark.parametrize("where", ["main", "session"])
def test_판정하다_오류가_나면_통과시키지_않는다(where: str, dirs, monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_args, **_kwargs):
        raise ValueError("고장")

    monkeypatch.setattr(GUARD, "classify_shared_checkout", _boom)
    decision, why = _verdict("git stash drop", dirs, where)
    assert decision == "ask"
    assert "ValueError" in why
    assert _verdict("git clean -fd", dirs, where)[0] == "deny"
