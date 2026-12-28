"""묻지 않아도 되는 두 꼴만 좁게 골라 낸다(설계서 2026-12-22 push-ledger-guard-fixes 2.5절).

(가) `is_local_test_db_create` — 내 PC 에 시험용 DB 를 만드는 `psql` 한 토막.
(나) `is_named_file_checkout` — 세션 폴더에서 파일 이름을 적은 `git checkout -- <파일>`.

둘 다 "다음을 모두 만족할 때만 참"이다. 조금이라도 다르거나 헷갈리면 거짓이고, 그러면 guard_policy 가 예전처럼 묻는다.
글자만 보고 판단하므로 다른 토막은 여기서 풀어 주지 않는다 — guard_policy 가 토막마다 따로 판정한다.
"""
from __future__ import annotations

import os
import re
import unicodedata

import git_dirs
from shell_payload import shell_c_payload
from shell_shape import (
    command_name, extract_substitutions, reduce_wrappers, shape_tokens, split_segments, strip_quotes, tokenize,
)

#: 세션 폴더 이름 앞머리(`session_worktree.py` 가 만든다).
SESSION_DIR_PREFIX = "foms-s-"

#: 뒤에 나오는 명령의 뜻을 바꿀 수 있어, 명령 어디에든 있으면 두 꼴 모두 묻는 것들.
_REWIRES_RE = re.compile(
    r"\beval\b|\balias\b|\bxargs\b|\bparallel\b|\bfunction\s|\bdotenv\b|\bdirenv\b|\bBASH_ENV\b|\bENV="
    r"|(?:^|[\s;&|({])(?:source|\.)\s+\S"  # 다른 파일의 설정을 읽어 온다
    r"|\bset\s+-\w*a|\ballexport\b|\bprintf\s+-v\b|\bhash\s+-p\b|\benable\s+-|\bshopt\b|\btrap\s"
    r"|(?:^|[\s;&|({])(?:PATH|HOME|XDG_CONFIG_HOME)\+?="  # 다른 실행 파일 · 다른 설정을 쓰게 한다
    r"|(?:^|[\s;&|])[^\s;&|()=]+\s*\(\s*\)\s*(?:[{(]|\[\[|(?:if|for|while|until|case|select)\b)",  # 함수로 바꿔치기
    re.IGNORECASE | re.MULTILINE,
)

#: 명령 이름 자리에 있으면 무엇을 돌리는지 읽을 수 없는 글자(`$X` · `` `…` `` · `{a,b}`).
_UNREADABLE = frozenset("$`{*?")
#: 뒤에 적은 이름의 변수를 바꾸는 명령. 이름을 읽을 수 없으면 접속 변수를 바꾸는지 알 수 없다.
_SETS_NAME = frozenset({"export", "declare", "typeset", "readonly", "local"})
_MAX_DEPTH = 6

#: 한 낱말로 붙지 않은 "출력 버리기".
_DROP_OUT = frozenset({">", ">>", "1>", "2>", "&>"})


def _flat(command: str) -> str:
    """줄 이음 · 따옴표 · 역슬래시를 뺀 글 — `P"GHOST"` 처럼 잘라 쓴 이름도 이어 붙여 본다."""
    return re.sub(r"\\\n|[\"'\\]", "", command)


def _has_odd_chars(command: str) -> bool:
    """보통 공백이 아닌 공백 · 보이지 않는 글자가 있는가."""
    return any(
        ch not in " \t\r\n" and (ch.isspace() or unicodedata.category(ch) in ("Cc", "Cf")) for ch in command
    )


def _hides_command(text: str, depth: int = 0) -> bool:
    """명령 이름이나 `export` 할 이름이 변수 · 치환이라 무엇을 하는지 읽을 수 없는 토막이 있는가.

    `"$PGB/initdb.exe"` 처럼 폴더만 변수이고 이름이 글자 그대로면 읽을 수 있다고 본다.
    """
    if depth > _MAX_DEPTH:
        return True
    for segment in split_segments(text):
        body, inners = extract_substitutions(segment)
        if any(_hides_command(inner, depth + 1) for inner in inners):
            return True
        words: list[str] | None = shape_tokens(tokenize(body.lstrip("( ")))
        if words[:1] == ["case"] and "in" in words:
            words = words[words.index("in") + 1:]
        while words and len(words) > 1 and re.fullmatch(r"[^()]*\)", words[0]):
            words = words[1:]  # `case` 의 `꼴)`
        while words:
            reduced = reduce_wrappers(words)
            if reduced is None:
                break
            words = reduced
        if not words:
            continue
        name = strip_quotes(words[0])
        if _UNREADABLE & set(name.rsplit("/", 1)[-1]) and not re.match(r"\w+\+?=", name):
            return True
        if name.lstrip("\\") in _SETS_NAME:
            targets = [strip_quotes(w).split("=", 1)[0] for w in words[1:]]
            if "-n" in targets or any(_UNREADABLE & set(target) for target in targets):
                return True
        payload = shell_c_payload(words)
        if payload is not None and _hides_command(payload, depth + 1):
            return True
    return False


def _rewired(command: str) -> bool:
    return (
        _has_odd_chars(command)
        or bool(_REWIRES_RE.search(command) or _REWIRES_RE.search(_flat(command)))
        or _hides_command(command)
    )


def _without_null_redirect(words: list[str]) -> list[str]:
    """띄어 쓴 `> /dev/null` 을 뺀 낱말들(붙여 쓴 것은 guard_policy 가 이미 뺐다)."""
    out: list[str] = []
    i = 0
    while i < len(words):
        if words[i] in _DROP_OUT and words[i + 1:i + 2] == ["/dev/null"]:
            i += 2
            continue
        out.append(words[i])
        i += 1
    return out


# ---------------------------------------------------------------------------
# (가) 내 PC 시험용 DB 만들기
# ---------------------------------------------------------------------------

#: 실행 파일. 앞 경로는 변수 하나(큰따옴표 안) · 드라이브 · 맨 위에서 시작하는 것만 받는다.
_PSQL_RE = re.compile(
    r"(?!.*\.\.)(?:(?:\$\w+|\$\{\w+\}|[A-Za-z]:)?(?:[\\/][\w .()+-]+)*[\\/])?psql(?:\.exe)?", re.IGNORECASE | re.ASCII
)
_CREATE_RE = re.compile(r" ?(?i:create) (?i:database) [a-z0-9_]+ ?;? ?", re.ASCII)
_DB_VALUES = {
    "-h": re.compile(r"127\.0\.0\.1"),
    "-p": re.compile(r"54[4-9][0-9]"),  # 5440~5499. 평소 개발 DB(5433)와 5432 는 뺀다
    "-U": re.compile(r"postgres"),
    "-d": re.compile(r"postgres"),
    "-c": _CREATE_RE,
}
#: 접속하는 곳을 말없이 바꾸는 것들 — 접속 변수 · 설정 파일 · 터널 · 운영 도구 · `psql` 바꿔치기.
_ELSEWHERE_RE = re.compile(
    r"PG(?:HOST|PORT|USER|DATABASE|PASS|SERVICE|SYSCONFDIR|OPTIONS|SSL|REQUIRE|TARGET|CONNECT|LOADBALANCE)"
    r"|\bPG[$`]|PSQLRC|pg_service|\bpsql\s*\(|railway|rlwy"
    r"|\b(?:ssh|autossh|plink|putty|socat|netsh|cloudflared|chisel|ngrok|kubectl|docker|wsl)\b"
    r"|\b(?:nc|ncat|netcat|gcloud|aws|az|heroku|flyctl|iptables|haproxy)\b|port-?forward|tunnel|proxy\b"
    r"|\b(?:coproc|tmux|setsid|start-process|start-job)\b|(?:^|[\n;&|(])\s*(?:start|screen)\s"
    r"|(?<![&<>])&(?![&>])",  # 뒤에서 돌리는 프로그램 — 5440 을 다른 서버로 이어 줄 수 있다
    re.IGNORECASE,
)
_DB_ENV = ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGSYSCONFDIR", "PGOPTIONS", "PSQLRC", "BASH_ENV")


def is_local_test_db_create(tokens_raw: list[str], full_command: str) -> bool:
    """`psql -h 127.0.0.1 -p 5440~5499 -U postgres -d postgres -c "CREATE DATABASE <이름>"` 과 꼭 맞는가.

    `tokens_raw` 는 따옴표를 벗기지 않은 `psql` 토막의 낱말, `full_command` 는 받은 명령 전체다.
    """
    words = _without_null_redirect(tokens_raw)
    if len(words) != 11:
        return False
    program = strip_quotes(words[0])
    if not _PSQL_RE.fullmatch(program) or "$SUBST" in program or ("$" in program and words[0][0] != '"'):
        return False
    seen: set[str] = set()
    for opt_raw, value in zip(words[1::2], words[2::2]):
        opt = strip_quotes(opt_raw)
        opt = "-c" if opt == "-qc" else opt
        rule = _DB_VALUES.get(opt)
        if rule is None or opt in seen or not rule.fullmatch(strip_quotes(value)):
            return False
        seen.add(opt)
    if any(os.environ.get(name) for name in _DB_ENV):
        return False
    return not (_rewired(full_command) or _ELSEWHERE_RE.search(full_command) or _ELSEWHERE_RE.search(_flat(full_command)))


# ---------------------------------------------------------------------------
# (나) 세션 폴더에서 파일 이름을 적은 checkout --
# ---------------------------------------------------------------------------

#: git 이 도는 폴더나 저장소를 바꾸는 것들. 폴더를 바꿔 주는 다른 프로그램(`pwsh -wd` · `sudo -D`)도 센다. 경로 속 `/cd/` 는 세지 않는다.
_MOVES_RE = re.compile(
    r"(?<![\w/.-])(?:cd|chdir|pushd|popd|set-location|sl|push-location|pop-location)(?![\w=-])"
    r"|--chdir|--git-dir|--work-tree|core\.worktree|\bgit\s*\("
    r"|(?:pwsh|powershell)(?:\.exe)?\b[^\n]*?\s[-/]+(?:wd|wo\w*)\b|working-?dir|\bautocd\b"
    r"|(?<![\w/.-])(?:sudo|doas|runuser|chroot|unshare|nsenter|systemd-run)(?![\w=-])|-execdir\b"
    r"|\bGIT_(?:DIR|WORK_TREE|COMMON_DIR|INDEX_FILE|OBJECT_DIRECTORY|CONFIG\w*|NAMESPACE|PREFIX|EXEC_PATH)\b",
    re.IGNORECASE,
)
_DASH_C_RE = re.compile(r"(?<!\S)-[A-Za-z]*C")  # 소문자 `-c` 와 달라 대소문자를 가린다
_CHECKOUT_OPTS = frozenset({"-q", "--quiet", "--ours", "--theirs", "--progress", "--no-progress"})
_REF_RE = re.compile(r"\w[\w./~^@-]*")
#: 이름이 이보다 많으면 하나하나 살피지 않고 묻는다(파일마다 디스크를 읽어 느려진다).
_MAX_NAMES = 50
_FILE_RE = re.compile(r"(?:[A-Za-z]:/)?[\w. @+,=/-]+")


#: `pwsh` 에서 이 뒤로는 돌릴 명령 글이 오는 옵션.
_PWSH_COMMAND_RE = re.compile(r"-+(?:c|com\w*|f|fi\w*|e|ec|en\w*)", re.IGNORECASE)
#: `pwsh -WorkingDirectory` 와 그 줄임말(`-wd` · `-wo…`). 값을 붙여 쓴 꼴도 잡는다.
_PWSH_FOLDER_RE = re.compile(r"[-/]+(?:wd|wo\w*)([:=].*)?", re.IGNORECASE | re.DOTALL)


def split_pwsh_folder(tokens: list[str]) -> tuple[list[str], str | None]:
    """`pwsh -WorkingDirectory <폴더>` 를 뺀 낱말들과 그 폴더(붙여 써서 읽지 않으면 `$`). 없으면 (그대로, None)."""
    if command_name(tokens) not in ("pwsh", "powershell"):
        return tokens, None
    for i, tok in enumerate(map(strip_quotes, tokens)):
        found = _PWSH_FOLDER_RE.fullmatch(tok)
        if found:
            after = i + 1 if found[1] else i + 2
            return tokens[:i] + tokens[after:], "$" if found[1] else strip_quotes("".join(tokens[i + 1:after]))
        if _PWSH_COMMAND_RE.fullmatch(tok):
            break
    return tokens, None


def path_key(path: str) -> str:
    """같은 폴더인지 견줄 때 쓰는 꼴."""
    return os.path.normcase(os.path.realpath(path))


def repo_top(path: str) -> str | None:
    """`path` 에서 위로 올라가며 처음 만나는 `.git` 이 있는 폴더."""
    cur = os.path.realpath(path)
    while not os.path.exists(os.path.join(cur, ".git")):
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent
    return cur


def _session_top(cwd: str) -> str | None:
    """`cwd` 가 든 세션 폴더(`foms-s-…` worktree)의 맨 위. 메인 · 승격 폴더 · 다른 저장소면 None."""
    top = repo_top(cwd)
    named = top is not None and os.path.basename(top).lower().startswith(SESSION_DIR_PREFIX)
    return top if named and os.path.isfile(os.path.join(top, ".git")) and git_dirs.git_dir(top) is not None else None


def _is_named_file(name: str, cwd: str, top: str) -> bool:
    """`name` 이 세션 폴더 안의 파일 하나를 가리키는가(지워져서 지금 없는 파일도 된다)."""
    if not _FILE_RE.fullmatch(name) or name.endswith("/") or name.startswith("//"):
        return False  # `//서버/…` 는 없는 서버면 몇 초씩 기다리므로 디스크를 읽기 전에 거른다
    parts = name.split("/")
    if any(p not in (".", "..") and p != p.rstrip(". ") for p in parts):
        return False  # 윈도는 이름 끝의 점과 공백을 버려 다른 폴더를 가리킬 수 있다
    target = os.path.realpath(os.path.join(cwd, name))
    inside = os.path.normcase(target).startswith(os.path.normcase(top).rstrip("\\/") + os.sep)
    return inside and not os.path.isdir(target)


def is_named_file_checkout(tokens: list[str], checkout_idx: int, *, full_command: str, cwd: str | None) -> bool:
    """세션 폴더에서 도는 `git checkout [가져올 판] -- <파일 이름>…` 인가.

    `tokens` 는 따옴표를 벗긴 git 토막의 낱말, `cwd` 는 훅이 준 현재 폴더다. 명령에 폴더를 옮기는 말이 있으면 거짓이다.
    """
    if not cwd or not os.path.isdir(cwd):
        return False
    if strip_quotes(tokens[0]).lower() not in ("git", "git.exe"):
        return False  # `./git` 처럼 다른 자리의 실행 파일
    if any(t not in ("--no-pager", "-P") for t in tokens[1:checkout_idx]):
        return False
    args = _without_null_redirect(tokens[checkout_idx + 1:])
    if "--" not in args:
        return False
    cut = args.index("--")
    before, names = [a for a in args[:cut] if a not in _CHECKOUT_OPTS], args[cut + 1:]
    if not 0 < len(names) <= _MAX_NAMES or len(before) > 1 or not all(_REF_RE.fullmatch(a) for a in before):
        return False
    flat = _flat(full_command)
    if _rewired(full_command) or any(_MOVES_RE.search(t) or _DASH_C_RE.search(t) for t in (full_command, flat)):
        return False
    top = _session_top(cwd)
    return top is not None and all(_is_named_file(name, cwd, top) for name in names)
