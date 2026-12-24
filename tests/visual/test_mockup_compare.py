"""U5b 시안 비교 명령 시험 — 자기 자신 · 정답표(일부러 틀린 사본) · 빈 화면.

브라우저(Playwright chromium)가 필요하다. 설치 시공비 시안은 실제 파일(docs/design/mockups)을 쓴다.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from tools.qa import mockup_compare as mc
from tools.qa import mockup_diff as md

ROOT = Path(__file__).resolve().parents[2]
PAY = ROOT / "docs/design/mockups/settlement-installer-pay.html"
ADD_STATE = "② 추가 금액 넣기"
ADD_SCOPE = "추가 금액 넣기"


def _self_args(out: Path, *extra: str) -> list[str]:
    return ["--mockup", str(PAY), "--mock-state", ADD_STATE, "--url", str(PAY), "--state", ADD_STATE,
            "--scope", ADD_SCOPE, "--viewport", "pc", "--out", str(out), *extra]


def _report(out: Path) -> dict:
    return json.loads((out / "report.json").read_text(encoding="utf-8"))


def test_mockup_against_itself_is_same(tmp_path: Path) -> None:
    """① 시안을 자기 자신과 견주면 끝 코드 0, 그림 · 보고서가 다 남는다."""
    assert mc.main(_self_args(tmp_path)) == mc.SAME
    rep = _report(tmp_path)
    assert rep["code"] == 0 and rep["rows"], rep
    assert all(r["verdict"] == md.SAME for r in rep["rows"])
    assert any(r["item"] == "button '추가 금액 넣기'" and r["mock"] == "L424" for r in rep["rows"])
    for name in ("report.md", "side_by_side.png", "crops/mock-scope.png", "crops/real-scope.png"):
        assert (tmp_path / name).is_file(), name
    assert "## 쓰지 않을 낱말" in (tmp_path / "report.md").read_text(encoding="utf-8")


# 일부러 틀리게 만든 사본: (바꿀 글, 바꾼 글) 과 정답(다르게 나와야 하는 항목).
MUTATIONS = [
    ("</head>", "<style>#addOk{background:#d92d20 !important}"
                "label[for=addItem]{color:#c81e1e !important}#addTitle{font-weight:400 !important}</style></head>"),
    ('<label for="addMemo">메모</label>', '<label for="addMemo">메모 적기</label>'),
    ('<footer><button class="btn" data-close>취소</button><button class="btn pri" id="addOk">',
     '<footer><button class="btn pri" id="addOk">'),
]
TRUTH = {
    "button '추가 금액 넣기'": "바탕색",
    "label '항목'": "글자색",
    "heading '추가 금액 넣기'": "굵기",
    "label '메모'": md.MISSING,
    "label '메모 적기'": md.EXTRA,
    "button '취소'": md.MISSING,
}


def _mutated_copy(tmp: Path) -> Path:
    text = PAY.read_text(encoding="utf-8")
    for old, new in MUTATIONS:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    for f in PAY.parent.glob("_*.css"):
        shutil.copy(f, tmp / f.name)
    dst = tmp / "mutated.html"
    dst.write_text(text, encoding="utf-8")
    return dst


def test_truth_table_catches_every_change_with_few_false_alarms(tmp_path: Path) -> None:
    """② 정답표: 바꾼 것은 하나도 놓치지 않고(놓침 0), 안 바꾼 곳을 다르다고 하는 것은 10% 이하."""
    real = _mutated_copy(tmp_path)
    out = tmp_path / "out"
    args = _self_args(out)
    args[args.index("--url") + 1] = str(real)
    assert mc.main(args) == mc.DIFF
    rows = {r["item"]: r for r in _report(out)["rows"]}
    for item, want in TRUTH.items():
        assert item in rows, f"놓침: {item} — 보고서 줄 {sorted(rows)}"
        verdict = rows[item]["verdict"]
        assert verdict == want or (verdict.startswith(md.DIFF_PREFIX) and want in verdict), (item, verdict)
    false = [i for i, r in rows.items() if i not in TRUTH and r["verdict"] != md.SAME]
    assert len(false) <= 0.10 * len(rows), f"헛다름 {len(false)}/{len(rows)}: {false}"


def test_empty_table_is_code_3(tmp_path: Path) -> None:
    """③ 실제 표에 자료 줄이 하나도 없으면 끝 코드 3."""
    mock, real = tmp_path / "mock.html", tmp_path / "real.html"
    page = ('<!doctype html><html><head><meta charset="utf-8"></head><body><section><h2>주문 목록</h2>'
            "<table><thead><tr><th>주문</th></tr></thead><tbody>{rows}</tbody></table>{tail}</section></body></html>")
    mock.write_text(page.format(rows="<tr><td>FO-1</td></tr>", tail=""), encoding="utf-8")
    real.write_text(page.format(rows="", tail="<p>자료가 없습니다.</p>"), encoding="utf-8")
    out = tmp_path / "out"
    code = mc.main(["--mockup", str(mock), "--url", str(real), "--scope", "주문 목록", "--out", str(out)])
    assert code == mc.EMPTY
    assert _report(out)["code"] == 3
