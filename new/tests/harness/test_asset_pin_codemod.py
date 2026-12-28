"""손 번호를 ``asset_url`` 로 바꾸는 도구(``tools/qa/asset_pin_codemod.py``)가 하는 일을 작은 저장소로 지킨다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tools.qa import asset_pin_audit, asset_pin_codemod

# 날짜 번호는 이어 붙여 만든다 — 손 번호를 막는 시험에 걸리지 않게.
OLD = "2026" + "0101" + "a"
NOTE = "2026" + "0101" + "b"
NEW = "2026" + "0102" + "c"


def _static(name: str, extra: str = "") -> str:
    return "{{ url_for('static', filename='" + name + "'" + extra + ") }}"


#: (바꾸기 전 줄, 바꾼 뒤 줄)
LINES = [
    (f"{{# <script src=\"{_static('js/a.js')}?v={NOTE}\"></script> #}}",) * 2,
    (f"<link rel=\"stylesheet\" href=\"{_static('css/bundle.css')}?v={OLD}\">",
     "{% include 'partials/shared/css_bundles/bundle.html' %}"),
    (f"<script src=\"{_static('js/a.js')}?v={OLD}\"></script>",
     "<script src=\"{{ asset_url('js/a.js') }}\"></script>"),
    (f"<script src=\"{_static('js/b.js', f', v={chr(39)}{OLD}{chr(39)}')}\"></script>",
     "<script src=\"{{ asset_url('js/b.js') }}\"></script>"),
    (f"<link rel=\"manifest\" href=\"{_static('manifest.json', f', v={chr(39)}{OLD}{chr(39)}')}\">",) * 2,
    (f"<script>load('/static/js/c.js?v={OLD}')</script>", "<script>load('{{ asset_url('js/c.js') }}')</script>"),
    (f"<script src=\"{_static('js/d.js')}\"></script>", "<script src=\"{{ asset_url('js/d.js') }}\"></script>"),
    (f"<img src=\"{_static('img/logo.png')}\">",) * 2,
    (f"<script src=\"{_static('vendor/three-0.1/t.js')}\"></script>",) * 2,
    (f"{{% set JS_V = '{OLD}' %}}", None),
    (f"<script src=\"{_static('js/e.js')}?v={{{{ JS_V }}}}\"></script>",
     "<script src=\"{{ asset_url('js/e.js') }}\"></script>"),
    (f"<script src=\"{_static('js/entry.js')}?v={OLD}\"></script>",
     "{% include 'partials/shared/js_chains/entry.html' %}<script src=\"{{ asset_url('js/entry.js') }}\"></script>"),
    ("<script src=\"{{ asset_url('js/a.js') }}\"></script>",) * 2,
]

ENTRY = ("(function () {\n  var MEAS_JS_V = '" + OLD + "';\n  var CHAIN = [\n    // 먼저 싣는다\n"
         "    '/static/js/a.js?v=' + MEAS_JS_V,\n    '/static/js/b.js?v=" + OLD + "',\n  ];\n})();\n")

FILES = {
    "templates/page.html": "".join(old + "\n" for old, _ in LINES),
    "static/css/bundle.css": f"@import url('./child.css?v={OLD}');\n",
    "static/css/child.css": f".a {{ background: url('../img/logo.png?v={OLD}'); }}\n",
    "static/js/entry.js": ENTRY,
    "static/manifest.json": f'{{"src": "/static/img/logo.png?v={OLD}"}}\n',
    "tests/test_x.py": f'URL = "a.js?v={OLD}"\n',
    **{f"static/js/{n}.js": "1;\n" for n in "abcde"},
    "static/img/logo.png": "png",
    "static/vendor/three-0.1/t.js": "1;\n",
}


def _build(root: Path) -> Path:
    for rel, text in FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    return root


def _snapshot(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): p.read_bytes().decode("utf-8") for p in root.rglob("*") if p.is_file()}


def _run(root: Path, *options: str) -> int:
    return asset_pin_codemod.main([str(root), *options])


def test_each_template_form_is_converted(tmp_path: Path) -> None:
    assert _run(_build(tmp_path), "--write", "--with-unversioned") == 0
    after = _snapshot(tmp_path)
    assert after["templates/page.html"] == "".join(new + "\r\n" for _, new in LINES if new is not None)
    assert "static/css/bundle.css" not in after  # 목록뿐인 묶음은 지운다
    assert "asset_url('css/child.css')" in after["templates/partials/shared/css_bundles/bundle.html"]
    chain = after["templates/partials/shared/js_chains/entry.html"]
    assert chain.index("asset_url('js/a.js')") < chain.index("asset_url('js/b.js')")
    assert "?v=" not in after["static/js/entry.js"] and "MEAS_JS_V" not in after["static/js/entry.js"]
    for rel in ("static/manifest.json", "static/css/child.css", "tests/test_x.py"):
        assert after[rel] == FILES[rel].replace("\n", "\r\n")


def test_without_the_option_bare_addresses_stay(tmp_path: Path) -> None:
    assert _run(_build(tmp_path), "--write") == 0
    assert LINES[6][0] in _snapshot(tmp_path)["templates/page.html"]


def test_check_counts_and_second_run_changes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    before = _snapshot(_build(tmp_path))
    assert _run(tmp_path, "--check", "--with-unversioned") == 1
    assert _snapshot(tmp_path) == before
    assert f"    1  {asset_pin_audit.LEFT_CSS_URL}" in capsys.readouterr().out
    assert _run(tmp_path, "--write", "--with-unversioned") == 0
    assert _run(tmp_path, "--check", "--with-unversioned") == 0
    assert "바뀌는 파일 0개" in capsys.readouterr().out


def test_bump_all_changes_only_the_numbers(tmp_path: Path) -> None:
    before = _snapshot(_build(tmp_path))
    assert _run(tmp_path, "--bump-all", NEW) == 0
    assert _snapshot(tmp_path) == before
    assert _run(tmp_path, "--bump-all", NEW, "--write") == 0
    untouched = ("static/manifest.json", "tests/test_x.py")
    assert _snapshot(tmp_path) == {rel: text if rel in untouched else text.replace(OLD, NEW) for rel, text in before.items()}


@pytest.mark.parametrize("options", [["--bump-all", "1234"], ["--skip", "html"], ["--bump-all", "--check"], ["--없는것"]])
def test_wrong_command_exits_with_2(tmp_path: Path, options: list[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        _run(_build(tmp_path), *options)
    assert stop.value.code == 2
