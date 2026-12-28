"""승격 가지에서 손으로 적은 화면 파일 번호(``?v=20261224a``)를 대신 올린다.

deploy 는 2026-12-24 부터 번호가 파일 내용에서 저절로 나온다(``asset_url``). 운영은 그 전환이 올라가기 전까지
손 번호 그대로다. 그래서 deploy 에서 만든 화면 고침을 그대로 얹으면 번호가 바뀌지 않고, 기기가 옛 파일을
하루까지 계속 쓴다. 승격 도구는 cherry-pick 을 마친 뒤 이 파일로 번호를 올리고 커밋 하나를 더한다.

올리는 것: 이번 승격으로 내용이 바뀐 static 파일을 부르는 번호 가운데 아직 운영의 옛 값인 것. 번호를 적은
CSS · 진입 JS 도 그때 내용이 바뀌므로 그것을 부르는 번호까지 따라 올린다. 커밋이 손으로 이미 올린 번호는
두고, 운영도 ``asset_url`` 을 쓰게 되면 올릴 것이 없어 아무 일도 하지 않는다.
설계서: docs/specs/2026-12-23-asset-url-auto_SPEC.md 5절
"""
from __future__ import annotations

import datetime
import pathlib
import posixpath
import re
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass, field

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from promote_hand_pins_tests import PinMove, edit_test_text  # noqa: E402
from tools.qa.asset_pin_bump import RE_JS_COMMENT, _mask  # noqa: E402
from tools.qa.asset_pin_files import PIN, Q, RE_CSS_COMMENT, RE_JCOMMENT, STATIC_ARG, Tree  # noqa: E402

_PATH = r"(?P<p>[A-Za-z0-9_./\-]+)"
_NUM = "(?P<pin>" + PIN + ")"
_END = r"\s*\)\s*-?\}\}\?v="
#: 템플릿에서 번호를 바로 적은 세 꼴.
_TEMPLATE_PINS = (
    re.compile(STATIC_ARG + _END + _NUM),
    re.compile(STATIC_ARG + r"\s*,\s*v\s*=\s*" + Q + _NUM + Q),
    re.compile("/static/" + _PATH + r"\?v=" + _NUM),
)
_TEMPLATE_VAR_USE = re.compile(STATIC_ARG + _END + r"\{\{\s*(?P<var>\w+)\s*\}\}")
_TEMPLATE_VAR_SET = re.compile(r"\{%-?\s*set\s+(?P<var>\w+)\s*=\s*" + Q + _NUM + Q)
_CSS_PIN = re.compile(r"(?P<p>[^\s\x27\x22()]+)\?v=" + _NUM)
_JS_PIN = re.compile("/static/" + _PATH + r"\?v=" + _NUM)
_JS_VAR_USE = re.compile("/static/" + _PATH + r"\?v=" + Q + r"\s*\+\s*(?P<var>\w+)")
#: 채널톡 작은 창은 주소 이름과 파일 이름이 다르다(foms/web/cs_draft_wam.py ``_ASSETS``).
_WAM_PIN = re.compile(r"(?:href|src)=\x22(?P<p>[a-z\-]+\.(?:css|js))\?v=" + _NUM)
WAM_FILES = {"app.js": "static/js/cs-agent/wam-draft.js", "app-handoff.js": "static/js/cs-agent/wam-handoff.js",
             "app-graft.js": "static/js/cs-agent/wam-graft.js", "app.css": "static/css/contexts/cs/cs-wam.css"}
_JS_VAR_SET = re.compile(r"\b(?:var|let|const)\s+(?P<var>\w+)\s*=\s*" + Q + _NUM + Q)

COMMIT_TITLE = "운영에 남은 손 버전 숫자를 올린다"


@dataclass(frozen=True)
class Spot:
    """번호가 적힌 자리 하나.

    ``targets`` 는 그 번호로 부르는 파일들(번호 변수는 여럿일 수 있다), ``said`` 는 그 줄에 적힌 이름이다.
    """

    rel: str
    start: int
    end: int
    pin: str
    targets: tuple[str, ...]
    said: str


@dataclass
class Raised:
    """올린 결과."""

    value: str = ""
    spots: dict[str, int] = field(default_factory=dict)
    tests: dict[str, int] = field(default_factory=dict)
    by_hand: list[str] = field(default_factory=list)
    assets: tuple[str, ...] = ()

    def summary(self) -> str:
        """PR 본문과 화면에 적을 한두 줄."""
        if not self.spots:
            return ""
        line = "화면 파일 버전 숫자: 바뀐 파일 %d개를 부르는 %d곳을 `%s` 로 올렸고 시험 %d곳도 맞췄습니다." % (
            len(self.assets), sum(self.spots.values()), self.value, sum(self.tests.values()))
        if self.by_hand:
            line += "\n옛 숫자가 남은 시험(CI 가 빨개지면 여기부터 보세요): " + ", ".join(self.by_hand)
        return line


def _spot(rel: str, m: re.Match, target: str) -> Spot:
    return Spot(rel, *m.span("pin"), m.group("pin"), (target,), posixpath.basename(m.group("p")))


def _var_spots(rel: str, code: str, use: re.Pattern, setter: re.Pattern) -> list[Spot]:
    """번호 변수 하나를 여러 주소가 나눠 쓰는 꼴."""
    users: dict[str, list[str]] = {}
    for m in use.finditer(code):
        users.setdefault(m.group("var"), []).append("static/" + m.group("p"))
    return [Spot(rel, *m.span("pin"), m.group("pin"), tuple(users[m.group("var")]), m.group("var"))
            for m in setter.finditer(code) if m.group("var") in users]


def spots_in(rel: str, text: str) -> list[Spot]:
    """파일 하나에서 주석 밖의 번호 자리를 모두 찾는다."""
    if rel.endswith(".html"):
        code = _mask(RE_JCOMMENT, text)
        found = [_spot(rel, m, "static/" + m.group("p")) for pattern in _TEMPLATE_PINS for m in pattern.finditer(code)]
        found += [_spot(rel, m, WAM_FILES[m.group("p")]) for m in _WAM_PIN.finditer(code) if m.group("p") in WAM_FILES]
        return found + _var_spots(rel, code, _TEMPLATE_VAR_USE, _TEMPLATE_VAR_SET)
    if rel.endswith(".css"):
        folder = posixpath.dirname(rel)
        return [_spot(rel, m, _css_target(folder, m.group("p"))) for m in _CSS_PIN.finditer(_mask(RE_CSS_COMMENT, text))]
    if rel.endswith(".js"):
        code = _mask(RE_JS_COMMENT, text)
        return [_spot(rel, m, "static/" + m.group("p")) for m in _JS_PIN.finditer(code)] + _var_spots(
            rel, code, _JS_VAR_USE, _JS_VAR_SET)
    return []


def _css_target(folder: str, address: str) -> str:
    if address.startswith("/"):
        return address.lstrip("/")
    return posixpath.normpath(posixpath.join(folder, address))


def _git(cwd: str, *args: str, write: str = "") -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, check=False, input=write.encode("utf-8"))


def _changed_files(worktree: str, base_ref: str) -> list[str]:
    proc = _git(worktree, "diff", "--name-only", "--no-renames", "-z", base_ref, "HEAD")
    if proc.returncode != 0:
        raise RuntimeError("바뀐 파일을 읽지 못했습니다: " + proc.stderr.decode("utf-8", "replace"))
    return [p for p in proc.stdout.decode("utf-8").split("\0") if p]


def _base_bytes(worktree: str, base_ref: str, rel: str) -> bytes | None:
    proc = _git(worktree, "show", f"{base_ref}:{rel}")
    return proc.stdout if proc.returncode == 0 else None


def _pins_by_target(spots: Iterable[Spot]) -> dict[str, set[str]]:
    pins: dict[str, set[str]] = {}
    for spot in spots:
        for target in spot.targets:
            pins.setdefault(target, set()).add(spot.pin)
    return pins


def _spots_to_raise(now: list[Spot], base: dict[str, set[str]], changed: list[str]) -> tuple[list[Spot], list[str]]:
    """바뀐 파일에서 시작해, 번호가 바뀌면서 내용이 바뀌는 묶음 파일까지 따라간다."""
    by_target: dict[str, list[Spot]] = {}
    for spot in now:
        for target in spot.targets:
            by_target.setdefault(target, []).append(spot)
    queue = [rel for rel in changed if rel.startswith("static/")]
    seen, picked = set(queue), {}
    assets: list[str] = []
    while queue:
        target = queue.pop(0)
        for spot in by_target.get(target, []):
            if spot.pin not in base.get(target, set()):
                continue
            picked[(spot.rel, spot.start)] = spot
            if target not in assets:
                assets.append(target)
            if spot.rel.startswith("static/") and spot.rel not in seen:
                seen.add(spot.rel)
                queue.append(spot.rel)
    return list(picked.values()), assets


def _next_value(day: str, used: Iterable[str]) -> str:
    """``day`` 로 적힌 어느 번호보다도 뒤인 값. 시험이 '날짜 + 글자 하나' 꼴을 본다."""
    last = max((pin[8:] for pin in used if pin.startswith(day)), default="")
    letters = "abcdefghijklmnopqrstuvwxyz"
    candidates = list(letters) + ["z" + c for c in letters]
    return day + next((c for c in candidates if c > last), "zzz")


def _open_promotions_pins(worktree: str, day: str, names: Iterable[str]) -> set[str]:
    """열려 있는 다른 승격 가지가 같은 파일에 오늘 쓴 번호.

    두 창이 같은 값을 쓰면 부딪히지 않고 합쳐져, 뒤에 들어간 고침이 기기에 안 보인다. 그래서 못 읽으면 멈춘다.
    """
    listed = _git(worktree, "ls-remote", "--heads", "origin", "refs/heads/promote/*")
    shas = [line.split(b"\t", 1)[0].decode() for line in listed.stdout.splitlines() if b"\t" in line]
    fetched = _git(worktree, "fetch", "--quiet", "--no-tags", "origin", *shas) if shas else listed
    if listed.returncode != 0 or fetched.returncode != 0:
        raise RuntimeError("열려 있는 승격 가지를 읽지 못했습니다: "
                           + (listed.stderr + fetched.stderr).decode("utf-8", "replace"))
    wanted = [arg for name in sorted(names) for arg in ("-e", name)]
    found: set[str] = set()
    for sha in shas:
        lines = _git(worktree, "grep", "-hF", *wanted, sha, "--", "templates", "static").stdout
        found |= set(re.findall(day + r"[a-z][a-z0-9]{0,3}", lines.decode("utf-8", "replace")))
    return found


def _write_spots(tree: Tree, spots: list[Spot], values: dict[tuple[str, int], str]) -> dict[str, int]:
    count: dict[str, int] = {}
    by_file: dict[str, list[Spot]] = {}
    for spot in spots:
        by_file.setdefault(spot.rel, []).append(spot)
    for rel, items in by_file.items():
        text = tree.read(rel) or ""
        for spot in sorted(items, key=lambda s: -s.start):
            text = text[:spot.start] + values[(rel, spot.start)] + text[spot.end:]
        tree.put(rel, text)
        count[rel] = len(items)
    return count


def _raise_tests(tree: Tree, moves: list[PinMove]) -> tuple[dict[str, int], list[str]]:
    """올린 번호를 글자로 적어 둔 시험을 맞춘다. 어느 파일 번호인지 모르면 두고 이름만 알린다."""
    count, by_hand = {}, []
    olds = {old for move in moves for old in move.old}
    for path in sorted((tree.root / "tests").rglob("*.py")):
        rel = path.relative_to(tree.root).as_posix()
        text = tree.read(rel) or ""
        if not any(old in text for old in olds):
            continue
        new, hits, unsure = edit_test_text(text, moves)
        if hits:
            tree.put(rel, new)
            count[rel] = hits
        if unsure:
            by_hand.append(rel)
    return count, by_hand


def raise_hand_pins(worktree: str, base_ref: str, *, today: datetime.date | None = None) -> Raised:
    """승격 가지의 파일을 고친다(커밋은 하지 않는다)."""
    changed = _changed_files(worktree, base_ref)
    tree = Tree(pathlib.Path(worktree), write=True)
    if not any(rel.startswith("static/") for rel in changed) or not (tree.root / "templates").is_dir():
        return Raised()
    files = tree.templates() + tree.static_files((".css", ".js"))
    now = [spot for rel in files for spot in spots_in(rel, tree.read(rel) or "")]
    base = [spot for spot in now if spot.rel not in set(changed)]
    before = {rel: _base_bytes(worktree, base_ref, rel) for rel in changed}
    for rel, raw in before.items():
        if raw is not None and rel.endswith((".html", ".css", ".js")) and rel.startswith(("templates/", "static/")):
            base += spots_in(rel, raw.decode("utf-8", "replace"))
    base_pins = _pins_by_target(base)
    spots, assets = _spots_to_raise(now, base_pins, changed)
    if not spots:
        return Raised()

    day = (today or datetime.date.today()).strftime("%Y%m%d")
    value = _next_value(day, {s.pin for s in spots} | _open_promotions_pins(worktree, day, {s.said for s in spots}))
    now_pins = _pins_by_target(now)
    values = {}
    for spot in spots:
        by_commit = {pin for t in spot.targets for pin in now_pins[t] - base_pins.get(t, set()) if pin > spot.pin}
        values[(spot.rel, spot.start)] = max(by_commit, default=value)
    olds = {asset: {s.pin for s in spots if asset in s.targets} for asset in assets}
    news = {asset: max(values[(s.rel, s.start)] for s in spots if asset in s.targets) for asset in assets}
    counted = _write_spots(tree, spots, values)
    moves = [PinMove(asset, frozenset(olds[asset]), news[asset],
                     before[asset] if asset in before else _base_bytes(worktree, base_ref, asset),
                     (tree.read(asset) or "").encode("utf-8") if asset.endswith((".css", ".js")) else None)
             for asset in assets]
    tests, by_hand = _raise_tests(tree, moves)
    tree.flush()
    return Raised(value, counted, tests, by_hand, tuple(assets))


def raise_and_commit(worktree: str, base_ref: str, *, today: datetime.date | None = None) -> Raised:
    """번호를 올리고 커밋 하나를 더한다. 올릴 것이 없으면 커밋도 없다.

    훅은 끈다 — post-commit 이 이 커밋을 세션 원장에 적으면, 승격을 다시 돌릴 때 올릴 커밋으로 뽑혀 막힌다.
    """
    raised = raise_hand_pins(worktree, base_ref, today=today)
    if not raised.spots:
        return raised
    commit = _git(worktree, "add", "--", *raised.spots, *raised.tests)
    if commit.returncode == 0:
        commit = _git(worktree, "-c", "user.email=promote@foms.local", "-c", "user.name=FOMS Promote",
                      "-c", "core.hooksPath=/dev/null", "commit", "-F", "-",
                      write=COMMIT_TITLE + "\n\n" + raised.summary() + "\n")
    if commit.returncode != 0:
        raise RuntimeError("번호를 올린 커밋을 만들지 못했습니다: " + commit.stderr.decode("utf-8", "replace"))
    return raised
