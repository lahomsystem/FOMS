"""생산 · 도면팀 펜 — 형광펜 색 · 굵기와 화이트(붓 · 네모)(사장님 2026-12-20).

사장님 원문: "최종 도면 저장> 형광펜은 색, 사이즈 조절 안됨. 이미지, 텍스트를 수정 시 필요한 '화이트'수정 기능도 필요해"
질문 창 답: 형광펜 "노랑 · 초록 · 분홍", 화이트 "두 가지 다"(붓 · 네모), 넣을 곳 "둘 다 양쪽"(도면팀 최종 확인 · 생산 펜 기록).

* 서버(drawing_note_write.clean_objects): 형광 세 색 · 굵기 0.2 ~ 40 · 투명 0.4, 흰 펜 굵기 0.2 ~ 60 · 불투명, 흰 네모 {type:'rect'}.
* 화면(Node 가짜 DOM, 도우미는 test_production_pen_record_screen 것): 형광 색 · 밀대 굵기가 기록에 실리고, 흰 네모를 끌어 만들고 지운다.
"""
from __future__ import annotations

import json

import pytest

from foms.services.production import drawing_note_write as writer
from tests.domains.test_production_pen_record_screen import JS, ROOT, _page, _payload, _run, cohort  # noqa: F401 — cohort 는 fixture
from tests.support.drawing_detail_paths import piece_text

PTS = [10, 10, 60, 40]
OPEN = [{"do": "open", "no": 2}, {"do": "write"}]
WHITE_JS = (JS / "foms-production-pen-white.js").read_text(encoding="utf-8")


def _pen(stroke, width, **extra):
    return {"type": "pen", "points": list(PTS), "stroke": stroke, "strokeWidth": width, **extra}


def _rect(**over):
    return {"type": "rect", "x": 100, "y": 50.5, "w": 200, "h": 80, "fill": "#ffffff", **over}


@pytest.mark.parametrize("color", ["#ffd400", "#22e06b", "#FF5FB4"])
@pytest.mark.parametrize("width", [8, 24, 40, 30, 0.2, 13.35, 6])  # 밀대 8 ~ 40 · 돋보기 칸(÷ 배율, 0.05 칸) · 옛 24 · 12 · 8 · 6
def test_형광펜_세_색과_굵기를_받는다(color, width) -> None:
    out = writer.clean_objects([_pen(color, width, opacity=0.4)])
    assert out == [{"type": "pen", "points": PTS, "stroke": color.lower(), "strokeWidth": width, "opacity": 0.4}]


def test_형광펜_투명값이_없어도_0_4_로_채운다() -> None:
    assert writer.clean_objects([_pen("#22e06b", 24)])[0]["opacity"] == 0.4


@pytest.mark.parametrize("width, opacity", [(4, None), (60, 1), (24, None), (0.2, 1)])
def test_흰_펜_붓은_불투명으로_60_까지(width, opacity) -> None:
    extra = {} if opacity is None else {"opacity": opacity}
    assert writer.clean_objects([_pen("#FFFFFF", width, **extra)]) == [{"type": "pen", "points": PTS, "stroke": "#ffffff", "strokeWidth": width}]


def test_흰_네모를_받고_정한_칸만_남긴다() -> None:
    out = writer.clean_objects([_rect(id="x1", stroke="#000000"), _pen("#e11d1d", 3)])
    assert out[0] == {"type": "rect", "x": 100, "y": 50.5, "w": 200, "h": 80, "fill": "#ffffff"}  # 그린 차례 그대로 — 그 위에 다시 쓴다
    assert out[1]["type"] == "pen"


@pytest.mark.parametrize("bad", [
    _pen("#ffd400", 40.5, opacity=0.4),   # 형광펜 40 넘음
    _pen("#22e06b", 0.15, opacity=0.4),   # 0.2 밑
    _pen("#ff5fb4", 13.33, opacity=0.4),  # 0.05 칸 아님
    _pen("#22e06b", 24, opacity=1),       # 형광펜은 0.4 만
    _pen("#00ff00", 24, opacity=0.4),     # 정한 형광 색 밖
    _pen("#ffffff", 60.5),                # 흰 펜 60 넘음
    _pen("#ffffff", 24, opacity=0.4),     # 흰 펜은 불투명만
    _pen("#e11d1d", 24),                  # 보통 펜은 9 까지 그대로
    {"type": "arrow", "points": PTS, "stroke": "#ffffff", "strokeWidth": 3},  # 화살표에 흰색 없음
    _rect(w=0), _rect(h=-5), _rect(fill="#000000"), _rect(fill="#ffd400"),
    _rect(x=None), _rect(w=True), _rect(h="80"), _rect(x=200_000),
])
def test_이상한_값은_거절(bad) -> None:
    with pytest.raises(writer.NoteRefusal) as err:
        writer.clean_objects([bad])
    assert err.value.code == "BAD_REQUEST"


def test_JS_값이_서버_약속과_같다() -> None:
    assert "var MARKERS = ['#ffd400', '#22e06b', '#ff5fb4'];" in WHITE_JS and "var WHITE = '#ffffff';" in WHITE_JS
    assert "marker: { min: 8, max: 40, step: 2, label: '형광펜 굵기' }" in WHITE_JS and "white: { min: 4, max: 60, step: 2, label: '화이트 굵기' }" in WHITE_JS
    assert writer.HIGHLIGHT_COLORS == ("#ffd400", "#22e06b", "#ff5fb4") and (writer.HIGHLIGHT_WIDTH_MAX, writer.WHITE_WIDTH_MAX) == (40, 60)


@pytest.mark.parametrize("rel, attr", [("templates/production/partials/home_parts_overlays.html", "data-pp-pen-white="),
                                       ("templates/drawing/partials/workbench_final_pen.html", "data-js-white=")])
def test_두_화면_모두_화이트_단추와_형광_세_색(rel, attr) -> None:
    tpl = piece_text(rel.rsplit("/", 1)[-1].removesuffix(".html")) if rel.startswith("templates/drawing/") else (ROOT / rel).read_text(encoding="utf-8")
    assert attr in tpl and "foms-production-pen-white.js') }}" in tpl
    assert '<button type="button" data-pp-tool="white" aria-pressed="false">화이트</button>' in tpl
    for color, label in (("#ffd400", "노랑"), ("#22e06b", "초록"), ("#ff5fb4", "분홍")):
        assert f'data-pp-color="{color}" aria-label="{label}"' in tpl
    assert 'data-pp-white-modes hidden' in tpl and ">붓</button>" in tpl and ">네모</button>" in tpl


def test_받는_차례는_지우개_다음_쓰는_판_앞() -> None:
    viewer = (JS / "foms-production-parts-viewer.js").read_text(encoding="utf-8")
    final = (ROOT / "static/js/drawing/foms-drawing-final-pen.js").read_text(encoding="utf-8")
    assert viewer.index("'data-pp-pen-erase'") < viewer.index("'data-pp-pen-white'") < viewer.index("'data-pp-pen-ink'")
    assert final.index("'data-js-erase'") < final.index("'data-js-white'") < final.index("'data-js-ink'")


def test_형광펜_초록_굵기_30_이_기록에_실린다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [{"do": "tool", "v": "marker"}, {"do": "color", "v": "#22e06b"}, {"do": "width", "v": "30"},
                             {"do": "pointer", "path": [[400, 300], [500, 300]]}, {"do": "tool", "v": "pen"},
                             {"do": "pointer", "path": [[400, 600], [500, 600]]}, {"do": "btn", "v": "save"}])
    assert (out[2]["colors_off"], out[2]["widths_off"], out[2]["slider_hidden"]) == (False, False, False)
    objs = _payload(out[-1]["writes"][0])["objects"]
    assert objs[0] == {"type": "pen", "points": [400, 300, 500, 300], "stroke": "#22e06b", "strokeWidth": 30, "opacity": 0.4}
    assert objs[1]["stroke"] == "#e11d1d" and objs[1]["strokeWidth"] == 5 and "opacity" not in objs[1]  # 펜 값은 따로 남는다


def test_화이트_붓과_네모_지우개_되돌리기(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, OPEN + [{"do": "pointer", "path": [[100, 100], [300, 100]]}, {"do": "tool", "v": "white"},
                             {"do": "pointer", "path": [[100, 150], [300, 150]]},
                             {"do": "click", "v": '[data-pp-wmode="rect"]'}, {"do": "pointer", "path": [[350, 400], [500, 450], [600, 500]]},
                             {"do": "pointer", "path": [[700, 700], [701, 701]]},  # 콕 찍기 = 버림
                             {"do": "tool", "v": "pen"}, {"do": "pointer", "path": [[360, 420], [580, 420]]},  # 네모 위에 다시 쓰기
                             {"do": "tool", "v": "erase"}, {"do": "pointer", "path": [[450, 490]]}, {"do": "btn", "v": "undo"},
                             {"do": "btn", "v": "save"}])
    white_on, rect_on, boxed, tap, erased, undone = out[3], out[5], out[6], out[7], out[11], out[12]
    assert (white_on["tool"], white_on["colors_off"], white_on["slider_hidden"]) == ("white", True, False)  # 붓 = 밀대 보임
    assert rect_on["slider_hidden"] is True  # 네모 = 밀대 숨김
    assert [o["stroke"] for o in boxed["objs"]] == ["#e11d1d", "#ffffff", "#ffffff"] and boxed["objs"][2]["tag"] == "rect"
    assert len(tap["objs"]) == 3
    assert [o["stroke"] for o in erased["objs"]] == ["#e11d1d", "#ffffff", "#e11d1d"]  # 지우개가 닿은 흰 네모만 지운다
    assert len(undone["objs"]) == 4
    objs = _payload(out[-1]["writes"][0])["objects"]
    assert objs[1] == {"type": "pen", "points": [100, 150, 300, 150], "stroke": "#ffffff", "strokeWidth": 24}
    assert objs[2] == {"type": "rect", "x": 350, "y": 400, "w": 250, "h": 100, "fill": "#ffffff"}
    assert objs[3]["stroke"] == "#e11d1d"
    assert writer.clean_objects(objs)[2] == objs[2]  # 화면이 만든 꼴을 서버가 그대로 받는다


def test_고른_굵기는_사람마다_남아_새_도면도_그_굵기로_열린다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    line = {"do": "pointer", "path": [[400, 300], [500, 300]]}
    picks = [{"do": "width", "v": "2.5"}, {"do": "tool", "v": "marker"}, {"do": "width", "v": "30"},
             {"do": "tool", "v": "white"}, {"do": "width", "v": "50"}]
    store = _run(page, OPEN + picks, storage={})[-1]["store"]
    (key, value), = store.items()
    user_id = key.removeprefix("foms.production.pen.width.")
    assert user_id.isdigit() and user_id != "0"  # 열쇠에 로그인한 사람 번호
    assert json.loads(value) == {"pen": 2.5, "marker": 30, "white": 50}

    def widths(storage):
        steps = [line, {"do": "tool", "v": "marker"}, line, {"do": "tool", "v": "white"}, line, {"do": "btn", "v": "save"}]
        return [o["strokeWidth"] for o in _payload(_run(page, OPEN + steps, storage=storage)[-1]["writes"][0])["objects"]]

    assert widths(store) == [2.5, 30, 50]
    assert widths({key + "9": value}) == [5, 24, 24]  # 다른 사람 값은 쓰지 않는다
    for broken in ("{", "null", '{"pen": 99, "marker": "30", "white": -1}'):
        assert widths({key: broken}) == [5, 24, 24]
