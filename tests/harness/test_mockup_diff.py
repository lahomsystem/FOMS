"""시안 비교 견주기(tools/qa/mockup_diff.py) 시험 — 브라우저 없이 목록만으로 돈다."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("mockup_diff", ROOT / "tools" / "qa" / "mockup_diff.py")
md = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(md)

PAIR = {"mock": "#14171c", "app": "#111827", "approval": {"ledger": "0a1b2c3d:12", "date": "2026-12-11"}}


def _item(kind, text, x, y, w=100, h=30, **kw):
    base = {"kind": kind, "text": text, "x": x, "y": y, "w": w, "h": h, "fontSize": "14px", "fontWeight": "400",
            "color": "rgb(20, 23, 28)", "effBg": "rgb(255, 255, 255)", "radius": "8px", "srcLine": None, "group": "창"}
    base.update(kw)
    return base


def _sample():
    return [
        _item("heading", "추가 금액", 0, 0, w=400, srcLine=398),
        _item("label", "개수 3", 0, 40, w=120),
        _item("label", "사유", 130, 40, w=120),
        _item("button", "추가 금액 넣기", 0, 80, w=160, srcLine=424, effBg="rgb(90, 103, 216)"),
        _item("button", "닫기", 170, 80, w=100),
    ]


def test_same_lists_have_no_difference():
    rows = md.compare_items(_sample(), copy.deepcopy(_sample()))
    assert len(rows) == 5 and all(r["verdict"] == md.SAME for r in rows)
    assert not md.has_difference(rows)


def test_variable_numbers_are_masked():
    real = copy.deepcopy(_sample())
    real[1]["text"] = "개수 12"
    assert not md.has_difference(md.compare_items(_sample(), real))


def test_token_pair_counts_as_same_but_unpaired_color_is_different():
    mock, real = _sample(), copy.deepcopy(_sample())
    for it in real:
        it["color"] = "rgb(17, 24, 39)"
    pairs = md.validate_token_map({"pairs": [PAIR]})
    assert not md.has_difference(md.compare_items(mock, real, pairs))
    assert md.has_difference(md.compare_items(mock, real, []))


def test_unpaired_color_de_5_3_is_different():
    real = copy.deepcopy(_sample())
    real[3]["effBg"] = "rgb(37, 99, 235)"
    assert md.delta_e2000("rgb(90, 103, 216)", "rgb(37, 99, 235)") == pytest.approx(5.3, abs=0.1)
    row = md.compare_items(_sample(), real)[3]
    assert row["verdict"].startswith(md.DIFF_PREFIX + "바탕색") and "ΔE 5.3" in row["verdict"]
    assert row["mock"] == "L424"


def test_small_color_gap_is_same():
    real = copy.deepcopy(_sample())
    real[0]["color"] = "rgb(21, 23, 28)"
    assert md.delta_e2000("rgb(20, 23, 28)", "rgb(21, 23, 28)") <= 3
    assert not md.has_difference(md.compare_items(_sample(), real))


def test_position_shift_182px_is_different():
    real = copy.deepcopy(_sample())
    real[4]["x"] += 182
    rows = md.compare_items(_sample(), real)
    assert "가로 자리" in rows[4]["verdict"] and rows[4]["verdict"].startswith(md.DIFF_PREFIX)


def test_size_weight_radius_and_missing_extra():
    real = copy.deepcopy(_sample())
    real[0]["fontSize"] = "16px"
    real[1]["fontWeight"] = "700"
    real[2]["radius"] = "12px"
    real[4]["text"] = "취소"
    rows = md.compare_items(_sample(), real)
    assert "글자 크기" in rows[0]["verdict"] and "굵기" in rows[1]["verdict"] and "둥글기" in rows[2]["verdict"]
    assert [r["verdict"] for r in rows[4:]] == [md.MISSING, md.EXTRA]


def test_reading_order_swap_is_reported():
    real = copy.deepcopy(_sample())
    real[1]["x"], real[2]["x"] = 130, 0
    verdicts = [r["verdict"] for r in md.compare_items(_sample(), real)]
    assert any("차례" in v for v in verdicts)


def test_table_column_ratio():
    def table(widths):
        x, out = 0, []
        for i, w in enumerate(widths):
            out.append(_item("th", f"칸{i}", x, 0, w=w, group="표"))
            x += w
        return out

    assert not md.has_difference(md.compare_items(table([100, 100, 200]), table([100, 100, 200])))
    rows = md.compare_items(table([100, 100, 200]), table([200, 100, 100]))
    assert any("칸 폭 비율" in r["verdict"] for r in rows)


def test_default_token_map_loads():
    assert isinstance(md.load_token_map(), list)


@pytest.mark.parametrize("bad", [
    {**PAIR, "approval": {"ledger": "0a1b2c3d:12", "date": "2026-12-11", "note": "사장님이 같다고 하셨다"}},
    {**PAIR, "approval": {"ledger": "사장님 말씀", "date": "2026-12-11"}},
    {**PAIR, "approval": {"ledger": "0a1b2c3d:12", "date": "어제"}},
    {**PAIR, "memo": "같다고 치자"},
    {"mock": "#14171c", "app": "#111827"},
])
def test_token_map_rejects_free_text_in_approval(bad):
    with pytest.raises(ValueError):
        md.validate_token_map({"pairs": [bad]})


def test_token_map_accepts_ledger_and_date_only(tmp_path):
    p = tmp_path / "map.json"
    p.write_text(json.dumps({"pairs": [PAIR]}, ensure_ascii=False), encoding="utf-8")
    assert md.load_token_map(p) == [{"mock": "#14171c", "app": "#111827"}]
