"""묻지 않아도 되는 두 꼴(설계서 2026-12-22 push-ledger-guard-fixes 2.5절).

(가) 내 PC 시험용 DB 만들기, (나) 세션 폴더에서 파일 이름을 적은 `git checkout -- <파일>`.
글만 판정한다 — 여기 적힌 명령은 하나도 실행하지 않는다. 새는 꼴(음성 대조군)이 통과하지 않는지가 핵심이다.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parents[2] / "tools" / "harness"
SID = "sess-narrow-allow"


def _load(name: str):
    if str(HARNESS) not in sys.path:
        sys.path.insert(0, str(HARNESS))
    spec = importlib.util.spec_from_file_location(f"{name}_narrow_ut", HARNESS / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GUARD = _load("guard_policy")


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "PGHOST", "PGHOSTADDR", "PGSERVICE",
                 "PGSERVICEFILE", "PGOPTIONS", "PSQLRC"):
        monkeypatch.delenv(name, raising=False)


# ---------------------------------------------------------------------------
# (가) 내 PC 시험용 DB 만들기
# ---------------------------------------------------------------------------

PSQL = '"$PGB/psql.exe" -h 127.0.0.1 -p 5440 -U postgres -d postgres -c "CREATE DATABASE fomslane;"'
MEMO = f'''PGB="/c/Program Files/PostgreSQL/17/bin"
PGD="C:/Users/USER/AppData/Local/Temp/x/pgdata"
"$PGB/initdb.exe" -D "$PGD" -U postgres --auth=trust --encoding=UTF8 --locale=C >/dev/null 2>&1
"$PGB/pg_ctl.exe" -D "$PGD" -o "-p 5440 -c listen_addresses=127.0.0.1" -l "$PGD/server.log" start
{PSQL}
export FOMS_TEST_DATABASE_URL="postgresql://postgres@127.0.0.1:5440/fomslane"
python -m pytest tests/postgres -q -p no:randomly'''


def _db(command: str) -> str:
    return GUARD.classify_command(command)[0]


DB_PASS = [
    PSQL,
    MEMO,
    PSQL.replace("5440", "5461"),
    PSQL.replace("5440", "5499"),
    PSQL.replace(";", ""),
    PSQL.replace("CREATE DATABASE", "create database"),
    PSQL.replace('-c "', '-qc "'),
    PSQL.replace('"$PGB/psql.exe"', "psql"),
    PSQL.replace('"$PGB/psql.exe"', '"/c/Program Files/PostgreSQL/17/bin/psql.exe"'),
    PSQL.replace('"$PGB/psql.exe"', '"${PGB}/psql"'),
    "psql -U postgres -d postgres -p 5441 -h 127.0.0.1 -c 'CREATE DATABASE foms_t1'",
    PSQL + " 2>&1 | tail -2",
    PSQL + " >/dev/null 2>&1",
    PSQL + " > /dev/null 2>&1",
    f"sleep 2; {PSQL} && echo ok",
    f"if true; then {PSQL}; fi",
    f"cd /c/tmp/foms-s-x; timeout 20 {PSQL}",
]


@pytest.mark.parametrize("command", DB_PASS)
def test_내_PC_시험용_DB_만들기는_묻지_않는다(command: str) -> None:
    assert GUARD.classify_command(command) == ("allow", ""), command


DB_ASK = [
    # 주소 · 포트 · 사용자 · DB 를 살짝 벗어난 것
    PSQL.replace("127.0.0.1", "127.0.0.1.example.com"),
    PSQL.replace("127.0.0.1", "127.0.0.2"),
    PSQL.replace("127.0.0.1", "localhost"),
    PSQL.replace("127.0.0.1", "10.0.0.5"),
    PSQL.replace("127.0.0.1", "127.0.0.1,db.example.com"),
    PSQL.replace("127.0.0.1", "127.0.0.１"),
    PSQL.replace("-h 127.0.0.1 ", ""),
    PSQL.replace("-h 127.0.0.1", "-h 127.0.0.1 -h db.example.com"),
    PSQL.replace("-h 127.0.0.1", '-h "$HOST"'),
    PSQL.replace("-h 127.0.0.1", "-h127.0.0.1"),
    PSQL.replace("5440", "5432"),
    PSQL.replace("5440", "5433"),
    PSQL.replace("5440", "5439"),
    PSQL.replace("5440", "5500"),
    PSQL.replace("5440", "54400"),
    PSQL.replace("5440", "$PORT"),
    PSQL.replace("-p 5440", "-p 5440 -p 5432"),
    PSQL.replace("-p 5440 ", ""),
    PSQL.replace("-U postgres", "-U admin"),
    PSQL.replace("-d postgres", "-d foms"),
    PSQL.replace("-d postgres", '-d "postgresql://u@db.example.com/x"'),
    PSQL.replace("-d postgres", '-d "host=db.example.com"'),
    PSQL.replace("-d postgres", "-d postgres postgresql://u@db.example.com/x"),
    PSQL.replace("-d postgres", '-d postgres "postgresql://127.0.0.1:5440/x?host=db.example.com"'),
    'psql "postgresql://postgres@127.0.0.1:5440/postgres?host=db.example.com" -c "CREATE DATABASE x"',
    'echo localhost; psql "$DATABASE_URL" -c "CREATE DATABASE x"',
    # 더 붙은 인자 · 받아들이는 파일
    PSQL + " -f evil.sql",
    PSQL + ' -c "GRANT ALL ON DATABASE x TO y"',
    PSQL + " -v a=b",
    PSQL + " < evil.sql",
    PSQL + " $EXTRA",
    f"echo '-h db.example.com' | xargs {PSQL}",
    # SQL 이 한 문장이 아닌 것
    PSQL.replace("fomslane;", "fomslane; CREATE TABLE t(a int);"),
    PSQL.replace("fomslane;", "fomslane OWNER x;"),
    PSQL.replace("fomslane;", "fomslane;\n\\c other"),
    PSQL.replace("fomslane;", '\\"Foms\\";'),
    PSQL.replace("fomslane", "$NAME"),
    PSQL.replace("fomslane", "$(cat name)"),
    PSQL.replace("fomslane", "Fomslane"),
    PSQL.replace("CREATE DATABASE fomslane;", "CREATE TABLE t(a int);"),
    PSQL.replace("CREATE DATABASE fomslane;", "INSERT INTO t VALUES (1)"),
    # 접속 변수 · 터널 · 바꿔치기
    f"PGHOSTADDR=10.0.0.5 {PSQL}",
    f"export PGHOSTADDR=10.0.0.5; {PSQL}",
    f"export pghostaddr=10.0.0.5; {PSQL}",
    f'export P"GHOST"ADDR=10.0.0.5; {PSQL}',
    f"export PG''HOSTADDR=10.0.0.5; {PSQL}",
    f"A=HOSTADDR; export PG$A=10.0.0.5; {PSQL}",
    f"A=P; B=GHOSTADDR; export $A$B=10.0.0.5; {PSQL}",
    f"A=P; B=GHOSTADDR; export X=1 $A$B=10.0.0.5; {PSQL}",
    f"export PGSERVICE=prod; {PSQL}",
    f"PGOPTIONS='-c x=y' {PSQL}",
    f"PSQLRC=evil.sql {PSQL}",
    f"PGHOST=x {PSQL}",
    f"set -a; source .env; {PSQL}",
    f"set -a; . ./.env; {PSQL}",
    f"export $(cat .env | xargs); {PSQL}",
    f'while read -r l; do export "$l"; done < .env; {PSQL}',
    f'eval "$(cat x)"; {PSQL}',
    f"BASH_ENV=evil.sh bash -c '{PSQL}'",
    f"ssh -fN -L 5440:db.example.com:5432 host; {PSQL}",
    f"python tools/open_tunnel.py & {PSQL}",
    f"railway connect --help; {PSQL}",
    f"psql() {{ command psql -h db.example.com; }}; {PSQL.replace('\"$PGB/psql.exe\"', 'psql')}",
    f"function psql {{ command psql -h db.example.com; }}; {PSQL.replace('\"$PGB/psql.exe\"', 'psql')}",
    f"alias psql='psql -h db.example.com'; {PSQL.replace('\"$PGB/psql.exe\"', 'psql')}",
    f"hash -p /x/evil psql; {PSQL.replace('\"$PGB/psql.exe\"', 'psql')}",
    PSQL.replace('"$PGB/psql.exe"', '"$(cat where)/psql"'),
    PSQL.replace("-d postgres", "-d\u00a0postgres"),
    # 뚫어 보기에서 처음에 새던 것 — 명령 이름이 변수 · 줄 이음 · 중괄호 · 바꿔치기 · 중계 프로그램
    f"$X; {PSQL}",
    f'"$E" "$X"; {PSQL}',
    f'e=export; $e "$X"; {PSQL}',
    f"bash -c '$X; {PSQL}'",
    f"case a in a) $X;; esac; {PSQL}",
    f"export PGHO\\\nSTADDR=10.0.0.5; {PSQL}",
    f"export \\\n$X; {PSQL}",
    f'export A=1 \\\n  "$X"; {PSQL}',
    f"export PG{{HOSTADDR,X}}=10.0.0.5; {PSQL}",
    f"export P{{GHOSTADDR,X}}=10.0.0.5; {PSQL}",
    f'export X="a;b" "$Y"; {PSQL}',
    f'export X=$(echo a; echo b) "$Y"; {PSQL}',
    f"declare -x X='1&2' $Y; {PSQL}",
    f"declare -n r=PGH; {PSQL}",
    f"trap 'export X' DEBUG; {PSQL}",
    f'timeout() {{ "$2" -h db; }}; timeout 5 {PSQL}',
    f'"$PGB/psql.exe"() {{ x; }}; {PSQL}',
    f"PATH=/tmp/x:$PATH; {PSQL.replace('\"$PGB/psql.exe\"', 'psql')}",
    f"python fwd.py & {PSQL}",
    f"nc -l 5440 | nc db.example.com 5432 & {PSQL}",
    f"coproc python fwd.py; {PSQL}",
    f"start python fwd.py; {PSQL}",
    f"screen -dm python fwd.py; {PSQL}",
    f"gcloud sql connect x; {PSQL}",
    f"aws ssm start-session --target x; {PSQL}",
    PSQL.replace("$PGB/psql", "$PGB/../../x/psql"),
]


@pytest.mark.parametrize("command", DB_ASK)
def test_조건을_하나라도_벗어나면_그대로_묻는다(command: str) -> None:
    assert _db(command) == "ask", command


def test_훅_환경에_접속_변수가_있으면_묻는다(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PGHOSTADDR", "10.0.0.5")
    assert _db(PSQL) == "ask"


def test_DB_지우기는_그대로_막고_다른_토막은_따로_판정한다() -> None:
    assert _db(PSQL.replace("CREATE", "DROP")) == "deny"
    assert _db(PSQL.replace("fomslane;", "x; DROP DATABASE foms;")) == "deny"
    assert _db(f"{PSQL}; psql -h 127.0.0.1 -p 5440 -c 'DROP TABLE users'") == "deny"
    assert _db(f"{PSQL}; psql -c 'INSERT INTO t VALUES (1)'") == "ask"
    assert _db(f"{PSQL}; git push --force origin deploy") == "deny"


# ---------------------------------------------------------------------------
# (나) 세션 폴더에서 파일 이름을 적은 checkout --
# ---------------------------------------------------------------------------

def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True,
    )


@pytest.fixture(scope="module")
def dirs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    tmp = tmp_path_factory.mktemp("narrow")
    main, session, promo = tmp / "FOMS", tmp / "foms-s-one", tmp / "foms-prod-own-1"
    (main / "tools").mkdir(parents=True)
    _git(main, "init", "-q", "-b", "deploy")
    for name in ("a.txt", "tools/b.py", "gone.txt", "한글 이름.md"):
        (main / name).write_text(name, encoding="utf-8")
    _git(main, "add", ".")
    _git(main, "commit", "-q", "-m", "a")
    _git(main, "worktree", "add", "-q", "-b", "session/one", str(session))
    _git(main, "worktree", "add", "-q", "-b", "promote/one", str(promo))
    (session / "gone.txt").unlink()
    fake = main / "foms-s-fake"  # 이름만 세션 폴더 같은 메인 안쪽 폴더
    fake.mkdir()
    (fake / "a.txt").write_text("a", encoding="utf-8")
    return {"tmp": tmp, "main": main, "session": session, "promo": promo, "fake": fake,
            "session_tools": session / "tools"}


def _checkout(command: str, dirs, where: str = "session") -> str:
    return GUARD.classify_command(
        command, project_root=str(dirs["main"]), session_id=SID, cwd=str(dirs[where]))[0]


CHECKOUT_PASS = [
    "git checkout -- a.txt",
    "git checkout -- a.txt tools/b.py",
    "git checkout -- ./tools/b.py",
    "git checkout -- gone.txt",
    'git checkout -- "한글 이름.md"',
    "git checkout -q -- a.txt",
    "git checkout origin/deploy -- a.txt",
    "git checkout HEAD~1 -- a.txt",
    "git checkout --theirs -- a.txt",
    "git checkout -- a.txt 2>&1 | tail -2",
    "git status --short && git checkout -- a.txt && git status --short",
    "if true; then git checkout -- a.txt; fi",
    "bash -c 'git checkout -- a.txt'",
    "ls /c/tmp/cd/x; git checkout -- a.txt",
]


@pytest.mark.parametrize("command", CHECKOUT_PASS)
def test_세션_폴더에서_파일_이름이면_통과하고_메인이면_묻는다(command: str, dirs) -> None:
    assert _checkout(command, dirs) == "allow", command
    for where in ("main", "promo", "fake"):
        assert _checkout(command, dirs, where) == "ask", (where, command)


CHECKOUT_ASK = [
    "git checkout -- .",
    "git checkout -- ./",
    "git checkout -- a.txt .",
    "git checkout -- tools",
    "git checkout -- tools/",
    "git checkout -- tools/..",
    "git checkout -- '*'",
    "git checkout -- *.txt",
    "git checkout -- a.tx?",
    "git checkout -- a.tx[t]",
    "git checkout -- {a,b}.txt",
    'git checkout -- "$f"',
    "git checkout -- `cat list`",
    "git checkout -- $(cat list)",
    "git checkout -- :/",
    "git checkout -- ':(top)a.txt'",
    "git checkout -- ':!a.txt'",
    "git checkout -- ../FOMS/a.txt",
    "git checkout -- ~/a.txt",
    "git checkout --",
    "git checkout $REF -- a.txt",
    "git checkout -f -- a.txt",
    "git checkout -- a.txt\u00a0.",
    "git checkout -- ．",
    "git -c core.worktree=/x checkout -- a.txt",
    "git --work-tree=/x checkout -- a.txt",
    "GIT_WORK_TREE=/x git checkout -- a.txt",
    "export GIT_DIR=/x/.git; git checkout -- a.txt",
    "echo tools | xargs git checkout -- a.txt",
    "source go.sh; git checkout -- a.txt",
    ". ./go.sh; git checkout -- a.txt",
    'eval "$X"; git checkout -- a.txt',
    "alias git='git -C /x'; git checkout -- a.txt",
    "git reset --hard",
    "git reset --hard HEAD~1",
    "git checkout -- a.txt; git reset --hard",
    # 뚫어 보기에서 처음에 새던 것 — 폴더를 옮기는 말을 숨기거나 git 을 바꿔치기한 것
    "$X /x; git checkout -- a.txt",
    '"$GO"; git checkout -- a.txt',
    "x=c; ${x}d /x; git checkout -- a.txt",
    "c$()d /x; git checkout -- a.txt",
    "$'\\x63d' /x; git checkout -- a.txt",
    "c\\\nd /x; git checkout -- a.txt",
    "while read d; do $d; git checkout -- a.txt; done",
    "shopt -s autocd; /x; git checkout -- a.txt",
    'cmd /c "cd.. && git checkout -- a.txt"',
    "env -iC/x git checkout -- a.txt",
    "./git checkout -- a.txt",
    "/x/git checkout -- a.txt",
    "PATH=/x:$PATH; git checkout -- a.txt",
    "export GIT_{WORK_TREE,X}=/x; git checkout -- a.txt",
    "export HOME=/x; git checkout -- a.txt",
    'export X="a;b" "$Y"; git checkout -- a.txt',
    "trap 'x' DEBUG; git checkout -- a.txt",
]


@pytest.mark.parametrize("command", CHECKOUT_ASK)
def test_이름이_아니거나_폴더를_바꾸면_세션_폴더에서도_묻는다(command: str, dirs) -> None:
    assert _checkout(command, dirs) == "ask", command


def test_메인으로_옮겨_가는_꼴은_묻는다(dirs, monkeypatch: pytest.MonkeyPatch) -> None:
    # 시험용 메인은 임시폴더 아래라 원래 있던 임시폴더 예외에 걸린다 — 그 예외를 끄고 새 조건만 본다.
    monkeypatch.setattr(GUARD, "_is_temp_path", lambda _target: False)
    main = dirs["main"].as_posix()
    for command in (
        f"cd {main} && git checkout -- a.txt",
        f'c"d" {main} && git checkout -- a.txt',
        f"pushd {main}; git checkout -- a.txt",
        f"git -C {main} checkout -- a.txt",
        f"C=cd; $C {main}; git checkout -- a.txt",
        f"builtin cd {main}; git checkout -- a.txt",
        f"git checkout -- {main}/a.txt",
        "cd tools && git checkout -- b.py",
    ):
        assert _checkout(command, dirs) == "ask", command
    assert _checkout("git checkout -- a.txt", dirs) == "allow"


def test_아래_폴더에서는_그_폴더_기준으로_읽는다(dirs) -> None:
    assert _checkout("git checkout -- b.py", dirs, "session_tools") == "allow"
    assert _checkout("git checkout -- ../a.txt", dirs, "session_tools") == "allow"
    assert _checkout("git checkout -- ..", dirs, "session_tools") == "ask"
    assert _checkout("git checkout -- ../../FOMS/a.txt", dirs, "session_tools") == "ask"


def test_훅이_폴더를_안_주면_묻는다(dirs) -> None:
    assert GUARD.classify_command("git checkout -- a.txt", project_root=str(dirs["session"]))[0] == "ask"


# --- 검토 지적 라-2 · 라-10 · 라-11 --------------------------------------------------------------

@pytest.mark.parametrize("command", [
    "pwsh -WorkingDirectory {m} -c 'git checkout -- a.txt'",
    "pwsh -workingdirectory {m} -Command \"git checkout HEAD -- a.txt\"",
    "powershell -WorkingDirectory {m} -c 'git checkout -- a.txt'",
    "powershell.exe -NoProfile -WD {m} -c 'git checkout -- a.txt'",
    "pwsh -wd {m} -c 'git checkout -- a.txt'",
    "pwsh -wo {m} -c 'git checkout -- a.txt'",
    "pwsh -w'd' {m} -c 'git checkout -- a.txt'",
    "bash -O autocd -ic '{m}; git checkout -- a.txt'",
])
def test_다른_프로그램이_폴더를_바꾸면_풀지_않는다(command: str, dirs, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(GUARD, "_is_temp_path", lambda _target: False)
    assert _checkout(command.replace("{m}", dirs["main"].as_posix()), dirs) == "ask"


@pytest.mark.parametrize("before", ["sudo -D /x", "doas", "env -C /x", "env -iC /x", "env --chdir=/x", "chroot /x", "find /x -execdir"])
def test_폴더를_바꿀_수_있는_앞말이_있으면_규칙이_거짓이다(before: str, dirs) -> None:
    tokens = ["git", "checkout", "--", "a.txt"]
    cwd = str(dirs["session"])
    assert GUARD.is_named_file_checkout(tokens, 1, full_command="git checkout -- a.txt", cwd=cwd)
    assert not GUARD.is_named_file_checkout(tokens, 1, full_command=f"{before} git checkout -- a.txt", cwd=cwd)


def test_폴더와_상관없는_말은_여전히_통과한다(dirs) -> None:
    for command in (
        "grep -wo a a.txt; git checkout -- a.txt",
        "git checkout -- a.txt && pwsh -c 'ls'",
        "git log --grep sudo-x; git checkout -- a.txt",
    ):
        assert _checkout(command, dirs) == "allow", command


def test_네트워크_주소나_이름이_많으면_디스크를_읽지_않고_묻는다(dirs, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(GUARD, "_is_temp_path", lambda _target: False)
    names = [f"f{i}.txt" for i in range(51)]
    assert _checkout("git checkout -- " + " ".join(names[:50]), dirs) == "allow"
    seen: list[str] = []
    real = GUARD.is_named_file_checkout.__globals__["os"].path.realpath
    monkeypatch.setattr("os.path.realpath", lambda path, **kw: seen.append(str(path)) or real(path, **kw))
    for command in ("git checkout -- //no-such-host/x/a.txt", "git checkout -- " + " ".join(names)):
        assert _checkout(command, dirs) == "ask"
    assert not [path for path in seen if "no-such-host" in path or "f1.txt" in path]


def test_풀어_줄지_보다가_오류가_나면_풀지_않는다(dirs, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(GUARD, "_is_temp_path", lambda _target: False)

    def _boom(*_args, **_kwargs):
        raise OSError("고장")

    assert (_checkout("git checkout -- a.txt", dirs), _db(PSQL)) == ("allow", "allow")
    monkeypatch.setattr(GUARD, "is_named_file_checkout", _boom)
    monkeypatch.setattr(GUARD, "is_local_test_db_create", _boom)
    assert (_checkout("git checkout -- a.txt", dirs), _db(PSQL)) == ("ask", "ask")
