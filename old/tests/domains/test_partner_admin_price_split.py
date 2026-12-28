"""단가표를 들여오고 검사하는 함수를 나눈 뒤에도 옛 함수와 답이 같은지 통째로 견준다.

단가와 이름은 모두 지어낸 것이다.
"""
from __future__ import annotations

import copy
import json
from typing import Any, Callable

import pytest

from foms.areas.partner_admin.service import price_list as new
from foms.services.partners import price_list as old

CATEGORIES = [
    {"id": "h0", "side": "left", "kind": "custom", "title": "기본 제품 가격", "headers": ["제품명", "자당 단가"],
     "types": ["text", "price"], "rowCells": [2, 2],
     "rows": [["여닫이", 90000], ["슬라이딩", 100000.0], ["서랍장 (3단)", 200000], ["파우더장 (600 이하)", 300000],
              ["파우더장 (900 이하)", 400000], ["주방 (1m 당)", 500000], ["", ""], None, ["금액 없음"]]},
    {"id": "h1", "side": "right", "kind": "paired", "title": "  내부   옵션 ", "headers": None,
     "types": ["text", "price", "text", "price", "text"],
     "rows": [["TYPE A", 0, "TYPE B", 0], ["여닫이", "", "여닫이 통 추가 (한통)", ""], ["넓이 추가 (100mm 당)", 100000, "거울 도어", 1.5],
              ["측면 마감 (폭 300mm 이하)", 1, "측면 마감 (폭 301~600mm)", 2], ["측면 마감 (폭 800mm 이상)", 3, True, None, "끝"]]},
    {"kind": "base", "types": ["price", "text", "text", "price"], "rows": [[1, "옆이 글자", "여닫이", 7]]},
    {},
]
REUSE = {"여닫이": "r7", "슬라이딩": "r2", "TYPE A": "", "거울 도어": "r2"}


def _item(key: str, **more: Any) -> dict[str, Any]:
    return {"key": key, "kind": "ja", "unit": "자", "role": "product", "name_col": 0, "price_col": 1,
            "pick_names": [], "for_products": [], **more}


def _sheet(*rows: Any, **more: Any) -> dict[str, Any]:
    return {"brand": "test", "seq": 3, "categories": [{"id": "h0", "title": "기본", "types": ["text", "price", "x"],
                                                        "rows": list(rows)}], **more}


def _row(name: Any, price: Any, *items: Any) -> dict[str, Any]:
    return {"cells": [name, price], "items": list(items)}


SHEETS: dict[str, Any] = {
    "빈 값": None,
    "카테고리 없음": {"categories": []},
    "카테고리가 글자": {"categories": ["x", None]},
    "바른 판": _sheet(_row("여닫이", "90,000원", _item("r1")), _row("슬라이딩", "", _item("r12")), side="right"),
    "오른쪽과 배치": {"categories": [{"side": "right", "layout": {"kind": "base"}, "rows": [None, "x", {}]}], "seq": "9"},
    "대분류 차례": _sheet(_row("여닫이", 1, _item("r1", tree=["장", ""], pick_names=["가"], tree_by_name={"가": ["장", "문"]})),
                    tree_order=["장", "", " 장 ", "주방", *[f"분류{n}" for n in range(40)]]),
    "대분류 차례가 비었음": _sheet(_row("여닫이", 1, _item("r1")), tree_order=["", None]),
    "대분류 차례가 묶음": _sheet(_row("여닫이", 1, _item("r1")), tree_order={"장": 1}),
    "틀린 금액": _sheet(_row("여닫이", "구만", _item("r1")), _row("", -1, _item("r2")), _row("서랍", True, _item("r3"))),
    "이름 빈 줄": {"categories": [{"rows": [_row(" ", 1, _item("r1")), _row(" ", "x", _item("r2"))]}]},
    "겹친 열쇠": _sheet(_row("여닫이", 1, _item("r1"), _item("r1")), _row("슬라이딩", 1, _item("r1"))),
    "틀린 계산 정보": _sheet(_row("여닫이", 1, _item("x1"), _item("r1", kind="?"), "글자", _item("r2", price_col=5),
                            _item("r3", kind="band", cond={"min": "가"}), _item("r4", name_col="가"))),
    "겹친 이름": _sheet(_row("여닫이", 1, _item("r1", pick_names=["문"])), _row("슬라이딩", 1, _item("r2", pick_names=["문"])),
                    _row("손잡이", 1, _item("r3", role="option", for_products=["없는 제품"]))),
    "오류 서른 넘음": _sheet(*[_row(f"제품{n}", "x", _item(f"r{n}")) for n in range(1, 41)], tree_order=["장"]),
    "오류 여러 가지": _sheet(_row("", "x", _item("r1")), _row("문", 1, _item("r1"), _item("z")), _row("문", "y", _item("r2"))),
    "품목 한도": _sheet(*[_row(f"제품{n}", n, _item(f"r{n}")) for n in range(1, old.MAX_ITEMS + 1)]),
    "품목 한도 넘음": _sheet(*[_row(f"제품{n}", n, _item(f"r{n}")) for n in range(1, old.MAX_ITEMS + 2)]),
    "차례 번호가 글자": _sheet(_row("여닫이", "x", _item("r1")), seq="가"),
}


def _answer(run: Callable[[], Any]) -> tuple[str, Any]:
    """돌려준 값이나 오류를 글자로 적는다. 칸 차례까지 견주려고 열쇠를 줄 세우지 않는다."""
    try:
        return "답", json.dumps(run(), ensure_ascii=False)
    except (old.PriceListError, new.PriceListError) as exc:
        return "단가표 오류", exc.errors
    except (TypeError, ValueError, AttributeError) as exc:
        return type(exc).__name__, str(exc)


@pytest.mark.parametrize("name", SHEETS)
def test_clean_sheet_answers_like_the_old_one(name: str) -> None:
    """바른 판과 틀린 판을 넣어 저장할 판과 오류 글의 차례가 같은지 본다. 받은 값도 똑같이 남아야 한다."""
    left, right = copy.deepcopy(SHEETS[name]), copy.deepcopy(SHEETS[name])
    assert _answer(lambda: new.clean_sheet(left)) == _answer(lambda: old.clean_sheet(right))
    assert left == right


def test_clean_sheet_cases_reach_both_ends() -> None:
    """위의 견주기가 빈 답끼리 견준 것이 아닌지 본다."""
    kinds = {name: _answer(lambda raw=raw: new.clean_sheet(copy.deepcopy(raw)))[0] for name, raw in SHEETS.items()}
    assert kinds["바른 판"] == kinds["대분류 차례"] == kinds["품목 한도"] == "답"
    assert kinds["품목 한도 넘음"] == kinds["틀린 금액"] == kinds["겹친 열쇠"] == "단가표 오류"


@pytest.mark.parametrize("reuse", [None, REUSE])
@pytest.mark.parametrize("seq", [0, 40])
def test_sheet_from_source_answers_like_the_old_one(reuse: dict[str, str] | None, seq: int) -> None:
    """들여온 판의 줄 · 열쇠 · 계산 정보가 옛 함수와 같은지 본다."""
    given = copy.deepcopy(CATEGORIES)
    answers = [_answer(lambda m=m: m.sheet_from_source(given, brand="test", reuse_keys=reuse, seq=seq)) for m in (new, old)]
    assert answers[0] == answers[1]
    assert answers[0][0] == "답" and '"items": [{' in answers[0][1]
    assert given == CATEGORIES


def test_reimport_over_a_saved_sheet_answers_like_the_old_one() -> None:
    """저장한 판 위에 다시 들여와도 같은 이름이 같은 열쇠를 쓰는지, 지운 줄의 이름까지 본다."""
    html = '<script id="data">' + json.dumps({"brands": {"test": CATEGORIES, "other": CATEGORIES[:1]}}) + "</script>"
    current = old.import_sheets(html)["sheets"]["test"]
    current["retired"] = [{"name": "금액 없음", "key": "r90"}, {"name": "주방 (1m 당)", "key": "r91"}]
    current["categories"][0]["rows"] = current["categories"][0]["rows"][:3]
    assert _answer(lambda: new.import_sheets(html, current=current)) == _answer(lambda: old.import_sheets(html, current=current))
