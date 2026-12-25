"""바깥 파일 선반(tools/qa/cdn_shelf.py)을 시험한다. 인터넷 없이 돌도록 꾸러미는 가짜로 만든다.

선반에서 파일이 하나 빠지면 옛 화면과 새 화면이 똑같이 꾸밈 없이 그려져 '같음'이 나온다. 그래서 빠진 것을 말하는지가 핵심이다.
"""
from __future__ import annotations

import base64
import hashlib
import io
import tarfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from tools.qa import cdn_shelf, fixture_browser, mockup_compare, same_styles, stage_same
from tools.qa.mockup_extract import make_context

BASE = "http://127.0.0.1:1"
JSDELIVR = "https://cdn.jsdelivr.net"
ICONS = "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css"
FONTS = f"{JSDELIVR}/gh/orioncactus/pretendard@v1.3.9"
BOOTSTRAP = f"{JSDELIVR}/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
ORT = f"{JSDELIVR}/npm/onnxruntime-web@1.30.0/dist/"

PACKAGES = {
    "bootstrap@5.3.3": {"dist/css/bootstrap.min.css": b"a{b:url(data:image/png;base64,AA)}"},
    "@fortawesome/fontawesome-free@6.4.0": {
        "css/all.min.css": b'@font-face{src:url("../webfonts/fa.woff2?v=1#x")}', "webfonts/fa.woff2": b"FA"},
    "pretendard@1.3.9": {
        "dist/web/variable/pretendardvariable-dynamic-subset.css":
            b"/* p */\n@font-face {\n\tsrc: url(./woff2-dynamic-subset/P.0.woff2);\n}\n",
        "dist/web/variable/woff2-dynamic-subset/P.0.woff2": b"P0"},
    "onnxruntime-web@1.30.0": {f"dist/{name}": name.encode() for name in cdn_shelf.FOLDER_FILES["onnxruntime-web"]},
}
PAGE = f"""<link href="{BOOTSTRAP}" rel="stylesheet">
<link href="{FONTS}/dist/web/variable/pretendardvariable-dynamic-subset.min.css" rel="stylesheet">
<link href="//cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css" rel="stylesheet">
<link rel="preconnect" href="https://cdn.jsdelivr.net">
"""
SCRIPT = f"""var VERSION = '1.30.0';
var DIR = '{JSDELIVR}/npm/onnxruntime-web@' + VERSION + '/dist/';
"""
ESCAPED = f'<iframe srcdoc="&lt;link href=&quot;{ICONS}&quot;&gt;&lt;link>"></iframe>'
MOCKUP = ESCAPED + '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR">'


def repository(root: Path, pages: dict[str, str]) -> Path:
    for name, text in pages.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


def fetcher(packages: dict[str, dict[str, bytes]], asked: list[str] | None = None) -> cdn_shelf.Fetch:
    def fetch(spec: str, into: Path) -> Path:
        if asked is not None:
            asked.append(spec)
        if spec not in packages:
            raise RuntimeError("없는 꾸러미")
        with tarfile.open(into / "packed.tgz", "w:gz") as packed:
            for name, body in packages[spec].items():
                entry = tarfile.TarInfo(f"package/{name}")
                entry.size = len(body)
                packed.addfile(entry, io.BytesIO(body))
        return into / "packed.tgz"

    return fetch


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return repository(tmp_path / "repo", {
        "templates/page.html": PAGE, "static/js/ai.js": SCRIPT, "docs/mock.html": MOCKUP,
        "static/dist/built.js": f"'{JSDELIVR}/npm/left-out@1.0.0/x.js'"})


@pytest.fixture
def shelf(tmp_path: Path, root: Path) -> Path:
    folder = tmp_path / "shelf"
    assert cdn_shelf.fill(folder, root, fetcher(PACKAGES)) == 0
    return folder


def held(folder: Path, url: str) -> bytes:
    found = cdn_shelf.shelved(url, folder)
    assert found, url
    return found[0]


class Route:
    """브라우저가 붙잡은 요청 하나. 무엇을 했는지만 적어 둔다."""

    def __init__(self, url: str) -> None:
        self.request = SimpleNamespace(url=url, method="GET", resource_type="stylesheet", headers={})
        self.done = ""
        self.sent: dict[str, Any] = {}

    def fulfill(self, **kwargs: Any) -> None:
        self.done, self.sent = "선반", kwargs

    def continue_(self, **kwargs: Any) -> None:
        self.done = "내보냄"

    def abort(self) -> None:
        self.done = "막음"


def test_addresses_are_read_from_screen_files(root: Path) -> None:
    assert cdn_shelf.addresses(root) == sorted(
        [BOOTSTRAP, ICONS, f"{FONTS}/dist/web/variable/pretendardvariable-dynamic-subset.min.css", ORT])


def test_every_address_in_this_repository_is_known() -> None:
    """빨개지면 새 바깥 주소가 생긴 것이다. `cdn_shelf.py` 에 그 주소를 npm 의 어디서 받는지 적는다."""
    found = cdn_shelf.addresses()
    assert found
    assert [url for url in found if not cdn_shelf.files_of(url)] == []


def test_fill_keeps_what_stylesheets_and_folder_addresses_call(shelf: Path) -> None:
    assert held(shelf, BOOTSTRAP) == PACKAGES["bootstrap@5.3.3"]["dist/css/bootstrap.min.css"]
    assert held(shelf, ICONS.replace("css/all.min.css", "webfonts/fa.woff2")) == b"FA"
    for name in cdn_shelf.FOLDER_FILES["onnxruntime-web"]:
        assert held(shelf, ORT + name) == name.encode()


def test_repository_stylesheet_points_at_the_font_pieces(shelf: Path) -> None:
    """저장소 맨 위의 CSS 는 꾸러미의 것과 글꼴 자리가 다르다. CDN 과 같은 자리를 가리켜야 조각이 받아진다."""
    piece = "packages/pretendard/dist/web/variable/woff2-dynamic-subset/P.0.woff2"
    css = held(shelf, f"{FONTS}/dist/web/variable/pretendardvariable-dynamic-subset.min.css")
    before, after = cdn_shelf.REBUILT["1.3.9", "dist/web/variable/pretendardvariable-dynamic-subset.min.css"]
    assert css == before + f"@font-face{{src:url(../../../{piece})}}".encode() + after
    assert held(shelf, f"{FONTS}/{piece}") == b"P0"


def test_filled_shelf_is_left_alone(shelf: Path, root: Path) -> None:
    asked: list[str] = []
    assert cdn_shelf.fill(shelf, root, fetcher(PACKAGES, asked)) == 0
    assert asked == []
    repository(root, {"templates/more.html": f'<script src="{JSDELIVR}/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css.map">'})
    assert cdn_shelf.fill(shelf, root, fetcher(PACKAGES, asked)) == 1
    assert asked


def test_fill_refuses_a_file_the_integrity_tag_would_drop(shelf: Path, root: Path,
                                                          capsys: pytest.CaptureFixture[str]) -> None:
    """한 바이트만 달라도 브라우저는 파일을 버리고, 견주는 두 화면이 함께 꾸밈 없이 그려진다."""
    def tag(body: bytes) -> str:
        value = base64.b64encode(hashlib.sha384(body).digest()).decode()
        return f'<link href="{BOOTSTRAP}"\n      rel="stylesheet" integrity="sha384-{value}">'

    repository(root, {"templates/page.html": PAGE + tag(held(shelf, BOOTSTRAP))})
    assert cdn_shelf.fill(shelf, root, fetcher(PACKAGES)) == 0
    repository(root, {"templates/page.html": PAGE + tag(b"other")})
    assert cdn_shelf.fill(shelf, root, fetcher(PACKAGES)) == 1
    assert f"integrity 값과 다름 {BOOTSTRAP}" in capsys.readouterr().out
    assert not (shelf / cdn_shelf.FILLED).exists()


@pytest.mark.parametrize("address", [
    f"{JSDELIVR}/npm/nowhere@1.0.0/a.js",
    f"{JSDELIVR}/npm/bootstrap@5.3.3/dist/css/gone.css",
    f"{JSDELIVR}/npm/bootstrap/dist/js/bootstrap.min.js",
    "https://cdnjs.cloudflare.com/ajax/libs/jquery/3.7.1/jquery.min.js",
    "https://fonts.googleapis.com/css2?family=Noto+Sans+KR",
])
def test_fill_names_what_it_could_not_find(tmp_path: Path, address: str, capsys: pytest.CaptureFixture[str]) -> None:
    folder = tmp_path / "shelf"
    root = repository(tmp_path / "repo", {"templates/page.html": f'<script src="{address}"></script>'})
    assert cdn_shelf.fill(folder, root, fetcher(PACKAGES)) == 1
    assert f"못 찾음 {address.split('?')[0]}" in capsys.readouterr().out
    assert not (folder / cdn_shelf.FILLED).exists()


def test_package_cannot_write_outside_its_folder(tmp_path: Path) -> None:
    packages = {"bootstrap@5.3.3": {"dist/css/bootstrap.min.css": b"a{}", "../../../escaped.txt": b"x"}}
    root = repository(tmp_path / "repo", {"templates/page.html": PAGE.splitlines()[0]})
    assert cdn_shelf.fill(tmp_path / "shelf", root, fetcher(packages)) == 1
    assert not list(tmp_path.rglob("escaped.txt"))


def test_shelf_answers_with_type_and_open_headers(shelf: Path) -> None:
    _, headers = cdn_shelf.shelved(ICONS.replace("css/all.min.css", "webfonts/fa.woff2"), shelf)
    assert headers["content-type"] == "font/woff2"
    assert headers["access-control-allow-origin"] == "*"
    assert cdn_shelf.shelved(BOOTSTRAP + "?v=2", shelf)[1]["content-type"].startswith("text/css")
    (shelf.parent / "secret.txt").write_text("x", encoding="utf-8")
    for outside in (f"{JSDELIVR}/../../secret.txt", f"{BASE}/static/a.css", f"{JSDELIVR}/npm/gone@1.0.0/a.js"):
        assert cdn_shelf.shelved(outside, shelf) is None


def through_stage_same(route: Route) -> None:
    browser = MagicMock()
    stage_same.open_page(browser, SimpleNamespace(base=BASE, cookies={}), next(iter(stage_same.VIEWS)),
                         "2026-01-05T09:00:00", [])
    handler = browser.new_context.return_value.new_page.return_value.route.call_args.args[1]
    handler(route)


HOOKS = {
    "fixture_browser": lambda route: fixture_browser._let_through(route, BASE),
    "same_styles": lambda route: same_styles.Browser._route(SimpleNamespace(base=BASE), route, 0),
    "mockup_compare": mockup_compare._outside,
    "stage_same": through_stage_same,
    "other": cdn_shelf.send,
}


@pytest.mark.parametrize("name", HOOKS)
def test_comparison_tools_serve_from_the_shelf_only_when_it_is_set(
        name: str, shelf: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(cdn_shelf.ENV, raising=False)
    plain = Route(BOOTSTRAP)
    HOOKS[name](plain)
    assert plain.done == "내보냄"

    monkeypatch.setenv(cdn_shelf.ENV, str(shelf))
    route = Route(BOOTSTRAP)
    HOOKS[name](route)
    assert (route.done, route.sent["status"], route.sent["body"]) == ("선반", 200, held(shelf, BOOTSTRAP))


def test_missing_file_is_named_and_sent_on(shelf: Path, monkeypatch: pytest.MonkeyPatch,
                                           capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv(cdn_shelf.ENV, str(shelf))
    route = Route(f"{JSDELIVR}/npm/gone@1.0.0/a.js")
    cdn_shelf.send(route)
    assert route.done == "내보냄"
    assert route.request.url in capsys.readouterr().err


@pytest.mark.parametrize("folder, wired", [("", False), ("shelf", True)])
def test_new_browsers_use_the_shelf(folder: str, wired: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    """시안 열기처럼 요청을 따로 가로채지 않는 곳은 브라우저를 만들 때 이어 둔 것만 믿는다."""
    monkeypatch.setenv(cdn_shelf.ENV, folder)
    context = make_context(MagicMock(), "pc")
    assert context.route.called is wired
    if wired:
        assert context.route.call_args.args == (cdn_shelf.ADDRESS, cdn_shelf.send)


def reals(folder: Path) -> dict[str, bytes]:
    """선반에 있는 그대로를 진짜 CDN 인 것처럼 돌려준다."""
    return {f"https://{path.relative_to(folder).as_posix()}": path.read_bytes()
            for host in cdn_shelf.HOSTS for path in (folder / host).rglob("*") if path.is_file()}


@pytest.mark.parametrize("url, changed, code", [
    (BOOTSTRAP, lambda body: body, 0),
    (BOOTSTRAP, lambda body: body + b"\n", 1),
    (ORT + "ort.wasm.min.js", lambda body: body.replace(b".", b","), 1),
])
def test_check_tells_how_the_real_file_differs(shelf: Path, url: str, changed: Any, code: int,
                                               capsys: pytest.CaptureFixture[str]) -> None:
    real = reals(shelf)
    real[url] = changed(real[url])
    assert cdn_shelf.check(shelf, real.__getitem__) == code
    said = capsys.readouterr().out
    assert f"다름 {code}" in said
    assert (f"다름 {url}" in said) is bool(code)


def test_check_fails_when_the_real_file_cannot_be_read(shelf: Path, tmp_path: Path) -> None:
    def refused(url: str) -> bytes:
        raise OSError("403")

    assert cdn_shelf.check(shelf, refused) == 1
    assert cdn_shelf.check(tmp_path / "empty", refused) == 1
