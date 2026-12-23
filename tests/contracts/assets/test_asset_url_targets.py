"""템플릿이 ``asset_url`` 로 부르는 파일이 정말 있는지, 주소의 번호가 파일 내용과 맞는지 본다.
거꾸로 어느 화면도 싣지 않는 CSS · JS 파일이 있는지도 본다.

화면을 열어 보는 시험이 없는 템플릿도 있어서, 글자로 적힌 경로를 여기서 모두 훑는다
(설계서 2026-12-23-asset-url-auto 4절). ``dist/`` 는 빌드해야 생기는 파일이라 뺀다.
"""
from __future__ import annotations

import re
from pathlib import Path

from flask import Flask

from foms.services.asset_urls import asset_url, clear_asset_url_cache
from tests.support.asset_urls import (
    ASSET_URL_PILOT_TEMPLATE,
    REPO_ROOT,
    STATIC_ROOT,
    css_bundle,
    expected_asset_version,
)

#: ``asset_url('…')`` · ``asset_version('…')`` 가운데 경로를 글자로 적은 것.
_RE_CALL = re.compile(r"asset_(?:url|version)\(\s*[\"'](?P<p>[^\"']+)[\"']\s*\)")
#: Jinja 주석만 지운다. HTML 주석 속 ``{{ asset_url(…) }}`` 는 서버가 그대로 실행한다.
_RE_JINJA_COMMENT = re.compile(r"\{#.*?#\}", re.S)
_SAMPLES = 8
#: 글자로 적힌 화면 파일 경로.
_RE_ASSET_PATH = re.compile(r"(?:css|js)/[\w./-]+\.(?:css|js)\b")
#: 설명글. 설명글에만 나온 파일은 싣는 것이 아니다.
_RE_NOTES = {
    ".html": re.compile(r"\{#.*?#\}|<!--.*?-->", re.S),
    ".css": re.compile(r"/\*.*?\*/", re.S),
    ".js": re.compile(r"/\*.*?\*/|(?:^|(?<=\s))//[^\n]*", re.S | re.M),
    ".py": re.compile(r'""".*?"""|(?:^|(?<=\s))#[^\n]*', re.S | re.M),
}
#: 레이아웃에 글자로 넣어 둔 스크립트의 사본이라 주소로는 싣지 않는 파일.
INLINE_COPIES = frozenset(f"js/runtime/{name}.js" for name in (
    "blueprint-viewer-global", "foms-pointer-hint-boot", "foms-screen-hint-boot", "foms-shell-mode-boot",
    "foms-theme-boot", "foms-viewport-hint-boot", "layout-head-init", "layout-scripts-chat", "layout-scripts-core"))


def called_paths(text: str) -> set[str]:
    """템플릿 글에 적힌 static 상대 경로들."""
    return {m.group("p") for m in _RE_CALL.finditer(_RE_JINJA_COMMENT.sub("", text))}


def missing_targets(templates: dict[str, str], static_root: Path) -> list[str]:
    """``templates`` 가 부르는데 ``static_root`` 에 없는 파일을 "경로 ← 템플릿" 꼴로."""
    return sorted(f"{path} ← {name}" for name, text in templates.items() for path in called_paths(text)
                  if not path.startswith("dist/") and not (static_root / path).is_file())


def mentioned_assets(name: str, text: str) -> set[str]:
    """``name`` 파일의 글이 설명글 밖에서 부르는 화면 파일들."""
    return set(_RE_ASSET_PATH.findall(_RE_NOTES[Path(name).suffix].sub("", text)))


def unloaded_assets(pages: dict[str, str], assets: dict[str, str]) -> list[str]:
    """``pages``(템플릿 · 파이썬)에서 시작해, 불린 파일이 또 부르는 것까지 따라가도 안 나오는 ``assets``."""
    todo = {path for name, text in pages.items() for path in mentioned_assets(name, text)}
    reached: set[str] = set()
    while todo:
        path = todo.pop()
        if path in assets and path not in reached:
            reached.add(path)
            todo |= mentioned_assets(path, assets[path])
    return sorted(set(assets) - reached)


def _texts(base: Path, root: Path, *suffixes: str) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
            for p in base.rglob("*") if p.suffix in suffixes and p.is_file()}


def _templates() -> dict[str, str]:
    return {p.relative_to(REPO_ROOT).as_posix(): p.read_text(encoding="utf-8")
            for p in (REPO_ROOT / "templates").rglob("*.html")}


def test_every_literal_asset_url_points_to_a_file() -> None:
    templates = _templates()
    assert called_paths((REPO_ROOT / ASSET_URL_PILOT_TEMPLATE).read_text(encoding="utf-8")), "경로를 하나도 못 읽었습니다."
    missing = missing_targets(templates, STATIC_ROOT)
    assert not missing, "asset_url 이 가리키는 파일이 없습니다(이 화면을 열면 오류가 납니다).\n" + "\n".join(missing)


def test_sampled_urls_carry_the_content_fingerprint() -> None:
    paths = sorted({p for text in _templates().values() for p in called_paths(text) if not p.startswith("dist/")})
    samples = paths[::max(1, len(paths) // _SAMPLES)]
    assert samples
    app = Flask("asset_url_targets", static_folder=str(STATIC_ROOT))
    app.config["TESTING"] = True
    clear_asset_url_cache()
    try:
        with app.test_request_context():
            for path in samples:
                assert asset_url(path) == f"/static/{path}?v={expected_asset_version(path)}"
    finally:
        clear_asset_url_cache()


def test_erp_pro_keeps_the_order_that_decides_which_rule_wins() -> None:
    """erp-pro 묶음은 아래에 실은 파일이 이긴다 — 번호 붙은 조각은 번호 차례로 오고, 본체가 맨 뒤다."""
    bundle = css_bundle("erp-pro")
    numbered = [rel for rel in bundle if re.search(r"/erp-pro/\d\d-", rel)]
    assert numbered and numbered == sorted(numbered) and bundle[0] == numbered[0]
    assert bundle[-1] == "css/foundation/erp-pro.css"


def test_every_css_and_js_file_is_loaded_somewhere() -> None:
    pages = _templates() | _texts(REPO_ROOT / "foms", REPO_ROOT, ".py")
    pages |= {p.name: p.read_text(encoding="utf-8") for p in REPO_ROOT.glob("*.py")}
    assets = _texts(STATIC_ROOT / "css", STATIC_ROOT, ".css") | _texts(STATIC_ROOT / "js", STATIC_ROOT, ".js")
    assert assets
    left = set(unloaded_assets(pages, assets))
    assert not left - INLINE_COPIES, (
        "어느 화면도 싣지 않는 파일입니다. 화면에 싣는 줄이 빠졌으면 넣고, 안 쓰는 파일이면 지웁니다.\n"
        + "\n".join(sorted(left - INLINE_COPIES)))
    assert not INLINE_COPIES - left, f"이제 화면이 싣거나 없어진 파일입니다. INLINE_COPIES 에서 뺍니다: {INLINE_COPIES - left}"


def test_unloaded_asset_judge() -> None:
    assets = {
        "js/a.js": "load('/static/js/b.js'); // js/note.js",
        "js/b.js": "", "js/note.js": "", "js/self.js": "var me = 'js/self.js';",
        "css/c.css": "/* js/note.js */",
    }
    pages = {
        "t.html": "{{ asset_url('js/a.js') }} {# js/note.js #} <!-- js/note.js -->",
        "m.py": "CSS = 'css/c.css'  # js/note.js",
    }
    assert unloaded_assets(pages, assets) == ["js/note.js", "js/self.js"]
    assert unloaded_assets(pages | {"t.html": ""}, assets) == ["js/a.js", "js/b.js", "js/note.js", "js/self.js"]


def test_missing_target_judge(tmp_path: Path) -> None:
    (tmp_path / "js").mkdir()
    (tmp_path / "js/a.js").write_bytes(b"1")
    text = "\n".join([
        "{{ asset_url('js/a.js') }} {{ asset_url(\"js/gone.js\") }} {{ asset_version('js/gone.css') }}",
        "{# {{ asset_url('js/note.js') }} #}",
        "<!-- {{ asset_url('js/html-note.js') }} -->",
        "{{ asset_url('dist/built.js') }} {{ asset_url(name) }}",
    ])
    assert missing_targets({"t.html": text}, tmp_path) == [
        "js/gone.css ← t.html", "js/gone.js ← t.html", "js/html-note.js ← t.html"]
