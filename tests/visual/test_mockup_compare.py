"""U5b 시안 비교 명령 시험 — 자기 자신 · 정답표(일부러 틀린 사본) · 빈 화면 · 덮은 수 · 카드 장부 줄.

브라우저(Playwright chromium)가 필요하다. 설치 시공비 시안은 실제 파일(docs/design/mockups)을 쓴다.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

from tools.qa import mockup_compare as mc
from tools.qa import mockup_diff as md

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "harness"))

import order_ledger as ol  # noqa: E402
import task_card_state_items as tci  # noqa: E402
import task_card_state_load as tcl  # noqa: E402

PAY_REL = "docs/design/mockups/settlement-installer-pay.html"
PAY = ROOT / PAY_REL
ADD_STATE = "② 추가 금액 넣기"
ADD_SCOPE = "추가 금액 넣기"
SCREEN_REL = "static/js/settlement/installer-pay-extra.js"
SID = "bbbb2222-0000"
CARD = "w-1211-bbbb2222"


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


# ---------------- 카드 ----------------
@pytest.fixture()
def card(tmp_path, monkeypatch):
    """임시 장부 뿌리에 카드 하나(열림 · 창 붙음 · 화면 파일 하나 고침)."""
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("FOMS_ORDER_PIN_DIR", str(tmp_path / "pins"))  # 실제 창의 뿌리 핀을 읽고 쓰지 않게
    events = ol.tasks_root() / CARD / "events.jsonl"
    ol.append(events, "open", "test", base_commit="abc")
    ol.append(events, "attached", "test", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    sha = hashlib.sha256((ROOT / SCREEN_REL).read_bytes()).hexdigest()
    ol.append(ol.tasks_root() / "_sessions" / SID / "edits.jsonl", "edit", "test", path=f"C:/DEV/FOMS/{SCREEN_REL}",
              root="C:/DEV/FOMS", sha=sha, tool_use_id="tu", existed=True, tool="Edit", agent_type=None)
    return events


def _cover(events: Path, lines: str = "396-426", sha: str | None = None, anchor: str = "#addModal",
           mockup: str = PAY_REL) -> None:
    ol.append(events, "cover", "test", mockup=mockup, lines=lines, state=ADD_STATE, viewport="pc", data="",
              sha=sha or hashlib.sha256((ROOT / mockup).read_bytes()).hexdigest(), anchor=anchor)


def _task_args(cover: int = 1) -> list[str]:
    return ["--task", CARD, "--cover", str(cover), "--url", str(PAY), "--state", ADD_STATE, "--scope", ADD_SCOPE]


def test_report_writes_compare_line_with_report_fingerprint(card: Path) -> None:
    """⑦ 카드로 견주면 카드 폴더에 보고서가 남고 `compare` 줄(보고서 지문 · 칸 · 끝 코드)이 생긴다."""
    _cover(card)
    assert mc.main(_task_args()) == mc.SAME
    rows = [r for r in ol.read(card) if r["k"] == "compare"]
    assert len(rows) == 1 and rows[0]["cover"] == 1 and rows[0]["code"] == 0
    report = card.parent / rows[0]["report"]
    assert report.name == "report.json" and report.parent.parent.name == "compare"
    assert rows[0]["sha"] == hashlib.sha256(report.read_bytes()).hexdigest()
    body = json.loads(report.read_text(encoding="utf-8"))
    assert SCREEN_REL in body["screen_shas"]
    assert tci._report_ok(tcl.load_card(CARD, ROOT), 1) is True


def test_changed_mockup_is_reanchored_or_tool_error(card: Path) -> None:
    """시안 지문이 카드와 다르면 닻으로 줄을 다시 찾아 적고, 닻도 못 찾으면 끝 코드 2."""
    _cover(card, sha="0" * 64)
    assert mc.main(_task_args(1)) == mc.SAME
    rows = [r for r in ol.read(card) if r["k"] == "compare"]
    notes = json.loads((card.parent / rows[-1]["report"]).read_text(encoding="utf-8"))["notes"]
    assert any(n.startswith("시안이 바뀜: 옛 줄 L396-426 → 새 줄 L396-") for n in notes), notes
    _cover(card, sha="0" * 64, anchor="#없는닻")
    assert mc.main(_task_args(2)) == mc.TOOL


def test_coverage_counts_covered_and_total(card: Path) -> None:
    """⑥ `--coverage` 는 시안 파일마다 전체 글자 덩어리 수와 시안 칸이 덮는 수를 적는다."""
    _cover(card, lines="396-426")
    _cover(card, lines="428-470")
    assert mc.main(["--task", CARD, "--coverage"]) == mc.SAME
    row = [r for r in ol.read(card) if r["k"] == "compare"][-1]
    assert row["mode"] == "coverage" and row["cover"] == 0
    body = json.loads((card.parent / row["report"]).read_text(encoding="utf-8"))
    (f,) = body["files"]
    assert f["mockup"] == PAY_REL and 0 < f["covered"] < f["total"]
    assert (row["covered"], row["total"]) == (f["covered"], f["total"])
    assert row["mockup"] == PAY_REL  # 카드 요약이 시안 파일마다 줄을 고르는 칸
    assert row["sha"] == hashlib.sha256((card.parent / row["report"]).read_bytes()).hexdigest()


def test_coverage_line_is_read_back_by_card_summary(card: Path) -> None:
    """적은 coverage 줄을 카드 요약 읽는 쪽(`mode`·`mockup` 칸)이 그대로 읽는다."""
    import task_card_read_summary as summ

    _cover(card, lines="396-426")
    assert mc.main(["--task", CARD, "--coverage"]) == mc.SAME
    data = tcl.load_card(CARD, ROOT)
    text = summ._coverage(data, PAY_REL)
    assert "안 잼" not in text and f"({PAY_REL})" in text
    f = json.loads((card.parent / [r for r in ol.read(card) if r["k"] == "compare"][-1]["report"])
                   .read_text(encoding="utf-8"))["files"][0]
    assert f"글자 덩어리 {f['total']}개 중 시안 칸이 덮는 {f['covered']}개" in text
