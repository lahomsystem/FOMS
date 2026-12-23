"""엣지 파트 도면 카드 색 이름표(사장님 2026-12-02 답 220 ~ 227 · 시안 2판) — 색 이름 크게 · 드문 색 빨강 · 같은 색끼리 모으기.

- 넷 판정: 띄어쓰기를 모두 뺀 글이 화이트 · 클린화이트 · 포그그레이 · 샌드그레이 가운데 하나와 똑같을 때만 지금 글자색(답 220 · 224).
  대조군: '화이트색' · '화이트 무광' · 섞인 글 · 아이보리 = 빨강.
- 빨강 조각: 색이 둘이면 드문 쪽만(화이트 · 메이플 → 메이플), 한 칸에 손으로 여러 색을 적은 글은 쪼개지 않고 통째 빨강.
- 빈 값: "색은 도면에서 확인해 주세요"(작은 회색 글 — 빨강 아님, 답 222).
- 이름표는 엣지와 재단(2026-12-10 "재단 탭에서도 엣지 탭처럼 위에 컬러 표기")에만 — 묶음 · "같은 색 N장" · 색 차례는 엣지만. 조립 · 검수는
  이름표 · 묶음 없음, 품목 줄 · 순서 지금 그대로. 쿼리 수 그대로.
- 엣지는 보기만(2026-12-10) — 맡기 · 완료 단추가 없어 누를 수 없다. 작업 중 · 완료 칸은 옛 기록을 DB 에 직접 심어 만든다.
  ('작업 중' 탭 · 남의 공장 엣지 카드 이름표는 답 234 — test_production_edge_label_more_1202.)
- 정렬(답 225 · 226): 상태 차례 안에서 넷(정한 차례) → 드문 색 가나다 → 색 둘 → 모르는 장.
- "같은 색 N장"(답 227): 묶음 첫 카드에만, 한 장이면 없음. 받아 오기 · 내 누름 · 맡아서 판에서 빠질 때 화면이 다시 센다(node).
- '내 공정' 탭 재단 카드에도 이름표(묶음 글 없음) — 엣지는 '내 공정'에서 빠졌다.
되돌리면 실패: 이름표가 없거나 다른 파트에 생김 · 빨강 규칙 · 모으기 · N장 글 · 다시 세기.
이름은 모두 지어낸 값(박엣지 · 김엣지 · 김재단 · 박반장 · 손님 가람 · 구름 · 솔바람 …).
"""
from __future__ import annotations

import re
from itertools import count
from pathlib import Path

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production.part_board import sort_cards
from foms.services.production.part_color import GROUP_NONE, GROUP_TWO, card_color, color_rank, color_runs, is_common
from models import Order, ProductionRun
from tests.domains.test_production_flow_read import Seed, cohort  # noqa: F401
from tests.domains.test_production_flow_screen import HOME, _node, _page
from tests.domains.test_production_home_query_count import _count_queries_and_marks
from tests.support.production_factory_seed import TABLET, put_mark, set_cookies
from tests.support.production_part_claim_seed import HOME_MINE, login, make_user, mark

ROOT = Path(__file__).resolve().parents[2]
_seq = count(1)
NONE_TEXT = "색은 도면에서 확인해 주세요"
DAY = "&day=none"


# --------------------------------------------------------------------------- #
# 준비물 — 장마다 이은 품목(색)을 정한 생산 주문
# --------------------------------------------------------------------------- #
def _seed(name: str, sheets: list[list[int]], colors: list[str], *, linked: bool = True) -> Seed:
    """생산 주문 — 품목 색 ``colors``, 도면 장마다 이은 품목 번호 ``sheets``(``linked`` 거짓이면 잇지 않는다). 시공일 없음(같은 장)."""
    prefix = f"ec{next(_seq)}"
    files = [{"key": f"{prefix}/d{j}.png", "filename": f"d{j}.png", "sheet_id": f"{prefix}-s{j}",
              **({"item_uids": [f"idx:{i}" for i in idx]} if linked else {})} for j, idx in enumerate(sheets)]
    items = [{"product_name": f"붙박이장{i + 1}", "spec_width": "2400", **({"color": c} if c else {})} for i, c in enumerate(colors)]
    sd = {"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": name}}, "drawing_current_files": files, "items": items}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status="PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()
    return Seed(order.id, tuple(f["key"] for f in files))


def _board_seed(client):
    """넷 · 띄어쓰기 섞임 · 드문 색 · 섞인 글 · 색 둘 · 빈 값 · 작업 중 · 완료가 섞인 엣지 판."""
    edge, other, lead = make_user("박엣지", part="edge"), make_user("김엣지", part="edge"), make_user("박반장", lead=True)
    o = {
        "gaRam": _seed("가람", [[0]], ["포그 그레이"]),
        "guRum": _seed("구름", [[0]], ["포그그레이"]),
        "sol": _seed("솔바람", [[0], [1]], ["포그그레이", "메이플"]),
        "deul": _seed("들꽃", [[0]], ["클린 화이트"]),
        "hani": _seed("하늬", [[0, 1, 2]], ["화이트", "메이플", " 화이트 "]),
        "dawn": _seed("새벽별", [[0]], ["화이트", "메이플"], linked=False),
        "eun": _seed("은하수", [[0]], ["바탕 포그그레이 홈바 티크 우드"]),
        "moon": _seed("달빛", [[0]], ["아이보리"]),
        "nuri": _seed("누리", [[0]], ["샌드그레이"]),
        "noeul": _seed("노을", [[0]], ["포그그레이"]),
    }
    put_mark(o["nuri"], 0, "edge", "NEED", other)  # 남이 작업 중 — 엣지는 보기만이라 단추로 못 누른다(옛 기록을 직접 심는다)
    put_mark(o["noeul"], 0, "edge", "DONE", other)  # 완료
    return edge, other, lead, o


def _grid(html: str) -> str:
    start = html.index("data-pp-grid", html.index('data-pp-pane="none"'))
    return html[start:html.index('<p class="pp-empty" data-pp-empty', start)]


def _cards(html: str) -> list[dict]:
    """판 카드 차례대로 {key, run, head, n, rare, item}."""
    out = []
    for art in re.findall(r"<article class=\"pp-card[^\"]*\"[^>]*data-pp-card.*?</article>", _grid(html), re.S):
        head = re.search(r'<span class="pp-colorhd[^"]*"(?: data-pp-cw="\d+")?><b>(.*?)</b>(?:<small data-pp-colorn( hidden)?>(.*?)</small>)?</span>', art, re.S)
        out.append({
            "key": re.search(r'data-key="([^"]+)"', art).group(1),
            "run": (re.search(r'data-pp-run="([^"]*)"', art) or [None, None])[1],
            "head": re.sub(r"<[^>]+>", "", head.group(1)) if head else None,
            "rare": re.findall(r'<span class="is-rare">([^<]*)</span>', head.group(1)) if head else None,
            "n": (head.group(3) or "") if head and head.group(3) is not None and not head.group(2) else "",
            "item": re.sub(r"<[^>]+>", "", re.search(r'<span class="fph-dr__pr pp-item">(.*?)</span>\s*\n', art, re.S).group(1)),
        })
    return out


# --------------------------------------------------------------------------- #
# 넷 판정 · 빨강 조각 · 빈 값
# --------------------------------------------------------------------------- #
def test_넷_판정은_띄어쓰기만_무시하고_똑같을_때만() -> None:
    for text in ("화이트", "클린 화이트", "클린화이트", "포그 그레이", " 포그그레이 ", "샌드　그레이", "샌드그레이"):
        assert is_common(text), text
    for text in ("화이트색", "화이트 무광", "아이보리", "메이플", "바탕 포그그레이 홈바 티크 우드", "포그그레이2", "", "그레이"):
        assert not is_common(text), text  # 대조군: 비슷한 글 맞추기 · 섞인 글 맞추기는 하지 않는다


def test_빨강_조각_색_둘은_드문_쪽만_섞인_글은_통째() -> None:
    sd = {"items": [{"product_name": "붙박이장", "color": "화이트"}, {"product_name": "화장대", "color": "메이플"},
                    {"product_name": "수납장", "color": "화 이트"}]}
    two = card_color(sd, {"key": "a.png", "item_uids": ["idx:0", "idx:1", "idx:2"]}, "화이트", "edge")
    assert two["segs"] == [{"text": "화이트", "rare": False}, {"text": "메이플", "rare": True}]  # 같은 색(띄어쓰기만 다름)은 한 번
    assert (two["text"], two["group"]) == ("화이트 · 메이플", GROUP_TWO)
    mixed = card_color({"items": [{"product_name": "홈바장", "color": "바탕 포그그레이 홈바 티크 우드"}]},
                       {"key": "b.png", "item_uids": ["idx:0"]}, "", "edge")
    assert mixed["segs"] == [{"text": "바탕 포그그레이 홈바 티크 우드", "rare": True}]  # 쪼개지 않고 한 글 = 빨강
    one = card_color({"items": [{"product_name": "장", "color": "포그 그레이"}]}, {"key": "c.png", "item_uids": ["idx:0"]}, "", "edge")
    assert one["segs"] == [{"text": "포그 그레이", "rare": False}] and one["group"] == "포그그레이"  # 글은 적힌 그대로


def test_빈_값과_못_이은_장은_카드_색_칸_그대로() -> None:
    two_items = {"items": [{"product_name": "장", "color": "화이트"}, {"product_name": "대", "color": "메이플"}]}
    unlinked = card_color(two_items, {"key": "a.png"}, "", "edge")  # 품목 둘 · 못 이은 장 = 품목 색 모두(사장님 2026-12-18)
    assert (unlinked["text"], unlinked["group"]) == ("화이트 · 메이플", GROUP_TWO)
    same = card_color({"items": [{"product_name": "장", "color": "클린 화이트"}, {"product_name": "대", "color": "클린화이트"}]},
                      {"key": "a.png"}, "", "edge")  # 운영 #6580 모양 — 띄어쓰기만 다른 같은 색 = 하나
    assert (same["text"], same["group"]) == ("클린 화이트", "클린화이트")
    no_color = {"items": [{"product_name": "장"}, {"product_name": "대", "color": " "}]}
    empty = card_color(no_color, {"key": "a.png"}, "", "edge")  # 품목에 색이 하나도 없을 때만 안내 글
    assert (empty["segs"], empty["text"], empty["group"]) == ([], "", GROUP_NONE)
    order_card = card_color(two_items, {"key": "@order"}, "아이보리", "edge")  # '도면 없음' 주문 카드 = 카드 색 칸(첫 품목) 그대로
    assert order_card["segs"] == [{"text": "아이보리", "rare": True}]
    cut = card_color(two_items, {"key": "a.png"}, "", "cut")  # 재단도 이름표(2026-12-10) — 못 이은 장도 같은 규칙
    assert (cut["text"], cut["group"]) == ("화이트 · 메이플", GROUP_TWO)
    for part in ("assemble", "inspect"):
        assert card_color(two_items, {"key": "a.png"}, "", part) is None  # 조립 · 검수는 이름표 없음


# --------------------------------------------------------------------------- #
# 정렬 · "같은 색 N장"
# --------------------------------------------------------------------------- #
def _c(pos: int, state: str, colors: list[str], **extra) -> dict:
    color = card_color({"items": [{"product_name": "x", "color": c} for c in colors]},
                       {"key": "k", "item_uids": [f"idx:{i}" for i in range(len(colors))]}, "", "edge")
    return {"order_pos": pos, "no": 1, "state": state, "color": color, **extra}


def test_정렬은_상태_차례_안에서_넷_드문_색_가나다_색_둘_모르는_장() -> None:
    cards = [_c(0, "none", ["아이보리"]), _c(1, "none", ["포그그레이"]), _c(2, "need", ["화이트"]), _c(3, "none", []),
             _c(4, "none", ["화이트", "메이플"]), _c(5, "none", ["메이플"]), _c(6, "none", ["샌드 그레이"]), _c(7, "done", ["화이트"]),
             _c(8, "none", ["클린화이트"]), _c(9, "none", ["화이트"]), _c(10, "none", ["포그 그레이"]), _c(11, "none", ["화이트"], block={"kind": "hold"}),
             _c(12, "need", ["메이플"]), _c(13, "none", ["바탕 포그그레이 홈바 티크 우드"])]
    got = [c["order_pos"] for c in sort_cards(cards, "edge")]
    # 미정: 화이트 · 클린화이트 · 포그그레이(둘) · 샌드그레이 · 메이플 · 바탕… · 아이보리 · 색 둘 · 모르는 장 → 작업 중 → 완료 → 막힘
    assert got == [9, 8, 1, 10, 6, 5, 13, 0, 4, 3, 2, 12, 7, 11]
    assert [c["order_pos"] for c in sort_cards([dict(c) for c in cards], "cut")] == got  # 재단도 같은 색끼리(2026-12-10)
    plain = [dict(c, color=None) for c in cards]  # 대조군: 조립 · 검수는 지금 차례(상태 → 주문 · 장 번호) 그대로
    assert [c["order_pos"] for c in sort_cards(plain, "assemble")] == [0, 1, 3, 4, 5, 6, 8, 9, 10, 13, 2, 12, 7, 11]
    assert color_rank(cards[0], "assemble") == () and color_runs(plain, "inspect", lambda c: 0) == plain


def test_같은_색_N장은_묶음_첫_안_끝낸_카드에만_한_장이면_없음() -> None:
    cards = sort_cards([_c(0, "none", ["포그그레이"]), _c(1, "none", ["포그 그레이"]), _c(2, "none", ["포그그레이"]),
                        _c(3, "none", ["메이플"]), _c(4, "need", ["포그그레이"]), _c(5, "need", ["포그그레이"]),
                        _c(6, "none", ["화이트", "메이플"]), _c(7, "none", ["화이트", "메이플"]), _c(8, "done", ["포그그레이"])], "edge")
    got = [(c["order_pos"], c["color"]["run"], c["color"]["n"]) for c in cards]
    # 미정 포그그레이 셋(첫 카드만 3) · 메이플 하나(글 없음) · 색 둘 묶음(세지 않음) · 작업 중 포그그레이 둘(따로 센다) · 완료(0)
    assert got == [(0, "1", 3), (1, "1", 0), (2, "1", 0), (3, "2", 0), (6, "", 0), (7, "", 0), (4, "4", 2), (5, "4", 0), (8, "5", 0)]


# --------------------------------------------------------------------------- #
# 화면 — 엣지 판 · 다른 파트 그대로 · '내 공정' · '작업 중'
# --------------------------------------------------------------------------- #
def test_엣지_판_이름표_빨강_모으기_N장(client, cohort) -> None:
    edge, _other, lead, o = _board_seed(client)
    cards = _cards(_page(client, edge, HOME + "?tab=parts" + DAY))
    heads = ["".join(c["head"].split()) for c in cards]
    assert heads == ["클린화이트", "포그그레이", "포그그레이", "포그그레이", "메이플", "바탕포그그레이홈바티크우드", "아이보리",
                     "화이트·메이플", "화이트·메이플", "샌드그레이", "포그그레이"]
    fog = {o["gaRam"].keys[0], o["guRum"].keys[0], o["sol"].keys[0]}
    assert {c["key"] for c in cards[1:4]} == fog and "포그 그레이" in {c["head"] for c in cards[1:4]}  # 띄어쓰기만 다른 글 = 한 묶음, 글은 적힌 그대로
    now = [c["key"] for c in _cards(_page(client, lead, HOME + "?tab=parts&part=cut" + DAY))]  # 지금 차례(모두 미정 — 주문 차례)
    assert [c["key"] for c in cards[1:4]] == [k for k in now if k in fog]  # 묶음 안 = 주문 · 장 번호 차례 그대로
    assert [c["n"] for c in cards] == ["", "같은 색 3장", "", "", "", "", "", "", "", "", ""]
    assert [c["rare"] for c in cards[:9]] == [[], [], [], [], ["메이플"], ["바탕 포그그레이 홈바 티크 우드"], ["아이보리"], ["메이플"], ["메이플"]]
    assert cards[1]["run"] == cards[2]["run"] == cards[3]["run"] and cards[7]["run"] is None and cards[8]["run"] is None
    # 품목 줄 = 치수 · 품목 이름(색은 이름표로 — 베끼는 글에는 숨은 색 그대로 "치수 · 색 · 품목 이름")
    hani = next(c for c in cards[7:9] if c["item"].startswith("W2400"))  # 색 둘 묶음 둘(이은 장 · 못 이은 장) 가운데 이은 장
    assert hani["item"] == "W2400 · 화이트 · 메이플 · 붙박이장1, 붙박이장2, 붙박이장3"
    html = _page(client, edge, HOME + "?tab=parts" + DAY)
    assert '<span class="pp-item__c" hidden>화이트 · 메이플 · </span>' in html
    assert "pp-colorhd is-none" not in html  # 못 이은 장(품목 둘)도 품목 색 모두라 안내 글 없음(사장님 2026-12-18)


def test_조립_검수는_이름표_묶음_없이_지금_그대로(client, cohort) -> None:
    _edge, _other, lead, o = _board_seed(client)
    assembler = make_user("김조립", part="assemble")
    pages = [_page(client, lead, HOME + f"?tab=parts&part={p}" + DAY) for p in ("assemble", "inspect")]
    pages.append(_page(client, assembler, HOME + "?tab=parts" + DAY))
    for html in pages:
        assert "pp-colorhd" not in html and "pp-item__c" not in html and "data-pp-run" not in html and "data-pp-colorn" not in html
    plain = _cards(pages[0])
    # 차례 = 지금 규칙(상태 → 주문 · 장 번호): 조립은 모두 미정이라 주문 차례 그대로(색으로 안 모음 — 솔바람 두 장이 붙어 선다),
    # 품목 줄 = "치수 · 색 · 품목 이름"(첫 품목 색)
    keys = [c["key"] for c in plain]
    assert len(keys) == 11 and keys.index(o["sol"].keys[1]) == keys.index(o["sol"].keys[0]) + 1
    assert next(c for c in plain if c["key"] == o["hani"].keys[0])["item"] == "W2400 · 화이트 · 붙박이장1, 붙박이장2, 붙박이장3"
    assert next(c for c in plain if c["key"] == o["eun"].keys[0])["item"] == "W2400 · 바탕 포그그레이 홈바 티크 우드 · 붙박이장1"
    # 재단은 엣지처럼 이름표 + 같은 색끼리 모아 "같은 색 N장"(2026-12-10) — 장 수는 조립과 같다
    cut_html = _page(client, lead, HOME + "?tab=parts&part=cut" + DAY)
    cut = _cards(cut_html)
    assert "pp-colorhd" in cut_html and "data-pp-run" in cut_html and "같은 색 " in cut_html
    assert sorted(c["key"] for c in cut) == sorted(keys) and [c["key"] for c in cut] != keys  # 같은 장들이 색 차례로 다시 선다
    runs = [c["run"] for c in cut if c["run"]]
    assert all(runs.index(r) + runs.count(r) - 1 == len(runs) - 1 - runs[::-1].index(r) for r in runs)  # 한 묶음은 붙어 선다
    assert next(c for c in cut if c["key"] == o["eun"].keys[0])["head"] == "바탕 포그그레이 홈바 티크 우드"  # 섞인 글 = 통째 한 이름표


def test_내_공정_탭_재단_카드는_이름표만(client, cohort) -> None:
    _edge, _other, _lead, o = _board_seed(client)
    cutter = make_user("김재단", part="cut")
    login(client, cutter)
    for key in ("moon", "gaRam"):
        assert mark(client, o[key], 0, "cut", "take", "none").status_code == 200
    mine = _page(client, cutter, HOME_MINE)
    screen = mine[mine.index("data-flow-screen"):mine.index('class="pp-overlays"')]
    assert screen.count('<span class="pp-colorhd">') == 2 and '<span class="is-rare">아이보리</span>' in screen
    assert "data-pp-colorn" not in screen and "data-pp-run" not in screen  # 묶음 글은 날짜 판만(이 탭은 주문 묶음 차례 그대로)
    # '작업 중' 탭 · 남의 공장 카드도 이름표(답 234) — test_production_edge_label_more_1202


def test_쿼리_수는_다른_파트와_같다(client, cohort) -> None:
    edge, _other, lead, _o = _board_seed(client)
    assembler = make_user("김조립", part="assemble")  # 이름표 없는 파트가 기준

    def q(who, url: str) -> tuple[int, str]:
        login(client, who)
        set_cookies(client, TABLET)
        assert client.get(url).status_code == 200  # warmup
        resp, n, _marks = _count_queries_and_marks(lambda: client.get(url))
        return n, resp.get_data(as_text=True)

    edge_n, edge_html = q(edge, HOME + "?tab=parts" + DAY)
    plain_n, _plain_html = q(assembler, HOME + "?tab=parts" + DAY)
    assert "pp-colorhd" in edge_html and edge_n == plain_n, (edge_n, plain_n)
    lead_edge, html = q(lead, HOME + "?tab=parts&part=edge" + DAY)
    lead_cut, cut_html = q(lead, HOME + "?tab=parts&part=cut" + DAY)
    lead_plain, _html = q(lead, HOME + "?tab=parts&part=assemble" + DAY)
    assert "같은 색 3장" in html and "pp-colorhd" in cut_html and lead_edge == lead_cut == lead_plain, (lead_edge, lead_cut, lead_plain)


def test_이름표_꼴은_시안대로_22px_굵게_빨강은_경고_토큰_작업_중_칸은_맨_위_한_줄() -> None:
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8"), flags=re.S)
    head = re.search(r"\.pp-card \.pp-colorhd > b \{([^}]*)\}", css).group(1)
    assert "font-size: calc(22px * var(--foms-fs, 1))" in head and "font-weight: 800" in head
    assert "line-clamp" not in head and "overflow: hidden" not in head  # 긴 색 이름도 자르지 않는다(꺾어 다 보인다)
    assert ".pp-card .pp-colorhd .is-rare { color: var(--fph-danger); }" in css
    assert ".pp-card .pp-colorhd.is-none > b { font-size: calc(16px * var(--foms-fs, 1)); font-weight: 700; color: var(--fph-text2);" in css
    assert ".pp-card .pp-colorhd > small { margin-left: auto;" in css and "font-size: calc(15px * var(--foms-fs, 1))" in css
    assert ".pp-grid.is-need .pp-card > .pp-colorhd { grid-column: 1 / -1; grid-row: 1; }" in css
    assert ".pp-grid.is-need .pp-card:has(> .pp-colorhd) > .pp-actbox { grid-row: 6; }" in css
    styles = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
    scripts = (ROOT / "templates/production/partials/home_scripts.html").read_text(encoding="utf-8")
    assert "parts.css') }}?v=20261223c" in styles and "parts-fresh.js') }}?v=20261202f" in scripts
    assert scripts.count("foms-production-flow.js') }}?v=20261223a") == 2


# --------------------------------------------------------------------------- #
# 화면 JS — 맡아서 판에서 빠짐 · 받아 오기 뒤 다시 세기
# --------------------------------------------------------------------------- #
def test_js_받아_오기로_끝나면_다시_센다(client, cohort, tmp_path) -> None:
    """엣지는 보기만이라 맡아서 판에서 빠지는 일이 없다(2026-12-10) — 판 글은 받아 오기로 옛 기록이 끝남으로 와야 바뀐다."""
    edge, other, _lead, o = _board_seed(client)
    url = HOME + "?tab=parts" + DAY
    html = _page(client, edge, url)
    since = re.search(r'data-pp-since="([^"]+)"', html).group(1)
    by_key = {o[k].keys[0]: o[k] for k in ("gaRam", "guRum", "sol")}
    first, second, third = (by_key[c["key"]] for c in _cards(html)[1:4])  # 포그그레이 묶음 차례대로
    put_mark(second, 0, "edge", "DONE", other)  # 둘째 장이 옛 기록으로 끝남 — 받아 오기로 온다
    synced = client.get(f"/api/production/part-marks?order_ids={second.id}&since={since}").get_json()
    res = _node(html, tmp_path, {"href": url, "fresh": True,
                                 "gets": [{"match": "/api/production/part-marks?", "json": synced}],
                                 "steps": [{"do": "colors"}, {"do": "sync"}, {"do": "colors"}]})
    before, after_sync = (dict(s["colors"]) for s in res["out"] if s["do"] == "colors")
    assert before[first.keys[0]] == "같은 색 3장" and before[second.keys[0]] == "" and before[third.keys[0]] == ""
    assert after_sync[first.keys[0]] == "같은 색 2장" and after_sync[third.keys[0]] == ""  # 끝난 장은 빠지고 남은 둘로 다시 센다
    assert second.keys[0] not in after_sync or after_sync[second.keys[0]] == ""
