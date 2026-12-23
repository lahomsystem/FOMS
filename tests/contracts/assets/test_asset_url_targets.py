"""템플릿이 ``asset_url`` 로 부르는 파일이 정말 있는지, 주소의 번호가 파일 내용과 맞는지 본다.

화면을 열어 보는 시험이 없는 템플릿도 있어서, 글자로 적힌 경로를 여기서 모두 훑는다
(설계서 2026-12-23-asset-url-auto 4절). ``dist/`` 는 빌드해야 생기는 파일이라 뺀다.
"""
from __future__ import annotations

import re
from pathlib import Path

from flask import Flask

from foms.services.asset_urls import asset_url, clear_asset_url_cache
from tests.support.asset_urls import ASSET_URL_PILOT_TEMPLATE, REPO_ROOT, STATIC_ROOT, expected_asset_version

#: ``asset_url('…')`` · ``asset_version('…')`` 가운데 경로를 글자로 적은 것.
_RE_CALL = re.compile(r"asset_(?:url|version)\(\s*[\"'](?P<p>[^\"']+)[\"']\s*\)")
#: Jinja 주석만 지운다. HTML 주석 속 ``{{ asset_url(…) }}`` 는 서버가 그대로 실행한다.
_RE_JINJA_COMMENT = re.compile(r"\{#.*?#\}", re.S)
_SAMPLES = 8


def called_paths(text: str) -> set[str]:
    """템플릿 글에 적힌 static 상대 경로들."""
    return {m.group("p") for m in _RE_CALL.finditer(_RE_JINJA_COMMENT.sub("", text))}


def missing_targets(templates: dict[str, str], static_root: Path) -> list[str]:
    """``templates`` 가 부르는데 ``static_root`` 에 없는 파일을 "경로 ← 템플릿" 꼴로."""
    return sorted(f"{path} ← {name}" for name, text in templates.items() for path in called_paths(text)
                  if not path.startswith("dist/") and not (static_root / path).is_file())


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
