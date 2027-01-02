"""재단 판을 진짜 크롬으로 누른다(사장님 2026-12-23) — 크게 보기에서 그날 도면 모두 넘기기 · 기본과 같이 작업.

- 크게 보기: ◀ ▶ · 옆으로 밀기 · 화살표 키로 그날 도면을 카드 순서대로 모두 넘기고, 고객이 바뀌면 이름을 띄운다. 끝 장에서는 멈춘다.
  키운 동안에는 넘어가지 않는다. 담아서 '내 공정' 탭으로 간 장도 차례에 남는다.
- 기본인 재단 장에서 다른 재단 직원이 [재단 같이 작업]을 누르면 기본 표시가 남은 채 작업 중이 되고, 완료 뒤에도 기본 누른 사람이 보인다.
- 남이 먼저 시작한 장에도 [기본]을 누를 수 있다.
- 펜으로 쓰는 사이에 도면이 바뀌면 [저장]이 이전 기록으로 남기고 새 도면을 연다. 쓰는 중에 긴급 알림 [확인]을 누르면 먼저 묻는다(사장님 2027-01-01).

화면 요청은 시험용 클라이언트가 그대로 받는다(서버를 따로 띄우지 않음). 크롬이 없는 곳에서는 건너뛴다.
"""
from __future__ import annotations

import io
import os
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from db import db_session
from foms.services.production.floor_alarm import SWITCH_ENV as ALARM_SWITCH
from foms.services.production.pen_record import SWITCH_ENV as PEN_SWITCH
from models import Order, ProductionDrawingNote, ProductionPartMark, User
from tests.domains.test_production_flow_read import PARTS, cohort  # noqa: F401
from tests.domains.test_production_flow_read import _order as seed_order
from tests.support import production_words_work as work_words
from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_part_claim_seed import login, make_user, mark
from tests.support.production_pen_storage import storage  # noqa: F401 — fixture

sync_api = pytest.importorskip("playwright.sync_api")
HOST = "foms.test"
PEN_SAVE = '[data-pp-pen="save"]'
SWITCH = "FOMS_NEW_AREAS"
#: 공장 화면과 그 화면이 부르는 저장을 모두 새 코드로 켠 모양.
NEW_CODE = "production_floor,production_marks,production_steps,production_materials,packing,remake,frame,alerts,files"


@pytest.fixture(params=["", NEW_CODE], ids=["옛 코드", "새 코드"], autouse=True)
def code(request, monkeypatch) -> str:
    """같은 시험을 옛 코드와 새 코드로 한 번씩 돌린다."""
    monkeypatch.setenv(SWITCH, request.param)
    return request.param


def _order(name: str, n: int):
    """판은 늦게 만든 주문이 앞이다 — 시계 눈금이 굵은 PC 에서 두 주문이 같은 시각이 되지 않게 잠깐 쉰다."""
    time.sleep(0.03)
    return seed_order(name, n)


def _png() -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (1400, 990), "white").save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except sync_api.Error as exc:
            pytest.skip(f"크롬이 없다: {str(exc)[:80]}")
        yield b
        b.close()


def _open(browser, app, who):
    """``who`` 로 로그인한 태블릿 화면(가로 · 손가락)."""
    client, png = app.test_client(), _png()
    login(client, who)
    set_cookies(client, TABLET)

    def answer(route):
        req = route.request
        u = urlparse(req.url)
        if u.netloc != HOST:
            return route.abort()
        if "/files/" in u.path or "/parts/thumb/" in u.path:
            page.pics.append(req.url)
            return route.fulfill(body=png, content_type="image/png")
        path = u.path + (f"?{u.query}" if u.query else "")
        headers = {k: v for k, v in req.headers.items() if k.lower() not in ("cookie", "host", "content-length")}
        resp = client.open(path, method=req.method, data=req.post_data_buffer, headers=headers)
        db_session.remove()
        return route.fulfill(status=resp.status_code, body=resp.get_data(), content_type=resp.headers.get("Content-Type", "text/plain"))

    ctx = browser.new_context(viewport={"width": 1440, "height": 960}, has_touch=True, is_mobile=True, service_workers="block")
    ctx.route("**/*", answer)
    page = ctx.new_page()
    page.set_default_timeout(15000)
    page.errors, page.pics = [], []
    page.on("pageerror", lambda e: page.errors.append(str(e)[:200]))
    page.goto(f"http://{HOST}{PARTS}", wait_until="domcontentloaded")
    _ready(page)
    return page


def _ready(page) -> None:
    """화면 스크립트가 모두 붙을 때까지 기다린다."""
    page.wait_for_load_state("load")
    page.wait_for_timeout(300)


def _shot(page, name: str) -> None:
    if os.environ.get("FOMS_SHOT_DIR"):
        page.wait_for_timeout(300)
        page.screenshot(path=str(Path(os.environ["FOMS_SHOT_DIR"]) / f"{name}.png"))


def _card(page, seed, no: int = 0):
    return page.locator(f'.pp-card[data-order-id="{seed.id}"][data-key="{seed.keys[no]}"]')


def _says(loc) -> str:
    return " ".join((loc.inner_text() or "").replace("\xa0", " ").split())


def _press(page, loc, wait_for: str) -> None:
    """단추를 누르고 확인 창이 뜨면 그 창의 실행 단추까지 누른다."""
    loc.click()
    run = page.locator("[data-pp-modal] [data-pp-modal-run]:visible, [data-pp-modal] [data-pp-run]:visible, [data-pp-modal] .foms-prod-home__btn--pri:visible")
    if run.count():
        run.last.click()
    page.wait_for_function(wait_for)


def _where(page) -> tuple[str, str]:
    return page.locator("[data-pp-v-page]").inner_text(), page.locator("[data-pp-v-title]").inner_text()


def _drag(page, dx: int) -> None:
    box = page.locator("[data-pp-v-zoom]").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx / 2, y)
    page.mouse.move(x + dx, y)
    page.mouse.up()
    page.wait_for_timeout(450)


def test_크게_보기에서_그날_도면을_모두_넘긴다(app, cohort, browser):  # noqa: F811
    c, b, a = _order("노을", 2), _order("구름", 1), _order("가람", 2)  # 판은 새 주문이 앞이다
    page = _open(browser, app, make_user("김재단", part="cut"))
    _card(page, a).locator("[data-pp-open]").first.click()
    assert _where(page)[0] == "1 / 5"
    seen = [_where(page)[1]]
    _drag(page, -40)  # 살짝 민 것은 넘기지 않는다
    assert _where(page)[0] == "1 / 5"
    _drag(page, 400)  # 첫 장에서 앞으로는 없다
    assert _where(page)[0] == "1 / 5"
    flash = page.locator("[data-pp-v-flash]")
    _drag(page, -400)
    assert _where(page)[0] == "2 / 5" and "is-on" not in flash.get_attribute("class")  # 같은 고객
    page.locator('[data-pp-v-step="1"]').click()
    page.wait_for_timeout(400)
    assert _where(page)[0] == "3 / 5" and "is-on" in flash.get_attribute("class") and "구름" in flash.inner_text()
    _shot(page, "r4view")
    seen.append(_where(page)[1])
    for at in ("4 / 5", "5 / 5", "5 / 5"):
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(400)
        assert _where(page)[0] == at
    seen.append(_where(page)[1])
    assert ["가람" in seen[0], "구름" in seen[1], "노을" in seen[2]] == [True] * 3, seen
    page.locator("[data-pp-v-big]").click()
    page.wait_for_timeout(400)
    _drag(page, 400)
    assert _where(page)[0] == "5 / 5"  # 키운 동안 밀기 = 그림 옮기기
    assert not page.errors, page.errors
    assert b.id and c.id


def test_다음_앞_도면_그림을_넘기기_전에_미리_받는다(app, cohort, browser):  # noqa: F811
    """사장님 2026-12-23 "도면 넘길 때 빈 화면 줄이기" — 지금 그림이 뜨면 가던 쪽 세 장 · 뒤 한 장만 받아 둔다(그날 전체를 받지 않는다).

    요청을 가로채는 동안 크롬은 그림 기억을 꺼서, 여기서는 미리 받는 것까지만 본다(곧바로 뜨는지는 시험 서버에서 잰다).
    """
    a = _order("가람", 7)
    page = _open(browser, app, make_user("김재단", part="cut"))

    def got() -> list[str]:
        page.wait_for_timeout(900)
        asked = [parse_qs(urlparse(u).query) for u in page.pics]
        assert not [u for u in page.pics if "/view/" in u]  # 원본은 받지 않는다
        page.pics.clear()
        return [q["key"][0].rsplit("/", 1)[1] for q in asked if q.get("size") == ["big"]]

    got()
    _card(page, a).locator("[data-pp-open]").first.click()
    assert got() == ["d0.png", "d1.png", "d2.png", "d3.png"]  # 가까운 장부터
    page.locator('[data-pp-v-step="1"]').click()
    assert "d4.png" in (now := got()) and "d5.png" not in now
    page.locator('[data-pp-v-step="1"]').click()
    assert "d5.png" in (now := got()) and "d6.png" not in now
    assert not page.errors, page.errors


def test_잇달아_누르면_누른_만큼_넘어가고_이름과_그림이_같은_장이다(app, cohort, browser):  # noqa: F811
    """사장님 2027-01-01 "도면을 연속으로 넘기는 버튼을 누르면 … 프리즈" — 미끄러지는 0.15초에 누른 것도 센다."""
    last, a = _order("구름", 3), _order("가람", 7)
    page = _open(browser, app, make_user("김재단", part="cut"))
    _card(page, a).locator("[data-pp-open]").first.click()
    step = page.locator('[data-pp-v-step="1"]')
    box = step.bounding_box()
    for _ in range(8):
        page.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_timeout(60)
    page.wait_for_timeout(600)
    at, title = _where(page)
    src = page.locator("[data-pp-v-img]").get_attribute("src")
    assert at == "9 / 10" and "구름" in title and f"/thumb/{last.id}?" in src and "d1.png" in src
    for _ in range(5):  # 끝 장에서는 더 가지 않는다
        page.keyboard.press("ArrowRight")
    page.wait_for_timeout(600)
    assert _where(page)[0] == "10 / 10"
    img = page.locator("[data-pp-v-img]")
    assert img.evaluate("n => [n.style.transition, n.style.transform, n.classList.contains('is-wait')]") == ["", "", False]
    assert not page.errors, page.errors


def test_다_넘긴_뒤_키우면_그림이_손가락을_바로_따라온다(app, cohort, browser):  # noqa: F811
    """넘기기에 쓴 0.15초 전환이 남으면 확대 · 이동이 늦게 따라온다."""
    a = _order("가람", 3)
    page = _open(browser, app, make_user("김재단", part="cut"))
    _card(page, a).locator("[data-pp-open]").first.click()
    page.locator('[data-pp-v-step="1"]').click()
    page.wait_for_timeout(600)
    page.locator("[data-pp-v-big]").click()
    page.wait_for_timeout(500)
    box = page.locator("[data-pp-v-zoom]").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 120, y)
    late = page.evaluate("""() => { const n = document.querySelector('[data-pp-v-img]');
      const shown = new DOMMatrix(getComputedStyle(n).transform), asked = new DOMMatrix(n.style.transform);
      return [Math.abs(shown.e - asked.e), shown.a, n.style.transition]; }""")
    page.mouse.up()
    assert late[0] < 1 and late[1] == 2.5 and not page.errors, (late, page.errors)


# 화면 폭 · 글자 배율마다 이름 칸과 단추에서 넘친 글(px)을 모은다
CLIPPED = """() => [...document.querySelectorAll('.pp-two--join.is-three')].filter(e => e.offsetParent).flatMap(e =>
  [...e.querySelectorAll('.pp-held__who b, .pp-held__who small, button:not(.pp-held)')].filter(n => n.scrollWidth > n.clientWidth + 1).map(n => n.innerText))"""


def test_단추_셋인_카드에서_긴_이름이_잘리지_않는다(app, cohort, browser):  # noqa: F811
    """사장님 2026-12-23 "긴 이름 잘림 고치기" — 자리가 모자라면 [재단 같이 작업]이 다음 줄로 내려가고 이름은 다 보인다."""
    for i, name in enumerate(("김재단", "황보가나다", "가나다라마바사", "Bayarsaikhan")):
        client = app.test_client()
        login(client, make_user(name, part="cut"))
        assert mark(client, _order(f"가람{i}", 1), 0, "cut", "take", "none").status_code == 200
    page = _open(browser, app, make_user("이시영", part="cut"))
    assert page.locator(".pp-two--join.is-three:visible").count() == 4
    for width, height in ((1440, 960), (1280, 720), (1200, 800)):
        page.set_viewport_size({"width": width, "height": height})
        for size in ("1", "1.2", "1.5"):
            page.evaluate("v => [document.documentElement, document.body].forEach(e => e.style.setProperty('--foms-fs', v))", size)
            page.wait_for_timeout(100)
            assert page.evaluate(CLIPPED) == [], (width, size)
            _shot(page, f"n{width}x{size}")
    page.set_viewport_size({"width": 1440, "height": 960})
    page.evaluate("[document.documentElement, document.body].forEach(e => e.style.setProperty('--foms-fs', '1'))")
    tops = page.evaluate("() => [...document.querySelectorAll('.pp-two--join.is-three')].map(e => new Set([...e.children].map(n => n.offsetTop)).size)")
    assert tops == [1] * 4  # 보통 글자 크기에서는 지금처럼 한 줄
    page.locator(".pp-two--join.is-three:visible").nth(1).locator("xpath=ancestor::article").locator("[data-pp-open]").first.click()
    assert page.evaluate(CLIPPED) == []
    _shot(page, "nview")
    assert not page.errors, page.errors


def test_담은_장도_크게_보기_차례에_남는다(app, cohort, browser):  # noqa: F811
    b, a = _order("구름", 1), _order("가람", 1)  # 판은 새 주문이 앞이다
    page = _open(browser, app, make_user("김재단", part="cut"))
    _press(page, _card(page, a).locator('[data-pp-act="take"]'), "document.querySelectorAll('[data-pp-away]').length === 1")
    assert not _card(page, a).is_visible()
    _card(page, b).locator("[data-pp-open]").first.click()
    assert _where(page)[0] == "2 / 2"
    _drag(page, 400)
    assert _where(page)[0] == "1 / 2" and "가람" in _where(page)[1]
    assert work_words.done("cut") in _says(page.locator("[data-pp-v-act]"))
    page.reload(wait_until="domcontentloaded")  # 다시 받은 판도 같다
    _ready(page)
    _card(page, b).locator("[data-pp-open]").first.click()
    assert _where(page)[0].endswith("/ 2")
    assert not page.errors, page.errors


def test_기본인_장에_같이_작업하고_작업_중인_장에_기본을_누른다(app, cohort, browser):  # noqa: F811
    a, b = _order("가람", 1), _order("구름", 1)
    basic, cutter, boss = make_user("이시영", part="cut"), make_user("김재단", part="cut"), make_user("박관리", role="ADMIN", team="CS")
    first = _open(browser, app, basic)
    _shot(first, "r1new")
    _press(first, _card(first, a).locator('[data-pp-act="basic"]'), "document.querySelector('.pp-card[data-state=basic]')")
    assert _says(_card(first, a).locator("[data-pp-actbox]")) .endswith("기본 취소")
    _card(first, a).locator("[data-pp-open]").first.click()
    mine = first.locator("[data-pp-v-act]")  # 내가 [기본]을 누른 장도 크게 보기에 하늘색 이름 칸(시안)
    assert _says(mine) == "기본 · 이시영 기본 취소" and mine.locator(".pp-st-basic").count() == 1
    _shot(first, "r8mybasic")
    first.locator("[data-pp-v-close]").click()

    second = _open(browser, app, cutter)
    box = _card(second, a).locator("[data-pp-actbox]")
    assert _says(box) == "기본 이시영 재단 같이 작업"
    _shot(second, "r2basic")
    _card(second, a).locator("[data-pp-open]").first.click()
    assert _says(second.locator("[data-pp-v-act]")) == "기본 이시영 재단 같이 작업"
    name = second.locator("[data-pp-v-act] .pp-held__who")
    assert name.locator("small").bounding_box()["x"] > name.locator("b").bounding_box()["x"]  # 크게 보기는 한 줄
    _shot(second, "r5viewbasic")
    second.locator("[data-pp-v-close]").click()
    admin = _open(browser, app, boss)
    if _card(admin, a).count():
        assert _says(_card(admin, a).locator("[data-pp-actbox]")).endswith("기본 취소 같이 작업")
        _shot(admin, "r7admin")
    box.locator('[data-pp-act="join"]').click()
    second.wait_for_timeout(300)
    _shot(second, "r3ask")
    second.keyboard.press("Escape")
    _press(second, box.locator('[data-pp-act="join"]'), "document.querySelectorAll('[data-pp-away]').length === 1")
    row = db_session.query(ProductionPartMark).filter_by(order_id=a.id, part="cut").one()
    assert (row.state, row.basic_by_name) == ("NEED", "이시영")
    db_session.remove()

    _press(second, _card(second, b).locator('[data-pp-act="take"]'), "document.querySelectorAll('[data-pp-away]').length === 2")
    first.reload(wait_until="domcontentloaded")
    _ready(first)
    assert _says(_card(first, a).locator("[data-pp-actbox]")) == "김재단 작업 중 기본 이시영 › 재단 같이 작업"
    assert _says(_card(first, b).locator("[data-pp-actbox]")) == "김재단 작업 중 › 기본 재단 같이 작업"
    _shot(first, "r6held")
    assert _card(first, a).locator(".pp-thumb").evaluate("n => getComputedStyle(n).opacity") == "1"  # 작업 중이어도 흐리지 않다
    oid = b.id
    _press(first, _card(first, b).locator('[data-pp-act="basic"]'), f"!document.querySelector('.pp-card[data-order-id=\"{oid}\"] [data-pp-act=\"basic\"]')")
    assert _says(_card(first, b).locator("[data-pp-actbox]")) == "김재단 작업 중 기본 이시영 › 재단 같이 작업"
    row = db_session.query(ProductionPartMark).filter_by(order_id=b.id, part="cut").one()
    assert (row.state, row.basic_by_name) == ("NEED", "이시영")
    client = app.test_client()
    login(client, cutter)
    assert mark(client, a, 0, "cut", "done", "need").status_code == 200
    first.reload(wait_until="domcontentloaded")
    _ready(first)
    first.locator("button:visible").filter(has_text="완료").first.click()
    done = _card(first, a).locator("[data-pp-actbox] .pp-donebox:visible")  # 남이 끝낸 장 — 목업대로 초록 상자 두 줄(사장님 2026-12-23)
    assert "김재단" in _says(done) and _says(done).endswith("기본 이시영")
    assert done.evaluate("n => getComputedStyle(n).backgroundColor") != "rgba(0, 0, 0, 0)"
    who = done.locator(".pp-who").bounding_box()
    small = done.locator(".pp-basicby").bounding_box()
    assert who["y"] > done.bounding_box()["y"] + 15 and who["x"] - done.bounding_box()["x"] < 20 and small["y"] < who["y"] + who["height"]  # 이름은 둘째 줄, 기본 이름은 그 줄에
    _shot(first, "r9done")
    assert not first.errors + second.errors + admin.errors


# 펜으로 쓰는 사이
def _day_answers(page, app, who) -> None:
    """판 다시 받기(``view=day``)는 어느 날 장인지 적은 머리글까지 있어야 끼운다 — ``_open`` 은 본문만 넘기므로 여기서 머리글도 넘긴다."""
    client = app.test_client()
    login(client, who)
    set_cookies(client, TABLET)

    def answer(route):
        u = urlparse(route.request.url)
        resp = client.get(f"{u.path}?{u.query}", headers={"X-Requested-With": "XMLHttpRequest"})
        db_session.remove()
        keep = {k: v for k, v in resp.headers.items() if k.lower().startswith(("x-foms", "content-type"))}
        route.fulfill(status=resp.status_code, body=resp.get_data(), headers=keep)

    page.route("**/*view=day*", answer)


@pytest.fixture
def writing(app, cohort, browser, storage, monkeypatch):  # noqa: F811
    """펜 권한이 있는 직원이 첫 도면에 선을 하나 그어 둔 화면."""
    monkeypatch.setenv(PEN_SWITCH, "on")
    monkeypatch.setenv(ALARM_SWITCH, "on")
    who = make_user("김재단", part="cut")
    db_session.get(User, who.id).production_pen_write = True
    db_session.commit()
    order = _order("가람", 2)
    for key in order.keys:
        storage.objects[key] = _png()
    page = _open(browser, app, who)
    _day_answers(page, app, who)
    _card(page, order).locator("[data-pp-open]").first.click()
    page.locator("[data-pp-pen-open]").click()
    page.locator("[data-pp-ink]").wait_for(state="attached")
    page.locator(PEN_SAVE).wait_for(state="visible")
    page.wait_for_timeout(600)
    box = page.locator("[data-pp-v-zoom]").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x - 100, y)
    page.mouse.down()
    page.mouse.move(x, y + 30)
    page.mouse.move(x + 100, y)
    page.mouse.up()
    page.wait_for_function("!document.querySelector('[data-pp-pen=save]').disabled")
    return page, order, who, storage


def _swap(order, store) -> str:
    """도면팀이 첫 도면을 새 도면으로 바꿔 넘겼다. 새 도면의 key 를 돌려준다."""
    row = db_session.get(Order, order.id)
    before = row.structured_data["drawing_current_files"]
    fresh = {**before[0], "key": before[0]["key"].replace("d0.png", "new0.png"), "filename": "new0.png"}
    row.structured_data = {**row.structured_data, "drawing_current_files": [fresh, *before[1:]],
                           "drawing_transfer_history": [{"action": "TRANSFER", "files": [fresh], "previous_current_files": before}]}
    db_session.commit()
    store.objects[fresh["key"]] = _png()
    return fresh["key"]


def test_쓰는_사이_도면이_바뀌면_이전_기록으로_남고_새_도면이_열린다(writing):
    page, order, who, store = writing
    fresh = _swap(order, store)
    page.locator('[data-pp-pen="save"]').click()
    page.wait_for_function("k => (document.querySelector('[data-pp-v-img]').getAttribute('src') || '').indexOf(k) > 0", arg="new0.png")
    page.wait_for_function("!document.querySelector('[data-pp-ptoast]').hidden")
    assert _says(page.locator("[data-pp-ptoast]")) == "도면이 바뀌어서 이전 기록으로 저장했어요."
    assert page.locator("[data-foms-home-status]").first.text_content() == ""  # 같은 글이 아래 단추를 가리지 않는다
    _shot(page, "pen_swap_new")
    db_session.expire_all()
    rows = db_session.query(ProductionDrawingNote).filter_by(order_id=order.id).all()
    assert [(r.drawing_key, r.owner_user_id) for r in rows] == [(order.keys[0], who.id)]  # 새 도면에는 아무것도 쓰지 않았다
    old = page.locator("[data-pp-pshow] [data-pp-show]:visible", has_text="이전")
    assert old.count() == 1, _says(page.locator("[data-pp-pbar]"))
    was = page.locator("[data-pp-v-img]").get_attribute("src")
    old.click()
    page.wait_for_function("s => document.querySelector('[data-pp-v-img]').getAttribute('src') !== s", arg=was)
    assert "바뀌기 전 도면" in _says(page.locator("[data-pp-pmeta]"))
    _shot(page, "pen_swap_old")
    assert not page.locator(PEN_SAVE).is_visible() and fresh != order.keys[0]
    assert not page.errors, page.errors


def test_쓰는_중에_급한_알림을_확인하면_먼저_묻는다(writing):
    page, order, _who, _store = writing
    at = page.url
    acked = "document.dispatchEvent(new CustomEvent('foms:urgent-acked', {detail: {notification_id: 1, order_id: %d, notification_type: 'PRODUCTION_FLOOR_NEW'}}))"
    page.evaluate(acked % order.id)
    ask = page.locator(".foms-floor-leave")
    ask.wait_for(state="visible")
    assert "쓰던 내용이 아직 저장되지 않았어요." in _says(ask)
    _shot(page, "pen_leave_ask")
    ask.get_by_role("button", name="계속 쓰기").click()
    page.wait_for_timeout(300)
    assert ask.count() == 0 and page.url == at and page.locator(PEN_SAVE).is_visible()
    page.evaluate(acked % order.id)
    with page.expect_navigation():
        ask.get_by_role("button", name="저장하지 않고 이동").click()
    assert page.url != at and not page.errors, page.errors
