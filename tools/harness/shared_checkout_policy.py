"""메인 폴더에서 남의 작업을 지울 수 있는 git 명령을 찾아 묻는다(설계서 2026-12-22 push-ledger-guard-fixes 2.4절).

메인 폴더는 여러 창이 함께 쓴다. 거기서 `git stash drop` · 가지를 옮기는 `git reset` · 강제로 옮기는
`checkout` · `switch` · 폴더 전체 되돌리기를 하면 다른 창의 작업이 사라진다. 세션 폴더(worktree)에서는 모든 폴더가
함께 쓰는 stash 를 지울 때만 묻고, 임시 저장소는 묻지 않는다. 어느 폴더에서 도는지 읽을 수 없으면 묻는다.

- 부르는 쪽(guard_policy)은 이미 통과로 판정한 명령만 넘긴다. 여기서는 묻기로 올리기만 하고 낮추지 않는다.
- git 을 띄우지 않는다. 폴더는 명령 글의 `cd` · `-C` 를 앞에서부터 따라가며 정하고, `.git` 은 직접 읽는다.
- `cd` 가 돌았는지 알 수 없으면(`a && cd x; …` · `if` · 반복문 · 함수 · `|` · `&` · 없는 폴더) 옮긴 폴더와 옮기지 않은
  폴더를 모두 품고 간다. 그 가운데 하나라도 메인이면 묻는다.
- `git stash pop` 은 일부러 넣지 않았다(설계서 2.4절). `git reset --hard` 는 guard_policy 가 따로 판정한다.
"""
from __future__ import annotations

import os
import re
from typing import NamedTuple

import git_dirs
from narrow_allow_policy import path_key, repo_top, split_pwsh_folder
from shell_payload import shell_c_payload
from shell_shape import (
    ENV_ASSIGN_RE, command_name, extract_substitutions, join_line_continuations, reduce_wrappers, region_end,
    shape_tokens, split_segments, strip_quotes, tokenize,
)

_STASH = "stash 는 모든 작업 폴더가 함께 쓰므로 다른 창이 치워 둔 작업이 사라질 수 있습니다"
_COMMITS = "다른 창이 아직 올리지 않은 커밋이 사라질 수 있습니다"
_FORCED = "고치던 파일이나 아직 올리지 않은 커밋이 사라질 수 있습니다"
_WHOLE = "다른 창이 고치던 파일이 모두 처음 상태로 되돌아갈 수 있습니다"

_QUICK_RE = re.compile(r"\b(?:stash|reset|checkout|switch|restore)\b")
#: git 이 보는 저장소를 바꾸는 값 — 명령에 있으면 어느 폴더인지 알 수 없다고 본다.
_DIVERT_RE = re.compile(r"\bGIT_(?:DIR|WORK_TREE|COMMON_DIR)\s*=|\bcore\.worktree\b", re.IGNORECASE)
_GO = frozenset({"cd", "chdir", "pushd", "set-location", "sl", "push-location"})
_BACK = frozenset({"popd", "pop-location"})
_GIT_VALUE_OPTS = frozenset({"-c", "--namespace", "--exec-path", "--super-prefix", "--config-env"})
#: 새 폴더 · 지우는 폴더를 읽을 때 값을 하나 더 먹는 git 옵션.
_DIR_VALUE_OPTS = frozenset({"-b", "-B", "-o", "-c", "-m", "--depth", "--branch", "--reason", "--origin", "--initial-branch"})
#: 실패할 일이 없다고 보는 명령 — `echo 시작 && cd <폴더>; …` 의 `cd` 는 돌았다고 본다.
_NEVER_FAILS = frozenset({"echo", "printf", "export", "set", "true", ":", "pwd", "sleep"})
#: 뒤 명령을 지금 셸에서 돌리는 앞말. 다른 앞말(`env` · `timeout` 등) 뒤의 `cd` 는 지금 셸에 남지 않는다.
_SAME_SHELL = frozenset({"command", "builtin", "time"})
_PWSH_COMMAND_RE = re.compile(r"-+(?:c|com\w*|f|fi\w*|e|ec|en\w*)", re.IGNORECASE)

_SIGN_RE = re.compile(r";;&|;;|;&|&&|\|\||\|&|[;\n&|{}]")
_LEAD_RE = re.compile(r"\s*(\(|!(?=\s)|(?:if|then|elif|else|do|while|until|for|select|case|fi|done|esac)(?=[\s;()]|$))")
_FUNCTION_RE = re.compile(r"(?:^|\s)(?:function\s+[^\s()]+(?:\s*\(\s*\))?|[^\s()]+\s*\(\s*\)|coproc(?:\s+\w+)?)$")
#: 주석을 찾을 때 한 덩어리로 건너뛰는 것(`$'…'` · `${…}` · 역슬래시와 그 뒤 글자).
_CHUNK_RE = re.compile(r"\$'(?:[^'\\]|\\.)*'|\$\{[^{}]*\}|\\.", re.DOTALL)
#: 폴더를 바꿔 돌려 주는 앞말 — `env -C <폴더>` · `sudo -D <폴더>`.
_MOVED_BY_WRAPPER_RE = re.compile(r"\benv\b.*\s(?:-[A-Za-z]*C|--chdir)|\b(?:sudo|doas)\b.*\s(?:-D|--chdir)", re.DOTALL)
_MAX_DEPTH = 6
_MAX_SPOTS = 12


class _Where(NamedTuple):
    """셸이 서 있는 폴더(모르면 None)와 `cd -` · `popd` 로 돌아갈 곳."""

    cur: str | None
    prev: str | None = None
    stack: tuple[str | None, ...] = ()

    def move(self, name: str, args: list[str]) -> _Where:
        """`cd` · `pushd` · `popd` 가 성공했을 때 서 있을 자리."""
        stack = self.stack
        if name in _BACK:
            return _Where(stack[-1] if stack and not args else None, self.cur, stack[:-1])
        if name in ("pushd", "push-location"):
            if not args or re.match(r"[-+]", args[0]):
                return _Where(None, self.cur, stack)  # 쌓아 둔 폴더를 돌리는 꼴 — 따라가지 않는다
            stack = (*stack, self.cur)
        args = [a for a in args if a == "-" or not re.match(r"[-+]|/[dD]$", a) or len(args) == 1]  # `cd -P` · `cd /d`
        return _Where(self.prev if args[:1] == ["-"] else _join(self.cur, args[0] if args else "~"), self.cur, stack)


#: 셸이 서 있을 수 있는 자리들. 하나면 확실하고, 여럿이면 그 가운데 어디인지 모른다.
_Spots = frozenset[_Where]
_NOWHERE: _Spots = frozenset()


class _Ctx(NamedTuple):
    main: str | None  # 메인 폴더(못 찾으면 None)
    diverted: bool  # git 이 보는 저장소를 바꾸는 값이 있다
    text_commands: frozenset[str]
    folders: dict[str, str]  # 이 명령이 앞에서 만든("made") · 만들었을지 모르는("maybe") · 지운("gone") 폴더. 나중 것이 뒤에 온다
    sure: bool = True  # 지금 읽는 명령이 반드시 도는 자리인가


class _Line:
    """`&&` · `||` · `|` 로 이어진 명령 한 줄을 읽는 동안 셸이 서 있을 수 있는 자리.

    `ok` 는 앞 명령이 성공했을 때, `fail` 은 실패했을 때의 자리다. `&&` 뒤는 `ok`, `||` 뒤는 `fail` 에서 돌고 줄이
    끝나면 둘을 합친다. 묶음(`kind`)은 `(` 하위 셸 · `{` 중괄호 · `?` 돌지 않을 수도 있는 것(`if` · 반복문 · 함수) · `case`.
    """

    def __init__(self, start: _Spots, kind: str = "") -> None:
        self.kind, self.start, self.seen = kind, start, start  # `seen` 은 이 묶음에서 거쳐 온 자리 모두
        self.restart(start)

    def restart(self, spots: _Spots) -> None:
        spots = (spots if len(spots) <= _MAX_SPOTS else frozenset({_Where(None)})) or self.start
        self.ok = self.fail = self.run = self.base = spots
        self.seen |= spots
        self.piped, self.join, self.read = _NOWHERE, "", False

    def apply(self, ok: _Spots, fail: _Spots) -> None:
        """명령이나 묶음 하나가 끝났다."""
        self.ok = ok | self.piped | (self.ok if self.join == "||" else _NOWHERE)
        self.fail = fail | self.piped | (self.fail if self.join == "&&" else _NOWHERE)
        self.piped, self.read = _NOWHERE, True

    def sign(self, sign: str) -> None:
        """명령 사이의 기호 하나. 앞에 명령이 없으면 줄만 바뀐 것이다."""
        if not self.read:
            pass
        elif sign in ("|", "|&"):
            self.piped, self.read = self.run | self.ok | self.fail, False
        elif sign in ("&&", "||"):
            self.run = (self.ok if sign == "&&" else self.fail) or self.ok | self.fail or self.start
            self.join, self.read = sign, False
        else:
            self.restart(self.ok | self.fail | (self.base if sign == "&" else _NOWHERE))
        if self.kind == "case" and sign in (";;", ";&", ";;&"):
            self.restart(self.seen)


def classify_shared_checkout(
    command: str, *, project_root: str | None, cwd: str | None, text_commands: frozenset[str]
) -> tuple[str, str]:
    """메인 폴더에서 남의 작업을 지울 수 있는 git 명령이면 ("ask", 까닭), 아니면 ("allow", "").

    `command` 는 heredoc 본문을 뺀 명령 글, `text_commands` 는 인자를 글로만 쓰는 명령(echo · grep 등) 이름이다.
    """
    flat = re.sub(r"[\"'\\]", "", command).lower()
    if "git" not in flat or not _QUICK_RE.search(flat):
        return "allow", ""
    ctx = _Ctx(
        main=_main_dir(project_root),
        diverted=bool(_DIVERT_RE.search(flat)) or any(os.environ.get(name) for name in git_dirs.GIT_ENV),
        text_commands=text_commands, folders={},
    )
    label = _walk(command, frozenset({_Where(_join(None, cwd or project_root or ""))}), ctx, 0)[0]
    return ("ask", label) if label else ("allow", "")


# --- 폴더 ---

def _join(base: str | None, text: str) -> str | None:
    """`base` 에서 본 `text` 폴더의 절대 경로. 변수 · 별표 · 네트워크 주소이거나 기준을 모르면 None."""
    if not text or any(c in text for c in "$`*?") or re.match(r"[\\/]{2}", text):
        return None
    text = os.path.expanduser(text)
    if os.name == "nt" and text.startswith("/"):
        text = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:/", text)
        text = re.sub(r"^/tmp(?=/|$)", lambda found: os.environ.get("TEMP", found[0]), text)
    if text.startswith("~") or os.name == "nt" and text.startswith("/"):
        return None  # 모르는 사용자의 홈 · Git Bash 안쪽 경로(`/usr` 등)
    if not os.path.isabs(text):
        if base is None:
            return None
        text = os.path.join(base, text)
    return os.path.normpath(text)


def _main_dir(project_root: str | None) -> str | None:
    """이 프로젝트의 메인 폴더. 세션 폴더에서 연 창이면 그 worktree 가 딸린 원래 폴더를 돌려준다."""
    top = repo_top(project_root) if project_root else None
    common = git_dirs.common_dir(top) if top else None  # 세션 폴더면 `…/worktrees/<이름>/../..` 꼴이라 편 뒤에 이름을 본다
    return str(common.resolve().parent) if common is not None and common.resolve().name == ".git" else None


def _inside(path: str, folder: str) -> bool:
    """`path` 가 `folder` 이거나 그 아래인가."""
    return (path_key(path) + os.sep).startswith(path_key(folder).rstrip("\\/") + os.sep)


def _state(path: str, ctx: _Ctx) -> str:
    """이 명령이 앞에서 `path` 를 만들었거나 지웠는가(`ctx.folders` 의 값). 적힌 것이 없으면 빈 글."""
    low = os.path.normcase(path)
    for folder, state in reversed(ctx.folders.items()):
        if (low + os.sep).startswith(folder + os.sep) or state != "gone" and folder.startswith(low + os.sep):
            return state
    return ""


def _place(path: str | None, ctx: _Ctx, stash: bool) -> str:
    """git 이 도는 폴더가 메인이면(`stash` 는 메인에 딸린 세션 폴더도) "main", 아니면 "other", 모르면 "unknown"."""
    if path is None or ctx.diverted:
        return "unknown"
    if not os.path.isdir(path):  # 이 명령이 새로 만드는 폴더라면, 메인 밖일 때만 통과시킨다
        return "other" if _state(path, ctx) in ("made", "maybe") and ctx.main and not _inside(path, ctx.main) else "unknown"
    top = stash and _main_dir(path) or repo_top(path)
    if top is None or not os.path.isdir(os.path.join(top, ".git")):
        return "other"  # 저장소가 아니거나, `.git` 이 파일인 세션 폴더
    if ctx.main is None:
        return "unknown"
    return "main" if path_key(top) == path_key(ctx.main) else "other"


# --- 명령 따라가기 ---

def _peel_groups(text: str) -> tuple[str, int, int]:
    """따옴표 밖의 하위 셸 괄호를 뗀 글과 연 수 · 닫은 수. 낱말에 붙어 짝이 맞는 괄호는 그대로 둔다."""
    out = ""
    opened = closed = nested = 0
    for part in re.split(r"(\\.|'[^']*'|\"(?:[^\"\\]|\\.)*\"|[()])", text, flags=re.DOTALL):
        if part == "(" and (not out or out[-1].isspace()):
            opened, part = opened + 1, " "
        elif part == "(":
            nested += 1
        elif part == ")" and nested:
            nested -= 1
        elif part == ")":
            closed, part = closed + 1, " "
        out += part
    return out, opened, closed


def _drop_comments(text: str) -> str:
    """낱말 자리의 `#` 부터 줄 끝까지를 뺀다. 따옴표 · `$( )` · `${ }` 안의 `#` 과 `$#` · `a#b` 는 글자다."""
    out: list[str] = []
    i = kept = 0
    fresh = True  # 낱말이 시작되는 자리인가
    while text.find("#", i) >= 0:
        ch = text[i]
        if ch == "#" and fresh:
            out.append(text[kept:i])
            i = kept = text.find("\n", i) if "\n" in text[i:] else len(text)
            continue
        chunk = _CHUNK_RE.match(text, i)
        end = chunk.end() if chunk else region_end(text, i) if ch in "'\"`$<>" else None
        fresh = fresh and chunk[0] == "\\\n" if chunk else not end and ch in " \t\n;&|()"
        i = end or i + 1
    return "".join(out) + text[kept:]


def _walk(text: str, run: _Spots, ctx: _Ctx, depth: int, comments: bool = True) -> tuple[str | None, _Spots]:
    """명령 글을 앞에서부터 따라간다. (처음 만난 물을 까닭, 다 돈 뒤 셸이 서 있을 자리)를 돌려준다."""
    if depth > _MAX_DEPTH:
        return None, run  # 이만큼 겹치면 guard_policy 가 먼저 묻는다
    text = join_line_continuations(_drop_comments(text) if comments else text)
    lines = [_Line(run)]
    pos, before = 0, ""
    for raw in split_segments(text):
        at = text.index(raw, pos)  # 토막은 글을 그대로 자른 것이라, 토막 사이에 남은 글이 이어 주는 기호다
        for sign in _SIGN_RE.findall(text[pos:at]):
            if sign == "{":
                lines.append(_Line(lines[-1].run, "?" if _FUNCTION_RE.search(before) else "{"))
            elif sign == "}":
                _close(lines, "{", "?")
            else:
                lines[-1].sign(sign)
        pos, before = at + len(raw), raw
        body, inners = extract_substitutions(raw)
        body, opened, closed = _peel_groups(_read_lead(lines, body))
        lines += [_Line(lines[-1].run, "(") for _ in range(opened)]
        line = lines[-1]
        here = ctx._replace(sure=ctx.sure and not any(x.join or x.piped or x.kind in ("?", "case") for x in lines))
        words = tokenize(body)
        label, ok, fail = _read_words(words, line.run, here, depth)
        label = next(filter(None, [*(_walk(inner, line.run, here, depth + 1)[0] for inner in inners), label]), None)
        if label:
            return label, run
        if words and not line.read:  # 이미 받은 것이 있으면 `done < 파일` 처럼 묶음 뒤에 붙은 글이다
            line.apply(ok, fail)
        for _ in range(closed):
            _close(lines, "(")
    while len(lines) > 1:
        _close(lines, lines[-1].kind)
    return None, lines[0].ok | lines[0].fail


def _close(lines: list[_Line], *kinds: str) -> None:
    """맨 안쪽 묶음이 `kinds` 가운데 하나면 닫고, 바깥 셸이 서 있을 자리를 바깥 줄에 알린다."""
    if lines[-1].kind in kinds and len(lines) > 1:
        done = lines.pop()
        done.sign(";")
        spots = {"(": done.start, "{": done.run}.get(done.kind, done.seen)
        lines[-1].apply(spots, spots)


def _read_lead(lines: list[_Line], text: str) -> str:
    """토막 앞머리의 제어 낱말과 여는 괄호로 묶음을 열고 닫은 뒤, 남은 명령 글을 돌려준다."""
    while True:
        found = _LEAD_RE.match(text)
        if not found:
            arm = re.match(r"[^()]*\)", text) if lines[-1].kind == "case" else None
            if not arm:
                return text
            text = text[arm.end():]  # `case` 의 `꼴)`
            continue
        word, text = found[1], text[found.end():]
        if word in ("(", "if", "while", "until", "for", "select", "case"):
            lines.append(_Line(lines[-1].run, word if word in ("(", "case") else "?"))
        elif word in ("fi", "done", "esac"):
            _close(lines, "?", "case")
        elif word in ("elif", "else"):
            lines[-1].restart(lines[-1].seen)
        if word in ("for", "select"):
            return ""
        if word == "case":
            text = re.sub(r"^.*?\sin(?=\s|$)", "", text, count=1, flags=re.DOTALL)


def _read_words(tokens: list[str], run: _Spots, ctx: _Ctx, depth: int) -> tuple[str | None, _Spots, _Spots]:
    """낱말로 나눈 명령 하나를 읽는다. 앞말과 `bash -c` 는 벗겨 안쪽을 다시 읽는다. 돌려주는 값은 `_walk` 와 같다."""
    tokens = shape_tokens(tokens)
    if not tokens:
        return None, run, run
    name = command_name(tokens)
    if name in _GO or name in _BACK:
        return (None, *_go(name, _plain_args(tokens[1:]), run, ctx))
    if name == "exit":
        return None, _NOWHERE, _NOWHERE
    if name in _NEVER_FAILS or all(ENV_ASSIGN_RE.match(strip_quotes(t)) and "$SUBST" not in t for t in tokens):
        return None, run, _NOWHERE
    if name in ctx.text_commands:
        return None, run, run
    failed = _NOWHERE if name == "mkdir" else run
    if name in ("mkdir", "rm", "rmdir", "mv", "git"):
        _note_dirs(name, _plain_args(tokens[1:]), run, ctx)
    first_git = next((i for i, t in enumerate(tokens) if command_name([t]) == "git"), len(tokens))
    if _MOVED_BY_WRAPPER_RE.search(" ".join(map(strip_quotes, tokens[:first_git]))):
        run = frozenset({_Where(None)})
    reduced = reduce_wrappers(tokens)
    if reduced is not None:
        label, ok, fail = _read_words(reduced, run, ctx, depth)
        stays = name in _SAME_SHELL or bool(ENV_ASSIGN_RE.match(strip_quotes(tokens[0])))
        return (label, ok, fail) if stays else (label, ok | run, fail | run)
    tokens, folder = split_pwsh_folder(tokens)
    if folder is not None:
        run = frozenset(_Where(_join(w.cur, folder)) for w in run)
    payload = shell_c_payload(tokens)
    if payload is not None:
        label, after = _walk(payload, run, ctx, depth + 1, comments=name != "cmd")
        return label, after if name == "eval" else run, after if name == "eval" else run
    return (_read_git(tokens[first_git:], run, ctx) if first_git < len(tokens) else None), run, failed


def _go(name: str, args: list[str], run: _Spots, ctx: _Ctx) -> tuple[_Spots, _Spots]:
    """`cd` 뒤의 자리(성공 · 실패). 있는 폴더나 이 명령이 만든 폴더로만 반드시 옮겨 간다고 본다."""
    def there(path: str | None) -> bool:
        state = _state(path, ctx) if path else "gone"
        return state == "made" or state != "gone" and os.path.isdir(path)

    moved = {w: w.move(name, args) for w in run}
    return frozenset(moved.values()), frozenset(w for w, new in moved.items() if not there(new.cur))


def _note_dirs(name: str, args: list[str], run: _Spots, ctx: _Ctx) -> None:
    """폴더를 만들거나 지우는 명령이면 `ctx.folders` 에 적는다."""
    for where in run:
        here, sub, rest = where.cur, name, args
        if name == "git":
            here, _, sub, rest = _split_git(args, here)
        names = [a for i, a in enumerate(rest) if not a.startswith("-") and (i == 0 or rest[i - 1] not in _DIR_VALUE_OPTS)]
        if sub == "worktree" and names:
            sub, names = f"worktree {names[0]}", names[1:2]
        if sub == "clone":
            names = names[1:2] or [re.sub(r"\.git$", "", n.rstrip("/")).rsplit("/", 1)[-1] for n in names]
        made = sub in ("mkdir", "init", "clone", "worktree add")
        if made or sub in ("rm", "rmdir", "mv", "worktree remove", "worktree move"):
            for path in filter(None, (_join(here, n) for n in names)):
                ctx.folders.pop(os.path.normcase(path), None)
                ctx.folders[os.path.normcase(path)] = "gone" if not made else "made" if ctx.sure else "maybe"


def _plain_args(tokens: list[str]) -> list[str]:
    """따옴표 · 출력 돌리기를 뺀 인자들."""
    out: list[str] = []
    skip = False
    for tok in tokens:
        if skip:
            skip = False
        elif tok[0] in "'\"":
            out.append(strip_quotes(tok))
        elif "<" in tok or ">" in tok:
            head = re.split(r"[<>]", tok, maxsplit=1)[0]
            if head and head != "&" and not head.isdigit():
                out.append(head)
            skip = tok[-1] in "<>&"
        else:
            out.append(tok)
    return out


def _split_git(words: list[str], here: str | None) -> tuple[str | None, bool, str, list[str]]:
    """git 뒤 낱말을 (도는 폴더, 저장소를 바꾸는 옵션이 있나, 하위 명령, 그 인자)로 나눈다."""
    i, diverted = 0, False
    while i < len(words) and words[i].startswith("-"):
        if words[i] == "-C":
            here = _join(here, words[i + 1]) if i + 1 < len(words) else None
            i += 2
        elif re.match(r"--(?:git-dir|work-tree)\b", words[i]):
            here, diverted = None, True
            i += 1 if "=" in words[i] else 2
        else:
            i += 2 if words[i] in _GIT_VALUE_OPTS else 1
    return here, diverted, words[i].lower() if i < len(words) else "", words[i + 1:]


def _read_git(tokens: list[str], run: _Spots, ctx: _Ctx) -> str | None:
    """git 명령 하나. 사라질 것이 있고 메인 폴더에서 돌(지도 모르)면 까닭, 아니면 None."""
    words = _plain_args(tokens[1:])
    found: dict[str, str] = {}
    for where in run:
        here, diverted, sub, args = _split_git(words, where.cur)
        loss = _READERS[sub](args, here) if sub in _READERS else None
        place = _place(here, ctx._replace(diverted=ctx.diverted or diverted), loss == _STASH) if loss else "other"
        found[place] = loss or ""
    if set(found) == {"main"}:
        return f"{'' if found['main'] == _STASH else '함께 쓰는 폴더라서, '}{found['main']}"
    loss = found.get("main") or found.get("unknown")
    return f"어느 폴더에서 도는지 알 수 없습니다. 함께 쓰는 폴더라면, {loss}" if loss else None


# --- 무엇이 사라지나 — 인자와 폴더를 받아 까닭 글이나 None 을 돌려준다 ---

def _split_paths(args: list[str]) -> tuple[list[str], list[str]]:
    """`--` 앞과 뒤."""
    cut = args.index("--") if "--" in args else len(args)
    return args[:cut], args[cut + 1:]


def _stash(args: list[str], _here: str | None) -> str | None:
    return _STASH if args and (args[0] in ("drop", "clear") or "$" in args[0]) else None


def _reset(args: list[str], here: str | None) -> str | None:
    before, paths = _split_paths(args)
    if "--hard" in before or "-p" in before or "--patch" in before:
        return None  # `--hard` 는 guard_policy 몫, `-p` 는 고른 조각만 되돌린다
    if any(a.startswith("--mer") for a in before):
        return _FORCED  # 대상이 없어도 올리려고 담아 둔 내용이 사라진다
    names = [a for a in before if not a.startswith("-")]
    if not names or names[0] in ("HEAD", "@"):
        return None
    if any("$" not in p for p in [*names[1:], *paths]):
        return None  # 파일을 적었으면 가지는 그대로다
    if len(names) == 1 and not paths and "--" not in args and _is_path(names[0], here):
        return None
    return _COMMITS


def _is_path(name: str, here: str | None) -> bool:
    """`git reset` 뒤 이름 하나가 가지 이름이 아니라 있는 파일 · 폴더 · 별표 꼴인가."""
    if name.startswith(":") or "{" in name:
        return False
    target = _join(here, name)
    return bool(re.search(r"[*?]", name)) or (target is not None and os.path.exists(target))


def _is_whole(path: str, here: str | None) -> bool:
    """폴더 전체를 가리킬 수 있는 경로인가(`.` · 별표 꼴 · `:/` · `:(…)` · `:!빼기` · 지금 폴더나 그 위)."""
    if path in (".", "./", ":") or path.startswith((":/", ":(", ":!", ":^")) or re.search(r"[*?\[]", path):
        return True
    target = _join(here, path)
    return target is not None and here is not None and _inside(here, target)


def _checkout(args: list[str], here: str | None) -> str | None:
    before, paths = _split_paths(args)
    for arg in before:
        if len(arg) > 2 and "--force".startswith(arg) or re.match(r"-[A-Zac-z]*[fB]", arg):
            return _FORCED  # `-b` 뒤 글자는 새 가지 이름이라 보지 않는다
        if arg.startswith("--pathspec-fr"):
            return _WHOLE  # 되돌릴 이름을 다른 파일에서 읽어 무엇인지 모른다
    names = [a for a in before if not a.startswith("-")]
    return _WHOLE if any(_is_whole(p, here) for p in [*names, *paths]) else None


def _switch(args: list[str], _here: str | None) -> str | None:
    forced = re.compile(r"--force|--di[a-z-]*$|-[A-Zabd-z]*[fC]")
    return _FORCED if any(forced.match(arg) for arg in args) else None


def _restore(args: list[str], here: str | None) -> str | None:
    before, names = _split_paths(args)
    staged = worktree = skip = False
    for arg in before:
        if skip:
            skip = False
        elif arg == "--source" or re.fullmatch(r"-[A-Za-rt-z]*s", arg):
            skip = True
        elif arg.startswith("--"):
            staged, worktree = staged or arg == "--staged", worktree or arg == "--worktree"
        elif arg.startswith("-"):
            letters = arg[1:].split("s", 1)[0]
            staged, worktree = staged or "S" in letters, worktree or "W" in letters
        else:
            names = [arg, *names]
    if staged and not worktree:
        return None  # 올릴 목록에서만 뺀다 — 파일 내용은 그대로다
    listed = any(arg.startswith("--pathspec-fr") for arg in before)
    return _WHOLE if listed or any(_is_whole(p, here) for p in names) else None


_READERS = {"stash": _stash, "reset": _reset, "checkout": _checkout, "switch": _switch, "restore": _restore}
