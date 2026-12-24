"""승격 도구가 운영의 손 번호(``?v=날짜``)를 대신 올리는지 본다.

deploy 는 번호가 파일 내용에서 저절로 나오고(``asset_url``) 운영은 아직 손 번호다. 화면 파일만 고친 커밋을 그대로
올리면 운영 기기가 옛 파일을 하루까지 쓴다. 이 파일의 번호는 모두 지어낸 시험 자료다.
설계서: docs/specs/2026-12-23-asset-url-auto_SPEC.md 5절
"""
from __future__ import annotations

import datetime
import hashlib
import re
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.promote_repo_fixture import git, head_sha

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "harness"))

import promote_completeness as completeness  # noqa: E402
import promote_file_compare as compare  # noqa: E402
import promote_hand_pins as pins  # noqa: E402
import promote_own_to_production as promote  # noqa: E402
import promote_pin_conflicts as conflicts  # noqa: E402
from promote_hand_pins_tests import PinMove, edit_test_text  # noqa: E402

OLD, NEW = "20261201a", "20261224a"
TODAY = datetime.date(2026, 12, 24)
CALL = "{{ url_for('static', filename='%s') }}?v=%s"


# ── 번호가 적힌 자리 찾기 ──


@pytest.mark.parametrize(("rel", "text", "targets"), [
    ("templates/a.html", CALL % ("css/a.css", OLD), ["static/css/a.css"]),
    ("templates/a.html", "{{ url_for('static', filename='css/a.css', v='%s') }}" % OLD, ["static/css/a.css"]),
    ("templates/a.html", '<script src="/static/js/a.js?v=%s"></script>' % OLD, ["static/js/a.js"]),
    ("templates/a.html", "{%% set pin = '%s' %%}%s %s" % (
        OLD, CALL % ("css/a.css", "{{ pin }}"), CALL % ("js/b.js", "{{ pin }}")), ["static/css/a.css", "static/js/b.js"]),
    ("templates/cs/cs_agent_wam.html", '<script src="app.js?v=%s">' % OLD, ["static/js/cs-agent/wam-draft.js"]),
    ("static/css/pages/all.css", '@import url("../parts/a.css?v=%s");' % OLD, ["static/css/parts/a.css"]),
    ("static/css/all.css", "a{background:url(/static/img/a.png?v=%s)}" % OLD, ["static/img/a.png"]),
    ("static/js/entry.js", "import('/static/js/a.js?v=%s');" % OLD, ["static/js/a.js"]),
    ("static/js/entry.js", "const A_JS_V = '%s';\nload('/static/js/a.js?v=' + A_JS_V);" % OLD, ["static/js/a.js"]),
])
def test_every_hand_number_form_is_found(rel: str, text: str, targets: list[str]) -> None:
    """운영에 있는 번호 꼴을 하나라도 못 알아보면 그 파일의 번호가 조용히 안 올라간다."""
    (spot,) = pins.spots_in(rel, text)
    assert (spot.pin, list(spot.targets)) == (OLD, targets)
    assert text[spot.start:spot.end] == OLD


@pytest.mark.parametrize(("rel", "text"), [
    ("templates/a.html", "{# " + CALL % ("css/a.css", OLD) + " #}"),
    ("templates/a.html", "{{ asset_url('css/a.css') }}"),
    ("static/css/all.css", '/* @import "a.css?v=%s"; */' % OLD),
    ("static/js/entry.js", "// import('/static/js/a.js?v=%s')\n" % OLD),
])
def test_comments_and_asset_url_are_not_numbers(rel: str, text: str) -> None:
    """주석과 ``asset_url`` 은 올릴 번호가 아니다."""
    assert pins.spots_in(rel, text) == []


def test_small_window_names_match_the_server() -> None:
    """채널톡 작은 창은 주소 이름과 파일 이름이 달라 도구가 표를 따로 들고 있다. 서버의 표와 같아야 한다."""
    from foms.web.cs_draft_wam import _ASSETS

    assert pins.WAM_FILES == {name: "static/" + path for name, path in _ASSETS.items()}


@pytest.mark.parametrize(("used", "want"), [
    ([], "a"), ([OLD], "a"), (["20261224a", "20261224c"], "d"), (["20261224z"], "za"), (["20261224za"], "zb"),
])
def test_next_number_comes_after_every_number_of_today(used: list[str], want: str) -> None:
    """시험이 '날짜 + 글자' 꼴만 받으므로 그 꼴로, 오늘 쓴 어느 번호보다 뒤로 낸다."""
    value = pins._next_value("20261224", used)
    assert value == "20261224" + want
    assert all(value > pin for pin in used)


# ── 시험에 적힌 번호 맞추기 ──

_BEFORE, _AFTER = b"a{}\r\n", b"b{}\n"
_MOVES = [PinMove("static/css/parts.css", frozenset({OLD}), NEW, _BEFORE, _AFTER),
          PinMove("static/js/home/step.js", frozenset({OLD}), NEW)]


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()[:12]


@pytest.mark.parametrize("line", [
    """assert "parts.css') }}?v=OLD" in html""",
    'assert re.search(r"css/parts\\.css[^>]*\\?v=OLD", html)',
    'PINS = {"static/js/home/step.js": "OLD"}',
    '    ("home/step.js", "OLD"),',
    'PIN = "OLD"\nassert f"parts.css?v={PIN}" in html',
    'CSS = "static/css/parts.css"\nPIN: str = "OLD"\nassert CSS + "?v=" + PIN in html',
])
def test_numbers_written_in_tests_follow(line: str) -> None:
    """어느 파일의 번호인지 글에서 알 수 있으면 함께 올린다."""
    text = line.replace("OLD", OLD)
    assert edit_test_text(text, _MOVES) == (text.replace(OLD, NEW), 1, False)


def test_digest_next_to_the_number_follows() -> None:
    """번호 옆에 내용 지문을 적어 둔 시험은 지문도 새 내용의 것으로 바꾼다(줄 끝 글자는 보지 않는다)."""
    line = '"static/css/parts.css": ("%s", "%s"),'
    assert edit_test_text(line % (_digest(_BEFORE), OLD), _MOVES)[0] == line % (_digest(_AFTER), NEW)


@pytest.mark.parametrize(("text", "unsure"), [
    ('assert css_pin("parts.css") >= "OLD"', False),
    ("# parts.css?v=OLD 때 고친 것", False),
    ('assert "other.css?v=OLD" in html', False),
    ('assert "arts.css?v=OLD" in html', False),
    ('PIN = "OLD"\nassert f"parts.css?v={PIN}" in html\nassert f"other.css?v={PIN}" in html', True),
    ('NAME = "parts"\nSTALE = {"OLD"}', True),
])
def test_other_numbers_in_tests_stay(text: str, unsure: bool) -> None:
    """'이보다 뒤' 비교 · 주석 · 다른 파일 번호는 그대로 둔다. 헷갈리면 바꾸지 않고 알리기만 한다."""
    text = text.replace("OLD", OLD)
    assert edit_test_text(text, _MOVES) == (text, 0, unsure)


# ── 부딪힌 곳 풀기 ──


def _conflict(ours: str, base: str, theirs: str) -> str:
    return "top\n<<<<<<< HEAD\n%s||||||| parent\n%s=======\n%s>>>>>>> pick\nend\n" % (ours, base, theirs)


HAND, AUTO = CALL % ("css/a.css", OLD) + "\n", "{{ asset_url('css/a.css') }}\n"


def test_conflict_of_numbers_only_takes_the_newer_one() -> None:
    """양쪽이 번호만 다르면 큰 번호다."""
    ours, theirs = CALL % ("css/a.css", NEW) + "\n", HAND
    assert conflicts.resolve_pin_hunks(_conflict(ours, HAND, theirs)) == "top\n" + ours + "end\n"


@pytest.mark.parametrize("theirs", ["<p>새 글</p>\n", "<p>옛 글</p>\n<p>새 줄</p>\n", ""])
def test_conflict_of_calling_style_keeps_production_lines(theirs: str) -> None:
    """운영과 바탕이 파일을 부르는 방법만 다르면, 커밋이 고친 줄만 받고 운영의 손 번호 줄은 남긴다."""
    text = _conflict(HAND + "<p>옛 글</p>\n", AUTO + "<p>옛 글</p>\n", AUTO + theirs)
    assert conflicts.resolve_pin_hunks(text) == "top\n" + HAND + theirs + "end\n"


@pytest.mark.parametrize("text", [
    _conflict(HAND + "<p>운영에만 있는 글</p>\n", AUTO + "<p>옛 글</p>\n", AUTO + "<p>새 글</p>\n"),
    _conflict(HAND, "", AUTO),
    _conflict("", "", "<p>새 글</p>\n"),
    _conflict(HAND, AUTO, "<p>새 글</p>\n").replace(">>>>>>> pick\n", ""),
    "부딪힌 곳이 없는 글\n",
])
def test_real_conflicts_are_left_to_people(text: str) -> None:
    """글이 정말 갈라졌으면 남의 커밋이 끼어 있다는 뜻이라 손대지 않는다."""
    assert conflicts.resolve_pin_hunks(text) is None


#: 전환은 부르는 글과 함께 설명 줄도 고쳤고, CSS 에서는 @import 줄을 목록 파일로 옮기며 지웠다.
SWITCHED = frozenset({(("{# 옛 설명 #}",), ("{# 새 설명 #}",)), (("@import 'b.css';",), ())})
OURS = "{# 옛 설명 #}\n" + HAND + "<p>옛 글</p>\n"
BASE = "{# 새 설명 #}\n" + AUTO + "<p>옛 글</p>\n"


@pytest.mark.parametrize(("theirs", "want"), [
    (BASE.replace("옛 글", "새 글"), OURS.replace("옛 글", "새 글")),
    (BASE + "<p>새 줄</p>\n", OURS + "<p>새 줄</p>\n"),
    ("<p>새 줄</p>\n" + BASE, "<p>새 줄</p>\n" + OURS),
    (BASE.replace("<p>옛 글</p>\n", ""), OURS.replace("<p>옛 글</p>\n", "")),
    (BASE.replace(AUTO, "<p>새 줄</p>\n" + AUTO), OURS.replace(HAND, "<p>새 줄</p>\n" + HAND)),
    (BASE.replace("새 설명", "더 새 설명"), None),
    (BASE.replace("{# 새 설명 #}\n", ""), None),
])
def test_line_the_switch_also_edited_stays_as_production_has_it(theirs: str, want: str | None) -> None:
    """전환이 함께 고친 설명 줄은 운영 글을 두고 커밋이 고친 줄만 받는다. 바로 그 줄을 커밋이 또 고쳤으면 사람이 본다."""
    text = _conflict(OURS, BASE, theirs)
    assert conflicts.resolve_pin_hunks(text, SWITCHED) == (want and "top\n" + want + "end\n")
    assert conflicts.resolve_pin_hunks(text) is None, "전환이 고친 줄인지 모르면 풀면 안 된다"


@pytest.mark.parametrize(("theirs", "want"), [
    ("/* 머리 */\n.a{color:red}\n", "/* 머리 */\n@import 'b.css';\n.a{color:red}\n"),
    ("/* 머리 */\n.new{}\n.a{}\n", None),
    (".new{}\n", None),
])
def test_import_line_left_only_in_production_never_disappears(theirs: str, want: str | None) -> None:
    """운영에만 남은 @import 줄 옆을 고칠 때, 줄이 사라지거나 새 줄이 엉뚱한 쪽에 끼면 화면이 조용히 틀어진다."""
    text = _conflict("/* 머리 */\n@import 'b.css';\n.a{}\n", "/* 머리 */\n.a{}\n", theirs)
    assert conflicts.resolve_pin_hunks(text, SWITCHED) == (want and "top\n" + want + "end\n")


@pytest.mark.parametrize(("ours", "base", "theirs", "want"), [
    ("a?v=%s\n" % OLD, "a?v=%s\n" % OLD, "a?v=%s\n" % NEW, "a?v=%s\n" % NEW),
    ("a?v=%s\n" % NEW, "a?v=%s\n" % OLD, "a?v=20261210a\n", "a?v=%s\n" % NEW),
    ('D = "aaaaaaaaaaaa"\n', 'D = "aaaaaaaaaaaa"\n', 'D = "bbbbbbbbbbbb"\n', 'D = "bbbbbbbbbbbb"\n'),
    ("on = '20261201a'\n", "on = '20261201a'\n", "on = '20261224a'\n", "on = '20261224a'\n"),
])
def test_number_the_commit_edited_next_to_a_call_is_not_lost(ours: str, base: str, theirs: str, want: str) -> None:
    """부르는 글이 달라 부딪힌 덩어리 안에서 커밋이 숫자만 고친 줄도 받는다. ``?v=`` 는 큰 쪽이다."""
    assert conflicts.resolve_pin_hunks(_conflict(HAND + ours, AUTO + base, AUTO + theirs)) == "top\n" + HAND + want + "end\n"


# ── 전환 때문에 달라 보이는 파일 ──


def _page(call: str, *lines: str) -> str:
    return "\n".join(["<head>", call.strip(), "</head>", *("<p>%d</p>" % i for i in range(9)), *lines]) + "\n"


@pytest.mark.parametrize(("production", "before", "after", "deploy", "want"), [
    (_page(HAND), _page(HAND), _page(AUTO), _page(AUTO), True),
    (_page(HAND.replace(OLD, NEW), "새 글"), _page(HAND), _page(AUTO), _page(AUTO, "새 글"), True),
    (_page(HAND), _page(HAND), _page(AUTO), _page(AUTO, "아직 운영에 없는 글"), False),
    (_page(HAND, "운영에만 있는 글"), _page(HAND), _page(AUTO), _page(AUTO), False),
    (_page("글"), _page("옛 글"), _page("옛 글"), _page("새 글"), False),
    (_page(HAND), _page(HAND), _page(HAND), _page(AUTO), False),
    (_page(HAND + "\n옛 설명", "새 글"), _page(HAND + "\n옛 설명"), _page(AUTO + "\n새 설명"), _page(AUTO + "\n새 설명", "새 글"), True),
    (_page(HAND, "P = '%s'" % NEW), *(_page(c, "P = '%s'" % OLD) for c in (HAND, AUTO, AUTO)), True),
    (None, None, "목록\n", "목록\n", True),
    (None, None, "목록\n", "고친 목록\n", False),
])
def test_only_the_switch_counts_as_the_same_page(
    monkeypatch: pytest.MonkeyPatch, production: str | None, before: str | None, after: str, deploy: str, want: bool
) -> None:
    """버전 전환만 다르면 '빠진 의존' 이 아니고, 다른 글이 하나라도 다르면 여전히 빠진 의존이다.

    전환이 안 건드린 파일을 누가 따로 바꿨으면 그 커밋은 빠진 의존이 맞다.
    """
    texts = {compare.SWITCH_BEFORE: before, compare.SWITCH_AFTER: after}
    monkeypatch.setattr(compare, "_blob_text", lambda _root, ref, _path: texts[ref])
    assert compare._only_switched(".", "templates/a.html", production, deploy) is want


# ── 저장소에서 실제로 돌려 본다 ──

_WHO = ("-c", "user.email=t@t", "-c", "user.name=t")
SITE = {
    "templates/page.html": "\n".join(
        ['<link href="%s">' % (CALL % (name, OLD)) for name in ("css/all.css", "css/other.css", "js/entry.js")] + ["{# 옛 설명 #}"]
        + ["<p>옛 글</p>", ""]),
    "static/css/all.css": '@import url("./a.css?v=%s");\n@import url("./b.css?v=%s");\n' % (OLD, OLD),
    "static/css/a.css": "a{}\n", "static/css/b.css": "b{}\n", "static/css/other.css": "o{}\n",
    "static/js/entry.js": "load('/static/js/step.js?v=%s');\n" % OLD, "static/js/step.js": "1;\n",
    "tests/test_page.py": 'ALL = "all.css?v=%s"\nOTHER = "other.css?v=%s"\n' % (OLD, OLD),
}


def _commit(repo: Path, files: dict[str, str]) -> str:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_bytes(text.encode("utf-8"))
    git(repo, "add", "-A")
    git(repo, *_WHO, "commit", "-m", "x")
    return head_sha(repo)


def _show(repo: Path, ref: str, rel: str) -> str:
    return subprocess.check_output(["git", "show", f"{ref}:{rel}"], cwd=repo, text=True, encoding="utf-8")


@pytest.fixture()
def site(tmp_path: Path) -> tuple[Path, Path, str]:
    """손 번호를 쓰는 운영 저장소. (작업 폴더, 원격, 운영 커밋)을 돌려준다."""
    bare, repo = tmp_path / "remote.git", tmp_path / "local"
    git(tmp_path, "init", "--bare", str(bare))
    git(tmp_path, "init", "-b", "production", str(repo))
    git(repo, "remote", "add", "origin", str(bare))
    base = _commit(repo, SITE)
    git(repo, "push", "origin", "production")
    return repo, bare, base


def test_changed_file_lifts_its_number_and_every_bundle_above_it(site: tuple[Path, Path, str]) -> None:
    """CSS 하나를 고치면 그것을 부르는 묶음의 번호와, 내용이 바뀐 묶음을 부르는 템플릿 · 시험의 번호까지 오른다."""
    repo, _bare, base = site
    _commit(repo, {"static/css/a.css": "a{color:red}\n"})
    raised = pins.raise_hand_pins(str(repo), base, today=TODAY)
    assert raised.spots == {"static/css/all.css": 1, "templates/page.html": 1} and raised.tests == {"tests/test_page.py": 1}
    assert (repo / "static/css/all.css").read_text("utf-8") == SITE["static/css/all.css"].replace(OLD, NEW, 1)
    assert (repo / "templates/page.html").read_text("utf-8") == SITE["templates/page.html"].replace(OLD, NEW, 1)
    assert (repo / "tests/test_page.py").read_text("utf-8") == SITE["tests/test_page.py"].replace(OLD, NEW, 1)


def test_number_another_open_promotion_used_is_skipped(site: tuple[Path, Path, str]) -> None:
    """두 창이 같은 날 같은 번호를 쓰면 뒤에 들어간 고침이 기기에 안 보인다. 열린 승격 가지의 번호는 피한다."""
    repo, _bare, base = site
    git(repo, "checkout", "-b", "promote/own-other")
    _commit(repo, {"templates/page.html": SITE["templates/page.html"].replace("other.css') }}?v=" + OLD, "other.css') }}?v=" + NEW)})
    git(repo, "push", "origin", "promote/own-other")
    git(repo, "checkout", "production")
    _commit(repo, {"static/css/other.css": "o{color:red}\n"})
    assert pins.raise_hand_pins(str(repo), base, today=TODAY).value == "20261224b"
    git(repo, "checkout", "--", ".")
    git(repo, "remote", "set-url", "origin", str(repo / "없는 폴더"))
    with pytest.raises(RuntimeError, match="승격 가지를 읽지 못했습니다"):
        pins.raise_hand_pins(str(repo), base, today=TODAY)


def test_number_the_commit_already_raised_is_kept(site: tuple[Path, Path, str]) -> None:
    """커밋이 손으로 올린 번호는 두고, 같은 파일을 부르는 나머지 자리만 그 번호로 맞춘다."""
    repo, _bare, _base = site
    base = _commit(repo, {"templates/second.html": CALL % ("css/other.css", OLD)})
    mine = SITE["templates/page.html"].replace("other.css') }}?v=" + OLD, "other.css') }}?v=20261223k")
    _commit(repo, {"static/css/other.css": "o{color:red}\n", "templates/page.html": mine})
    assert pins.raise_hand_pins(str(repo), base, today=TODAY).spots == {"templates/second.html": 1}
    assert (repo / "templates/second.html").read_text("utf-8") == CALL % ("css/other.css", "20261223k")
    assert (repo / "templates/page.html").read_text("utf-8") == mine


def test_nothing_happens_once_production_uses_asset_url(site: tuple[Path, Path, str]) -> None:
    """운영도 ``asset_url`` 을 쓰게 되면 올릴 번호가 없어 커밋을 더하지 않는다."""
    repo, _bare, _base = site
    base = _commit(repo, {"templates/page.html": "{{ asset_url('css/a.css') }}\n", "static/css/all.css": "x{}\n"})
    head = _commit(repo, {"static/css/a.css": "a{color:red}\n"})
    assert pins.raise_and_commit(str(repo), base, today=TODAY).summary() == ""
    assert head_sha(repo) == head


def test_number_commit_does_not_enter_the_session_ledger(site: tuple[Path, Path, str], tmp_path: Path) -> None:
    """번호 커밋에는 훅을 돌리지 않는다. 원장에 적히면 승격을 다시 돌릴 때 올릴 커밋으로 뽑혀 막힌다."""
    repo, _bare, base = site
    trace = tmp_path / "hook-ran"
    hook = repo / ".git" / "hooks" / "post-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_bytes(b"#!/bin/sh\necho ran >> '%s'\n" % trace.as_posix().encode("utf-8"))
    hook.chmod(0o755)
    head = _commit(repo, {"static/css/a.css": "a{color:red}\n"})
    assert trace.read_text("utf-8") == "ran\n", "시험이 심은 훅이 돌지 않는다"
    raised = pins.raise_and_commit(str(repo), base, today=TODAY)
    assert head_sha(repo) != head and _show(repo, "HEAD", "static/css/all.css").count(NEW) == 1
    assert _show(repo, "HEAD", "tests/test_page.py").count(NEW) == 1, "번호를 맞춘 시험이 커밋에 빠졌다"
    assert pins.COMMIT_TITLE in subprocess.check_output(["git", "log", "-1", "--format=%B"], cwd=repo, encoding="utf-8")
    assert trace.read_text("utf-8") == "ran\n", "번호 커밋에서 훅이 돌았다"
    assert raised.value == NEW


def test_switch_commit_is_never_a_missing_dependency(
    site: tuple[Path, Path, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """운영에만 있는 글이 있어 바탕이 다른 화면이라도, 전환 커밋은 빠진 의존으로 세지 않는다. 다른 커밋은 그대로 센다."""
    repo, _bare, base = site
    page = SITE["templates/page.html"]
    git(repo, "checkout", "-b", "deploy")
    switched = _commit(repo, {"templates/page.html": page.replace("옛 설명", "새 설명")})
    monkeypatch.setattr(compare, "SWITCH_BEFORE", base)
    monkeypatch.setattr(compare, "SWITCH_AFTER", switched)
    first = _commit(repo, {"templates/page.html": page.replace("옛 설명", "새 설명").replace("옛 글", "새 글")})
    second = _commit(repo, {"templates/page.html": page.replace("옛 설명", "새 설명").replace("옛 글", "더 새 글")})
    git(repo, "checkout", "production")
    production = _commit(repo, {"templates/page.html": page + "<p>운영에만 있는 글</p>\n"})
    result = completeness.analyze_promote_completeness(str(repo), [second], base_ref=production)
    assert [item.sha for item in result.missing] == [first] and result.equivalent_reasons == {switched: "asset_url"}
    assert completeness.analyze_promote_completeness(str(repo), [first, second], base_ref=production).complete


def test_promotion_from_switched_deploy_reaches_production_devices(
    site: tuple[Path, Path, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """전환된 deploy 에서 만든 고침을 올리면, 전환 커밋을 함께 올리라고 막지 않고 손 번호를 올린 PR 을 연다.

    전환이 함께 고친 설명 줄은 운영 글로 남는다.
    """
    repo, bare, base = site
    git(repo, "checkout", "-b", "deploy")
    auto = re.sub(r"\{\{ url_for\('static', filename=('[^']+')\) \}\}\?v=\w+", r"{{ asset_url(\1) }}", SITE["templates/page.html"])
    auto = auto.replace("옛 설명", "새 설명")
    switched = _commit(repo, {"templates/page.html": auto})
    for module in (compare, conflicts):
        monkeypatch.setattr(module, "SWITCH_BEFORE", base)
        monkeypatch.setattr(module, "SWITCH_AFTER", switched)
    assert conflicts.switch_edits(str(repo), "templates/page.html") == {(("{# 옛 설명 #}",), ("{# 새 설명 #}",))}
    assert conflicts.switch_edits(str(repo), "templates/없는 화면.html") == frozenset()
    feat = _commit(repo, {"static/css/a.css": "a{color:red}\n", "templates/page.html": auto.replace("옛 글", "새 글")})
    git(repo, "push", "origin", "deploy")
    asked: list[list[str]] = []

    def gh(_cwd: str, args: list[str]) -> subprocess.CompletedProcess[str]:
        asked.append(args)
        return subprocess.CompletedProcess(args, 0, "https://example/pr/1\n", "")

    (tmp_path / "wts").mkdir()
    assert promote.promote_own_commits(str(repo), [feat], worktree_parent=str(tmp_path / "wts"), gh_runner=gh) == 0
    refs = subprocess.check_output(["git", "for-each-ref", "--format=%(refname)", "refs/heads/promote/"], cwd=bare, text=True)
    (ref,) = refs.split()
    page = _show(bare, ref, "templates/page.html")
    value = re.search(r"all\.css'\) \}\}\?v=(\w+)", page).group(1)
    assert value > OLD and page == SITE["templates/page.html"].replace(OLD, value, 1).replace("옛 글", "새 글")
    assert _show(bare, ref, "static/css/all.css") == SITE["static/css/all.css"].replace(OLD, value, 1)
    assert "`%s`" % value in asked[0][asked[0].index("--body") + 1]
