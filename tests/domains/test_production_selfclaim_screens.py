"""파트 맡기 고침 P1 화면(설계서 2026-11-23 §8 · 승인 때 고친 것 1~3) — 그려진 HTML · JS 배선 구조.

* 2026-11-25 multi-holder §8-2 로 낱말이 바뀌었다: [작업 시작] · "박재단 작업 중"(+ [같이 작업]) · 관리자 · 보기만 칸도 "김재단 작업 중" ·
  [시작 취소] · "내 작업" 꼬리 · "재단 완료 · 김민준"('끝' → '완료') · 아침 칩 "어제부터 내 작업". 그대로: [되돌리기] · "안 본 도면" ·
  거르개 글 · "미정" · "재단 3/5" · "n장 미완료" · "바뀐 기록 보기".
* 막힌 칸 = button aria-disabled + 까닭(서버 거절 글) — 누를 수 있고(초점) 말풍선이 뜬다. 남이 맡은 칸 = 누르면 [담당 바꾸기] 창.
* 작업 시트: 카드 쓴 파트 칸 옆 글 · 막힘 글 자리 · [바뀐 기록 보기] · 회색 [제작 완료] 까닭 · 반장 손 체크 확인 창.
대조군: 읽기 전용 · 카드를 안 쓴 주문은 지금 꼴(새 단추 · 새 글 없음).
"""
from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
from html import unescape
from pathlib import Path

import pytest

from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.part_constants import PART_CUT, PART_EDGE
from tests.support import production_words_complete as complete_words
from tests.support import production_words_work as work_words
from tests.support.node_check_runners import run_page_check
from tests.support.production_factory_seed import TABLET, factory_user, mixed_order
from tests.support.production_find import card_of, row_of
from tests.support.production_open_home import cohort, open_home  # noqa: F401
from tests.support.production_open_sheet import SHEET, open_sheet
from tests.support.production_orders import lead, plain_order, put_mark, worker
from tests.support.production_part_claim_seed import login
from tests.support.production_press import claim, done
from tests.support.production_roles import FIRST_WORK, LAST_WORK, label, rest_after

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/production"
FLOW_CHECK = ROOT / "tests/support/production_flow_node_checks.js"
NEW_JS = ("foms-production-parts-claim.js", "foms-production-parts-modal.js", "foms-production-sheet-parts.js")
TOUCHED_JS = NEW_JS + ("foms-production-parts.js", "foms-production-parts-viewer.js", "foms-production-parts-sync.js",
                       "foms-production-sheet-page.js", "foms-production-home-steps.js",
                       "foms-production-parts-crew.js",  # 여러 명 같이 작업 M2(2026-11-25 multi-holder)
                       "foms-production-parts-cancel.js")  # 취소 창 미리 안내 조각(11-27 덧붙임 둘 — 창 글 파일에서 옮김)
_REASON = "자재 기다림"
_HELD = {"production": {"hold": {"active": True, "reason": _REASON}}}
#: 카드 시험은 '기본' 단추가 있는 재단 판을 본다(공정 차례가 바뀌어도 그대로). 차례가 뜻을 가진 날짜 줄 · 작업 시트만 ``FIRST_WORK``.
_CANCEL = work_words.start_cancel(PART_CUT).replace(" 취소", "&nbsp;취소")  # [시작 취소] 단추 글(줄이 안 갈리는 빈칸)


def _mark(order, j: int, state: str, who, *, part=PART_CUT, picked_at=None, handed=None) -> None:
    """표시 줄 하나를 지금 시각으로 심는다."""
    now = now_utc_naive()
    put_mark(order, j, part, state, who, picked_at=picked_at or now, done_at=now, handed=handed)


# --------------------------------------------------------------------------- #
# 파트 계정 카드
# --------------------------------------------------------------------------- #
def test_내_담당은_한_층_맡기_취소_남의_담당은_누름_칸_막힘은_까닭(client, cohort) -> None:  # noqa: F811
    me, park = worker(PART_CUT, name="김민준"), worker(PART_CUT, name="박재단")
    order = plain_order(4, day=0, name="한빛")
    held = plain_order(1, day=0, name="보류집", extra=_HELD)
    _mark(order, 0, "NEED", me, picked_at=now_utc_naive() - datetime.timedelta(days=1))
    _mark(order, 1, "NEED", park)
    _mark(order, 2, "DONE", me)
    me_id, held_id, order_id = me.id, held.id, order.id
    html = open_home(client, me)
    assert f'data-key="{order.keys[0]}"' not in html.split("data-pp-awaybox", 1)[0]  # 내 작업 카드는 날짜 판에서 빠지고 '내 공정' 탭에 같은 조각(2026-11-28 흐름)
    mine = card_of(open_home(client, None, tab="mine"), order, 0)
    assert f'<div class="pp-two is-mine"><button type="button" class="foms-prod-home__btn pp-release" data-pp-act="release">{_CANCEL}</button>' in mine
    assert f'<button type="button" class="fph-qr__done pp-act pp-fin is-pair" data-pp-act="done">{work_words.done(PART_CUT)}</button></div>' in mine
    assert f'<span class="pp-tag" data-pp-tag aria-label="{work_words.MY_WORK} · 어제부터">{work_words.MY_WORK} · <span class="is-old">어제부터</span></span>' in mine
    assert 'class="fph-dr__by pp-by has-tag"' in mine and f'data-picked-id="{me_id}"' in mine
    other = card_of(html, order, 1)
    assert 'class="fph-wi pp-act pp-st-taken pp-held" data-pp-act="held"' in other and f"<b>{work_words.working_by(park.name)}</b>" in other
    assert '<div class="pp-two pp-two--join is-three">' in other and f'data-pp-act="join">{work_words.join(PART_CUT)}</button></div>' in other  # §8-2 6 · 11-27 파트 이름
    assert "pp-tag" not in other
    assert work_words.done_by(PART_CUT, me.name) in card_of(html, order, 2) and f"{label(PART_CUT)} {work_words.UNDO_DONE}</button>" in card_of(html, order, 2)  # '끝' → '완료'(K4)
    assert f'data-pp-act="take">{work_words.start(PART_CUT)}</button>' in card_of(html, order, 3)  # 파트마다 [<파트> 시작](11-27)
    hold = card_of(html, held, 0)
    assert '<button type="button" class="fph-wi pp-act pp-st-hold" aria-disabled="true"' in hold and f">{work_words.hold_for(_REASON)}</button>" in hold
    assert f'data-pp-why="{work_words.HOLD_NOTE}"' in hold and 'data-pp-act="take"' not in hold
    assert f'aria-describedby="pp-why-{held_id}-1"' in hold and f'<p class="pp-why" id="pp-why-{held_id}-1" role="status" hidden></p>' in hold
    # 이름 줄 = 작업 시트 링크 · 시공 줄 감싸개 · 판 순서(미정 → 담당 → 완료)
    assert f'<a class="pp-ln pp-sheetlink" href="{SHEET}/{order_id}"' in mine and '<div class="pp-duerow">' in mine
    folder = order.keys[0].rsplit("/", 1)[0]  # 이 주문 도면 열쇠의 앞부분
    keys = re.findall(rf'data-key="{folder}/d(\d)\.png"', html.split("data-pp-awaybox", 1)[0])
    assert keys == ["3", "1", "2"]  # 파트 계정 날짜 판: 미정 → 담당 → 완료(11-27) — 내 작업(d0)은 '내 공정' 탭
    # 아침 칩(밤 넘긴 내 작업 1장) · 창 몸 글 · 고르기 · 거절 글 자리
    assert f'data-pp-mchip aria-expanded="false" aria-controls="pp-mpop">어제부터 {work_words.MY_WORK} 1장' in html
    assert '<p class="pp-mbody" data-pp-modal-body hidden></p>' in html and "data-pp-modal-choices" in html
    assert 'role="alert" aria-live="assertive"' in html
    # 30초 받아 오기 "어제부터" 판정 = 서버 KST 오늘
    cfg = json.loads(unescape(re.search(r'data-foms-parts-config="([^"]+)"', html).group(1)))
    assert cfg["today"] == get_today_kst().isoformat()


def test_손_체크한_파트_카드는_완료_칸이고_단추가_없다(client, cohort) -> None:  # noqa: F811
    me = worker(PART_CUT, name="김재단")
    order = plain_order(2, day=0, name="손집", done=(PART_CUT,))
    html = open_home(client, me)
    card = card_of(html, order, 0)
    assert 'data-state="hand"' in card and 'class="pp-card is-done"' in card
    assert ('<button type="button" class="fph-wi pp-act pp-st-done pp-hand" aria-disabled="true"' in card
            and f"<span>{work_words.done_by(PART_CUT, '박반장')}</span><small>작업 시트에서 완료</small></button>" in card)
    assert 'data-pp-act="' not in card and "안 본 도면 없어요" in html  # 미정 수 · 일괄 기본에서 빠짐


def test_보류_주문은_완료_기본_카드에도_막힘을_싣고_되돌린_뒤_그림_규칙이_서버와_같다(client, cohort) -> None:  # noqa: F811
    """완료 · 기본 카드에도 data-pp-block — 되돌리면(완료 → 담당 · 기본 → 안 봄) JS 가 그 값으로 그린다. 서버는 같은 상태를
    [시작 취소][보류 칸] · 보류 칸으로 그린다. JS 규칙(claim.special 은 상태와 상관없이 카드의 data-pp-block 을 읽음)은 아래 정적 단언."""
    me = worker(PART_CUT, name="김재단")
    held = plain_order(4, day=0, name="보류집", extra=_HELD)
    _mark(held, 0, "DONE", me)
    _mark(held, 1, "BASIC", me)
    _mark(held, 2, "NEED", me)  # = 완료 카드를 되돌린 뒤 상태(내 작업)
    html = open_home(client, me) + open_home(client, None, tab="mine")  # 담당(d2) = 내 작업 → '내 공정' 탭(2026-11-28 흐름, 같은 조각)
    for j in range(4):  # 완료 · 기본 · 담당 · 안 본 장 모두 같은 막힘 값
        card = card_of(html, held, j)
        assert 'data-pp-block="hold" data-pp-block-text="보류 · 자재 기다림"' in card, j
    done, basic = card_of(html, held, 0), card_of(html, held, 1)
    assert "재단 완료 · 김재단" in done and 'data-pp-act="undo"' in done  # 완료 취소는 보류에도 된다(§4-6)
    assert 'data-pp-act="undo"' in basic
    # 되돌린 뒤 상태의 서버 그림 = 내 작업 [시작 취소][보류 칸] · 안 본 장 = 보류 칸(단추 없음)
    mine = card_of(html, held, 2)
    assert '<div class="pp-two is-mine"><button type="button" class="foms-prod-home__btn pp-release" data-pp-act="release">재단 시작&nbsp;취소</button><button type="button" class="fph-wi pp-act pp-st-hold"' in mine
    fresh = card_of(html, held, 3)
    assert 'class="fph-wi pp-act pp-st-hold"' in fresh and 'data-pp-act=' not in fresh
    claim = (JS / "foms-production-parts-claim.js").read_text(encoding="utf-8")
    block = claim[claim.index("function block(card)"):claim.index("function whyId(")]
    assert block.index("attr(card, 'data-pp-block')") < block.index("preLeft(card)")  # 주문 막힘이 먼저(상태 무관)
    special = claim[claim.index("function special("):claim.index("function renderTag(")]
    assert "var b = block(card);" in special and "if (st === 'none') { if (b) { box.appendChild(blockChip(card, b)); } return !!b; }" in special
    assert "two.appendChild(b ? blockChip(card, b) : actBtn(" in special


def test_남은_N장_모두_기본은_막힌_안_본_장을_빼고_창_목록과_같다(client, cohort) -> None:  # noqa: F811
    me = worker(PART_CUT, name="김재단")
    plain_order(2, day=0, name="보통집")
    plain_order(3, day=0, name="보류한집", extra=_HELD)
    html = open_home(client, me)
    assert '<span class="pp-unseen" data-pp-unseen-text="2">안 본 도면 <b>2</b>장</span>' in html  # 글도 막힌 장 뺌(사장님 2026-11-26 — 두 숫자 같게)
    assert f'<span>{work_words.NOBODY} <span data-pp-count="unseen">2</span>장<span data-pp-all> 모두</span> {work_words.BASIC}</span>' in html  # 단추 = 막히지 않은 2장 · '미정'(12-01 답 100)
    bulk = re.search(r'<button type="button" class="foms-prod-home__btn" data-pp-act="bulk"[^>]*>', html).group(0)
    assert "hidden" not in bulk
    parts = (JS / "foms-production-parts.js").read_text(encoding="utf-8")
    assert "function bulkable(card) { return attr(card, 'data-state') === 'none' && !attr(card, 'data-pp-block') && attr(card, 'data-order-card') !== '1'; }" in parts  # 주문 카드 뺌(11-28)
    assert "unseen: bulkable(card) ? 1 : 0, look: bulkable(card) ? 1 : 0" in parts  # 단추 숫자 · 글 숫자 같은 기준
    assert "openModal('bulk', board.cardsOf(pane).filter(bulkable), btn);" in parts  # 창 목록 = 단추 숫자 기준


def test_모두_막힌_날은_모두_기본_단추가_숨는다(client, cohort) -> None:  # noqa: F811
    me = worker(PART_CUT, name="김재단")
    plain_order(2, day=0, name="보류만집", extra=_HELD)
    html = open_home(client, me)
    bulk = re.search(r'<button type="button" class="foms-prod-home__btn" data-pp-act="bulk"[^>]*>', html).group(0)
    assert bulk.endswith(" hidden>") and '<span data-pp-count="unseen">0</span>' in html
    assert '<span class="pp-unseen" data-pp-unseen-text="0">안 본 도면 없어요</span>' in html  # 모두 막힘 = 0장


def test_관리자_남의_담당은_고르기_창_단추_지금_완료_단추_그대로_읽기_전용은_지금_꼴(client, cohort) -> None:  # noqa: F811
    kim = worker(PART_CUT, name="김재단")
    admin, cs = worker(None, name="관리", role="ADMIN", team="CS"), worker(None, name="상담", team="CS")
    order = plain_order(1, day=0, name="한빛")
    _mark(order, 0, "NEED", kim)
    card = card_of(open_home(client, admin, part=PART_CUT), order, 0)
    assert 'class="fph-wi pp-act pp-st-need pp-not-need pp-held" data-pp-act="held"' in card and f"<b>{work_words.working_by(kim.name)}</b>" in card  # K5
    assert f'<button type="button" class="fph-qr__done pp-act pp-fin pp-only-need" data-pp-act="check">{work_words.done(PART_CUT)}</button>' in card  # 대신 완료
    card = card_of(open_home(client, cs, part=PART_CUT), order, 0)
    assert f'<span class="fph-wi pp-act pp-st-need">{work_words.working_by(kim.name)}</span>' in card and "<button" not in card.split("pp-actbox")[1]


# --------------------------------------------------------------------------- #
# 날짜 줄 · 작업 시트
# --------------------------------------------------------------------------- #
def test_날짜_줄_칸_아래_이름과_단계_칸_미완료(client, cohort) -> None:  # noqa: F811
    kim, park = worker(FIRST_WORK, name="김재단"), worker(FIRST_WORK, name="박재단")
    order = plain_order(5, day=0, name="부분집")
    for j in range(3):
        _mark(order, j, "DONE", kim, part=FIRST_WORK)
    _mark(order, 3, "NEED", park, part=FIRST_WORK)
    row = row_of(open_home(client, worker(None, name="반장"), tab=None), order)
    assert (f'<span class="fph-dr__sg"><span class="fph-dr__ing">{label(FIRST_WORK)} 작업&nbsp;중</span><small class="is-miss">2장 미완료</small>'  # '작업 중' 붙임(D6 ⑥)
            f'<small class="is-late">늦음 — 오늘 시공, 아직 {label(FIRST_WORK)}&nbsp;단계</small></span>') in row  # 맨 뒤 = PC 와 같은 늦음 글(UI 평가 B1) · 끝 '재단 단계' 붙임(답 242 (다))
    assert '<span class="fph-dr__steps has-hd" aria-label="공정">' in row
    # 네모 아래 = 사람 이름만(UI 평가 G7 · G8, 2026-11-29) — 공정 이름 · 장 수는 숨은 글 · title 에
    assert f'<i></i><span class="visually-hidden">{label(FIRST_WORK)} 3/5 · 2장 미완료 · {park.name} {work_words.WORKING}</span>' in row
    assert f'<small class="fph-dr__hd" aria-hidden="true"><b>{park.name}</b></small>' in row
    assert row.count(f'<small class="fph-dr__hd is-none" aria-hidden="true"><b>{work_words.NOBODY}</b></small>') == 2  # 조립 · 검수(엣지는 보기만이라 칸이 없다)


def test_작업_시트_카드_진행_글_막힘_글_바뀐_기록_까닭_손_체크_창(client, cohort) -> None:  # noqa: F811
    kim = worker(FIRST_WORK, name="김재단")
    order = plain_order(5, day=0, name="시트집")
    for j in range(3):
        _mark(order, j, "DONE", kim, part=FIRST_WORK)
    _mark(order, 3, "NEED", kim, part=FIRST_WORK, handed="박재단")
    plain = plain_order(2, day=0, name="빈시트")
    boss = lead(name="반장")  # [제작 완료](까닭 글이 붙는 단추)는 반장 · 관리자에게만 그린다(UI 평가 G10, 2026-11-29)
    html = open_sheet(client, boss, order)
    # 2026-11-27 "도면이 주, 작업 시트는 보기": 칸 옆 글 "도면 3/5 · 2장 미완료 · 바뀜 1" 대신 보기 줄(세부 기록 — 사람 · 때 · 같은 꼬리 "바뀜 n")
    assert re.search(rf'<span>{label(FIRST_WORK)}</span> <small class="fpp-note is-run">3/5 완료 · {kim.name} \d+/\d+ \d\d:\d\d부터 작업 중 · 바뀜 1</small>', html)
    assert '<p class="fpp-stepmsg" data-foms-sheet-stepmsg role="status" hidden></p>' in html
    assert 'data-foms-sheet-loglink aria-expanded="false" aria-controls="foms-sheet-log">바뀐 기록 보기 ›</button>' in html
    left = " · ".join([f"{label(FIRST_WORK)} 2장", *(f"{label(part)} 5장" for part in rest_after(FIRST_WORK) if part != PART_EDGE)])  # 작업 공정 차례대로 남은 장(엣지는 이 글에 안 들어간다)
    assert f'data-foms-sheet-complete-why="미완료가 있어요 — {left}"' in html
    parts = json.loads(unescape(re.search(r'data-foms-sheet-parts="([^"]+)"', html).group(1)))
    assert parts["sheets"] == 5 and parts["parts"][FIRST_WORK]["uses_cards"] and parts["parts"][FIRST_WORK]["left_n"] == 2
    assert html.count("data-foms-sheet-confirm ") + html.count("data-foms-sheet-confirm hidden") >= 1
    assert "foms-production-sheet-parts.js?v=" in html and html.index("sheet-parts.js") < html.index("sheet-page.js")
    # 대조군: 카드를 안 쓴 주문 — 칸 옆 글 · 기록 단추 · 까닭 글 없음(손 체크 확인 창 자료는 있다)
    other = open_sheet(client, None, plain)
    # (2026-11-27 "도면이 주": 도면 있는 주문은 보기 줄 "재단 미정"이 같은 글 꼴 fpp-note 를 쓴다 — 칸 옆 카드 글 표지만 없다)
    assert "data-foms-sheet-cardnote" not in other and "data-foms-sheet-loglink" not in other and "data-foms-sheet-complete-why" not in other
    assert "data-foms-sheet-parts=" in other


# --------------------------------------------------------------------------- #
# JS 배선
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", TOUCHED_JS)
def test_JS_크기_문법_innerHTML_없음(name) -> None:
    path = JS / name
    src = path.read_text(encoding="utf-8")
    assert len(src.splitlines()) < 300, f"{name} — 새 JS 300줄 래칫"
    assert "innerHTML" not in src and "insertAdjacentHTML" not in src, f"{name} — 서버 글은 textContent 로만"
    assert "location.reload" not in src
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    result = subprocess.run([node, "--check", str(path)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr


def test_판_JS_를_두_번_실어도_한_번_누르면_창_하나_요청_하나(client, cohort, tmp_path) -> None:  # noqa: F811
    """셸이 화면 조각을 다시 끼우면 판 JS 가 또 돈다 — 그래도 누름 · 받아 오기 시계가 두 벌이 되지 않는다."""
    order = plain_order(1)
    html = open_home(client, worker(PART_CUT), device=TABLET)
    got = run_page_check(FLOW_CHECK, html, tmp_path, {
        "twice": True, "posts": [claim(client, None, order, part=PART_CUT).get_json()],
        "steps": [{"do": "click", "key": order.keys[0], "act": "take"}, {"do": "run"}]})
    once, twice = got["bound"]
    assert once[0] > 5 and once[1] > 0 and twice == once, "두 번째 싣기가 누름이나 시계를 또 묶었다"
    opened, ran = got["out"]
    assert not opened["modal"]["hidden"] and ran["modal"]["hidden"] and ran["sent"] == 1
    assert [(c["method"], c["body"]["action"]) for c in got["calls"] if c["method"] != "GET"] == [("POST", "take")]


def test_첫_화면은_판_JS_를_쓰는_차례대로_한_번씩_싣는다(client, cohort) -> None:  # noqa: F811
    """뒤 조각이 앞 조각의 이름(FomsPartsBoard · FomsPartsModal)을 쓴다 — 빠지거나 앞뒤가 바뀌면 단추가 먹지 않는다."""
    plain_order(1)
    html = open_home(client, worker(PART_CUT), device=TABLET)
    names = re.findall(r'<script src="[^"]*/foms-production-parts(-[a-z]+)?\.js[^"]*" defer', html)
    assert len(names) == len(set(names)), names
    used = [names.index(n) for n in ("-viewer", "-claim", "-modal", "-cancel", "-crew", "", "-sync")]
    assert used == sorted(used), names


def test_생산_판과_작업_시트의_쓰기_요청은_정한_파일에서만() -> None:
    """쓰기 길이 하나라야 잠금 · 두 번 누름 막기 · 거절 글이 한곳에서 지켜진다. 나머지 조각은 읽기(GET)만 한다."""
    write = re.compile(r"method:\s*'(?!GET')|fomsMutationFetch|XMLHttpRequest|sendBeacon")
    writers = {f.stem.removeprefix("foms-production-") for f in JS.glob("*.js")
               if re.match(r"foms-production-(parts|sheet)", f.name) and write.search(f.read_text(encoding="utf-8"))}
    assert writers == {"parts", "parts-finish", "sheet-page", "sheet-date", "sheet-factory"}


def test_창이_뜨면_뒤_판은_못_누르고_초점은_창_안에서_돌다가_누른_카드로(client, cohort, tmp_path) -> None:  # noqa: F811
    order = plain_order(2)
    key, look = order.keys[0], {"do": "window"}
    take = {"do": "click", "key": key, "act": "take"}
    html = open_home(client, lead(), part=FIRST_WORK, device=TABLET)
    taken = claim(client, None, order, part=FIRST_WORK).get_json()
    out = run_page_check(FLOW_CHECK, html, tmp_path, {"posts": [taken], "steps": [
        take, look, {"do": "tab", "at": "last"}, {"do": "tab", "at": "first", "back": True}, {"do": "close"}, look,
        take, {"do": "run"}, look]})["out"]
    opened, end, start, closed, ran = out[1]["window"], out[2], out[3], out[5]["window"], out[8]["window"]
    assert opened["behind"] == "inert" and opened["focus"][0] == "window"
    assert end["kept"] and start["kept"] and end["from"] != end["to"]
    assert [end["from"], end["to"]] == [start["to"], start["from"]]  # 끝 단추에서 Tab = 첫 단추로, 첫 단추에서 Shift+Tab = 끝 단추로
    assert closed["hidden"] and closed["behind"] == "free" and closed["focus"] == [key, work_words.start(FIRST_WORK)]
    assert ran["hidden"] and ran["behind"] == "free" and ran["focus"][0] == key  # 단추가 다시 그려져도 그 카드로


def test_시작한_카드가_판에서_빠지면_초점은_판_머리_거르개로(client, cohort, tmp_path) -> None:  # noqa: F811
    """공정 담당 화면에서는 시작한 카드가 '내 공정'으로 옮겨 간다 — 돌아갈 단추가 숨었으니 늘 보이는 거르개로 간다."""
    order = plain_order(2)
    html = open_home(client, worker(FIRST_WORK), device=TABLET)
    taken = claim(client, None, order, part=FIRST_WORK).get_json()
    out = run_page_check(FLOW_CHECK, html, tmp_path, {"posts": [taken], "steps": [
        {"do": "click", "key": order.keys[0], "act": "take"}, {"do": "run"}, {"do": "window"}]})["out"]
    assert order.keys[0] not in out[1]["screen"]["cards"]
    assert out[2]["window"]["hidden"] and out[2]["window"]["focus"][0] == "filter"


def _finish_before_inspect(order, *, left: tuple[str, ...] = ()) -> None:
    """검수 앞 공정을 도면마다 끝내 둔다(``left`` 의 공정은 남긴다)."""
    for sheet in range(len(order.keys)):
        for part in {FIRST_WORK, *rest_after(FIRST_WORK)} - {LAST_WORK, *left}:
            put_mark(order, sheet, part, "DONE", worker(part))


def _asks_after_last(client, tmp_path, order, me, title: str, url: str, body: dict) -> None:
    """``me`` 가 둘째 장을 검수 완료하면 ``title`` 을 이어 묻는다 — 잠깐은 안 눌리고, 풀린 뒤에 누르면 ``url`` 로 간다."""
    claim(client, me, order, 1, LAST_WORK)
    html = open_home(client, me, tab="mine", device=TABLET)
    posts = [done(client, None, order, 1, LAST_WORK).get_json(), client.post(url, json=body).get_json()]
    run = {"do": "run"}
    got = run_page_check(FLOW_CHECK, html, tmp_path, {"posts": posts, "hold": 500, "steps": [
        {"do": "click", "key": order.keys[1], "act": "done"}, run, {"do": "window"}, run, {"do": "later"}, run]})
    window, early, late = got["out"][2]["window"], got["out"][3], got["out"][5]
    assert window["title"] == title and window["list_hidden"]  # 도면 줄이 없는 창은 빈 목록 자리를 안 남긴다
    assert window["locked"] and early["sent"] == 0  # [검수 완료]를 잇달아 두 번 눌러도 제작 완료가 안 나간다
    last = [c for c in got["calls"] if c["method"] == "POST"][-1]
    assert late["sent"] and (last["url"], last["body"]) == (url, body)


def test_마지막_검수_뒤에_이어_묻는_제작_완료는_잠깐_안_눌린다(client, cohort, tmp_path) -> None:  # noqa: F811
    order, me = mixed_order(2, f2=()), factory_user("가짜검수1", part=LAST_WORK)
    _finish_before_inspect(order)
    put_mark(order, 0, LAST_WORK, "DONE", worker(LAST_WORK))  # 남이 검수한 장 — 내 화면만 보고는 마지막 장인 줄 모른다
    _asks_after_last(client, tmp_path, order, me, complete_words.COMPLETE_ASK, f"/api/orders/{order.id}/production/complete", {})
    css = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8")
    assert re.search(r"\.foms-prod-change-modal__list\[hidden\]\s*\{\s*display:\s*none", css)  # 숨긴 목록이 자리를 안 차지한다


def test_2공장_몫이_다_되면_2공장_제작_완료를_이어_묻는다(client, cohort, tmp_path) -> None:  # noqa: F811
    order, me = mixed_order(2, f2=(1,)), factory_user("가짜검수2", factory=2, part=LAST_WORK)
    _finish_before_inspect(order)
    _asks_after_last(client, tmp_path, order, me, "2공장 " + complete_words.COMPLETE_ASK,
                     f"/api/orders/{order.id}/production/factory-done", {"factory": 2, "done": True})


@pytest.mark.parametrize("who", ["검수 담당", "반장"])  # 반장에게는 제작 완료 재료(finish)가 안 와서, 앞 공정 낱말만 보고 풀린다
def test_막힌_까닭_말풍선은_받아_오기가_안_덮고_저절로_닫힌_뒤에_풀린다(client, cohort, tmp_path, who) -> None:  # noqa: F811
    order, first, me = plain_order(), worker(FIRST_WORK), lead() if who == "반장" else worker(LAST_WORK)
    _finish_before_inspect(order, left=(FIRST_WORK,))
    claim(client, first, order, 0, FIRST_WORK)
    html = open_home(client, me, part=LAST_WORK, device=TABLET)
    done(client, first, order, 0, FIRST_WORK)  # 화면을 연 뒤에 앞 공정이 끝났다
    login(client, me)
    since = re.search(r'data-pp-since="([^"]+)"', html).group(1)
    news = client.get(f"/api/production/part-marks?order_ids={order.id}&since={since}").get_json()
    get, sync = {"match": "/api/production/part-marks?", "json": news}, {"do": "sync"}
    card = {"do": "card", "key": order.keys[0]}
    out = run_page_check(FLOW_CHECK, html, tmp_path, {"gets": [get, get], "hold": 5000, "steps": [
        {"do": "why", "key": order.keys[0]}, sync, card, {"do": "later"}, card, sync, card]})["out"]
    why, reading, closed, opened = out[0]["why"], out[2], out[4], out[6]
    assert label(FIRST_WORK) in why and reading["why"] == why and reading["card"]["acts"] == []  # 읽는 동안은 카드를 안 바꾼다
    assert closed["why"] == "" and closed["card"]["acts"] == []  # 저절로 닫힘
    assert opened["card"]["acts"] == [["take", work_words.start(LAST_WORK)]]  # 다음 받아 오기에서 풀린다


def test_PC_완료_칸_날짜는_아주_넓은_화면에서만() -> None:
    """2026-11-23 지휘: 칸 아래 이름(has-hd)을 늘 보이게 한 뒤에도 아주 넓은 화면(줄 칸 1,500px 이상)의 "김재단 11/21" 글은 그대로."""
    css = (ROOT / "static/css/contexts/production/pc.css").read_text(encoding="utf-8")
    base, wide = css.split("@container fpc (min-width: 1500px) {", 1)
    assert ".fpc-s__m > .fpc-s__at { display: none;" in base
    block = wide[:wide.index("/* ── 작업 시트(PC)")]  # 아주 넓은 덩이(다음 절 앞까지)
    assert ".fpc-s__m > .fpc-s__at { display: inline; }" in block
    tpl = (ROOT / "templates/production/partials/home_pc_macros.html").read_text(encoding="utf-8")
    assert "<small class=\"fpc-s__at\">{{ _day or '기록 없음' }}</small>" in tpl
