"""TypeScript 빌드 결과(static/dist)를 부르는 템플릿과 빌드 설정이 서로 맞는지, 다시 빌드할 때를 제대로 아는지 본다."""
import os
import re
from pathlib import Path

import pytest

from tools.ops import build_frontend

ROOT = Path(__file__).resolve().parents[2]
DIST_TAG = re.compile(r"<script[^>]*asset_url\('dist/([\w-]+)\.js'\)[^>]*>")
VITE_ENTRY = re.compile(r"'([\w-]+)': '(frontend/[\w./-]+\.ts)'")


def _dist_tags() -> dict[str, str]:
    """템플릿이 부르는 빌드 파일 이름 → 그 script 태그."""
    tags = {}
    for path in (ROOT / "templates").rglob("*.html"):
        for match in DIST_TAG.finditer(path.read_text(encoding="utf-8")):
            tags[match.group(1)] = match.group(0)
    return tags


def test_every_dist_script_has_a_vite_entry_and_source():
    entries = dict(VITE_ENTRY.findall((ROOT / "vite.config.mjs").read_text(encoding="utf-8")))
    assert _dist_tags().keys() == entries.keys()
    assert [source for source in entries.values() if not (ROOT / source).is_file()] == []


def test_dist_scripts_load_as_modules():
    # 빌드 결과는 ES 모듈이다. type="module" 이 없으면 안의 이름이 전역으로 새어 다른 파일과 부딪친다.
    assert [tag for tag in _dist_tags().values() if 'type="module"' not in tag] == []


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
