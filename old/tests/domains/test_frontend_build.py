"""TypeScript 빌드 결과(static/dist)를 부르는 템플릿과 빌드 설정이 서로 맞는지, 다시 빌드할 때를 제대로 아는지 본다."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tools.ops import build_frontend

ROOT = Path(__file__).resolve().parents[2]
DIST_TAG = re.compile(r"<(?:script|link)[^>]*asset_url\('dist/([\w.-]+)'\)[^>]*>")
DIST_ADDRESS = re.compile(r"asset_url\('dist/([\w.-]+)'\)")
GROUPS = ("shared", "screens", "styles")
# 빌드 설정의 표 읽기와 이름 검사만 부른다. argv[1] 은 표를 둔 폴더다.
CHECK_TABLES = ("import { checkNames, readEntries } from './vite.config.mjs';"
                "try { checkNames(readEntries(process.argv[1])); } catch (e) { console.log(e.message); process.exit(1); }")


def _vite_entries() -> dict[str, dict[str, str]]:
    """빌드 표의 칸 → {빌드 파일 이름: 소스}. 표는 frontend/<폴더>/entries.json 이다."""
    groups: dict[str, dict[str, str]] = {group: {} for group in GROUPS}
    for table in sorted((ROOT / "frontend").glob("*/entries.json")):
        for group, files in json.loads(table.read_text(encoding="utf-8")).items():
            for name, file in files.items():
                built = name if group == "styles" else f"{name}.js"
                groups[group][built] = f"frontend/{table.parent.name}/{file}"
    return groups


def _dist_tags() -> list[tuple[str, str]]:
    """템플릿이 부르는 빌드 파일 이름과 그 태그."""
    return [(match.group(1), match.group(0)) for path in (ROOT / "templates").rglob("*.html")
            for match in DIST_TAG.finditer(path.read_text(encoding="utf-8"))]


def _chain_files() -> set[str]:
    """차례로 싣는 파일 목록(js_chains)이 부르는 빌드 파일 이름. 이 목록에는 태그 없이 주소만 있다."""
    lists = (ROOT / "templates/partials/shared/js_chains").glob("*.html")
    return {name for path in lists for name in DIST_ADDRESS.findall(path.read_text(encoding="utf-8"))}


def _wrong_tags(tags: list[tuple[str, str]], entries: dict[str, dict[str, str]]) -> list[str]:
    """빌드 설정에 없는 파일을 부르거나, 묶음에 맞지 않게 싣는 태그."""
    def fits(name: str, tag: str) -> bool:
        module = 'type="module"' in tag
        if name in entries["shared"]:
            return module  # ES 모듈이라 type="module" 이 없으면 안의 이름이 전역으로 샌다
        if name in entries["screens"]:
            return " defer" in tag and not module  # 모듈로 실으면 화면을 다시 열 때 돌지 않는다
        return name in entries["styles"] and 'rel="stylesheet"' in tag
    return [tag for name, tag in tags if not fits(name, tag)]


def test_every_dist_tag_matches_the_vite_config():
    entries = _vite_entries()
    assert _dist_tags(), "템플릿에서 빌드 파일을 부르는 태그를 하나도 찾지 못했다"
    assert _wrong_tags(_dist_tags(), entries) == []


def test_every_built_file_is_called_by_a_template():
    """늦게 받는 파일은 태그 없이 `data-…` 칸에 주소만 적으므로 주소로 센다."""
    built = {name for group in _vite_entries().values() for name in group}
    called = {name for path in (ROOT / "templates").rglob("*.html")
              for name in DIST_ADDRESS.findall(path.read_text(encoding="utf-8"))}
    assert built == called


def test_chain_files_are_plain_scripts():
    """목록의 파일은 보통 <script> 로 실린다. 모듈로 만든 파일을 넣으면 안의 이름이 전역으로 샌다."""
    assert _chain_files() <= set(_vite_entries()["screens"])


def test_every_vite_entry_has_a_source():
    entries = _vite_entries()
    assert sorted(entries) == sorted(GROUPS)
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
    built = [ROOT / "static/dist" / name for name in _vite_entries()["screens"]]
    if not all(path.is_file() for path in built):
        pytest.skip("화면 코드를 아직 빌드하지 않음: python tools/ops/build_frontend.py")
    for path in built:
        code = path.read_text(encoding="utf-8").strip()
        assert code.startswith('"use strict";'), path.name
        assert not re.search(r"(?:^|[;}])\s*(?:import\s*[\w{*\"'`]|export\s*[{*])", code), path.name


def _check_tables(root: Path, tables: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """root 에 표와 소스를 만들고, 빌드가 쓰는 검사를 node 로 돌린다."""
    node = shutil.which("node")
    if node is None or not (ROOT / "node_modules/vite").is_dir():
        pytest.skip("node 나 화면 패키지가 없음: npm ci")
    for folder, table in tables.items():
        _write(root / "frontend" / folder / "main.ts", at=100)
        (root / "frontend" / folder / "entries.json").write_text(table, encoding="utf-8")
    return subprocess.run([node, "--input-type=module", "-e", CHECK_TABLES, str(root)],
                          cwd=ROOT, capture_output=True, encoding="utf-8")


def test_right_tables_pass(tmp_path: Path):
    result = _check_tables(tmp_path, {
        "shell": '{"shared": {"overlay-fab": "main.ts"}}',
        "my_tasks": '{"screens": {"my-tasks": "main.ts", "my-tasks-desk": "main.ts"}}',
    })
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(("tables", "reason"), [
    ({"my": '{"screens": {"my-tasks": "main.ts"}}', "my_tasks": '{"shared": {"my-tasks": "main.ts"}}'}, "겹칩니다"),
    ({"completion": '{"screens": {"settlement": "main.ts"}}'}, "시작해야 합니다"),
    ({"completion": '{"screens": {"completionist": "main.ts"}}'}, "시작해야 합니다"),
    ({"completion": '{"screens": {"completion": "no-such.ts"}}'}, "없습니다"),
    ({"completion": '{"screen": {"completion": "main.ts"}}'}, "모르는 칸"),
])
def test_wrong_tables_stop_the_build(tmp_path: Path, tables: dict[str, str], reason: str):
    result = _check_tables(tmp_path, tables)
    assert result.returncode == 1, result.stdout + result.stderr
    assert reason in result.stdout


def _build(root: Path, files: dict[str, str]) -> Path:
    """root/frontend 에 파일을 만들고 진짜로 빌드한 결과 폴더."""
    node = shutil.which("node")
    vite = ROOT / "node_modules/vite/bin/vite.js"
    if node is None or not vite.is_file():
        pytest.skip("node 나 화면 패키지가 없음: npm ci")
    for name, text in files.items():
        (root / "frontend" / name).parent.mkdir(parents=True, exist_ok=True)
        (root / "frontend" / name).write_text(text, encoding="utf-8")
    result = subprocess.run([node, str(vite), "build", "--config", str(ROOT / "vite.config.mjs")],
                            cwd=root, capture_output=True, encoding="utf-8", timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    return root / "static/dist"


def test_a_picture_in_css_points_at_the_built_file(tmp_path: Path):
    """CSS 가 부르는 그림은 빌드 폴더의 주소로 적히고, 그 파일이 거기 있어야 한다."""
    picture = "x" * 5000  # 4KB 보다 작으면 파일로 내지 않고 CSS 안에 넣는다
    built = _build(tmp_path, {
        "one/entries.json": '{"shared": {"one": "main.ts"}, "styles": {"one.css": "a.css"}}', "one/main.ts": "console.log(1);\n",
        "one/a.css": '.one { background: url("./img/sky.webp?v=20251001"); }\n', "one/img/sky.webp": picture})
    urls = re.findall(r"url\([\"']?([^\"')]+)", (built / "one.css").read_text(encoding="utf-8"))
    assert urls == ["/static/dist/sky.webp?v=20251001"]
    assert (built / "sky.webp").read_text(encoding="utf-8") == picture


def test_shared_helper_does_not_become_a_second_file(tmp_path: Path):
    """두 구역이 같은 도우미를 써도 조각 파일이 생기지 않아야 한다. 배포 중인 옛 서버에는 그 파일이 없다."""
    files = {"shell/help.ts": "export const help = (name: string) => console.log('help', name, 'x'.repeat(9));\n"}
    for area in ("one", "two"):
        files[f"{area}/entries.json"] = json.dumps({
            "shared": {area: "main.ts"}, "screens": {f"{area}-screen": "screen.ts"}, "styles": {f"{area}.css": "a.css"}})
        files[f"{area}/main.ts"] = f"import {{ help }} from '../shell/help';\nhelp('{area}');\n"
        files[f"{area}/screen.ts"] = "void import('../shell/help').then(({ help }) => help('later'));\n"
        files[f"{area}/a.css"] = f".{area} {{ color: red; }}\n"  # 내용이 똑같은 CSS 는 Vite 가 하나만 낸다
    built = _build(tmp_path, files)
    assert sorted(path.relative_to(built).as_posix() for path in built.rglob("*") if path.is_file()) == [
        "one-screen.js", "one.css", "one.js", "two-screen.js", "two.css", "two.js"]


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
