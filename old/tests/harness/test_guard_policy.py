"""셸 가드 정책 케이스 테이블 테스트 (TDD).

두 계층을 검증한다:
  1. tools/harness/guard_policy.classify_command 직접 판정 (빠른 단위)
  2. .claude/hooks/guard_shell.py  (stdin JSON → stdout JSON, 신 PreToolUse 스키마)

케이스 테이블(CASES)은 두 계층 모두에서 파라미터라이즈로 재사용된다.
(Cursor 훅 계층은 2026-11-30 걷어내기 3차로 훅과 함께 없앴다.)
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CLAUDE_HOOK = ".claude/hooks/guard_shell.py"

# (expected_decision, command) — 승인 스펙 §9.3 케이스 테이블.
# deploy plain push 는 컨텍스트(project_root) 유무에 따라 달라지므로
# 공유 테이블에서는 제외하고 전용 테스트로 검증한다.
CASES: list[tuple[str, str]] = [
    # --- deny -----------------------------------------------------------
    ("deny", "rm -rf /"),
    ("deny", "drop database x;"),
    ("deny", "git push --force origin production"),
    ("deny", "git push -f origin production"),
    ("deny", "git push origin production --force"),
    ("deny", "git push --force-with-lease origin production"),
    ("deny", "git push origin HEAD:production --force"),
    ("deny", "git push origin deploy --force"),
    ("deny", "git reset --hard origin/deploy"),
    ("deny", "git clean -fdx"),
    # --- ask ------------------------------------------------------------
    ("ask", "git push origin production"),
    ("ask", "git push origin HEAD:production"),
    ("ask", "git push origin deploy:production"),
    ("ask", "git reset --hard"),
    ("deny", "del /s /q C:\\"),
    # SEC-13: Railway 변경·운영 접속, 공개 DB 주소, DB 쓰기 SQL 은 사용자 확인
    ("ask", "railway redeploy -s web"),
    ("ask", "railway --service web redeploy"),
    ("ask", "railway variables --set A=1"),
    ("ask", "railway variable set A=1"),
    ("ask", "railway ssh"),
    ("ask", "railway run python x.py"),
    ("ask", "railway connect Postgres"),
    ("ask", "timeout 5 railway up"),
    ("ask", "bash -c 'railway redeploy'"),
    ("ask", 'psql "postgresql://u@x.proxy.rlwy.net:1/db"'),
    ("ask", 'psql -c "UPDATE users SET is_active = true WHERE id = 1"'),
    ("ask", 'psql -c "INSERT INTO t VALUES (1)"'),
    ("ask", "python -c \"cur.execute('DELETE FROM t WHERE id = 1')\""),
    ("allow", "railway status"),
    ("allow", "railway logs -s web -n 50"),
    ("allow", "railway -s web logs"),
    ("allow", "railway variables --service Postgres --kv"),
    ("allow", "railway link --project FOMS-DEV"),
    ("allow", 'psql -c "SELECT 1"'),
    ("allow", "grep proxy.rlwy.net notes.md"),
    ("allow", "python -c \"print('update notes')\""),
    # --- 우회 봉합: 첫 토큰 디스패치 우회(deny 유지) ---------------------
    # 개행 세그먼트 우회 (다줄 명령 2번째 줄부터의 위험 명령)
    ("deny", "git status\ngit push --force origin production"),
    ("ask", "git status\ngit push origin production"),
    # KEY=VAL prefix / 환경변수 주입
    ("deny", "FOO=bar git push --force origin production"),
    ("deny", "GIT_SSH_COMMAND=ssh git push --force origin production"),
    # 실행 래퍼
    ("deny", "env git push --force origin production"),
    ("deny", "nohup git push --force origin production"),
    ("deny", "timeout 60 git push --force origin production"),
    ("deny", "xargs git push --force origin production"),
    # shell -c "<payload>"
    ("deny", "bash -c 'git push --force origin production'"),
    ("deny", 'sh -lc "git push --force origin production"'),
    # 서브셸 / 명령치환
    ("deny", "(git push --force origin production)"),
    ("deny", "$(git push --force origin production)"),
    # --- allow ----------------------------------------------------------
    ("allow", "git push origin deploy --dry-run"),
    ("allow", "echo 'drop table 사용법 메모'"),
    ("allow", "echo 'drop table x'"),
    ("allow", "git commit -F msg.txt"),
    ("allow", "pip install -r requirements.txt"),
    ("allow", "pip install requests"),
    ("allow", 'pip install "sentry-sdk[flask]"'),
    ("allow", "pip install -U pytest"),
    ("allow", "pip install sqlalchemy==2.0.30"),
    ("allow", "python -m pip install ruff"),
    ("allow", "pip install -e ."),
    ("allow", 'pip install "sentry-sdk[flask]" 2>&1 | tail -8'),
    ("allow", "pytest tests/harness -q"),
    ("allow", "python -m pytest tests -q"),
    ("allow", 'rg "rm -rf" docs/'),
    ("allow", "grep -n 'git push --force' notes.txt"),
    # --- Remove-Item · pip · npm 은 2026-12-02 부터 가드가 보지 않는다(걸린 기록 0건) ---
    ("allow", r"Remove-Item -Recurse -Force C:\tmp\foms-cbtn2"),
    ("allow", r"Remove-Item -Recurse -Force 'C:\tmp\foms-cbtn2' -ErrorAction SilentlyContinue"),
    ("allow", r"Remove-Item -Recurse -Force -Path C:\tmp\foms-s-abc"),
    ("allow", r"Remove-Item -Recurse -Force C:\tmp\foms-cbtn, C:\tmp\foms-cbtn2"),
    (
        "allow",
        'powershell -NoProfile -Command "Remove-Item -Recurse -Force'
        " 'C:\\tmp\\foms-cbtn2' -ErrorAction SilentlyContinue\"",
    ),
    # --- ablation v2 §5 (2026-09-10): 임시폴더 면제를 rm·reset·checkout 으로 확장 ---
    # Git Bash 드라이브 표기(/c/tmp/...)도 임시폴더다 — 이전엔 "/" 로 시작해 루트 deny 오탐
    ("allow", "rm -rf /c/tmp/abl-T1-A"),
    ("allow", "rm -rf C:/tmp/foms-s-x"),
    ("allow", r"rm -rf 'C:\tmp\foms-s-x' C:/tmp/foms-s-y"),
    ("deny", "rm -rf /c/tmp"),
    ("deny", "rm -rf /c/tmp/../DEV"),
    ("allow", "cd /c/tmp/foms-s-x && git reset --hard"),
    ("allow", "git -C C:/tmp/foms-prod-own-1 checkout --ours -- docs/AI_STATUS.md"),
    ("ask", "git checkout -- README.md"),
    ("ask", "cd C:/DEV/FOMS && git reset --hard"),
    ("deny", "cd /c/tmp/foms-s-x && git reset --hard origin/deploy"),
    # heredoc 본문은 데이터다 — 문서·스크립트 파일에 적힌 위험 명령 문자열로 발화하지 않는다
    ("allow", "cat >> docs/x.md <<'MD'\n| deploy | git push origin HEAD:deploy |\nMD"),
    ("allow", "cat > notes.txt <<'EOF'\nrm -rf /\nEOF"),
    ("allow", "python - <<'PY'\nprint('git push --force origin production')\nPY"),
    # 단, 셸에 먹이는 heredoc 은 실행되므로 본문을 그대로 판정한다
    ("deny", "bash <<'EOF'\ngit push --force origin production\nEOF"),
    ("deny", "sh <<EOF\nrm -rf /\nEOF"),
    # heredoc 뒤에 이어지는 실제 명령은 여전히 판정한다
    ("deny", "cat > x.txt <<'EOF'\nhello\nEOF\ngit push --force origin production"),
    # --- ablation v2 §6 MOVE-TO-CODE: `git add -f` 는 ignored 파일(로그·비밀·산출물)을 추적에 넣는다 ---
    ("ask", "git add -f docs/harness/logs/SHELL_GUARD_LOG.md"),
    ("ask", "git add --force .env"),
    ("ask", "git add -fA ."),
    ("ask", "git add -Af ."),
    ("allow", "git add -A"),
    ("allow", "git add -- CLAUDE.md"),
    ("allow", "git add -p foms/"),
]

_IDS = [f"{dec}:{cmd}".replace("\n", "\\n") for dec, cmd in CASES]


def _load_policy():
    """guard_policy 모듈을 저장소 경로에서 직접 로드한다."""
    module_path = REPO_ROOT / "tools" / "harness" / "guard_policy.py"
    spec = importlib.util.spec_from_file_location("guard_policy_under_test", module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_claude_hook(command: str) -> str:
    """Claude 훅을 subprocess 로 실행하고 permissionDecision(또는 'allow')을 반환."""
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    proc = subprocess.run(
        [sys.executable, CLAUDE_HOOK],
        input=json.dumps(payload),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert proc.returncode == 0, f"hook crashed: {proc.stderr}"
    out = proc.stdout.strip()
    if not out:
        return "allow"
    data = json.loads(out)
    assert "decision" not in data, "레거시 top-level 'decision' 키가 남아있음"
    return data["hookSpecificOutput"]["permissionDecision"]


# ---------------------------------------------------------------------------
# 1. 정책 모듈 직접 판정
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("expected,command", CASES, ids=_IDS)
def test_classify_command(expected: str, command: str) -> None:
    """classify_command 가 케이스 테이블대로 판정한다."""
    policy = _load_policy()
    decision, _label = policy.classify_command(command)
    assert decision == expected, f"{command!r} → {decision} (기대: {expected})"


def test_rm_deny_labels_name_the_matched_rule() -> None:
    """deny 라벨은 실제로 걸린 규칙을 말해야 한다(ablation v2 §5: 라벨 불일치)."""
    policy = _load_policy()
    _, label = policy.classify_command("rm -rf /")
    assert "루트" in label, label
    _, label = policy.classify_command("rm -rf ../x")
    assert "상위" in label, label
    _, label = policy.classify_command("rm -rf ~/x")
    assert "홈" in label, label
    _, label = policy.classify_command("rm -rf /opt/x")
    assert "절대 경로" in label, label


# ---------------------------------------------------------------------------
# 2. Claude 훅 (subprocess)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("expected,command", CASES, ids=_IDS)
def test_claude_hook_decision(expected: str, command: str) -> None:
    """Claude PreToolUse 훅이 케이스 테이블대로 판정을 출력한다."""
    assert _run_claude_hook(command) == expected




# ---------------------------------------------------------------------------
# 스키마 계약 회귀
# ---------------------------------------------------------------------------

def test_claude_deny_uses_new_schema() -> None:
    """deny 는 hookSpecificOutput.permissionDecision 신스키마로 출력(레거시 키 없음)."""
    payload = {"tool_name": "Bash", "tool_input": {"command": "git push --force origin production"}}
    proc = subprocess.run(
        [sys.executable, CLAUDE_HOOK],
        input=json.dumps(payload),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    data = json.loads(proc.stdout.strip())
    assert data["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
    assert data["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "reason" not in data and "decision" not in data


def test_claude_allow_emits_nothing() -> None:
    """allow 는 아무 출력도 하지 않는다(통과)."""
    payload = {"tool_name": "Bash", "tool_input": {"command": "git status"}}
    proc = subprocess.run(
        [sys.executable, CLAUDE_HOOK],
        input=json.dumps(payload),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert proc.stdout.strip() == ""


def test_composite_command_takes_max_risk() -> None:
    """복합 명령은 최고 위험 세그먼트를 채택한다."""
    policy = _load_policy()
    decision, _ = policy.classify_command("git status && git push --force origin production")
    assert decision == "deny"


def test_wrapped_bypass_is_not_allowed() -> None:
    """래퍼/서브셸로 감싼 위험 명령은 allow 로 새지 않는다(대표 표본 직접 확인)."""
    policy = _load_policy()
    for command in (
        "FOO=bar git push --force origin production",
        "env git push --force origin production",
        "timeout 60 git push --force origin production",
        "bash -c 'git push --force origin production'",
        "$(git push --force origin production)",
    ):
        decision, _ = policy.classify_command(command)
        assert decision != "allow", command


def test_deploy_push_asks_without_project_root() -> None:
    """project_root 없으면 deploy push 는 ask(세션 범위 확인)."""
    policy = _load_policy()
    for command in ("git push origin deploy", "git push", "git push origin HEAD:deploy"):
        decision, label = policy.classify_command(command)
        assert decision == "ask", command
        assert "deploy" in label.lower() or "세션" in label


def _repo_with_session_branch(tmp_path: Path, *, upstream_deploy: bool, branch: str) -> Path:
    """bare origin + deploy 클론에 <branch> 를 만든 뒤 커밋 1개를 얹는다.

    파라미터:
        tmp_path: 임시 디렉터리.
        upstream_deploy: True 면 <branch> 의 upstream 을 origin/deploy 로 설정.
        branch: 체크아웃할 브랜치 이름.
    반환:
        작업 클론 경로.
    """
    bare, local = tmp_path / "remote.git", tmp_path / "local"
    run = lambda cwd, *a: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)
    run(tmp_path, "init", "--bare", str(bare))
    run(tmp_path, "clone", str(bare), str(local))
    run(local, "config", "user.email", "t@t")
    run(local, "config", "user.name", "t")
    (local / "README").write_text("base\n", encoding="utf-8")
    run(local, "add", "README")
    run(local, "commit", "-m", "base")
    run(local, "branch", "-M", "deploy")
    run(local, "push", "-u", "origin", "deploy")
    run(local, "checkout", "-b", branch)
    if upstream_deploy:
        run(local, "branch", f"--set-upstream-to=origin/deploy", branch)
    (local / "work.txt").write_text("w\n", encoding="utf-8")
    run(local, "add", "work.txt")
    run(local, "commit", "-m", "session work")
    return local


def test_no_refspec_push_from_session_branch_tracking_deploy_asks(tmp_path: Path) -> None:
    """C4: session/* 브랜치의 upstream 이 origin/deploy 면 무refspec push 도 범위 분류 대상."""
    policy = _load_policy()
    local = _repo_with_session_branch(tmp_path, upstream_deploy=True, branch="session/x")
    for command in ("git push", "git push origin"):
        decision, label = policy.classify_command(command, project_root=str(local), session_id="sess-x")
        assert decision == "ask", f"{command}: {label}"


def test_no_refspec_push_from_session_branch_without_upstream_asks(tmp_path: Path) -> None:
    """C4: push 대상을 못 읽는 session/* 브랜치는 deploy 도달 배제 불가 → 안전측 ask."""
    policy = _load_policy()
    local = _repo_with_session_branch(tmp_path, upstream_deploy=False, branch="session/y")
    decision, label = policy.classify_command("git push", project_root=str(local), session_id="sess-y")
    assert decision == "ask", label


def test_no_refspec_push_from_feature_branch_allows(tmp_path: Path) -> None:
    """C4 회귀: 비세션 브랜치 + upstream 없음은 기존대로 allow(오탐 방지)."""
    policy = _load_policy()
    local = _repo_with_session_branch(tmp_path, upstream_deploy=False, branch="feature/z")
    decision, label = policy.classify_command("git push", project_root=str(local), session_id="sess-z")
    assert decision == "allow", label


def _repo_on_deploy_tip(tmp_path: Path) -> Path:
    """bare origin + deploy 클론을 만들고 **HEAD 를 origin/deploy 그대로** 둔다.

    `origin/deploy..HEAD` 가 비는 상태를 결정적으로 만든다.

    파라미터:
        tmp_path: 임시 디렉터리.
    반환:
        작업 클론 경로.
    """
    bare, local = tmp_path / "remote-tip.git", tmp_path / "local-tip"
    run = lambda cwd, *a: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)
    run(tmp_path, "init", "--bare", str(bare))
    run(tmp_path, "clone", str(bare), str(local))
    run(local, "config", "user.email", "t@t")
    run(local, "config", "user.name", "t")
    (local / "README").write_text("base" + chr(10), encoding="utf-8")
    run(local, "add", "README")
    run(local, "commit", "-m", "base")
    run(local, "branch", "-M", "deploy")
    run(local, "push", "-u", "origin", "deploy")
    return local


def test_deploy_push_allows_when_scope_empty(tmp_path: Path) -> None:
    """`origin/deploy..HEAD` 가 비면 allow.

    2026-08-27: 이 테스트는 원래 **CI 체크아웃 자신**(`REPO_ROOT`)을 project_root 로 썼다.
    그래서 `origin/deploy` 참조가 있는 환경(deploy 로의 push 런)에서만 통했고,
    **base=production 인 PR 런에서는 그 참조가 없어** 정책이 안전측 `ask`("baseline 조회
    실패")를 돌려주며 빨개졌다. 정책은 옳게 동작한 것이고 **틀린 것은 테스트의 환경
    가정**이었다 — 운영 승격 PR 에 harness CI 를 붙이자마자 드러났다.

    형제 테스트들처럼 저장소를 **직접 만들어** 쓴다. 어느 이벤트에서 돌든 결과가 같다.
    """
    policy = _load_policy()
    local = _repo_on_deploy_tip(tmp_path)
    decision, label = policy.classify_command(
        "git push origin deploy",
        project_root=str(local),
        session_id="test-sess",
    )
    assert decision == "allow", label
    assert label == ""


def test_claude_hook_error_asks_instead_of_allowing() -> None:
    """판정 중 예외(깨진 페이로드)는 통과가 아니라 ask 로 닫는다(SEC-13)."""
    payload = {"tool_name": "Bash", "tool_input": ["not", "a", "dict"]}
    proc = subprocess.run(
        [sys.executable, CLAUDE_HOOK],
        input=json.dumps(payload),
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    data = json.loads(proc.stdout.strip())
    assert data["hookSpecificOutput"]["permissionDecision"] == "ask"


def test_session_start_drift_tool_only_queries_railway() -> None:
    """세션 시작 훅이 부르는 drift 도구는 Railway GraphQL 조회만 한다(mutation 0)."""
    source = (Path(REPO_ROOT) / "tools" / "ops" / "check_deploy_drift.py").read_text(encoding="utf-8")
    assert "mutation" not in source.lower()


# ---------------------------------------------------------------------------
# 읽기 전용 확인 도구(readonly_probe) 호출만 `railway ssh` 여도 통과 — 설계서 2026-12-09
# ---------------------------------------------------------------------------

_PROBE = "python scripts/maintenance/readonly_probe.py"
_SELECT_1 = '--sql "SELECT 1"'

PROBE_CASES: list[tuple[str, str]] = [
    # 통과: 서비스·환경 옵션 있음/없음, python3, 홑따옴표 물음, 표준 오류 합치기
    ("allow", f'railway ssh -- {_PROBE} --sql "SELECT count(*) FROM orders"'),
    ("allow", f"railway ssh -s web -e production -- {_PROBE} {_SELECT_1}"),
    ("allow", f"railway -s web ssh --project FOMS -- python3 scripts/maintenance/readonly_probe.py {_SELECT_1}"),
    ("allow", f"railway ssh -- {_PROBE} --sql 'SELECT id FROM orders WHERE name = \"x\"'"),
    ("allow", f"railway ssh -- {_PROBE} {_SELECT_1} 2>&1"),
    ("allow", f"railway ssh -p 65ffbdc5-9bdf -e production -s FOMS -- {_PROBE} --sql \"'SELECT count(*) FROM orders'\""),
    ("allow", f"railway ssh -- {_PROBE} --sql-b64 U0VMRUNUIDEgV0hFUkUgJ2EnPSdhJw=="),
    ("ask", f"railway ssh -- {_PROBE} --sql-b64 'U0VMRUNU$(id)'"),
    ("ask", f"railway ssh -- {_PROBE} --sql-b64 U0VM;id"),
    ("ask", f"railway ssh -- {_PROBE} --sql-b64"),
    # 묻기: 앞뒤에 다른 명령이 붙음
    ("ask", f"railway ssh -- {_PROBE} {_SELECT_1} && echo x"),
    ("ask", f"railway ssh -- {_PROBE} {_SELECT_1} | cat"),
    ("ask", f"railway ssh -- {_PROBE} {_SELECT_1} > out.txt"),
    ("ask", f"railway ssh -- {_PROBE} {_SELECT_1}; echo x"),
    ("ask", f"cd /c/DEV/FOMS && railway ssh -- {_PROBE} {_SELECT_1}"),
    ("ask", f"railway ssh -- {_PROBE} {_SELECT_1}\necho x"),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT\n1"'),
    # 묻기: 다른 모양
    ("ask", f"railway ssh -- python scripts/maintenance/other_script.py {_SELECT_1}"),
    ("ask", 'railway ssh -- python -c "print(1)"'),
    ("ask", f"railway ssh {_PROBE} {_SELECT_1}"),
    ("ask", f"railway ssh -- bash {_PROBE} {_SELECT_1}"),
    ("ask", f"railway ssh -- {_PROBE} {_SELECT_1} --extra"),
    ("ask", f"railway ssh -- {_PROBE} --sql SELECT 1"),
    ("ask", f"railway ssh -- {_PROBE}"),
    ("ask", f"railway ssh -- {_PROBE} --sql"),
    ("ask", "railway ssh"),
    ("ask", f"railway ssh -x y -- {_PROBE} {_SELECT_1}"),
    ("ask", f"railway ssh -s -- {_PROBE} {_SELECT_1}"),
    # 묻기: 물음 안의 셸 특수 글자
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT $HOME"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT 1;"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT 1; SELECT 2"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT `id`"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT \\1"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT 1 | cat"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT 1 > 0"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT 1 < 2"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT 1 & 2"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "$(id)"'),
    ("ask", f'railway ssh -- {_PROBE} --sql "SELECT 1">out'),
]

_PROBE_IDS = [f"{dec}:{cmd}".replace("\n", "\\n") for dec, cmd in PROBE_CASES]


@pytest.mark.parametrize("expected,command", PROBE_CASES, ids=_PROBE_IDS)
def test_readonly_probe_shape(expected: str, command: str) -> None:
    """읽기 전용 확인 도구 호출은 정확히 그 모양일 때만 통과하고, 나머지 railway ssh 는 묻는다."""
    policy = _load_policy()
    decision, _label = policy.classify_command(command)
    assert decision == expected, f"{command!r} → {decision} (기대: {expected})"


def test_readonly_probe_labels() -> None:
    """통과일 때 라벨은 비어 있고, 다른 railway ssh 의 라벨은 그대로다."""
    policy = _load_policy()
    assert policy.classify_command(f"railway ssh -- {_PROBE} {_SELECT_1}") == ("allow", "")
    assert policy.classify_command("railway ssh") == ("ask", "Railway 배포·설정·운영 접속(railway ssh)")


def test_readonly_probe_other_chunk_decision_wins() -> None:
    """확인 도구 덩어리 옆에 더 위험한 덩어리가 있으면 그 덩어리 판정이 이긴다."""
    policy = _load_policy()
    probe = f"railway ssh -- {_PROBE} {_SELECT_1}"
    assert policy.classify_command(f"{probe} && git push origin production")[0] == "ask"
    assert policy.classify_command(f"{probe} && railway redeploy -s web")[0] == "ask"
    assert policy.classify_command(f"{probe} && git push --force origin production")[0] == "deny"
    assert policy.classify_command(f"git push --force origin production && {probe}")[0] == "deny"
