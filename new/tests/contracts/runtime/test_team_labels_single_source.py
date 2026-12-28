"""팀 이름 사본 금지 — 'CS' 키에 '…팀' 값을 가진 dict 는 옛 코드와 새 주문 구역에 하나씩뿐."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from foms.areas.order_rules.service.team_labels import TEAM_LABELS as NEW_TEAM_LABELS
from foms.services.orders.team_labels import TEAM_LABELS

ROOT = Path(__file__).resolve().parents[3]
#: 옛 코드의 정본과, 그것을 대신할 새 주문 구역의 정본. 옛 코드를 지울 때 첫 줄도 지운다.
CANON = (
    ROOT / "foms" / "services" / "orders" / "team_labels.py",
    ROOT / "foms" / "areas" / "order_rules" / "service" / "team_labels.py",
)


def _team_copy_hits(source: str) -> list[int]:
    hits: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Dict):
            continue
        for key, value in zip(node.keys, node.values):
            if (
                isinstance(key, ast.Constant) and key.value == "CS"
                and isinstance(value, ast.Constant) and isinstance(value.value, str)
                and value.value.endswith("팀")
            ):
                hits.append(node.lineno)
                break
    return hits


def test_no_team_label_copies_in_foms() -> None:
    found = [
        f"{path.relative_to(ROOT).as_posix()}:{line}"
        for path in sorted((ROOT / "foms").rglob("*.py"))
        if path not in CANON
        for line in _team_copy_hits(path.read_text(encoding="utf-8"))
    ]
    assert found == [], found


def test_old_and_new_names_are_the_same() -> None:
    assert NEW_TEAM_LABELS == TEAM_LABELS


def test_detector_catches_a_copy() -> None:
    assert _team_copy_hits('X = {"CS": "라홈팀", "SALES": "영업팀"}') == [1]


_OPTION_RE = re.compile(
    r'<option value="(CS|SALES|MEASURE|DRAWING|PRODUCTION|CONSTRUCTION|SHIPMENT)"[^>]*>\s*([^<]*팀)\s*</option>'
)


def _option_mismatches(html: str) -> list[tuple[str, str]]:
    return [(code, text.strip()) for code, text in _OPTION_RE.findall(html) if text.strip() != TEAM_LABELS[code]]


def test_template_team_options_match_canon() -> None:
    found = [
        f"{path.relative_to(ROOT).as_posix()}: {bad}"
        for path in sorted((ROOT / "templates").rglob("*.html"))
        for bad in _option_mismatches(path.read_text(encoding="utf-8"))
    ]
    assert found == [], found


def test_option_detector_catches_old_name() -> None:
    assert _option_mismatches('<option value="CS">라홈팀</option>') == [("CS", "라홈팀")]


def test_team_labels_table() -> None:
    assert TEAM_LABELS == {
        "CS": "CS팀", "SALES": "영업팀", "MEASURE": "실측팀", "DRAWING": "도면팀",
        "PRODUCTION": "생산팀", "CONSTRUCTION": "시공팀", "SHIPMENT": "출고팀",
    }


def test_js_has_no_team_labels_copy() -> None:
    src = (ROOT / "static" / "js" / "orders" / "erp-order-shared.js").read_text(encoding="utf-8")
    assert "ERP_TEAM_LABELS" not in src


_SCRIPT_COPY_RE = re.compile(r"""\bCS['"]?\s*:\s*['"`][^'"`\n]*팀['"`]""")


def _script_copy_hits(source: str) -> list[str]:
    """새 화면 스크립트에 적은 팀 이름 사본: 'CS' 키에 '…팀' 값을 주거나, 선택 칸 이름이 정본과 다른 곳."""
    return _SCRIPT_COPY_RE.findall(source) + [str(bad) for bad in _option_mismatches(source)]


def test_new_screen_scripts_have_no_team_labels_copy() -> None:
    scripts = sorted((ROOT / "frontend").rglob("*.ts*"))
    assert scripts, "새 화면 스크립트를 찾지 못했다"
    found = [
        f"{path.relative_to(ROOT).as_posix()}: {bad}"
        for path in scripts
        for bad in _script_copy_hits(path.read_text(encoding="utf-8"))
    ]
    assert found == [], found


def test_script_detector_catches_a_copy() -> None:
    assert _script_copy_hits("const TEAMS = { CS: 'CS팀', SALES: '영업팀' };")
    assert _script_copy_hits('const html = `<option value="CS">라홈팀</option>`;')
    assert not _script_copy_hits("const DONE = { CS: '완료' };")
