"""작업실 요청사항 칸에 보일 공장 요청 줄을 옛것과 새것에 똑같이 만들게 해 견준다."""

from __future__ import annotations

import itertools
from typing import Any

import pytest

import foms.areas.drawing_fix.service.requests_view as new
import foms.services.drawing_fix_requests_view as old
from tests.areas.drawing_fix.same_call import AT, ORDER_ID, PEOPLE, ask, drawing, order_of, person, same, sheets_of

GATEWAY = f"orders/{ORDER_ID}/drawing_gateway"
PHOTO = {"key": f"{GATEWAY}/a.jpg", "filename": "가.jpg"}
STRANGE = {"key": "orders/8/drawing_gateway/b.jpg", "filename": "남의 것.jpg"}


def _rows(requests: Any, *, name: str = "drawer", stage: str = "PRODUCTION", **more: Any) -> list[dict[str, Any]]:
    """요청이 든 주문을 그 사람이 볼 때의 줄."""
    sd = sheets_of(stage=stage, drawing_fix={"requests": requests}, **more)
    return same(old, new, "factory_requests_view", order_of(sd, stage), sd, person(name))


@pytest.mark.parametrize("sd", [None, [], "글", {}, {"drawing_fix": None}, {"drawing_fix": "글"}, {"drawing_fix": {}},
                                {"drawing_fix": {"requests": None}}, {"drawing_fix": {"requests": []}},
                                {"drawing_fix": {"requests": [None, "글", {}, {"id": ""}, {"id": "a", "from": "sales"}]}}], ids=str)
def test_nothing_to_show(sd: Any) -> None:
    """공장 요청이 없거나 모양이 깨졌으면 빈 목록이다."""
    assert same(old, new, "factory_requests_view", order_of(sd), sd, person("drawer")) == []


@pytest.mark.parametrize("name", PEOPLE)
@pytest.mark.parametrize("stage", ["CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED"])
def test_who_gets_buttons(name: str, stage: str) -> None:
    """단추는 생산 · 시공 단계에서 도면팀과 관리자에게만, 열린 요청에만 나온다. 새 요청이 위에 온다."""
    rows = _rows([ask("a"), ask("b", state="done"), {**ask("c"), "from": None}], name=name, stage=stage)
    may = name in ("admin", "drawer") and stage in ("PRODUCTION", "CONSTRUCTION")
    assert [(row["id"], row["can_act"]) for row in rows] == [("c", may), ("b", False), ("a", may)]


@pytest.mark.parametrize("state", ["open", "done", "rejected", None])
@pytest.mark.parametrize("checked", [True, False, None, 1])
@pytest.mark.parametrize("via", [None, "stage_exit"])
def test_status_line(state: Any, checked: Any, via: Any) -> None:
    """반려 · 반영 완료 · 열림 · 단계가 바뀌어 닫힘마다 표와 기록 줄이 같다. 이름이나 때가 없으면 그 자리는 뺀다."""
    for who, at, note in itertools.product((None, " 홍길동 "), (None, "", "깨진 때", AT), (None, "도면대로")):
        row = _rows([ask(state=state, checked=checked, via=via, checked_by_name=who, checked_at=at, done_at=at,
                         rejected_by_name=who, rejected_at=at, reject_note=note)])[0]
        want = None if state == "rejected" else "checked" if checked is True else "open" if state == "open" else None
        assert row["badge"] == want
        assert bool(row["reject_line"]) is (state == "rejected")
        assert bool(row["closed_line"]) is (state in ("done", None) and checked is not True and via == "stage_exit")
        assert row["checked_by"].startswith("홍길동") is (want == "checked" and who is not None)
        assert want == "checked" or row["checked_by"] == ""


FILES = [
    drawing("s1"), drawing("s1", filename=None), drawing("s1", filename="이름.없는.PNG"), drawing("s1", filename="글.pdf"), drawing("s1", filename="점없음"),
    drawing("s1", filename="사진.jpg"), drawing("s1", filename="사진.gif"),
    drawing("s1", key="orders/8/drawing/남의 것.png"), drawing("s1", key="바깥.png"), drawing("s1", key=f"orders/{ORDER_ID}/drawing/s1.heic", filename=""),
]


@pytest.mark.parametrize("entry", FILES, ids=[str(no) for no in range(len(FILES))])
def test_target_drawing_still_there(entry: dict[str, Any]) -> None:
    """고른 도면이 지금도 있으면 지금 번호와 이름이 나온다. 그림은 이 주문의 그림 파일일 때만 열어 준다."""
    assert new._IMAGE_EXTENSIONS == old._IMAGE_EXTENSIONS
    chip = _rows([ask(numbers=(9,))], drawing_current_files=[drawing("s0"), drawing("s2"), entry])[0]["targets"]
    assert [one["no"] for one in chip] == [3]
    assert bool(chip[0]["view_url"]) is (entry["key"].startswith(f"orders/{ORDER_ID}/") and str(entry["filename"]) not in ("글.pdf", "점없음"))


@pytest.mark.parametrize("numbers", [(2, 5), (2,), (), (None, "5"), (True, 5), (5, 2.0)], ids=str)
def test_target_drawing_gone(numbers: tuple[Any, ...]) -> None:
    """바뀌어 없어진 도면은 적어 둔 번호만 나온다. 번호가 숫자가 아니면 그 칸을 뺀다."""
    rows = _rows([ask(targets=("sheet:gone", "sheet:gone2"), numbers=numbers), ask("b", targets=(), numbers=())])
    assert rows[0]["targets"] == []
    assert [one["no"] for one in rows[1]["targets"]] == [no for no in numbers if type(no) is int]


@pytest.mark.parametrize("empty", ["targets", "numbers"])
def test_missing_columns(empty: str) -> None:
    """대상이나 번호 칸이 비어 있어도 같다."""
    _rows([ask(**{"note": None, "by_name": None, "at": None}) | {empty: None}])


PENS = [None, "글", {}, {"key": None}, {"key": f"{GATEWAY}/pen.png"}, {"key": f"{GATEWAY}/pen.png", "by": " 이영희 ", "filename": " 펜.png "},
        {"key": STRANGE["key"], "by": "이영희"}, {"key": f"orders/{ORDER_ID}/drawing/pen.png"}]


@pytest.mark.parametrize("pen", PENS, ids=[str(no) for no in range(len(PENS))])
@pytest.mark.parametrize("by_name", [None, "", " 김철수 "])
def test_pen_and_photos(pen: Any, by_name: Any) -> None:
    """펜 기록은 사진 맨 앞에 온다. 이 주문 파일이 아니면 펜도 사진도 열어 주지 않고, 가린 사진 수를 센다."""
    for photos in (None, [], [PHOTO], [PHOTO, STRANGE, None]):
        row = _rows([ask(pen=pen, by_name=by_name, photos=photos)])[0]
        has_pen = isinstance(pen, dict) and str(pen.get("key")).startswith(GATEWAY)
        assert [bool(photo.get("is_pen")) for photo in row["photos"]] == [True] * has_pen + [False] * (PHOTO in (photos or []))
        assert row["photos_hidden"] == (2 if photos and len(photos) == 3 else 0)


@pytest.mark.parametrize("want", [None, "", " ", "a", " b ", "없음", 5])
def test_focus(want: Any) -> None:
    """주소로 가리킨 요청 카드에만 표지가 붙는다."""
    for rows in ([], [{"id": "a"}, {"id": "b"}], [{"id": ""}, {"id": "5"}]):
        found = same(old, new, "mark_focus", rows, want)
        assert found is (str(want or "").strip() in [row["id"] for row in rows if row["id"]])
