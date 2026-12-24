"""deploy 올리기 명령 — 규칙 검사는 각자 돌리고, "고른 시험 → 올리기" 는 한 창씩 차례로 한다.

설계서: docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md §1 · docs/specs/2026-12-23-push-faster-2_SPEC.md §3.2 ·
docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.2.

사용:
  python tools/harness/deploy_push.py [--skip-smoke] [--dry-run] [--session-id <id>]

순서:
  0. 시작 전에 rebase · merge · cherry-pick · revert 가 진행 중이거나, HEAD 가 가지에서 떨어져 있거나(detached),
     추적 파일에 커밋 안 한 변경이 있으면 아무것도 바꾸지 않고 거절한다(exit 1).
  1. origin/deploy 를 받아 뒤처졌으면 rebase 로 맞춘다. 세션 작업 폴더에서는 잠금 밖에서, 메인 체크아웃에서는
     잠금 안에서 한다. 이 명령이 시작한 rebase 가 멈췄을 때만 되돌린다(exit 2). 그 사이 다른 창이 고친 파일은
     되돌리기 전에 사본을 뜨고 되도록 폴더에도 그대로 둔다(`rebase_keep.py`). 되돌리지 못했을 때도 exit 2 이고,
     알림 글에 지금 상태를 적는다. 다른 창이 먼저 시작한 rebase 가 있으면 그대로 두고 멈춘다(exit 2).
  2. `--skip-smoke` 가 없으면 남의 세션 커밋이 섞였는지 먼저 검사하고(섞였으면 smoke 를 돌지 않고 exit 3, 올릴 커밋이
     없으면 검사는 건너뜀) `scripts/ops/pre_push_smoke.ps1` 을 두 번에 나눠 돈다(0 이 아니면 멈춤).
     ㉠ `-Stage rules` 규칙 검사 · 앱 켜 보기 · ruff. 줄을 서지 않는다.
     ㉡ 큰 시험 차례(`tests/_big_run_lock.py`)를 받고, 그 사이 deploy 가 바뀌었으면 맞춘 뒤 ㉠ 을 다시 한다. 부딪히면 여기서 멈춘다.
     ㉢ `-Stage tests` 고른 시험. 차례는 올린 뒤에 넘긴다. 고른 시험이 적으면(한 프로세스) 차례를 받지 않는다.
     모든 화면에 닿는 파일(models.py · uv.lock …)을 고친 푸시는 ㉡ · ㉢ 대신 GitHub 에서 먼저 통과시킨다(`github_first.py`).
     임시 브랜치를 올려 GitHub 검사 셋을 돌리고, PC 는 GitHub 가 못 하는 시험만 돈다. 통과하면 다시 맞추고, 커밋이 달라졌으면
     ㉠ 과 마이그레이션 갈래 검사를 다시 한다. GitHub 를 쓸 수 없거나 `FOMS_GITHUB_FIRST=off` 면 ㉡ · ㉢ 으로 간다.
  3. 잠금(`push_lock`, 늘 차례보다 나중에 쥔다) 안에서 다시 받고 맞춘 뒤 같은 검사를 한 번 더 한다(섞였으면 exit 3).
     smoke 가 도는 사이 남의 커밋이 섞일 수 있기 때문이다. 괜찮으면 `git push origin HEAD:deploy`. 거절되거나 연결이 끊기면 잠금 안에서 두 번까지 다시 한다.
  4. 올린 뒤 CI 확인 · 배포 반영 확인 안내를 내보낸다(`post_push_watch` 훅이 push 뒤에 붙이는 안내와 같다).
     3 의 rebase 뒤에는 smoke 를 다시 돌리지 않는다.

이 명령 안의 push 는 가드 훅이 못 본다. 그래서 훅과 같은 기준(`deploy_push_scope.classify_deploy_scope`)을 여기서 직접 쓴다.
대상은 deploy 하나뿐이고 강제 push 옵션은 없다. `--dry-run` 은 push 만 `git push --dry-run` 으로 바꾼다. 모든 화면에 닿는 파일을
고쳤으면 규칙 검사까지만 하고 어느 길로 갈지 알린다.
세션 id 는 환경변수 `CLAUDE_CODE_SESSION_ID` 가 기본이고, `--session-id` 가 그 값과 다르면 거절한다(exit 3).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import time
from contextlib import AbstractContextManager, nullcontext
from typing import Any, Callable

import github_first
import rebase_keep
from push_lock import DEFAULT_TIMEOUT_S, push_lock

REMOTE = "origin"
BRANCH = "deploy"
REFSPEC = f"HEAD:{BRANCH}"
MAX_PUSH_RETRIES = 2
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_REBASE_CONFLICT = 2
EXIT_FOREIGN = 3
SESSION_ENV = "CLAUDE_CODE_SESSION_ID"
#: 거절 가운데 "남이 먼저 올려서"(non-fast-forward)만 다시 시도한다. `[remote rejected]`(보호 가지 · 서버 훅)는 다시 해도 같다.
_RETRY_NEEDLES = ("fetch first", "non-fast-forward")
#: 연결이 끊긴 것. 시험을 다 통과하고도 GitHub 연결이 한 번 끊겨 31분을 버린 일이 있다(2026-12-23).
_NETWORK_NEEDLES = (
    "Empty reply from server", "Could not resolve host", "Failed to connect", "Connection was reset", "Connection timed out",
    "Recv failure", "The requested URL returned error: 5",
)
NETWORK_PAUSE_S = 5.0
_REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
#: 고른 시험이 이만큼까지면 한 프로세스로 돌아 차례를 받지 않는다(pre_push_smoke.ps1 의 $splitWork 와 같은 수).
ONE_PROCESS_FILES = 8
#: 다른 창이 먼저 시작한 rebase 가 있어 git 이 거절할 때의 글. 그 rebase 는 우리 것이 아니므로 되돌리면 안 된다.
_OTHERS_REBASE_NEEDLES = ("already a rebase-merge directory", "already a rebase-apply directory")
_IN_PROGRESS = (
    ("rebase-merge", "rebase"), ("rebase-apply", "rebase"), ("MERGE_HEAD", "merge"),
    ("CHERRY_PICK_HEAD", "cherry-pick"), ("REVERT_HEAD", "revert"),
)

Classify = Callable[[str, "str | None", "tuple[str, ...]"], Any]
Smoke = Callable[[str, str], int]  # (저장소, 단계 "rules" · "tests" · "heads") → 끝 코드
Turn = Callable[[str], "AbstractContextManager[Any]"]


def _git(root: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def _err(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _rev_count(root: str, rng: str) -> int | None:
    proc = _git(root, "rev-list", "--count", rng)
    if proc.returncode != 0:
        return None
    try:
        return int((proc.stdout or "").strip())
    except ValueError:
        return None


def _behind_count(root: str) -> int | None:
    """HEAD 가 origin/deploy 보다 몇 커밋 뒤인가. 알 수 없으면 None."""
    return _rev_count(root, f"HEAD..{REMOTE}/{BRANCH}")


def _ahead_count(root: str) -> int | None:
    """HEAD 가 origin/deploy 보다 몇 커밋 앞인가. 알 수 없으면 None."""
    return _rev_count(root, f"{REMOTE}/{BRANCH}..HEAD")


def _git_path_exists(root: str, name: str) -> bool:
    proc = _git(root, "rev-parse", "--git-path", name)
    path = (proc.stdout or "").strip()
    return proc.returncode == 0 and bool(path) and os.path.exists(os.path.join(root, path))


def _in_progress_op(root: str) -> str | None:
    """진행 중인 rebase · merge · cherry-pick · revert 가 있으면 그 이름."""
    for name, label in _IN_PROGRESS:
        if _git_path_exists(root, name):
            return label
    return None


def precheck(root: str) -> str | None:
    """올리기 전에 작업 폴더 상태를 본다. 문제가 있으면 거절 사유 글, 괜찮으면 None. 아무것도 바꾸지 않는다."""
    op = _in_progress_op(root)
    if op:
        return (
            f"{op} 가 아직 끝나지 않은 작업 폴더라 올리지 않습니다. 손으로 풀던 내용은 그대로 두었습니다 — "
            f"`git {op} --continue` 로 마치거나 `git {op} --abort` 로 물린 뒤 다시 부르세요."
        )
    if _git(root, "symbolic-ref", "-q", "HEAD").returncode != 0:
        return "HEAD 가 가지에서 떨어져 있어(detached) 올리지 않습니다. 가지로 돌아간 뒤 다시 부르세요."
    status = _git(root, "status", "--porcelain", "--untracked-files=no")
    if status.returncode != 0:
        return f"작업 폴더 상태를 읽지 못해 올리지 않습니다. {status.stderr.strip()}"
    if (status.stdout or "").strip():
        return "추적 중인 파일에 커밋하지 않은 변경이 있어 올리지 않습니다. 커밋하거나 되돌린 뒤 다시 부르세요."
    return None


def _dropped(text: str) -> bool:
    return any(needle in text for needle in _NETWORK_NEEDLES)


def _fetch(root: str) -> subprocess.CompletedProcess[str]:
    """origin/deploy 를 받는다. GitHub 연결이 끊긴 것이면 두 번까지 다시 한다."""
    fetch = _git(root, "fetch", REMOTE, BRANCH)
    for attempt in range(MAX_PUSH_RETRIES):
        if fetch.returncode == 0 or not _dropped(fetch.stderr or ""):
            break
        print(f"GitHub 연결이 끊겼습니다. 다시 받습니다({attempt + 1}/{MAX_PUSH_RETRIES}).", flush=True)
        time.sleep(NETWORK_PAUSE_S)
        fetch = _git(root, "fetch", REMOTE, BRANCH)
    return fetch


def sync_with_deploy(root: str, session_id: str | None = None) -> int:
    """origin/deploy 를 받아 오고 뒤처졌으면 rebase 한다. 0 성공 · 1 받기 실패 · 2 멈춤(되돌린 결과는 알림 글에 적는다)."""
    fetch = _fetch(root)
    if fetch.returncode != 0:
        _err(f"git fetch 실패:\n{fetch.stderr}")
        return EXIT_FAIL
    behind = _behind_count(root)
    if behind is None:
        _err("origin/deploy 와 비교하지 못했습니다.")
        return EXIT_FAIL
    if behind == 0:
        return EXIT_OK
    reason = precheck(root)
    if reason:
        _err(reason)
        return EXIT_FAIL
    start = rebase_keep.remember(_git, root)
    if start is None:
        _err("지금 커밋과 가지를 읽지 못해 맞추기를 시작하지 않습니다.")
        return EXIT_FAIL
    print(f"origin/deploy 가 {behind}커밋 앞서 있어 맞춥니다(rebase).", flush=True)
    # autostash 가 켜진 PC 에서도 남의 수정을 stash 로 치우지 않게 한다. 그런 수정이 있으면 rebase 가 거절된다
    rebase = _git(root, "rebase", "--no-autostash", f"{REMOTE}/{BRANCH}")
    if rebase.returncode == 0:
        return EXIT_OK
    detail = rebase.stderr.strip()
    if _in_progress_op(root) != "rebase":  # 시작도 못 하고 거절됐으면 바뀐 것이 없으니 되돌리지 않는다
        _err(f"rebase 가 실패했습니다(멈춰 있는 rebase 가 없어 되돌릴 것도 없습니다).\n{detail}")
        return EXIT_FAIL
    if any(needle in detail for needle in _OTHERS_REBASE_NEEDLES):
        _err(
            "이 폴더에서 다른 창이 먼저 시작한 rebase 가 아직 끝나지 않아 멈췄습니다. 그 rebase 와 고치던 파일은 "
            f"건드리지 않았습니다. 그쪽이 끝난 뒤 다시 이 명령을 부르세요.\ngit 이 남긴 글:\n{detail.splitlines()[0]}"
        )
        return EXIT_REBASE_CONFLICT
    _err(rebase_keep.undo_stopped_rebase(
        _git, root, start, session_id, _in_progress_op, onto=f"{REMOTE}/{BRANCH}", detail=detail,
    ))
    return EXIT_REBASE_CONFLICT


def _default_classify(root: str, session_id: str | None, extra: tuple[str, ...]) -> Any:
    from deploy_push_scope import classify_deploy_scope

    return classify_deploy_scope(root, session_id, extra)


def _extra_ledger_roots(root: str) -> tuple[str, ...]:
    """커밋 훅이 같이 적는 메인 체크아웃 원장 폴더(워크트리에서 부를 때)."""
    proc = _git(root, "rev-parse", "--git-common-dir")
    common = os.path.abspath(os.path.join(root, (proc.stdout or "").strip())) if proc.returncode == 0 else ""
    if common and os.path.basename(common) == ".git":
        main = os.path.dirname(common)
        if os.path.abspath(main) != os.path.abspath(root):
            return (main,)
    return ()


def check_scope(root: str, session_id: str | None, classify: Classify) -> int:
    """이번 올림에 남의 세션 커밋이 섞였는지 본다. 0 올려도 됨 · 3 거절."""
    result = classify(root, session_id, _extra_ledger_roots(root))
    if result.kind in ("empty", "own"):
        return EXIT_OK
    _err(
        f"올리지 않았습니다 — {result.label or '세션 범위를 확인하지 못했습니다'}\n"
        "남의 커밋이 섞였거나 이 세션 몫을 가리지 못한 경우입니다. 자기 몫만 올리려면 "
        "`python tools/harness/push_own_session_commits.py --session-id <id>` 를 쓰세요."
    )
    return EXIT_FOREIGN


def _push_once(root: str, dry_run: bool) -> subprocess.CompletedProcess[str]:
    args = ["push"] + (["--dry-run"] if dry_run else []) + [REMOTE, REFSPEC]
    return _git(root, *args)


def _is_non_fast_forward(text: str) -> bool:
    """남이 먼저 올려서 거절됐나(`! [rejected]` + fetch first · non-fast-forward). `[remote rejected]` 는 아니다."""
    return "! [rejected]" in text and any(needle in text for needle in _RETRY_NEEDLES)


def _screen_followup(root: str, before: str, after: str) -> None:
    """올린 화면 파일 안내. 안내가 어떻게 깨져도 올린 결과와 끝 코드는 그대로다(불러오기까지 감싼다)."""
    try:
        import push_followup

        push_followup.announce(root, before, after)
    except Exception as exc:  # noqa: BLE001 - 안내만 빠진다
        _err(f"화면 확인 안내를 만들지 못했습니다({type(exc).__name__}). 올린 결과는 그대로입니다.")


def push_with_retry(
    root: str, session_id: str | None, classify: Classify, *, dry_run: bool = False,
) -> int:
    """잠금 안에서 받기 → 맞추기 → 검사 → push. 거절되면 두 번까지 처음부터 다시 한다."""
    unanswered: tuple[str, str] | None = None  # 답을 못 받은 올림의 (앞 번호, 올린 번호)
    for attempt in range(MAX_PUSH_RETRIES + 1):
        code = sync_with_deploy(root, session_id)
        if code != EXIT_OK:
            return code
        if _ahead_count(root) == 0 and unanswered:
            print("답만 끊겼을 뿐 앞서 올린 것이 들어가 있습니다.", flush=True)
            _screen_followup(root, *unanswered)
            return EXIT_OK
        if _ahead_count(root) == 0:
            print("올릴 새 커밋이 없습니다(이미 origin/deploy 에 들어 있음).", flush=True)
            return EXIT_OK
        code = check_scope(root, session_id, classify)
        if code != EXIT_OK:
            return code
        # 올리고 나면 origin/deploy 가 옮겨 가므로 앞 값을 먼저 잡는다(rebase 로 다시 쓰인 뒤의 번호)
        before = (_git(root, "rev-parse", f"{REMOTE}/{BRANCH}").stdout or "").strip()
        after = (_git(root, "rev-parse", "HEAD").stdout or "").strip()
        push = _push_once(root, dry_run)
        if push.returncode == 0:
            print((push.stdout or "") + (push.stderr or ""), end="", flush=True)
            if not dry_run:
                _screen_followup(root, before, after)
            return EXIT_OK
        text = (push.stderr or "") + (push.stdout or "")
        dropped = _dropped(text)
        if not dropped and not _is_non_fast_forward(text):
            _err(f"git push 실패(다시 해도 같아 멈춥니다):\n{text}")
            return EXIT_FAIL
        unanswered = (before, after) if dropped and not dry_run else None
        if attempt < MAX_PUSH_RETRIES and dropped:
            print(f"GitHub 연결이 끊겼습니다. 다시 올립니다({attempt + 1}/{MAX_PUSH_RETRIES}).\n{text}", flush=True)
            time.sleep(NETWORK_PAUSE_S)
        elif attempt < MAX_PUSH_RETRIES:
            print(f"그 사이 남이 먼저 올려 거절됐습니다. 다시 맞춰 올립니다({attempt + 1}/{MAX_PUSH_RETRIES}).", flush=True)
    _err(f"{MAX_PUSH_RETRIES}번 다시 했지만 올리지 못했습니다. 잠시 뒤 다시 부르세요.\n{text}")
    return EXIT_FAIL


def run_smoke(root: str, stage: str) -> int:
    """시험 한 단계. "heads" 는 마이그레이션이 두 갈래로 갈라졌는지 보는 시험 하나, 나머지는 pre_push_smoke.ps1 의 단계다."""
    script = os.path.join(root, "scripts", "ops", "pre_push_smoke.ps1")
    command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script, "-Stage", stage]
    extra: dict[str, str] = {}
    if stage == "heads":
        command = [sys.executable, "-m", "pytest", "tests/domains/test_alembic_single_head.py", "-q", "-p", "no:playwright"]
        extra = {"DATABASE_URL": "sqlite:///:memory:", "SECRET_KEY": "ci-secret-key", "FLASK_ENV": "testing"}
    # 올라가는 것은 커밋뿐이라 커밋된 변경만 보고 시험을 고른다(smoke_select.py COMMITTED_ONLY_ENV)
    proc = subprocess.run(
        command, cwd=root,
        # 차례는 이 명령이 쥐고 있다(big_run_turn). 안에서 도는 pytest 가 또 줄을 서면 서로 끝없이 기다린다
        env={**os.environ, **extra, "FOMS_SMOKE_COMMITTED": "1", "FOMS_PYTEST_NO_LOCK": "1"},
    )
    return proc.returncode


def _load(name: str, *parts: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, os.path.join(_REPO, *parts))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _selection(root: str) -> dict[str, Any] | None:
    """이번 푸시가 고를 시험(`smoke_select.py --json`). 고르지 못하면(전체를 돌리게 된다) None."""
    if os.environ.get("FOMS_SMOKE_FULL") == "1":
        return None
    proc = subprocess.run(
        [sys.executable, os.path.join(root, "tools", "harness", "smoke_select.py"), "--since-ref", f"{REMOTE}/{BRANCH}", "--json"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "FOMS_SMOKE_COMMITTED": "1", "PYTHONUTF8": "1"},
    )
    try:
        found = json.loads(proc.stdout.splitlines()[-1]) if proc.returncode == 0 else None
    except (ValueError, IndexError):
        return None
    return found if isinstance(found, dict) and "after_rules" in found else None


def _picked_count(root: str) -> int | None:
    """고른 시험 파일 수(앞에서 이미 돈 규칙 시험은 뺀다). 고르지 못하면 None."""
    found = _selection(root)
    return int(found["after_rules"]) if found else None


def big_run_turn(root: str) -> AbstractContextManager[Any]:
    """큰 시험 차례. 고른 시험이 적으면 차례 없이 바로 간다."""
    count = _picked_count(root)
    if count is not None and count <= ONE_PROCESS_FILES:
        return nullcontext()
    queue = _load("_foms_big_run_lock", "tests", "_big_run_lock.py")
    return queue.push_turn(queue.PICKED_RUN_GB if count is not None and count <= 700 else queue.WHOLE_RUN_GB)


def _is_main_checkout(root: str) -> bool:
    """세션 작업 폴더(foms-s-*)가 아니면 메인 체크아웃 — 여러 창이 한 작업 트리를 나눠 쓴다."""
    from deploy_push_scope import _is_session_worktree

    return not _is_session_worktree(root)


def ci_gate_guidance(checked_sha: str = "") -> str:
    """push 뒤 `post_push_watch` 훅이 붙이는 CI-GATE 안내(훅은 이 명령의 push 를 못 본다). 훅을 못 불러오면 같은 뜻의 짧은 글.

    checked_sha = 올린 커밋이 GitHub 검사 셋을 이미 통과한 그 커밋일 때 그 번호.
    """
    try:
        return str(_load("_foms_post_push_watch", ".claude", "hooks", "post_push_watch.py")._ci_gate_message(BRANCH, checked_sha))
    except Exception as exc:  # noqa: BLE001 - 안내만 못 읽는 것이라 push 결과는 그대로 둔다
        return (
            f"[CI-GATE] push 감지 ({BRANCH}). CI 가 초록이 될 때까지 `python tools/harness/ci_watch.py` 로 확인하고, "
            f"그 뒤 `python tools/ops/check_deploy_drift.py` 로 Railway 반영도 확인하라(안내 훅을 못 불러옴: {exc})."
        )


def resolve_session_id(arg: str | None, env: str | None) -> tuple[str | None, str | None]:
    """(세션 id, 거절 사유). 환경변수가 정본이고, 인자가 그와 다르면 거절한다."""
    arg, env = (arg or "").strip() or None, (env or "").strip() or None
    if env and arg and arg != env:
        return None, (
            f"--session-id({arg}) 가 이 창의 세션({SESSION_ENV}={env})과 달라 올리지 않습니다. "
            "남의 세션 이름으로 올리는 일을 막기 위한 것입니다."
        )
    if arg and not env:
        _err(f"경고: {SESSION_ENV} 가 없어 --session-id({arg}) 를 그대로 믿습니다.")
    return env or arg, None


def _sync_in_line(root: str, session_id: str | None, lock_timeout_s: float) -> int:
    """최신을 받아 맞춘다. 메인 체크아웃은 여러 창이 쓰는 트리라 맞출 때도 줄을 선다."""
    with push_lock(lock_timeout_s, cwd=root) if _is_main_checkout(root) else nullcontext():
        return sync_with_deploy(root, session_id)


def _run_stage(root: str, session_id: str | None, classify: Classify, smoke: Smoke, stage: str) -> int:
    """남의 커밋이 섞였는지 보고 smoke 한 단계를 돈다. 멈출 일이면 오래 걸리는 시험을 돌기 전에 멈춘다."""
    if _ahead_count(root) != 0:
        code = check_scope(root, session_id, classify)
        if code != EXIT_OK:
            return code
    smoke_code = smoke(root, stage)
    if smoke_code != 0:
        _err(f"push 전 시험(smoke)이 실패했습니다(exit {smoke_code}). 올리지 않습니다.")
        return EXIT_FAIL
    return EXIT_OK


def _test_then_push(
    root: str, session_id: str | None, classify: Classify, smoke: Smoke, turn: Turn, lock_timeout_s: float, push: Callable[[], int],
    dry_run: bool, outside: github_first.Outside | None, green: list[str],
) -> int:
    """규칙 검사(줄 없음) → 차례 받기 → 바뀌었으면 맞추고 규칙 검사 다시 → 고른 시험 → 올리기 → 차례 넘기기."""
    checked = _git(root, "rev-parse", "HEAD").stdout  # 검사보다 먼저 잰다 — 도는 사이 커밋이 생기면 다시 검사하게
    code = _run_stage(root, session_id, classify, smoke, "rules")
    if code != EXIT_OK:
        return code
    found = None if os.environ.get(github_first.SWITCH_ENV) == "off" else _selection(root)
    by_github = github_first.check_then_push(github_first.Caller(
        root=root, session_id=session_id, checked=checked.strip(), dry_run=dry_run, turn=lambda: turn(root), push=push,
        stage=lambda name: _run_stage(root, session_id, classify, smoke, name),
        sync=lambda: _sync_in_line(root, session_id, lock_timeout_s),
    ), found, outside or github_first.real_outside(_git, root), green.append) if found and found.get("github_first") else None
    if by_github is not None:
        return by_github
    with turn(root):
        code = _sync_in_line(root, session_id, lock_timeout_s)
        if code == EXIT_OK and _git(root, "rev-parse", "HEAD").stdout != checked:
            print("그 사이 올릴 커밋이 바뀌어 규칙 검사를 다시 합니다.", flush=True)
            code = _run_stage(root, session_id, classify, smoke, "rules")
        if code == EXIT_OK:
            code = _run_stage(root, session_id, classify, smoke, "tests")
        return push() if code == EXIT_OK else code


def deploy_push(
    root: str,
    *,
    skip_smoke: bool = False,
    dry_run: bool = False,
    session_id: str | None = None,
    classify: Classify | None = None,
    smoke: Smoke | None = None,
    turn: Turn | None = None,
    outside: github_first.Outside | None = None,
    lock_timeout_s: float = DEFAULT_TIMEOUT_S,
) -> int:
    """deploy 올리기 전체 순서. 종료 코드: 0 성공 · 1 실패 · 2 rebase 가 멈춤 · 3 남의 커밋 섞임."""
    classify = classify or _default_classify
    rebase_keep.prune(_git, root)
    reason = precheck(root)
    if reason:
        _err(reason)
        return EXIT_FAIL
    code = _sync_in_line(root, session_id, lock_timeout_s)
    if code != EXIT_OK:
        return code

    def push() -> int:
        with push_lock(lock_timeout_s, cwd=root):
            return push_with_retry(root, session_id, classify, dry_run=dry_run)

    green: list[str] = []  # GitHub 검사 셋을 통과한 커밋
    if skip_smoke:
        code = push()
    else:
        code = _test_then_push(
            root, session_id, classify, smoke or run_smoke, turn or big_run_turn, lock_timeout_s, push, dry_run, outside, green,
        )
    if code == EXIT_OK:
        head = (_git(root, "rev-parse", "HEAD").stdout or "").strip()
        label = "(--dry-run 이라 실제로는 올리지 않았습니다) " if dry_run else ""
        if head not in green:
            print(f"{label}CI 확인: python tools/harness/ci_watch.py {head} {BRANCH}", flush=True)
        if not dry_run:
            print(ci_gate_guidance(head if head in green else ""), flush=True)
    return code


def main(argv: list[str] | None = None) -> int:
    """CLI 진입점."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project-root", default=os.getcwd(), help="저장소(또는 워크트리) 폴더(기본: 현재 폴더)")
    parser.add_argument("--skip-smoke", action="store_true", help="push 전 시험(smoke)을 건너뜀")
    parser.add_argument("--dry-run", action="store_true", help="push 만 `git push --dry-run` 으로 바꿔 보여 줌")
    parser.add_argument("--session-id", default=None, help=f"세션 id(기본: 환경변수 {SESSION_ENV}, 그 값과 다르면 거절)")
    parser.add_argument("--lock-timeout", type=float, default=DEFAULT_TIMEOUT_S, help="줄 서기 최대 대기(초)")
    args = parser.parse_args(argv)
    session_id, refusal = resolve_session_id(args.session_id, os.environ.get(SESSION_ENV))
    if refusal:
        _err(refusal)
        return EXIT_FOREIGN
    return deploy_push(
        os.path.abspath(args.project_root),
        skip_smoke=args.skip_smoke,
        dry_run=args.dry_run,
        session_id=session_id,
        lock_timeout_s=args.lock_timeout,
    )


if __name__ == "__main__":
    raise SystemExit(main())
