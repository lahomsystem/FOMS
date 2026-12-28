"""생산 태블릿 확인 창 · 알림 다듬기(2026-11-29 UI 평가 D6 · D7 · D8 · D14 — 고침 안 글자 그대로).

* D6 확인 창 실행 단추 색이 넷(시작 보라 · 완료 초록 · 기본 청록 · 담당 바꾸기 '다음' 밤색) → 시작 · 완료 둘만 색, 나머지는 시작 색.
  반장 고르기 칸의 흰 단추(C59 — 끝내는 [대신 완료]만 진함)는 그대로.
* D7 누른 뒤 알림 글이 화면 아래 가운데 작은 칸 → 누른 카드 가까이(그림 칸 아래쪽 안 · 카드 밖 단추는 그 아래, 6초 뒤 숨김).
* D8 반장 담당 창 단추 여섯이 8px 간격, '오재단 시작 취소' 바로 아래 '대신 완료' → 되돌리는 단추와 끝내는 단추 사이 16px 이상.
* D14 검수 마지막 장: 검수 완료 확인 바로 뒤 '제작 완료할까요?'가 한 번 더 → 마지막 장 완료 창 안에 [제작 완료도 같이](사람이 고름) —
  검수 완료 저장 성공 · 서버 order_ready 뒤에만 지금 제작 완료 API. 그 창에서 [검수 완료]만 고르면 다시 묻지 않는다. 마지막 장이 아니거나
  화면에 그 주문 장이 다 있지 않으면(2공장 · 다른 사람이 검수한 장) 지금 창 그대로(서버가 order_ready 를 주면 예전처럼 묻는다).

이름은 모두 지어낸 값이다. JS 는 서버가 그린 진짜 판 위에서 Node 로 돌리고, 서버 답은 진짜 API 응답 JSON 이다.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from tests.support import production_words_complete as complete_words
from tests.support.production_factory_seed import HOME_NONE, PART_NONE, TABLET, set_cookies
from tests.support.production_page_scripts import production_scripts
from tests.support.production_part_claim_seed import BULK, HOME_MINE, ONE, login, make_order, make_user, mark, patch_sd
from tests.support.production_roles import label
from tests.support.subprocess_helpers import run_multi_holder_node_check as _node

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "tests/support/production_multi_holder_node_checks.js"
JS = ROOT / "static/js/production"
CSS = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8").replace("\r\n", "\n")
TOUCH = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {"
FINISH = "제작 완료도 같이"
LINE = "마지막 도면이에요. 제작 완료하면 시공 대기로 넘어가요."
MADE = "제작 완료했어요 — 시공 대기로 넘어갔어요"
CUT_ADMIN = HOME_NONE + "&tab=parts&part=cut"
INSPECT_ADMIN = HOME_NONE + "&tab=parts&part=inspect"


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _page(client, who, url: str, tmp_path: Path, name: str) -> Path:
    login(client, who)
    set_cookies(client, TABLET)
    resp = client.get(url)
    assert resp.status_code == 200, url
    page = tmp_path / f"{name}.html"
    page.write_text(resp.get_data(as_text=True), encoding="utf-8")
    return page


def _ok(resp) -> dict:
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def _strip(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _block(css: str, head: str) -> str:
    """head 로 시작하는 @media 덩이 몸통(괄호 짝) — 같은 머리가 여럿이면 이어 붙인다."""
    out, at = [], css.find(head)
    while at >= 0:
        i, depth = at + len(head), 1
        for j in range(i, len(css)):
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            if depth == 0:
                out.append(css[i:j])
                break
        at = css.find(head, at + 1)
    return "\n".join(out)


def _rules(css: str, selector: str) -> list[str]:
    """선택자 목록(쉼표로 나눔)에 selector 가 그대로 든 규칙 몸통들(파일 차례)."""
    return [m.group(2) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css) if selector in [x.strip() for x in m.group(1).split(",")]]


def _outside(css: str, head: str) -> str:
    """@media 덩이를 뺀 맨 바깥 규칙만."""
    body = _block(css, head)
    return css.replace(body, "") if body else css


def _inspect_order(client, *, done_first: bool = True):
    """검수만 남은 2장 주문 — 강검수가 두 장 [검수 시작], ``done_first`` 면 도면 1 [검수 완료]."""
    kang = make_user("강검수", part="inspect")
    order = make_order(2, steps_done=PRODUCTION_PART_KEYS[:-1])
    login(client, kang)
    for j in (0, 1):
        _ok(mark(client, order, j, "inspect", "take", "none"))
    if done_first:
        _ok(mark(client, order, 0, "inspect", "done", "need"))
    return kang, order


# --------------------------------------------------------------------------- #
# D6 — 실행 단추 색 둘
# --------------------------------------------------------------------------- #
def test_D6_창_실행_단추_색은_시작과_완료_둘뿐():
    css = _strip(CSS)
    tones = ("need", "basic", "unbasic", "taken", "release", "join", "done")
    run = {}
    for tone in tones:
        bodies = _rules(css, f".foms-prod-home .pp-modal .pp-mgo--{tone}")
        found = [m.group(1).strip() for b in bodies for m in re.finditer(r"(?<![\w-])background:\s*([^;]+);", b)]
        assert found, tone
        run[tone] = found[-1]
    assert run["done"] == "var(--fph-done-700)"  # 완료 = 초록
    assert {run[t] for t in tones if t != "done"} == {"var(--fph-brand-dark)"}  # 시작 · 기본 · 시작 취소 · 담당 바꾸기 · [다음] = 시작 색
    assert len(set(run.values())) == 2
    # 고르기 칸 흰 단추(C59)는 그대로 — 진한 단추는 끝내는 [대신 완료] 하나. [시작 취소] 테두리 = 글과 같은 미정 색(G6 — 옛 기본 하늘 테두리)
    for tone, line in (("taken", "var(--fph-taken-300)"), ("release", "border: 2px solid var(--fph-release-700)"), ("join", "var(--fph-brand)")):
        body = _rules(css, f".foms-prod-home .pp-modal .pp-mchoices .pp-mgo--{tone}")[-1]
        assert "background: var(--fph-surface)" in body and line in body, tone


# --------------------------------------------------------------------------- #
# D8 — 되돌리는 ↔ 끝내는 단추 16px
# --------------------------------------------------------------------------- #
def test_D8_반장_고르기_창_되돌리는_단추와_끝내는_단추_사이_16(client, cohort, tmp_path):
    css = _strip(CSS)
    sel = ".foms-prod-home .pp-modal .pp-mchoices:has(.pp-mgo--release):has(.pp-mgo--done)"
    assert "row-gap: 16px" in "\n".join(_rules(_outside(css, TOUCH), sel))
    # 가로 터치 태블릿(화면 크기 80% 도) 보이는 16px — 그 덩이의 틈 8 줄보다 센 고르개라 줄 사이만 덮는다
    touch = _block(css, TOUCH)
    assert "row-gap: max(16px, calc(16px / var(--foms-ui-zoom, 1)))" in "\n".join(_rules(touch, sel))
    assert touch.index(sel) > touch.index(".foms-prod-home .pp-modal .pp-mchoices { gap:")
    # 그 고르개가 실제 창에 걸린다: 둘이 작업 중인 장 → 반장 고르기 창 = [김재단 시작 취소][오재단 시작 취소][담당 바꾸기 ›] /
    # [같이 작업][대신 완료] — 되돌리는 단추(release)와 끝내는 단추(done)가 같이, 끝내는 단추는 맨 끝
    kim, oh, lead = make_user("김재단", part="cut"), make_user("오재단", part="cut"), make_user("박반장", lead=True)
    order = make_order(2)
    login(client, kim)
    _ok(mark(client, order, 0, "cut", "take", "none"))
    login(client, oh)
    _ok(mark(client, order, 0, "cut", "join", "need"))
    page = _page(client, lead, CUT_ADMIN, tmp_path, "lead")
    w = _node(page, {"steps": [{"do": "click", "key": order.keys[0], "act": "held"}]})["out"][0]["modal"]
    cls = [c["cls"] for c in w["choices"]]
    assert [c["text"] for c in w["choices"]] == ["김재단 시작 취소", "오재단 시작 취소", "담당 바꾸기 ›", "같이 작업", "대신 완료"]
    assert "pp-mgo--release" in cls[0] and "pp-mgo--release" in cls[1] and "pp-mgo--done" in cls[-1]


# --------------------------------------------------------------------------- #
# D7 — 알림 글은 누른 카드 가까이
# --------------------------------------------------------------------------- #
def test_D7_누른_뒤_알림_글은_누른_카드_가까이_6초_뒤_숨김(client, cohort, tmp_path):
    kim = make_user("김재단", part="cut")
    order = make_order(3)
    page = _page(client, kim, PART_NONE, tmp_path, "kim")
    take = _ok(mark(client, order, 0, "cut", "take", "none"))
    bulk = _ok(client.post(BULK, json={"part": "cut", "seen": "none", "items": [
        {"order_id": order.id, "drawing_key": k} for k in order.keys[1:]]}))
    res = _node(page, {"posts": [take, bulk], "steps": [
        {"do": "click", "key": order.keys[0], "act": "take"}, {"do": "run"}, {"do": "timers"}, {"do": "status"},
        {"do": "bulk"}, {"do": "run"}]})
    out = res["out"]
    took = out[1]
    assert took["sent"] == 1 and took["status"].startswith(f"{label('cut')} 시작했어요")
    assert set(took["status_cls"].split()) >= {"foms-prod-home__status", "is-near"} and "is-below" not in took["status_cls"]
    assert "is-out" in out[3]["status_cls"] and out[3]["status"] == took["status"]  # 6초 뒤 숨김 — 글은 그대로
    # 카드 밖 단추(판 머리 [남은 N장 모두 기본]) = 그 단추 바로 아래, 숨김은 새 글마다 풀린다
    assert out[5]["status"] == "2장 기본으로 했어요" and {"is-near", "is-below"} <= set(out[5]["status_cls"].split())
    assert "is-out" not in out[5]["status_cls"]


def test_D7_자리_꼴은_터치_화면만_지금_알림_칸_꼴_그대로():
    css = _strip(CSS)
    coarse = _block(css, "@media (pointer: coarse) {")
    near = "\n".join(_rules(coarse, ".foms-prod-home > .foms-prod-home__status.is-near:not(:empty)"))
    for piece in ("position: fixed", "top: var(--pp-near-y)", "left: var(--pp-near-x)", "max-width: var(--pp-near-w)", "bottom: auto",
                  "transform: translate(-50%, -100%)", "pointer-events: none", "background: var(--fph-surface)", "border-radius: 12px"):
        assert piece in near, piece
    assert "transform: translate(-50%, 0)" in "\n".join(_rules(coarse, ".foms-prod-home > .foms-prod-home__status.is-near.is-below:not(:empty)"))
    assert "display: none" in "\n".join(_rules(coarse, ".foms-prod-home > .foms-prod-home__status.is-out"))  # 12-01 답 97: 아래 가운데 글도
    assert ".is-near" not in _outside(css, "@media (pointer: coarse) {")  # PC(마우스)는 지금 그대로
    near_js = (JS / "foms-production-parts-near.js").read_text(encoding="utf-8")
    assert "var HIDE_MS = 6000;" in near_js and "/ zoom()" in near_js  # 넘김 말풍선과 같은 6초 · 화면 크기 배율로 나눔
    assert "if (window.FomsPartsNear) { window.FomsPartsNear(box); }" in (JS / "foms-production-parts.js").read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# D14 — 검수 마지막 장 완료 창 안 [제작 완료도 같이]
# --------------------------------------------------------------------------- #
def test_D14_마지막_장_창에서_제작_완료도_같이_한_번에(client, cohort, tmp_path):
    kang, order = _inspect_order(client)
    page = _page(client, kang, HOME_MINE, tmp_path, "kang")  # 도면 2(내 작업) · 도면 1(오늘 끝낸 것)
    login(client, kang)
    last = _ok(mark(client, order, 1, "inspect", "done", "need"))
    assert last["data"]["order_ready"] == {"order_id": order.id}
    complete = _ok(client.post(f"/api/orders/{order.id}/production/complete", json={}))
    res = _node(page, {"posts": [last, complete], "steps": [
        {"do": "click", "key": order.keys[1], "act": "done"}, {"do": "press", "sel": "[data-pp-finish]"}]})
    w = res["out"][0]["modal"]
    assert w["title"] == "검수 완료할까요?" and w["run"]["text"] == "검수 완료" and not w["run"]["hidden"]
    assert w["finish"] == {"hidden": False, "text": FINISH, "disabled": False} and w["body"] == LINE  # 단추 둘 — 사람이 고른다
    pressed = res["out"][1]
    # 한 번 누름 = 검수 완료 저장 → (성공 · order_ready) → 지금 제작 완료 API. 셋째 창 누름 없음
    assert pressed["sent"] == 2 and [c["url"] for c in res["calls"]] == [ONE, f"/api/orders/{order.id}/production/complete"]
    assert res["calls"][0]["body"]["action"] == "done" and res["calls"][1]["body"] == {}
    assert pressed["modal"]["hidden"] and pressed["status"] == MADE


def test_D14_마지막_장_창에서_검수_완료만_고르면_다시_묻지_않는다(client, cohort, tmp_path):
    kang, order = _inspect_order(client)
    page = _page(client, kang, HOME_MINE, tmp_path, "kang")
    login(client, kang)
    last = _ok(mark(client, order, 1, "inspect", "done", "need"))
    assert last["data"]["order_ready"]  # 서버는 물을 수 있다고 하지만 창 안에서 이미 고를 수 있었다
    res = _node(page, {"posts": [last], "steps": [{"do": "click", "key": order.keys[1], "act": "done"}, {"do": "run"}]})
    ran = res["out"][1]
    assert ran["sent"] == 1 and ran["modal"]["hidden"] and ran["status"] == "검수 완료했어요"
    assert [c["url"] for c in res["calls"]] == [ONE]


def test_D14_마지막_장이_아니면_지금_창_그대로(client, cohort, tmp_path):
    kang, order = _inspect_order(client, done_first=False)  # 두 장 다 작업 중 — 도면 1 은 마지막이 아니다
    page = _page(client, kang, HOME_MINE, tmp_path, "kang")
    login(client, kang)
    first = _ok(mark(client, order, 0, "inspect", "done", "need"))
    assert first["data"]["order_ready"] is None
    res = _node(page, {"posts": [first], "steps": [{"do": "click", "key": order.keys[0], "act": "done"}, {"do": "run"}]})
    w = res["out"][0]["modal"]
    assert w["finish"] is not None and w["finish"]["hidden"] and w["body"] == ""
    assert res["out"][1]["modal"]["hidden"] and res["out"][1]["status"] == "검수 완료했어요"


def test_D14_화면에_그_주문_장이_다_없으면_보이지_않고_예전처럼_묻는다(client, cohort, tmp_path):
    """도면 1 은 다른 검수 직원이 검수(내 '내 공정'에 없음) — 이 화면만으로 마지막 장을 모르니 단추 없이, 서버가 order_ready 를 주면 예전 창."""
    yoon, kang = make_user("윤검수", part="inspect"), make_user("강검수", part="inspect")
    order = make_order(2, steps_done=PRODUCTION_PART_KEYS[:-1])
    login(client, yoon)
    _ok(mark(client, order, 0, "inspect", "take", "none"))
    _ok(mark(client, order, 0, "inspect", "done", "need"))
    login(client, kang)
    _ok(mark(client, order, 1, "inspect", "take", "none"))
    page = _page(client, kang, HOME_MINE, tmp_path, "kang")
    login(client, kang)
    last = _ok(mark(client, order, 1, "inspect", "done", "need"))
    assert last["data"]["order_ready"] == {"order_id": order.id}
    res = _node(page, {"posts": [last], "steps": [{"do": "click", "key": order.keys[1], "act": "done"}, {"do": "run"}]})
    assert res["out"][0]["modal"]["finish"]["hidden"]
    after = res["out"][1]["modal"]
    assert not after["hidden"] and after["title"] == complete_words.COMPLETE_ASK and after["close"] == "나중에"  # 지금 이어 묻기 그대로
    assert after["finish"]["hidden"]


def test_D14_같이_골랐어도_서버가_제작_완료할_수_없다면_보내지_않고_말한다(client, cohort, tmp_path):
    kang, order = _inspect_order(client)
    page = _page(client, kang, HOME_MINE, tmp_path, "kang")  # 화면은 도면 1 완료로 봤다
    login(client, kang)
    _ok(mark(client, order, 0, "inspect", "undo", "done"))  # 그사이 도면 1 검수 완료를 되돌림
    late = _ok(mark(client, order, 1, "inspect", "done", "need"))
    assert late["data"]["order_ready"] is None
    res = _node(page, {"posts": [late], "steps": [
        {"do": "click", "key": order.keys[1], "act": "done"}, {"do": "press", "sel": "[data-pp-finish]"}]})
    pressed = res["out"][1]
    assert pressed["sent"] == 1 and [c["url"] for c in res["calls"]] == [ONE]  # 제작 완료 요청은 안 나간다(말없이 하지 않음)
    assert pressed["modal"]["hidden"] and pressed["status"] == "검수 완료했어요 · 제작 완료는 못 했어요"


def test_D14_제작_완료가_거절되면_그_창에_서버_글(client, cohort, tmp_path):
    kang, order = _inspect_order(client)
    page = _page(client, kang, HOME_MINE, tmp_path, "kang")
    login(client, kang)
    last = _ok(mark(client, order, 1, "inspect", "done", "need"))
    patch_sd(order.id, hold={"active": True, "reason": "자재 기다림"})  # 검수 완료 저장 뒤 그사이 보류
    refused = client.post(f"/api/orders/{order.id}/production/complete", json={})
    assert refused.status_code == 409
    res = _node(page, {"posts": [last, {"__status": 409, "body": refused.get_json()}], "steps": [
        {"do": "click", "key": order.keys[1], "act": "done"}, {"do": "press", "sel": "[data-pp-finish]"}]})
    pressed = res["out"][1]
    w = pressed["modal"]
    assert pressed["sent"] == 2 and not w["hidden"] and w["title"] == "제작 완료할까요?" and w["lost"]
    said = refused.get_json()
    assert w["err"] == (said.get("error") or said.get("message")) and w["err"] and w["finish"]["hidden"]  # 서버 글 그대로(parts.js 와 같은 순서)
    assert pressed["status"] == "검수 완료했어요"  # 검수 완료는 저장됐다


def test_D14_반장_검수_완료_창에도(client, cohort, tmp_path):
    kang, order = _inspect_order(client)
    login(client, kang)
    lead = make_user("박반장", lead=True)
    page = _page(client, lead, INSPECT_ADMIN, tmp_path, "lead")
    login(client, lead)
    last = _ok(mark(client, order, 1, "inspect", "check", "need"))  # 반장 [검수 완료] = 대신 완료(check)
    assert last["data"]["order_ready"] == {"order_id": order.id}
    complete = _ok(client.post(f"/api/orders/{order.id}/production/complete", json={}))
    res = _node(page, {"posts": [last, complete], "steps": [
        {"do": "click", "key": order.keys[1], "act": "check"}, {"do": "press", "sel": "[data-pp-finish]"}]})
    assert res["out"][0]["modal"]["finish"]["hidden"] is False
    assert [c["body"].get("action") for c in res["calls"]] == ["check", None] and res["out"][1]["status"] == MADE


def test_D14_그린_화면의_단추_꼴과_싣는_차례(client, cohort, tmp_path):
    kang, _order = _inspect_order(client)
    html = _page(client, kang, HOME_MINE, tmp_path, "kang").read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    [btn] = soup.select("[data-pp-modal] [data-pp-finish]")
    assert btn.has_attr("hidden") and btn.has_attr("data-pp-modal-run") and "pp-mgo--done" in btn["class"]  # 닫힌 채 · 실행 길 · 완료 색
    assert btn.get_text(strip=True) == FINISH
    first, second = soup.select("[data-pp-modal] [data-pp-modal-run]")  # [검수 완료] 다음이 [제작 완료도 같이]
    assert second is btn and set(btn["class"]) == {*first["class"], "pp-mgo--done"}  # 같은 단추 꼴에 완료 색만 더했다
    served = production_scripts(html)
    chain = ["parts-modal", "parts-crew", "parts-give", "parts-finish", "parts-near", "parts"]  # 창 글 → 창 조각들 → 쓰기
    assert [pair for pair in served if pair[0] in chain] == [(name, True) for name in chain]
    assert soup.select('link[rel="stylesheet"][href*="contexts/production/parts.css"]')


def test_D14_저장하는_동안_창의_단추는_모두_잠긴다(client, cohort, tmp_path):
    kang, order = _inspect_order(client)
    lead = make_user("박반장", lead=True)
    fresh, worked = make_order(3, run=False), make_order(2)
    login(client, make_user("김재단", part="cut"))
    _ok(mark(client, worked, 0, "cut", "take", "none"))
    mine = _page(client, kang, HOME_MINE, tmp_path, "kang")
    board = _page(client, lead, CUT_ADMIN, tmp_path, "lead")
    cases = (  # (화면, 창을 여는 누름, 저장을 보내는 누름) — 검수 마지막 장 · 바로 완료 글이 있는 시작 창 · 반장 고르기 창
        (mine, {"do": "click", "key": order.keys[1], "act": "done"}, {"do": "run"}),
        (board, {"do": "click", "key": fresh.keys[0], "act": "take"}, {"do": "run"}),
        (board, {"do": "click", "key": worked.keys[0], "act": "held"}, {"do": "choice", "text": "김재단 시작 취소"}),
    )
    for page, opening, saving in cases:
        res = _node(page, {"posts": ["__hang"], "steps": [opening, {"do": "locks"}, saving, {"do": "locks"}]})
        before, during = res["out"][1]["locks"], res["out"][3]["locks"]
        assert res["out"][2]["sent"] == 1 and len(before) == len(during) >= 3, opening
        assert not any(locked for _text, locked in before) and all(locked for _text, locked in during), (opening, during)


def test_D14_창_글이_바뀌면_제작_완료도_같이_는_닫힌다(client, cohort, tmp_path):
    kang, order = _inspect_order(client)
    page = _page(client, kang, HOME_MINE, tmp_path, "kang")
    login(client, make_user("윤검수", part="inspect"))
    lost = mark(client, order, 1, "inspect", "done", "need")  # 남이 먼저 맡은 장 — 서버의 진짜 경합 거절 글
    assert lost.status_code == 409
    login(client, kang)
    last = _ok(mark(client, order, 1, "inspect", "done", "need"))
    refusal = {"__status": 409, "body": lost.get_json()}
    for posts, title in (([refusal], "검수 완료할까요?"), ([last, refusal], complete_words.COMPLETE_ASK)):
        res = _node(page, {"posts": posts, "steps": [
            {"do": "click", "key": order.keys[1], "act": "done"}, {"do": "press", "sel": "[data-pp-finish]"}]})
        assert res["out"][0]["modal"]["finish"]["hidden"] is False
        shown = res["out"][1]["modal"]
        assert (shown["title"], shown["lost"], shown["finish"]["hidden"]) == (title, True, True), posts


def test_D14_일괄_처리_뒤에는_제작_완료를_묻지_않는다(client, cohort, tmp_path):
    order = make_order(2)
    choi = make_user("최조립", part="assemble")
    page = _page(client, choi, f"{HOME_NONE}&tab=parts&part=assemble", tmp_path, "choi")
    login(client, choi)
    done = _ok(client.post(BULK, json={"part": "assemble", "seen": "none",
                                       "items": [{"order_id": order.id, "drawing_key": key} for key in order.keys]}))
    # 지금 서버의 일괄 답에는 물음 칸이 없다. 답에 실려 와도 일괄 처리 뒤에는 창이 다시 열리지 않아야 한다
    done["data"]["order_ready"] = {"order_id": order.id}
    res = _node(page, {"posts": [done], "steps": [{"do": "bulk"}, {"do": "run"}]})
    ran = res["out"][1]
    assert ran["sent"] == 1 and ran["modal"]["hidden"] and [c["url"] for c in res["calls"]] == [BULK]
