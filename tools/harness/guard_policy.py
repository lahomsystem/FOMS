"""셸 명령 위험도 판정 공유 정책 (Claude/Cursor guard 훅 공통 소비).

핵심 설계 (재작성 배경 = 부분문자열 매칭 오탐/우회 제거):
  - **argv 토큰화 기반** 판정. 부분문자열(substring) 스캔을 폐기해
    `echo 'drop table 메모'` 같은 무해한 명령의 오탐을 차단한다.
  - 복합 명령(`&&`, `||`, `;`, `|`)은 세그먼트로 분해 후 각각 판정하고
    **최고 위험도**를 채택한다.
  - `git push` refspec을 파싱해 `HEAD:production`·`x:production`·plain
    `production` 도달을 감지하고, force 플래그(`-f`/`--force`/
    `--force-with-lease`/`+refspec`)는 위치와 무관하게 감지한다.

공개 API:
    classify_command(command: str) -> tuple[str, str]
        반환 (decision, label). decision ∈ {"deny", "ask", "allow"}.
        label 은 로그/사유 표기용 한글 요약(allow 는 빈 문자열).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from collections.abc import Callable

# 셸 겉모양 읽기(토막 · 명령 안의 명령 · 앞말)는 shell_shape — 같은 폴더에서 불러온다.
_HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
if _HARNESS_DIR not in sys.path:
    sys.path.insert(0, _HARNESS_DIR)
from shell_shape import (  # noqa: E402  (sys.path 준비 뒤에 불러와야 한다)
    ENV_ASSIGN_RE as _ENV_ASSIGN_RE,
    REDIRECT_RE as _REDIRECT_RE,
    clean_word as _clean_word,
    command_name as _command_name,
    drop_group_tail as _drop_group_tail,
    drop_redirects as _drop_redirects,
    extract_substitutions as _extract_substitutions,
    reduce_wrappers as _reduce_wrappers,
    shape_tokens as _shape_tokens,
    split_segments as _split_segments,
    strip_quotes as _strip_quotes,
    strip_shell_grouping as _strip_shell_grouping,
    tokenize as _tokenize,
)
from shell_payload import shell_c_payload as _shell_c_payload  # noqa: E402
from narrow_allow_policy import is_local_test_db_create, is_named_file_checkout, split_pwsh_folder  # noqa: E402
from shared_checkout_policy import classify_shared_checkout  # noqa: E402

# ---------------------------------------------------------------------------
# 상수: 보호 브랜치 · 안전 명령 집합
# ---------------------------------------------------------------------------

#: force push 가 절대 금지되는 보호 브랜치 (도달 시 deny).
PROTECTED_FORCE_BRANCHES: frozenset[str] = frozenset(
    {"main", "master", "deploy", "production"}
)

#: 세션 worktree 브랜치 프리픽스 (session_worktree.py BRANCH_PREFIX 와 동일).
SESSION_BRANCH_PREFIX = "session/"

#: plain push 라도 사용자 명시 승인이 필요한 브랜치 (도달 시 ask).
#: CLAUDE.md 절대규칙: production push 는 사용자 명시 요청 시에만.
APPROVAL_REQUIRED_BRANCHES: frozenset[str] = frozenset({"production"})

#: 인자를 데이터로만 취급하는(실행하지 않는) 명령 — 내용 패턴 미적용.
CONTENT_SAFE_COMMANDS: frozenset[str] = frozenset(
    {
        "echo", "printf", "print",
        "rg", "grep", "egrep", "fgrep", "ag", "ack",
        "cat", "less", "more", "head", "tail",
        "select-string", "write-output", "write-host",
    }
)

#: DB 클라이언트 — SQL 인자 안의 파괴 구문을 컨텍스트로 판정.
DB_CLIENTS: frozenset[str] = frozenset(
    {"psql", "mysql", "mysqldump", "mariadb", "sqlite3", "mongo", "mongosh", "cockroach"}
)

#: git 전역 옵션 중 뒤 토큰을 값으로 소비하는 플래그 (subcommand 위치 보정).
_GIT_GLOBAL_VALUE_FLAGS: frozenset[str] = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--super-prefix"}
)

#: `git push` 의 강제 · 지우기 옵션. 짧은 것은 `-uf` · `-qd` 처럼 묶어 쓰기도 한다(`-o` 는 뒤에 값이 붙는다).
_FORCE_FLAG_RE = re.compile(r"--force.*|-(?!o)[A-Za-z46]*f[A-Za-z46]*")
_DELETE_FLAG_RE = re.compile(r"--delete|-(?!o)[A-Za-z46]*d[A-Za-z46]*")

#: 이름을 하나하나 적지 않고 여러 브랜치를 한꺼번에 올리거나 지우는 옵션.
_MANY_BRANCH_FLAGS: frozenset[str] = frozenset({"--all", "--branches", "--prune"})

#: 글자 그대로 읽히는 브랜치 이름. 다른 글자(`*` · `$`)가 있거나 비었으면 어디로 올라가는지 알 수 없다.
_PLAIN_BRANCH_RE = re.compile(r"[\w.+/@#=,%-]+")

# 위험도 우선순위 (복합 명령에서 최고 위험 채택용).
_RISK_ORDER = {"allow": 0, "ask": 1, "deny": 2}

# classify_command 호출 동안 deploy scope 검사용 컨텍스트(재귀 언랩 공유).
_ctx_project_root: str | None = None
_ctx_session_id: str | None = None
#: 같은 명령 안 선행 `cd <dir>` 세그먼트가 알려 준 작업 디렉토리(임시폴더 면제·푸시 실효 저장소 판정용).
_ctx_cwd_hint: str | None = None
#: 훅 입력 JSON 의 `cwd` — 명령에 cd·-C 가 없을 때 push 실효 저장소의 기준(설계서 2026-11-02 F1).
_ctx_payload_cwd: str | None = None
#: 받은 명령 전체 — 토막 하나를 풀어 줄 때 앞뒤에 그 뜻을 바꾸는 말이 없는지 본다(narrow_allow_policy).
_ctx_command: str = ""

#: 래퍼/서브셸/`shell -c` 재귀 언랩 최대 깊이 (무한 재귀 방지).
_MAX_UNWRAP_DEPTH = 5


# ---------------------------------------------------------------------------
# 저수준 파서
# ---------------------------------------------------------------------------

#: heredoc 본문을 **실행**하는 소비자 — 이들에게 먹이는 본문은 명령으로 판정한다.
_SHELL_HEREDOC_CONSUMERS: frozenset[str] = frozenset(
    {"bash", "sh", "zsh", "dash", "ksh", "pwsh", "powershell", "cmd"}
)
_HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def _heredoc_consumer(prefix: str) -> str:
    """heredoc 연산자 앞 텍스트에서 본문을 받는 명령 이름을 뽑는다(마지막 세그먼트의 첫 토큰).

    파라미터:
        prefix: 같은 줄에서 `<<` 앞까지의 문자열.
    반환: 소문자 명령 이름(없으면 빈 문자열).
    """
    last = re.split(r"&&|\|\||;|\|", prefix)[-1].strip()
    tokens = _tokenize(last) if last else []
    return _command_name(tokens) if tokens else ""


def _strip_heredoc_bodies(command: str) -> str:
    """셸이 아닌 명령에 먹이는 heredoc 본문을 제거한다 — 본문은 데이터다.

    `cat > 문서 <<'MD' ... MD`, `python - <<'PY' ... PY`, `git commit -F - <<EOF` 의 본문에
    적힌 위험 명령 문자열은 실행되지 않는데, 세그먼트 분해가 본문 각 줄을 명령으로 읽어
    deploy 푸시 ask·rm 재귀 deny 오탐을 냈다(2026-09-09 감사 H-13·H-16). `bash <<EOF` 처럼
    셸이 본문을 실행하는 경우는 그대로 둔다.

    파라미터:
        command: 개행 정규화된 원본 명령.
    반환: heredoc 본문 줄이 제거된 명령(종결 태그 줄도 제거).
    """
    lines = command.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        match = _HEREDOC_RE.search(line)
        if not match:
            out.append(line)
            i += 1
            continue
        tag = match.group(2)
        keep_body = _heredoc_consumer(line[: match.start()]) in _SHELL_HEREDOC_CONSUMERS
        out.append(line)
        i += 1
        while i < len(lines) and lines[i].strip() != tag:
            if keep_body:
                out.append(lines[i])
            i += 1
        i += 1  # 종결 태그 줄 소비
    return "\n".join(out)


def _git_subcommand_index(tokens: list[str]) -> int | None:
    """전역 옵션(`-C dir` 등)을 건너뛰고 git subcommand 토큰 인덱스를 반환."""
    i = 1
    while i < len(tokens):
        tok = _strip_quotes(tokens[i])
        if tok.startswith("-"):
            i += 2 if tok in _GIT_GLOBAL_VALUE_FLAGS else 1
            continue
        return i
    return None


def _refspec_dest(refspec: str) -> str:
    """push refspec(`src:dst`/`dst`/`+dst`/`refs/heads/dst`)에서 목적지 브랜치명 추출(따옴표 · 리다이렉션은 뗀다)."""
    ref = _clean_word(refspec).lstrip("+").rstrip(")")  # `( … deploy) > 파일` 의 닫는 괄호는 이름이 아니다
    dst = ref.split(":", 1)[1] if ":" in ref else ref
    if dst.startswith(("refs/heads/", "heads/")):
        dst = dst.split("heads/", 1)[1]
    elif dst.startswith("refs/"):
        dst = dst.rsplit("/", 1)[-1]
    return dst.lower()


# ---------------------------------------------------------------------------
# git subcommand 판정기
# ---------------------------------------------------------------------------

def _git_out(project_root: str, *args: str) -> str | None:
    """git 명령의 stdout(strip). 실패하거나 출력이 비면 None."""
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=project_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return (proc.stdout or "").strip() or None


def _current_branch(project_root: str) -> str | None:
    """현재 체크아웃 브랜치 이름. 실패 시 None."""
    return _git_out(project_root, "rev-parse", "--abbrev-ref", "HEAD")


def _push_dest_branch(project_root: str) -> str | None:
    """타깃 없는 `git push`가 실제로 갱신할 원격 브랜치명(마지막 컴포넌트, 소문자).

    브랜치 이름만 보면 `session/*` worktree에서 `git push`가 deploy를 갱신하는
    경로(upstream=`origin/deploy` + `push.default=upstream`)를 놓친다.
    `@{push}`(push.default 반영)를 우선 보고 없으면 `@{u}`로 폴백한다.

    파라미터:
        project_root: 저장소(또는 worktree) 루트.
    반환:
        `origin/deploy` → `"deploy"`. upstream 미설정·조회 실패 시 None.
    """
    for ref in ("@{push}", "@{u}"):
        out = _git_out(project_root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", ref)
        if out:
            return out.rsplit("/", 1)[-1].lower()
    return None


def _classify_deploy_push_scope(
    project_root: str | None,
    session_id: str | None,
) -> tuple[str, str]:
    """deploy push 세션 범위 판정. 실패 시 ask(묵시 allow 금지)."""
    if not project_root:
        return "ask", "deploy 푸시(실효 저장소 판정 불가 — 세션 범위 확인 필요)"
    try:
        harness_dir = os.path.dirname(os.path.abspath(__file__))
        if harness_dir not in sys.path:
            sys.path.insert(0, harness_dir)
        from deploy_push_scope import classify_deploy_scope  # type: ignore[import-not-found]

        extra = (_ctx_project_root,) if _ctx_project_root else ()  # 커밋 훅이 메인 원장에도 적는다 — 읽는 쪽도 같이
        result = classify_deploy_scope(project_root, session_id, extra)
    except Exception as exc:  # noqa: BLE001 - 판정 실패는 ask 격상
        return "ask", f"deploy 푸시 범위 판정 실패({type(exc).__name__})"
    if result.kind in ("empty", "own"):
        return "allow", ""
    return "ask", result.label or "deploy 푸시(세션 확인 필요)"


def _push_targets(refspecs: list[str], project_root: str | None) -> set[str]:
    """올라갈 브랜치 이름들. `HEAD` · `@` 는 지금 브랜치와 같은 이름으로 올라간다(지금 브랜치를 모르면 `$` 로 남긴다)."""
    targets = {_refspec_dest(r) for r in refspecs}
    if targets & {"head", "@"}:
        branch = _current_branch(project_root) if project_root else None
        targets = targets - {"head", "@"} | {(branch or "$").lower()}
    return targets


def _classify_git_push(
    tokens: list[str],
    push_idx: int,
    *,
    project_root: str | None = None,
    session_id: str | None = None,
) -> tuple[str, str]:
    """`git push` 위험도 판정 (force·production·deploy 세션 범위).

    파라미터:
        tokens: 따옴표 제거된 argv 토큰.
        push_idx: 'push' 토큰의 인덱스.
        project_root: 저장소 루트(deploy scope 검사용, 선택).
        session_id: 현재 세션 id(선택).
    반환: (decision, label).
    """
    rest = tokens[push_idx + 1:]
    has_force = False
    dry_run = False
    positionals: list[str] = []
    for tok in rest:
        if tok.startswith("-"):
            if _FORCE_FLAG_RE.fullmatch(tok):
                has_force = True
            if tok in ("--dry-run", "-n"):
                dry_run = True
            continue
        if tok.startswith("+"):  # `+refspec` = force push refspec
            has_force = True
        positionals.append(tok)

    # 첫 positional 은 remote, 나머지는 refspec.
    refspecs = positionals[1:] if len(positionals) >= 2 else []
    targets = _push_targets(refspecs, project_root)
    hit = ", ".join(sorted(targets & PROTECTED_FORCE_BRANCHES))

    if "--mirror" in rest:
        return "deny", "원격 저장소를 통째로 덮는 푸시(--mirror)"
    if hit and (any(_DELETE_FLAG_RE.fullmatch(t) for t in rest) or any(r.startswith(":") for r in refspecs)):
        return "deny", f"보호 브랜치 지우기({hit})"
    if has_force:
        return ("deny", f"보호 브랜치 강제 푸시({hit})") if hit else ("ask", "강제 푸시(대상 확인 필요)")

    if targets & APPROVAL_REQUIRED_BRANCHES:
        return "ask", "production 푸시(사용자 승인 필요)"

    if dry_run:
        return "allow", ""

    if any(c in r for r in refspecs for c in "$`") or any(not _PLAIN_BRANCH_RE.fullmatch(t) for t in targets):
        return "ask", "푸시 대상을 읽을 수 없음"
    if _MANY_BRANCH_FLAGS.intersection(rest):
        return "ask", "여러 브랜치를 한꺼번에 올리거나 지우는 푸시"

    targets_lower = {t.lower() for t in targets if t}
    if "deploy" in targets_lower:
        return _classify_deploy_push_scope(project_root, session_id)

    if not targets:
        # `git push` / `git push origin` — 현재 브랜치 푸시
        if project_root is None:
            return "ask", "deploy 푸시(세션 범위 확인 필요)"
        branch = _current_branch(project_root)
        if branch is None or branch.lower() == "deploy":
            return _classify_deploy_push_scope(project_root, session_id)
        dest = _push_dest_branch(project_root)
        if dest in APPROVAL_REQUIRED_BRANCHES or (dest is None and branch.lower() in APPROVAL_REQUIRED_BRANCHES):
            return "ask", "production 푸시(사용자 승인 필요)"
        if dest == "deploy":
            # 브랜치명이 deploy가 아니어도 실효 push 대상이 origin/deploy면 분류 대상.
            return _classify_deploy_push_scope(project_root, session_id)
        if dest is None and branch.lower().startswith(SESSION_BRANCH_PREFIX):
            # 세션 worktree인데 push 대상을 못 읽음 → deploy 도달 가능성 배제 불가.
            return "ask", "세션 브랜치 무refspec 푸시(대상 확인 불가)"
        return "allow", ""

    return "allow", ""


def _git_effective_dir(tokens: list[str]) -> str | None:
    """git 명령이 **명시적으로** 가리키는 디렉토리 — `-C <dir>` 또는 같은 명령의 선행 `cd`.

    project_root 는 보지 않는다: 세션 worktree(`c:/tmp/foms-s-*`)에서 며칠씩 일하는 세션이
    `git reset --hard` 를 치면 그 미커밋 작업이 진짜로 날아간다. 면제는 "임시 경로를 명령에 직접
    적은" 경우(승격·실험 worktree 청소)로 한정한다.

    파라미터:
        tokens: 따옴표 제거된 argv 토큰(첫 토큰 = git).
    반환: 디렉토리 문자열 또는 None(명시된 것이 없음).
    """
    explicit = _git_c_flag_dir(tokens)
    return explicit if explicit is not None else _ctx_cwd_hint


def _git_c_flag_dir(tokens: list[str]) -> str | None:
    """git 전역 옵션 `-C <dir>` 값. 없으면 None."""
    i = 1
    while i < len(tokens):
        tok = _strip_quotes(tokens[i])
        if tok == "-C" and i + 1 < len(tokens):
            return _strip_quotes(tokens[i + 1])
        if not tok.startswith("-"):
            break
        i += 2 if tok in _GIT_GLOBAL_VALUE_FLAGS else 1
    return None


def _cd_hint(tokens: list[str]) -> str:
    """`cd`/`pushd`/`popd` 세그먼트가 남기는 작업 디렉토리 힌트.

    `popd`·`cd -` 는 "-", 인자 없는 `cd` 는 "~" — 둘 다 가드가 미리 알 수 없는 값이라
    effective_repo.resolve_repo_root 가 None(판정 불가)으로 닫는다.
    """
    if _command_name(tokens) == "popd":
        return "-"
    args = [_strip_quotes(t) for t in tokens[1:]]
    args = [a for a in args if a == "-" or not a.startswith("-")]
    return args[0] if args else "~"


def _push_scope_root(tokens: list[str]) -> str | None:
    """`git push` 의 deploy 범위를 판정할 저장소 루트 — 명령이 실제로 도는 저장소.

    `-C` → 앞선 `cd` → 훅 입력 cwd → 메인 순서(설계서 2026-11-02 F1). 메인만 보던 시절에는
    메인의 낡은 로컬 deploy 때문에 워크트리 푸시가 매번 "타 세션 커밋 포함" ask 였다.
    해석 불가면 None — 호출부(_classify_deploy_push_scope)가 ask 로 닫는다.
    """
    if not _ctx_project_root:
        return None
    harness_dir = os.path.dirname(os.path.abspath(__file__))
    if harness_dir not in sys.path:
        sys.path.insert(0, harness_dir)
    from effective_repo import resolve_repo_root  # type: ignore[import-not-found]

    base = _ctx_payload_cwd or _ctx_project_root
    return resolve_repo_root(_git_effective_dir(tokens), base=base, reference_root=_ctx_project_root)


def git_command_dir(command: str, subcommand: str) -> str | None:
    """명령 안 첫 `git <subcommand>` 가 도는 폴더의 명시 값(`-C` 또는 앞선 cd)(공개 API).

    커밋 원장 훅이 "어느 저장소의 HEAD 를 적을지" 정할 때 쓴다(설계서 2026-11-02 F2).
    명시가 없으면 None — 호출부가 훅 입력 cwd 로 떨어진다. 괄호 서브셸 안은 보지 않는다.
    """
    normalized = (command or "").replace("\r\n", "\n").replace("\r", "\n")
    hint: str | None = None
    for raw_segment in _split_segments(_strip_heredoc_bodies(normalized)):
        tokens = _tokenize(re.sub(r"\s+", " ", raw_segment).strip())
        while tokens and _ENV_ASSIGN_RE.match(_strip_quotes(tokens[0])):
            tokens = tokens[1:]
        if not tokens:
            continue
        name = _command_name(tokens)
        if name in ("cd", "pushd", "popd"):
            hint = _cd_hint(tokens)
            continue
        if name != "git":
            continue
        idx = _git_subcommand_index(tokens)
        if idx is not None and _strip_quotes(tokens[idx]).lower() == subcommand:
            explicit = _git_c_flag_dir(tokens)
            return explicit if explicit is not None else hint
    return None


def first_cd_dir(command: str) -> str | None:
    """명령에서 처음 나오는 `cd` · `pushd` 가 가리키는 폴더 글자(공개 API). 없으면 None.

    따옴표 안의 `cd` 글자와 괄호 서브셸 안은 세지 않는다(`git_command_dir()` 와 같은 낱말 끊기).
    인자 없는 `cd`(`~`)나 `cd -` 도 그 글자 그대로 돌려준다 — 풀 수 없는 값은 호출부가 None 으로 닫는다.
    """
    normalized = (command or "").replace("\r\n", "\n").replace("\r", "\n")
    for raw_segment in _split_segments(_strip_heredoc_bodies(normalized)):
        tokens = _tokenize(re.sub(r"\s+", " ", raw_segment).strip())
        while tokens and _ENV_ASSIGN_RE.match(_strip_quotes(tokens[0])):
            tokens = tokens[1:]
        if tokens and _command_name(tokens) in ("cd", "pushd"):
            return _cd_hint(tokens)
    return None


def _in_temp_worktree(tokens: list[str]) -> bool:
    """git 명령의 실효 디렉토리가 임시폴더 하위(세션·승격 worktree)인지."""
    effective = _git_effective_dir(tokens)
    return bool(effective) and _is_temp_path(effective)


def _classify_git_reset(tokens: list[str], reset_idx: int) -> tuple[str, str]:
    """`git reset` 위험도 판정 (--hard + origin 대상 = 로컬 파괴).

    임시폴더 worktree 안의 `reset --hard`(대상 없음)는 허용한다 — 승격·세션 worktree 정리에서
    반복되던 ask 오탐(2026-09-09 감사 H-14). origin 대상 파괴는 어디서든 deny.
    """
    rest = tokens[reset_idx + 1:]
    if not any(t == "--hard" for t in rest):
        return "allow", ""
    for tok in rest:
        low = tok.lower()
        if low == "origin" or low.startswith("origin/"):
            return "deny", "reset --hard origin(로컬 커밋 파괴)"
    if _in_temp_worktree(tokens):
        return "allow", ""
    return "ask", "reset --hard(로컬 변경 폐기)"


def _classify_git_clean(tokens: list[str], clean_idx: int) -> tuple[str, str]:
    """`git clean` 위험도 판정 (force 플래그 = untracked 파괴 삭제)."""
    for tok in tokens[clean_idx + 1:]:
        if tok == "--force":
            return "deny", "git clean 강제 삭제"
        if re.fullmatch(r"-[a-eg-z]*f[a-eg-z]*", tok):  # 단일 대시 클러스터에 f 포함
            return "deny", "git clean 강제 삭제"
    return "allow", ""


def _surely(rule: Callable[..., bool], *args: object, **kwargs: object) -> bool:
    """풀어 줄지 보는 규칙 하나. 판정하다 오류가 나면 풀어 주지 않는다."""
    try:
        return rule(*args, **kwargs)
    except Exception:  # noqa: BLE001 - 판정하지 못하면 예전처럼 묻는다
        return False


def _classify_git_checkout(tokens: list[str], checkout_idx: int) -> tuple[str, str]:
    """`git checkout -- <path>` (작업트리 변경 폐기) = ask. 임시폴더 worktree 안이거나 세션 폴더에서 파일 이름을 적었으면 allow."""
    if any(t == "--" for t in tokens[checkout_idx + 1:]):
        if _in_temp_worktree(tokens) or _surely(
                is_named_file_checkout, tokens, checkout_idx, full_command=_ctx_command, cwd=_ctx_payload_cwd):
            return "allow", ""
        return "ask", "checkout -- (작업 변경 폐기)"
    return "allow", ""


def _classify_git_add(tokens: list[str], add_idx: int) -> tuple[str, str]:
    """`git add -f/--force` = ask — ignored 파일(로그·비밀·산출물)을 추적에 넣는 유일한 경로.

    2026-09-09 감사 MOVE-TO-CODE 2순위: 텍스트 규칙으로는 막지 못한 산출물 커밋 혼입.

    파라미터:
        tokens: 따옴표 제거된 argv 토큰.
        add_idx: 'add' 토큰의 인덱스.
    반환: (decision, label).
    """
    for tok in tokens[add_idx + 1:]:
        stripped = _strip_quotes(tok)
        if stripped == "--":
            break
        if stripped == "--force" or re.fullmatch(r"-[A-Za-z]*f[A-Za-z]*", stripped):
            return "ask", "git add 강제(ignored 파일 추적)"
    return "allow", ""


def _classify_git_worktree(tokens: list[str], idx: int) -> tuple[str, str]:
    """`git worktree add` 직접 호출은 막고 도구로 안내(설계서 2026-12-08 F4, 판정은 worktree_add_policy)."""
    harness_dir = os.path.dirname(os.path.abspath(__file__))
    if harness_dir not in sys.path:
        sys.path.insert(0, harness_dir)
    from worktree_add_policy import classify_worktree  # type: ignore[import-not-found]

    return classify_worktree(tokens, idx, repo_root=_push_scope_root(tokens))


def _classify_git(tokens: list[str]) -> tuple[str, str]:
    """git 명령 디스패처."""
    idx = _git_subcommand_index(tokens)
    if idx is None:
        return "allow", ""
    sub = _strip_quotes(tokens[idx]).lower()
    if sub == "add":
        return _classify_git_add(tokens, idx)
    if sub == "push":
        return _classify_git_push(
            tokens,
            idx,
            project_root=_push_scope_root(tokens),
            session_id=_ctx_session_id,
        )
    if sub == "reset":
        return _classify_git_reset(tokens, idx)
    if sub == "clean":
        return _classify_git_clean(tokens, idx)
    if sub == "checkout":
        return _classify_git_checkout(tokens, idx)
    if sub == "worktree":
        return _classify_git_worktree(tokens, idx)
    return "allow", ""


# ---------------------------------------------------------------------------
# 비-git 명령 판정기
# ---------------------------------------------------------------------------

def _has_flag(tokens: list[str], *names: str) -> bool:
    """토큰에 지정 플래그(정확 일치)가 존재하는지."""
    lowered = {t.lower() for t in tokens}
    return any(n in lowered for n in names)


def _classify_rm(tokens: list[str]) -> tuple[str, str]:
    """`rm` 위험도 판정 (재귀+강제 + 루트/상위/드라이브 대상 = deny)."""
    recursive_force = False
    for tok in tokens[1:]:
        if tok.startswith("--"):
            continue
        if re.fullmatch(r"-[a-z]*", tok, re.IGNORECASE):
            has_r = bool(re.search(r"r", tok, re.IGNORECASE))
            has_f = "f" in tok
            if has_r and has_f:
                recursive_force = True
    if _has_flag(tokens, "--recursive") and _has_flag(tokens, "--force"):
        recursive_force = True
    if not recursive_force:
        return "allow", ""
    targets = [_strip_quotes(tok) for tok in tokens[1:] if not _strip_quotes(tok).startswith("-")]
    # 임시폴더(c:/tmp·%TEMP% — Git Bash /c/tmp 표기 포함) 하위만 지우면 allow(워크트리 청소).
    if targets and all(_is_temp_path(t) for t in targets):
        return "allow", ""
    for target in targets:
        low = target.lower()
        slashed = low.replace("\\", "/")
        if low in ("/", "\\", "*", "/*") or re.fullmatch(r"[a-z]:[\\/]?", low) or re.fullmatch(r"/[a-z]/?", slashed):
            return "deny", "rm 재귀 삭제(루트/드라이브)"
        if low in (".", "..") or slashed.startswith("../"):
            return "deny", "rm 재귀 삭제(상위/현재 경로)"
        if low == "~" or slashed.startswith("~/"):
            return "deny", "rm 재귀 삭제(홈 ~)"
        if slashed.startswith("/"):
            return "deny", "rm 재귀 삭제(절대 경로)"
    return "allow", ""


def _temp_roots() -> frozenset[str]:
    """임시폴더 루트 집합(소문자·슬래시 정규화) — `c:/tmp` + %TEMP%/%TMP%.

    반환: 정규화된 루트 경로 frozenset. 호출 시점 환경변수를 읽는다.
    """
    roots = {"c:/tmp"}
    for var in ("TEMP", "TMP"):
        val = os.environ.get(var, "")
        if val:
            roots.add(val.replace("\\", "/").rstrip("/").lower())
    return frozenset(roots)


def _is_temp_path(target: str) -> bool:
    """대상 경로가 임시폴더 루트의 '하위'인지 판정한다.

    파라미터:
        target: 삭제 대상 경로 토큰(따옴표 포함 가능).
    반환: 루트 하위면 True. 루트 자체·`..` 포함(상위 탈출)·미확정 경로는 False.
    """
    low = _strip_quotes(target).replace("\\", "/").rstrip("/").lower()
    drive = re.fullmatch(r"/([a-z])(/.*)?", low)  # Git Bash 표기 /c/tmp/x → c:/tmp/x
    if drive:
        low = f"{drive.group(1)}:{drive.group(2) or ''}"
    if ".." in low.split("/"):
        return False
    return any(low.startswith(root + "/") for root in _temp_roots())


def _classify_windows_delete(tokens: list[str]) -> tuple[str, str]:
    """`del /s /q <drive>` = deny (드라이브 통째 재귀 삭제)."""
    flags = {t.lower() for t in tokens[1:]}
    if "/s" in flags and "/q" in flags:
        for tok in tokens[1:]:
            if re.fullmatch(r"[a-z]:[\\/]?", _strip_quotes(tok).lower()):
                return "deny", "재귀 강제 삭제(del /s /q)"
    return "allow", ""


#: 조건 있는 DB 쓰기 SQL — 사용자가 지시한 것만 하도록 확인(SEC-13, 2026-10-20).
_SQL_WRITE_RE = re.compile(
    r"\b(update\s+[\w.\"]+\s+set|insert\s+into|delete\s+from|alter\s+table"
    r"|create\s+(?:unique\s+)?(?:table|index|database)|grant|revoke)\b"
)

#: 배포·환경변수를 바꾸거나 운영 안으로 들어가는 Railway 하위 명령(SEC-13).
_RAILWAY_MUTATING: frozenset[str] = frozenset({
    "up", "deploy", "redeploy", "restart", "down", "delete", "remove", "ssh", "run",
    "shell", "connect", "add", "scale", "volume", "domain",
})
_RAILWAY_VALUE_FLAGS: frozenset[str] = frozenset({
    "-s", "--service", "-e", "--environment", "-p", "--project",
})
#: 하위 명령 뒤에 오면 변경이 되는 동사(``railway variables --set`` 등).
_RAILWAY_SUB_MUTATING: dict[str, frozenset[str]] = {
    "variables": frozenset({"--set", "set", "delete", "--delete"}),
    "variable": frozenset({"--set", "set", "delete", "--delete"}),
    "environment": frozenset({"new", "delete"}),
}


#: Railway 공개 GraphQL — 이 주소로 가는 mutation 은 운영 설정을 바꾼다
#: (2026-10-22 SPEC docs/specs/2026-10-22-railway-api-mutation-guard_SPEC.md).
_RAILWAY_API_HOSTS: tuple[str, ...] = ("backboard.railway.com", "backboard.railway.app")
#: GraphQL 연산 모양의 mutation 만 — 설명문 "mutation 은 …"·정규식 리터럴은 걸리지 않는다.
_GRAPHQL_MUTATION_RE = re.compile(r"\bmutation\s*(?:[A-Za-z_]\w*\s*)?[({]", re.IGNORECASE)
_RAILWAY_API_LABEL = "Railway API 변경 요청(mutation)"
#: 받는 글자를 네트워크로 보내거나 실행하는 명령 — 이들의 인자·heredoc 본문만 검사한다(R1).
_RAILWAY_API_SENDERS: frozenset[str] = frozenset({
    "curl", "wget", "python", "python3", "py", "node", "powershell", "pwsh",
    "irm", "iwr", "invoke-restmethod", "invoke-webrequest",
})
#: 스크립트 파일을 읽어 볼 실행기(R2)와 그 옵션.
_SCRIPT_RUNNERS: frozenset[str] = frozenset({"python", "python3", "py", "node"})
_SCRIPT_VALUE_OPTS: frozenset[str] = frozenset({
    "-X", "-W", "--check-hash-based-pycs", "-r", "--require", "--import", "--loader",
})
_SCRIPT_INLINE_OPTS: frozenset[str] = frozenset({"-c", "-e", "--eval", "-p", "--print", "-"})
_SCRIPT_SCAN_MAX_BYTES = 256 * 1024


def _has_railway_mutation(text: str) -> bool:
    """글자 안에 Railway API 주소와 GraphQL mutation 연산이 함께 있는지."""
    lower = text.lower()
    return any(h in lower for h in _RAILWAY_API_HOSTS) and bool(_GRAPHQL_MUTATION_RE.search(text))


def _heredoc_railway_mutation(command: str) -> bool:
    """실행기(python·node 등)에 먹이는 heredoc 본문에 Railway API mutation 이 있는지(R1).

    `_strip_heredoc_bodies` 가 본문을 데이터로 지우기 전에 본다. 소비자는 `<<` 앞 명령
    (`python - <<'PY'`, `python <<PY`)과 같은 줄 태그 뒤 파이프 다음 명령(`cat <<'EOF' | python -`) 둘 다다.
    """
    lines = command.split("\n")
    i = 0
    while i < len(lines):
        match = _HEREDOC_RE.search(lines[i])
        if not match:
            i += 1
            continue
        line, tag = lines[i], match.group(2)
        consumers = {_heredoc_consumer(line[: match.start()])}
        tail = line[match.end():]
        if "|" in tail:
            after = tail.split("|", 1)[1].strip()
            if after:
                consumers.add(_command_name(_tokenize(after)))
        body: list[str] = []
        i += 1
        while i < len(lines) and lines[i].strip() != tag:
            body.append(lines[i])
            i += 1
        i += 1
        if consumers & _RAILWAY_API_SENDERS and _has_railway_mutation("\n".join(body)):
            return True
    return False


def _script_target(tokens: list[str]) -> str | None:
    """`python [옵션] x.py` · `py -3 x.py` · `python -m a.b` · `node x.js` 의 실행 파일 경로(없으면 None)."""
    i = 1
    while i < len(tokens):
        tok = tokens[i]
        if tok == "-m":
            if i + 1 >= len(tokens):
                return None
            return tokens[i + 1].replace(".", "/") + ".py"
        if tok in _SCRIPT_INLINE_OPTS:
            return None
        if tok in _SCRIPT_VALUE_OPTS:
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        return tok
    return None


def _resolve_script_path(target: str) -> str | None:
    """상대 경로를 같은 명령의 `cd`·저장소 루트·현재 폴더 순으로 풀어 실제 파일을 찾는다."""
    msys = re.match(r"^/([a-zA-Z])/(.*)$", target)
    if msys:
        target = f"{msys.group(1)}:/{msys.group(2)}"
    if os.path.isabs(target):
        return target if os.path.isfile(target) else None
    for base in (_ctx_cwd_hint, _ctx_project_root, os.getcwd()):
        if base:
            candidate = os.path.join(base, target)
            if os.path.isfile(candidate):
                return candidate
    return None


def _script_has_railway_mutation(tokens: list[str]) -> bool:
    """실행하는 스크립트 파일 안에 Railway API mutation 이 있는지(R2). 못 읽으면 False."""
    target = _script_target(tokens)
    path = _resolve_script_path(target) if target else None
    if not path:
        return False
    try:
        if os.path.getsize(path) > _SCRIPT_SCAN_MAX_BYTES:
            return False
        with open(path, encoding="utf-8", errors="replace") as fh:
            return _has_railway_mutation(fh.read())
    except OSError:
        return False


#: 읽기 전용 확인 도구 호출 — 운영 서버에서 이 스크립트 한 가지만 묻지 않고 통과시킨다.
#: 확인 도구 뒤에 붙어도 되는 넘겨쓰기(표준 오류 합치기 · 버리기) — 그 밖은 파일에 쓰는 일이라 묻는다.
_PROBE_SAFE_REDIRECTS: frozenset[str] = frozenset({"2>&1", ">&2", "2>/dev/null"})
_PROBE_PYTHONS: frozenset[str] = frozenset({"python", "python3"})
_PROBE_SCRIPT = "scripts/maintenance/readonly_probe.py"
_PROBE_OPTION_VALUE_RE = re.compile(r"[\w.\-]+")
_PROBE_BARE_SQL_RE = re.compile(r"[\w.,\-]+")
#: `--sql-b64` 값 — base64 글자만(원격 셸이 그대로 넘긴다). 글자 값이 든 물음은 이 길로 보낸다.
_PROBE_B64_RE = re.compile(r"[A-Za-z0-9+/]+={0,2}")
#: 물음 글자 안에 있으면 원격 셸이 명령으로 읽을 수 있는 것들(줄바꿈 포함).
_PROBE_SQL_FORBIDDEN = frozenset("$`\\;\r\n|><&")


def _probe_sql_token_ok(token: str) -> bool:
    """`--sql` 뒤 토큰 하나가 따옴표 한 겹(또는 안전한 맨 글자)이고 셸 특수 글자가 없는지."""
    if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
        body = token[1:-1]
        return bool(body) and token[0] not in body and not (_PROBE_SQL_FORBIDDEN & set(body))
    return bool(_PROBE_BARE_SQL_RE.fullmatch(token))


def _is_readonly_probe(tokens: list[str]) -> bool:
    """`railway ssh [-s|-e|-p 값] -- python scripts/maintenance/readonly_probe.py --sql <한 토큰>` 과 정확히 맞는지.

    따옴표를 벗기지 않은 낱말 목록을 받는다. 옵션은 `ssh` 앞뒤 어디든 올 수 있고,
    `--` 뒤는 `python`(`python3`) · 스크립트 · `--sql` · 물음 한 토큰으로 딱 끝나야 한다.
    """
    if not tokens or _command_name(tokens) != "railway":
        return False
    seen_ssh, i, n = False, 1, len(tokens)
    while i < n:
        tok = tokens[i]
        if tok in _RAILWAY_VALUE_FLAGS:
            if i + 1 >= n or not _PROBE_OPTION_VALUE_RE.fullmatch(tokens[i + 1]):
                return False
            i += 2
        elif tok == "ssh" and not seen_ssh:
            seen_ssh, i = True, i + 1
        elif tok == "--" and seen_ssh:
            i += 1
            break
        else:
            return False
    else:
        return False
    rest = tokens[i:]
    return (
        len(rest) == 4
        and rest[0] in _PROBE_PYTHONS
        and rest[1] == _PROBE_SCRIPT
        and (
            (rest[2] == "--sql" and _probe_sql_token_ok(rest[3]))
            or (rest[2] == "--sql-b64" and bool(_PROBE_B64_RE.fullmatch(rest[3])))
        )
    )


def _classify_railway(tokens: list[str], raw_tokens: list[str] | None = None) -> tuple[str, str]:
    """Railway CLI — 조회(status·logs·link·variables 조회)는 통과, 변경·운영 접속은 ask.

    단 읽기 전용 확인 도구 호출 한 모양(`_is_readonly_probe`)만 `ssh` 여도 통과
    (설계서 docs/specs/2026-12-09-prod-readonly-probe_SPEC.md).
    `raw_tokens` 는 따옴표를 벗기지 않은 낱말 목록이다(없으면 tokens 를 그대로 쓴다).
    """
    if _is_readonly_probe(raw_tokens if raw_tokens is not None else tokens):
        return "allow", ""
    args = [t.lower() for t in tokens[1:]]
    sub, skip = "", False
    for t in args:  # 값을 받는 전역 옵션(`railway -s web redeploy`)의 값은 하위 명령이 아니다.
        if skip:
            skip = False
        elif t in _RAILWAY_VALUE_FLAGS:
            skip = True
        elif not t.startswith("-"):
            sub = t
            break
    if sub in _RAILWAY_MUTATING:
        return "ask", f"Railway 배포·설정·운영 접속(railway {sub})"
    risky = _RAILWAY_SUB_MUTATING.get(sub)
    if risky and any(t in risky or t.startswith("--set=") for t in args):
        return "ask", f"Railway 설정 변경(railway {sub})"
    return "allow", ""


def _classify_db_sql(segment_lower: str) -> tuple[str, str]:
    """SQL 파괴 구문(drop database/table, truncate table, 무조건 DELETE)은 deny, 그 밖 쓰기는 ask."""
    if re.search(r"\bdrop\s+(database|table)\b", segment_lower):
        return "deny", "DB 파괴 명령(drop)"
    if re.search(r"\btruncate\s+table\b", segment_lower):
        return "deny", "DB 파괴 명령(truncate)"
    if re.search(r"\bdelete\s+from\s+\w+\s*;?\s*$", segment_lower):
        return "deny", "무조건 DELETE"
    if _SQL_WRITE_RE.search(segment_lower):
        return "ask", "DB 쓰기 SQL"
    return "allow", ""


# ---------------------------------------------------------------------------
# 세그먼트 · 최상위 판정
# ---------------------------------------------------------------------------

def _unwrapped_text(segment: str, tokens: list[str]) -> str | None:
    """서브셸/명령치환/실행 래퍼/`shell -c` 를 벗긴 안쪽 명령 글. 벗길 겉옷이 없으면 None.

    `segment` 는 그룹 문자 벗기기에, `tokens` 는 래퍼 · `shell -c` 벗기기에 쓴다.
    """
    grouped = _strip_shell_grouping(segment)
    if grouped is not None:
        return grouped
    if not tokens:
        return None
    reduced = _reduce_wrappers(tokens)
    if reduced is not None:
        return " ".join(reduced)
    return _shell_c_payload(split_pwsh_folder(tokens)[0])  # `-wd <폴더>` 가 끼면 안쪽 글을 못 찾는다


def _classify_segment(segment: str, depth: int = 0) -> tuple[str, str]:
    """단일 명령 세그먼트의 위험도를 판정한다(래퍼/서브셸/`shell -c` 언랩 포함)."""
    tokens_raw = _tokenize(segment)
    inner = _unwrapped_text(segment, tokens_raw)
    if inner is not None:
        return _classify_command(inner, depth + 1)
    if not tokens_raw:
        return "allow", ""
    tokens = [_strip_quotes(t) for t in tokens_raw]
    name = _command_name(tokens_raw)
    segment_lower = segment.lower()

    # 내용-안전 명령(echo/grep 등)은 인자를 데이터로만 취급 → 즉시 allow.
    if name in CONTENT_SAFE_COMMANDS:
        return "allow", ""

    if name == "git":
        kept = [_strip_quotes(t) for t in _drop_redirects(tokens_raw)]
        verdict = _classify_git(kept)
        idx = _git_subcommand_index(kept)
        if kept == tokens or (idx is not None and kept[idx].lower() == "push"):
            return verdict
        # 푸시가 아닌 명령(checkout · reset …)은 빼기 전과 견줘 더 센 판정을 쓴다 — 묻던 것이 풀리지 않게.
        return max(verdict, _classify_git(tokens), key=lambda v: ("allow", "ask", "deny").index(v[0]))

    if name == "rm":
        return _classify_rm(tokens)

    if name in ("del", "erase"):
        return _classify_windows_delete(tokens)

    if name == "railway":
        return _classify_railway(tokens, tokens_raw)

    # Railway 공개 GraphQL 로 보내는 변경 요청 — 명령 글자(R1)와 실행 스크립트 파일(R2).
    if name in _RAILWAY_API_SENDERS and _has_railway_mutation(segment):
        return "ask", _RAILWAY_API_LABEL
    if name in _SCRIPT_RUNNERS and _script_has_railway_mutation(tokens):
        return "ask", _RAILWAY_API_LABEL

    # Railway 공개 DB/Redis 프록시로 직접 붙는 명령은 무엇이든 확인(SEC-13).
    if ".proxy.rlwy.net" in segment_lower:
        return "ask", "Railway 공개 DB 주소 직접 접속"

    if name == "format":
        for tok in tokens[1:]:
            if re.fullmatch(r"[a-z]:", _strip_quotes(tok).lower()):
                return "deny", "드라이브 포맷"
        return "allow", ""

    # 원시 SQL(첫 토큰이 SQL 동사) 또는 DB 클라이언트 컨텍스트.
    if name in ("drop", "truncate", "delete") or name in DB_CLIENTS:
        decision, label = _classify_db_sql(segment_lower)
        if decision == "ask" and name == "psql" and _surely(is_local_test_db_create, tokens_raw, _ctx_command):
            return "allow", ""  # 내 PC 시험용 DB 만들기
        if decision != "allow":
            return decision, label

    # python -c "...UPDATE ... SET..." 처럼 한 줄 스크립트로 DB 를 쓰는 경로.
    if name in ("python", "python3", "py") and "-c" in tokens and _SQL_WRITE_RE.search(segment_lower):
        return "ask", "DB 쓰기 SQL(python -c)"

    return _net_hidden_git(tokens_raw)


def _net_hidden_git(tokens_raw: list[str]) -> tuple[str, str]:
    """읽어 내지 못한 앞말(`sudo` 등) 뒤에 따옴표 없이 선 `git push` · `git worktree add` 를 건져 판정한다.

    첫 낱말이 모르는 명령이면 지금까지는 통째로 통과였다. 앞말 뒤 `git` 낱말부터를 git 명령으로 다시 읽는다.
    push 는 판정이 통과여도 한 번 묻는다(`--dry-run` 만 통과) — 사장님 결정(2026-12-09).
    """
    for i in range(1, len(tokens_raw)):
        if _command_name([tokens_raw[i]]) != "git":
            continue
        sub_tokens = [_strip_quotes(t) for t in _drop_redirects(tokens_raw[i:])]
        idx = _git_subcommand_index(sub_tokens)
        sub = sub_tokens[idx].lower() if idx is not None else ""
        if sub not in ("push", "worktree"):
            continue
        decision, label = _classify_git(sub_tokens)
        if sub == "push" and decision == "allow" and not _git_push_info(sub_tokens, idx)["dry_run"]:
            return "ask", "읽지 못한 앞말 뒤의 git push"
        return decision, label
    return "allow", ""


def _classify_command(command: str, depth: int) -> tuple[str, str]:
    """`classify_command` 의 재귀 본체(래퍼 언랩 깊이 추적).

    개행/연산자로 세그먼트를 분해해 각각 판정하고 최고 위험도를 채택한다.

    파라미터:
        command: 판정할 명령 문자열(래퍼 언랩 시 하위 명령).
        depth: 재귀 언랩 깊이(_MAX_UNWRAP_DEPTH 초과 시 보수적으로 ask).
    반환: (decision, label).
    """
    if not command or not isinstance(command, str):
        return "allow", ""
    if depth > _MAX_UNWRAP_DEPTH:
        return "ask", "언랩 깊이 상한 초과(의심 명령)"

    global _ctx_cwd_hint
    normalized = command.replace("\r\n", "\n").replace("\r", "\n")
    unified = _strip_heredoc_bodies(normalized)
    best_decision, best_label = "allow", ""
    if _heredoc_railway_mutation(normalized):  # 본문은 지우기 전에 본다(R1)
        best_decision, best_label = "ask", _RAILWAY_API_LABEL
    # 언랩한 하위 명령(서브셸·`bash -c`)의 cd 는 바깥 셸 위치를 바꾸지 않는다 — 끝나면 되돌린다.
    outer_hint = _ctx_cwd_hint
    probe_seen = probe_dirty = False
    try:
        segments = _split_segments(unified)
        for raw_segment in segments:
            outer, inners = _extract_substitutions(raw_segment)  # `$( )` · 백틱 안은 따로 판정
            segment = re.sub(r"\s+", " ", outer).strip()
            tokens = _tokenize(segment)
            shaped = _shape_tokens(tokens)  # 맨 앞 `if`·`then`·`do`·`!` 와 `2>&1` 을 벗긴다
            if shaped is not tokens:
                # 벗겨진 넘겨쓰기(`>out`)가 확인 도구에 붙었으면 한 덩어리 전체가 그 모양이 아니다.
                if any(_REDIRECT_RE.match(t) and t not in _PROBE_SAFE_REDIRECTS for t in tokens):
                    probe_dirty = probe_dirty or _is_readonly_probe(shaped)
                tokens, segment = shaped, " ".join(shaped)
            if tokens and _command_name(tokens) in ("cd", "pushd", "popd"):
                _ctx_cwd_hint = _cd_hint(tokens)
            probe_seen = probe_seen or _is_readonly_probe(tokens)
            results = [_classify_segment(s, depth) for s in dict.fromkeys((segment, _drop_group_tail(segment))) if s]
            results += [_classify_command(inner, depth + 1) for inner in inners]
            for decision, label in results:
                if _RISK_ORDER[decision] > _RISK_ORDER[best_decision]:
                    best_decision, best_label = decision, label
            if best_decision == "deny":
                break
        # 읽기 전용 확인 도구는 명령 한 덩어리 전체가 그 모양일 때만 통과다 — 앞뒤에 다른 명령이나
        # 줄바꿈이 붙으면 묻는다(다른 덩어리가 더 높은 판정이면 그 판정이 이긴다).
        if best_decision == "allow" and (probe_dirty or (
                probe_seen and (len(segments) > 1 or "\n" in normalized.strip()))):
            best_decision, best_label = "ask", "읽기 전용 확인 명령에 다른 명령이 붙음"
    finally:
        if depth > 0:
            _ctx_cwd_hint = outer_hint
    return best_decision, best_label


def classify_command(
    command: str,
    *,
    project_root: str | None = None,
    session_id: str | None = None,
    cwd: str | None = None,
) -> tuple[str, str]:
    """셸 명령 전체의 위험도를 판정한다(공개 API).

    복합 명령은 세그먼트(연산자·개행 경계)로 분해해 각각 판정하고 최고 위험도를
    채택한다. 선행 환경변수 할당(`KEY=VAL`)·실행 래퍼(`env`/`nohup`/`timeout`/
    `xargs`)·`shell -c "<문자열>"`·서브셸/명령치환(`(...)`,`$(...)`)은 벗겨 내부
    명령을 재귀 판정하므로 첫 토큰 디스패치 우회를 차단한다.

    파라미터:
        command: 판정할 원본 명령 문자열.
        project_root: 저장소 루트(deploy 세션 범위 검사용, 선택).
        session_id: 현재 에이전트 세션 id(선택).
        cwd: 훅 입력의 작업 폴더(선택). 명령에 cd·-C 가 없을 때 push 실효 저장소 기준.
    반환:
        (decision, label) 튜플. decision ∈ {"deny","ask","allow"}.
        label 은 로그/사유용 한글 요약(allow 시 빈 문자열).
    """
    global _ctx_project_root, _ctx_session_id, _ctx_cwd_hint, _ctx_payload_cwd, _ctx_command
    prev = (_ctx_project_root, _ctx_session_id, _ctx_cwd_hint, _ctx_payload_cwd, _ctx_command)
    text = command.replace("\r\n", "\n").replace("\r", "\n") if isinstance(command, str) else ""
    _ctx_project_root, _ctx_session_id, _ctx_cwd_hint, _ctx_payload_cwd = project_root, session_id, None, cwd
    _ctx_command = text
    try:
        verdict = _classify_command(command, 0)
    finally:
        _ctx_project_root, _ctx_session_id, _ctx_cwd_hint, _ctx_payload_cwd, _ctx_command = prev
    try:  # 말씀 장부는 셸로 고치지 못하게 막는다. 이 규칙이 없거나 깨져도 다른 판정은 그대로 간다.
        from order_ledger_policy import classify_order_ledger

        ledger = classify_order_ledger(text, cwd)
        if ledger[0] == "deny":
            return ledger
    except Exception:  # noqa: BLE001 - 이 규칙만 건너뛴다
        pass
    if verdict[0] != "allow":
        return verdict
    # 통과한 명령만 한 번 더 본다 — 여러 창이 함께 쓰는 메인 폴더에서 남의 작업을 지우는 꼴이면 묻는다.
    try:
        return classify_shared_checkout(
            _strip_heredoc_bodies(text), project_root=project_root, cwd=cwd, text_commands=CONTENT_SAFE_COMMANDS)
    except Exception as exc:  # noqa: BLE001 - 판정하지 못하면 통과시키지 않고 묻는다
        return "ask", f"함께 쓰는 폴더에서 남의 작업을 지우는 명령인지 판정하지 못했습니다({type(exc).__name__})"


# ---------------------------------------------------------------------------
# push 세그먼트 식별 (post_push_watch 등 하네스 도구가 재사용)
# ---------------------------------------------------------------------------

def _git_push_info(tokens_raw: list[str], push_idx: int) -> dict:
    """`git push` 세그먼트의 대상 브랜치와 dry-run 여부를 추출한다.

    파라미터:
        tokens_raw: argv 토큰(따옴표 포함).
        push_idx: 'push' 서브커맨드 토큰 인덱스.
    반환: {"kind":"git_push","targets":[브랜치...],"dry_run":bool}.
    """
    rest = [_strip_quotes(t) for t in tokens_raw[push_idx + 1:]]
    dry_run = any(t in ("--dry-run", "-n") for t in rest)
    positionals = [t for t in rest if not t.startswith("-")]
    refspecs = positionals[1:] if len(positionals) >= 2 else []
    return {
        "kind": "git_push",
        "targets": [_refspec_dest(r) for r in refspecs],
        "dry_run": dry_run,
    }


def _gh_merge_info(tokens_raw: list[str]) -> dict | None:
    """`gh pr merge ...` 세그먼트면 병합 정보를, 아니면 None 을 반환한다."""
    subs = [_strip_quotes(t).lower() for t in tokens_raw[1:]]
    if len(subs) >= 2 and subs[0] == "pr" and subs[1] == "merge":
        return {"kind": "gh_merge", "targets": [], "dry_run": False}
    return None


def _segment_push_info(tokens_raw: list[str]) -> dict | None:
    """세그먼트 토큰이 실제 push 명령(git push / gh pr merge)이면 정보를, 아니면 None."""
    if not tokens_raw:
        return None
    name = _command_name(tokens_raw)
    if name == "git":
        tokens_raw = _drop_redirects(tokens_raw)
        idx = _git_subcommand_index(tokens_raw)
        if idx is not None and _strip_quotes(tokens_raw[idx]).lower() == "push":
            return _git_push_info(tokens_raw, idx)
        return None
    if name == "gh":
        return _gh_merge_info(tokens_raw)
    return None


def find_push_segments(command: str) -> list[dict]:
    """명령의 '실제 실행 세그먼트' 중 push 성격(git push / gh pr merge)만 찾아 반환한다(공개 API).

    부분문자열 매칭 대신 argv 토큰 위치 기반이라 `echo '...git push...'` 같은
    인용 페이로드나 `python -c "..."` 를 push 로 오탐하지 않는다.

    파라미터:
        command: 원본 명령 문자열.
    반환:
        각 push 세그먼트별 {"kind","targets","dry_run"} 딕셔너리 리스트.
        push 세그먼트가 없으면 빈 리스트.
    """
    results: list[dict] = []
    if command and isinstance(command, str):
        _collect_push_infos(command.replace("\r\n", "\n").replace("\r", "\n"), 0, results)
    return results


def _collect_push_infos(command: str, depth: int, results: list[dict]) -> None:
    """`classify_command` 와 같은 모양 읽기로 push 세그먼트를 모은다 — 앞말·제어 낱말·`$( )`·`bash -c` 안까지."""
    if depth > _MAX_UNWRAP_DEPTH:
        return
    for raw_segment in _split_segments(command):
        outer, inners = _extract_substitutions(raw_segment)
        for inner in inners:
            _collect_push_infos(inner, depth + 1, results)
        segment = _drop_group_tail(re.sub(r"\s+", " ", outer).strip())
        tokens = _shape_tokens(_tokenize(segment))
        info = _segment_push_info(tokens)
        if info is not None:
            results.append(info)
            continue
        inner_text = _unwrapped_text(" ".join(tokens), tokens)
        if inner_text:
            _collect_push_infos(inner_text, depth + 1, results)
