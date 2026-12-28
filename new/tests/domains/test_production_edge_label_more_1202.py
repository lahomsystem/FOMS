"""색 이름표 넓히기(사장님 2026-12-02 답 234 "'작업 중' 탭 · 남의 공장 카드에도 이름표").

- '작업 중' 탭(반장 · 관리자 · 읽기 전용, ``?tab=crew``): 이름표 파트 카드에도 맨 위 색 이름표 · 네 색 밖 빨간 글. 차례는 지금 그대로(시공일 ·
  주문 순 — 색으로 안 모음), "같은 색 N장"(묶음 번호 · 글) 없음. 품목 줄은 날짜 판 카드와 같이 색을 숨긴 칸으로(베끼는 글은 그대로).
- 남의 공장 카드(2공장 — 날짜 판 뒤 묶음): 이름표 파트 판이면 같은 이름표 · 빨간 글, 차례(주문 · 장 번호) 그대로, 묶음 글 없음.
- 이름표 파트 = 엣지 · 재단(2026-12-10 사장님 지시 — 재단 카드도 엣지처럼 색 이름표). 조립 · 검수 카드는 두 곳 다 이름표 없음 · 품목 줄 색 그대로.
- 엣지는 보기만 하는 공정이라(2026-12-10) '작업 중' 탭 칩에는 없다 — 옛 엣지 기록이 DB 에 있어도 칩이 안 생긴다. 엣지 판 자체와 남의 공장
  엣지 카드는 그대로 이름표.
되돌리면 실패: 두 곳 이름표가 없거나 조립 · 검수에 생김 · 차례가 색으로 바뀜 · 묶음 글이 생김 · 엣지 칩이 작업 중 탭에 나옴.
이름은 모두 지어낸 값(박엣지 · 김엣지 · 김재단 · 박반장 · 손님 가람 · 구름 · 해솔 · 가온 …).
"""
from __future__ import annotations

import copy
import re

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order
from tests.domains.test_production_edge_color_1202 import DAY, NONE_TEXT, _board_seed, _cards, _seed
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_flow_screen import HOME, HOME_CREW, _page
from tests.support.production_factory_seed import put_mark
from tests.support.production_part_claim_seed import login, make_user, mark
from tests.support.production_roles import label

HEAD = re.compile(r'<span class="pp-colorhd([^"]*)"(?: data-pp-cw="\d+")?><b>(.*?)</b>(<small data-pp-colorn[^>]*>.*?</small>)?</span>', re.S)


def _arts(html: str, marker: str) -> list[dict]:
    """``marker`` 가 붙은 카드(article) 차례대로 {key, head, rare, none, n, run, item}."""
    out = []
    for art in re.findall(r'<article class="pp-card[^"]*"[^>]*' + marker + r'.*?</article>', html, re.S):
        head = HEAD.search(art)
        item = re.search(r'<span class="fph-dr__pr pp-item">(.*?)</span>\s*\n', art, re.S).group(1)
        out.append({
            "key": re.search(r'data-key="([^"]+)"', art).group(1),
            "head": re.sub(r"<[^>]+>", "", head.group(2)) if head else None,
            "rare": re.findall(r'<span class="is-rare">([^<]*)</span>', head.group(2)) if head else None,
            "none": bool(head) and "is-none" in head.group(1),
            "n": bool(head and head.group(3)),
            "run": "data-pp-run" in art,
            "item": re.sub(r"<[^>]+>", "", item),
            "item_c": re.findall(r'<span class="pp-item__c" hidden>([^<]*)</span>', item),
        })
    return out


def _screen(html: str) -> str:
    return html[html.index("data-flow-screen"):html.index('class="pp-overlays"')]


# --------------------------------------------------------------------------- #
# '작업 중' 탭
# --------------------------------------------------------------------------- #
def test_작업_중_탭_재단_카드에_이름표_빨간_글_차례는_그대로(client, cohort) -> None:
    _edge, _other, lead, o = _board_seed(client)
    cutter = make_user("김재단", part="cut")
    put_mark(o["nuri"], 0, "cut", "NEED", cutter)  # 재단 작업 중 · 완료 — 옛 엣지 기록(_board_seed)은 칩에 안 나온다
    put_mark(o["noeul"], 0, "cut", "DONE", cutter)
    scr = _screen(_page(client, lead, HOME_CREW + "&part=cut"))
    people, none = scr.split('<section class="fpf-none is-full">')
    held, free = _arts(people, "data-pp-card "), _arts(none, "data-pp-card ")
    # 사람 묶음(김재단 · 누리 작업 중) — 네 색 샌드그레이 = 지금 글자색
    assert [(c["key"], c["head"], c["rare"]) for c in held] == [(o["nuri"].keys[0], "샌드그레이", [])]
    # 미정 = 차례 그대로(시공일 없음 → 주문 · 장 번호 순, 색으로 안 모음 — 날짜 판이면 클린 화이트 들꽃이 맨 앞)
    order = [o[k].keys[j] for k, j in (("gaRam", 0), ("guRum", 0), ("sol", 0), ("sol", 1), ("deul", 0), ("hani", 0),
                                         ("dawn", 0), ("eun", 0), ("moon", 0))]
    assert [c["key"] for c in free] == order
    assert [c["head"] for c in free] == ["포그 그레이", "포그그레이", "포그그레이", "메이플", "클린 화이트", "화이트 · 메이플", "화이트 · 메이플",
                                       "바탕 포그그레이 홈바 티크 우드", "아이보리"]
    assert [c["rare"] for c in free] == [[], [], [], ["메이플"], [], ["메이플"], ["메이플"], ["바탕 포그그레이 홈바 티크 우드"], ["아이보리"]]
    assert not any(c["none"] for c in free)  # 못 이은 장(품목 둘)도 품목 색 모두(사장님 2026-12-18) — 색 모름 안내 글은 다온(색 빈 품목)에서 본다
    assert not any(c["n"] or c["run"] for c in held + free)  # "같은 색 N장" · 묶음 번호 없음(이 탭은 이름표와 빨간 글만)
    assert "data-pp-colorn" not in scr and "data-pp-run" not in scr
    # 품목 줄 = 날짜 판 카드와 같이 색은 숨은 칸(베끼는 글은 "치수 · 색 · 품목 이름" 그대로)
    assert free[0]["item_c"] == ["포그 그레이 · "] and free[0]["item"] == "W2400 · 포그 그레이 · 붙박이장1"


def test_작업_중_탭_전체_칩은_재단_카드만_이름표_다른_파트는_그대로(client, cohort) -> None:
    _edge, _other, lead, o = _board_seed(client)  # 김엣지가 누리 엣지를 맡은 옛 기록이 DB 에 있다 — 칩에는 안 나온다
    cutter, builder = make_user("김재단", part="cut"), make_user("박조립", part="assemble")
    login(client, cutter)
    assert mark(client, o["moon"], 0, "cut", "take", "none").status_code == 200
    login(client, builder)
    assert mark(client, o["gaRam"], 0, "assemble", "take", "none").status_code == 200
    scr = _screen(_page(client, lead, HOME_CREW))
    by_part = re.findall(rf'<h3 class="fpf-g">([^<]+) <small>· ({label("cut")}|{label("edge")}|{label("assemble")}) (\d)장</small></h3>', scr)
    assert by_part == [("김재단", label("cut"), "1"), ("박조립", label("assemble"), "1")]  # 엣지 칩 없음(보기만)
    assert "김엣지" not in scr
    cut_card = scr[scr.index("김재단 <small>"):scr.index("박조립 <small>")]
    asm_card = scr[scr.index("박조립 <small>"):]
    assert "W2400 · 아이보리 · 붙박이장1" in re.sub(r"<[^>]+>", "", cut_card)  # 재단 카드 = 이름표(색 글은 품목 줄 숨은 칸에도)
    assert '<span class="pp-colorhd"><b><span>아이보리</span></b></span>' not in cut_card  # 아이보리는 드문 색이라 빨간 글
    assert '<span class="pp-colorhd"><b><span class="is-rare">아이보리</span></b></span>' in cut_card
    assert "pp-colorhd" not in asm_card and "pp-item__c" not in asm_card  # 조립 카드 = 지금 그대로(품목 줄에 색)
    for part in ("assemble", "inspect"):  # 다른 파트 칩 = 이름표 · 숨은 색 칸 · 묶음 없음
        other = _screen(_page(client, lead, HOME_CREW + "&part=" + part))
        assert "pp-colorhd" not in other and "pp-item__c" not in other and "data-pp-run" not in other


# --------------------------------------------------------------------------- #
# 남의 공장 카드(2공장)
# --------------------------------------------------------------------------- #
def _second(seed, sheets: list[int]) -> None:
    """그 주문 장(번호들)을 2공장으로 — 공장 지정 API 가 쓰는 꼴(``drawing_factory.sheets``)."""
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    files = sd["drawing_current_files"]
    sd["drawing_factory"] = {"sheets": {files[j]["sheet_id"]: 2 for j in sheets}, "files": {}, "at": "2026-12-02T00:00:00+00:00",
                             "by_name": "오가람"}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _elsewhere_seed():
    """1공장 장 하나 + 2공장 장 넷(네 색 · 드문 색 · 색 모름 · 색 둘) — 이은 품목 색."""
    hae = _seed("해솔", [[0], [1]], ["포그그레이", "메이플"])
    gaon = _seed("가온", [[0]], ["월넛"])
    daon = _seed("다온", [[0]], [""])
    bit = _seed("빛솔", [[0, 1]], ["화이트", "체리"])
    for seed, sheets in ((hae, [1]), (gaon, [0]), (daon, [0]), (bit, [0])):
        _second(seed, sheets)
    return hae, gaon, daon, bit


def test_남의_공장_엣지_카드에_이름표_빨간_글_차례는_그대로(client, cohort) -> None:
    edge, lead = make_user("박엣지", part="edge"), make_user("박반장", lead=True)
    hae, gaon, daon, bit = _elsewhere_seed()
    want = {hae.keys[1]: ("메이플", ["메이플"], False), gaon.keys[0]: ("월넛", ["월넛"], False), daon.keys[0]: (NONE_TEXT, [], True),
            bit.keys[0]: ("화이트 · 체리", ["체리"], False)}
    cut = _page(client, lead, HOME + "?tab=parts&part=cut" + DAY)  # 지금 차례(재단 판, 주문 · 장 번호 순)
    now = [c["key"] for c in _arts(cut[cut.index('<section class="pp-elsewhere"'):], "data-pp-elsewhere ")]
    assert sorted(now) == sorted(want)
    for who, url in ((edge, HOME + "?tab=parts" + DAY), (lead, HOME + "?tab=parts&part=edge" + DAY), (lead, HOME + "?tab=parts&part=cut" + DAY)):
        html = _page(client, who, url)
        away = _arts(html[html.index('<section class="pp-elsewhere"'):], "data-pp-elsewhere ")
        assert [c["key"] for c in away] == now  # 차례 그대로(색으로 안 모음)
        assert {c["key"]: (c["head"], c["rare"], c["none"]) for c in away} == want  # 드문 색 빨강 · 색 모름 = 회색 안내 글
        assert not any(c["n"] or c["run"] for c in away)  # 묶음 글 · 번호 없음
        hae2 = next(c for c in away if c["key"] == hae.keys[1])
        assert hae2["item_c"] == ["메이플 · "] and hae2["item"] == "W2400 · 메이플 · 붙박이장2"  # 품목 줄 색은 숨은 칸
        mine = _cards(html)  # 내 공장 카드(해솔 1/2)는 지금처럼
        assert [(c["key"], c["head"]) for c in mine] == [(hae.keys[0], "포그그레이")]


def test_남의_공장_카드_다른_파트는_지금_그대로(client, cohort) -> None:
    builder, lead = make_user("김조립", part="assemble"), make_user("박반장", lead=True)
    hae, _gaon, _daon, _bit = _elsewhere_seed()
    pages = [_page(client, builder, HOME + "?tab=parts" + DAY)]
    pages += [_page(client, lead, HOME + f"?tab=parts&part={p}" + DAY) for p in ("assemble", "inspect")]
    for html in pages:
        away = html[html.index('<section class="pp-elsewhere"'):]
        assert "pp-colorhd" not in away and "pp-item__c" not in away and away.count("data-pp-elsewhere ") == 4
        assert "W2400 · 메이플 · 붙박이장2" in re.sub(r"<[^>]+>", "", away)  # 품목 줄 색 그대로
