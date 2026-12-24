"""TypeScript 빌드 결과(static/dist)를 부르는 템플릿과 빌드 설정이 서로 맞는지, 다시 빌드할 때를 제대로 아는지 본다."""
import os
import re
from pathlib import Path

import pytest

from tools.ops import build_frontend

ROOT = Path(__file__).resolve().parents[2]
DIST_TAG = re.compile(r"<(?:script|link)[^>]*asset_url\('dist/([\w.-]+)'\)[^>]*>")
VITE_GROUP = re.compile(r"^const (SHARED_SCRIPTS|SCREEN_SCRIPTS|STYLES) = \{\n(.*?)^\};", re.MULTILINE | re.DOTALL)
VITE_ENTRY = re.compile(r"'([\w.-]+)': '(frontend/[\w./-]+\.(?:ts|css))'")


def _vite_entries() -> dict[str, dict[str, str]]:
    """빌드 설정의 묶음 이름 → {빌드 파일 이름: 소스}."""
    config = (ROOT / "vite.config.mjs").read_text(encoding="utf-8")
    groups = {name: dict(VITE_ENTRY.findall(body)) for name, body in VITE_GROUP.findall(config)}
    return {name: {built if name == "STYLES" else f"{built}.js": source for built, source in entries.items()}
            for name, entries in groups.items()}


def _dist_tags() -> list[tuple[str, str]]:
    """템플릿이 부르는 빌드 파일 이름과 그 태그."""
    return [(match.group(1), match.group(0)) for path in (ROOT / "templates").rglob("*.html")
            for match in DIST_TAG.finditer(path.read_text(encoding="utf-8"))]


def _wrong_tags(tags: list[tuple[str, str]], entries: dict[str, dict[str, str]]) -> list[str]:
    """빌드 설정에 없는 파일을 부르거나, 묶음에 맞지 않게 싣는 태그."""
    def fits(name: str, tag: str) -> bool:
        module = 'type="module"' in tag
        if name in entries["SHARED_SCRIPTS"]:
            return module  # ES 모듈이라 type="module" 이 없으면 안의 이름이 전역으로 샌다
        if name in entries["SCREEN_SCRIPTS"]:
            return " defer" in tag and not module  # 모듈로 실으면 화면을 다시 열 때 돌지 않는다
        return name in entries["STYLES"] and 'rel="stylesheet"' in tag
    return [tag for name, tag in tags if not fits(name, tag)]


def test_every_dist_tag_matches_the_vite_config():
    entries = _vite_entries()
    assert _dist_tags(), "템플릿에서 빌드 파일을 부르는 태그를 하나도 찾지 못했다"
    assert _wrong_tags(_dist_tags(), entries) == []


def test_every_built_file_is_called_by_a_template():
    built = {name for group in _vite_entries().values() for name in group}
    assert built == {name for name, _ in _dist_tags()}


def test_every_vite_entry_has_a_source():
    entries = _vite_entries()
    assert sorted(entries) == ["SCREEN_SCRIPTS", "SHARED_SCRIPTS", "STYLES"]
    assert all(entries.values())
    assert [source for group in entries.values() for source in group.values() if not (ROOT / source).is_file()] == []


@pytest.mark.parametrize(("tag", "right"), [
    ("""<script src="{{ asset_url('dist/settlement.js') }}" defer></script>""", True),
    ("""<script type="module" src="{{ asset_url('dist/settlement.js') }}"></script>""", False),
    ("""<script src="{{ asset_url('dist/settlement.js') }}"></script>""", False),
    ("""<script src="{{ asset_url('dist/overlay-fab.js') }}" defer></script>""", False),
    ("""<link rel="stylesheet" href="{{ asset_url('dist/settlement.css') }}">""", True),
    ("""<link rel="stylesheet" href="{{ asset_url('dist/no-such.css') }}">""", False),
])
def test_wrong_tags_are_caught(tag: str, right: bool):
    found = [(match.group(1), match.group(0)) for match in DIST_TAG.finditer(tag)]
    assert len(found) == 1
    assert (_wrong_tags(found, _vite_entries()) == []) is right


def test_screen_scripts_run_again_when_loaded_twice():
    """화면 스크립트는 한 덩어리 보통 스크립트여야 셸이 다시 만들 때마다 돈다."""
    built = [ROOT / "static/dist" / name for name in _vite_entries()["SCREEN_SCRIPTS"]]
    if not all(path.is_file() for path in built):
        pytest.skip("화면 코드를 아직 빌드하지 않음: python tools/ops/build_frontend.py")
    for path in built:
        code = path.read_text(encoding="utf-8").strip()
        assert code.startswith('"use strict";'), path.name
        assert not re.search(r"(?:^|[;}])\s*(?:import\s*[\w{*\"'`]|export\s*[{*])", code), path.name


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """소스보다 나중에 빌드한 작은 프로젝트."""
    for name in (*build_frontend.CONFIG_FILES, "frontend/shell/a.ts"):
        _write(tmp_path / name, at=100)
    _write(tmp_path / build_frontend.INSTALLED_LOCK, at=200)
    _write(tmp_path / "static/dist/a.js", at=200)
    return tmp_path


def _write(path: Path, *, at: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")
    os.utime(path, (at, at))


def test_nothing_to_do_when_build_is_newer(project: Path):
    assert not build_frontend.needs_build(project)
    assert not build_frontend.needs_install(project)


@pytest.mark.parametrize("changed", ["frontend/shell/a.ts", "vite.config.mjs", "package-lock.json"])
def test_changed_source_or_config_needs_build(project: Path, changed: str):
    _write(project / changed, at=300)
    assert build_frontend.needs_build(project)
    assert build_frontend.needs_install(project) == (changed == "package-lock.json")


def test_missing_output_needs_build(project: Path):
    (project / "static/dist/a.js").unlink()
    assert build_frontend.needs_build(project)
