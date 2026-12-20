"""U4 시안 뽑기 시험 — 시험용 시안 넷과 정답표(fixtures/mockup_truth)로 뽑은 결과를 맞춰 본다.

브라우저(Playwright chromium)가 필요하다. 설치 시공비 시안은 실제 파일(docs/design/mockups)을 쓴다.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.qa import mockup_extract as mx

ROOT = Path(__file__).resolve().parents[2]
TRUTH_DIR = Path(__file__).parent / "fixtures" / "mockup_truth"
TRUTH = json.loads((TRUTH_DIR / "truth.json").read_text(encoding="utf-8"))
PAY_MOCKUP = ROOT / "docs" / "design" / "mockups" / "settlement-installer-pay.html"


@pytest.mark.parametrize("name", sorted(TRUTH))
def test_fixture_chunks_match_truth(name: str) -> None:
    spec = TRUTH[name]
    res = mx.extract_mockup(TRUTH_DIR / name, spec["steps"], "pc", spec["scope"])
    assert res["state"]["reached"] is True
    got = [(i["kind"], i["text"], i["lineLabel"]) for i in res["items"]]
    for want in spec["chunks"]:
        assert tuple(want) in got, f"{name}: 정답표의 {want} 가 뽑히지 않음 — 뽑힌 것 {got}"
    texts = {i["text"] for i in res["items"]}
    for absent in spec["absent_texts"]:
        assert absent not in texts, f"{name}: 안 보이는 글 '{absent}' 가 뽑힘"
    assert [i["order"] for i in res["items"]] == list(range(len(res["items"])))
    assert len(res["source_sha256"]) == 64


def test_fixture_style_and_position_fields() -> None:
    spec = TRUTH["static_basic.html"]
    res = mx.extract_mockup(TRUTH_DIR / "static_basic.html", [], "pc")
    save = next(i for i in res["items"] if i["text"] == "저장하기")
    for key, want in spec["style"]["저장하기"].items():
        assert save[key] == want, key
    assert save["w"] > 0 and save["h"] > 0 and "x" in save and "y" in save
    # U3 견주기(mockup_diff)가 받는 항목 칸을 모두 가졌는지(mockup_diff 는 가져오지 않는다)
    for key in ("kind", "text", "x", "y", "w", "h", "fontSize", "fontWeight", "color", "effBg", "radius", "srcLine", "group"):
        assert all(key in i for i in res["items"]), key
    assert save["fontSize"].endswith("px") and save["radius"] == "8px"
    assert save["srcLine"] == 11 and isinstance(save["group"], str) and save["group"]
    ys = [i["y"] for i in res["items"]]
    assert ys == sorted(ys)


def test_missing_button_answers_none() -> None:
    res = mx.extract_mockup(TRUTH_DIR / "tabs_modal.html", ["없는 단추"], "pc", "body")
    assert res["state"]["reached"] is False
    assert res["state"]["answer"] == "없음"
    assert mx.find_button(res, "창 확인") == "없음"
    ok = mx.extract_mockup(TRUTH_DIR / "tabs_modal.html", ["둘째 창"], "pc", "[role=dialog]")
    assert mx.find_button(ok, "창 확인") == "L15"
    assert mx.find_button(ok, "이런 단추는 없다") == "없음"


@pytest.mark.parametrize("viewport", sorted(mx.VIEWPORTS))
def test_viewport_sizes(viewport: str) -> None:
    res = mx.extract_mockup(TRUTH_DIR / "static_basic.html", [], viewport)
    want = mx.VIEWPORTS[viewport]
    assert (res["viewport"]["width"], res["viewport"]["height"]) == (want["width"], want["height"])


def test_installer_pay_mockup_real() -> None:
    res = mx.extract_mockup(PAY_MOCKUP, ["② 추가 금액 넣기"], "pc", "body")
    assert res["state"]["reached"] is True
    assert len(res["items"]) >= 50, len(res["items"])
    assert mx.find_button(res, "추가 금액 넣기") == "L424"
    assert mx.find_button(res, "이 시안에 없는 단추") == "없음"
    missing = mx.extract_mockup(PAY_MOCKUP, ["이 시안에 없는 단추"], "pc", "body")
    assert missing["state"]["answer"] == "없음"
