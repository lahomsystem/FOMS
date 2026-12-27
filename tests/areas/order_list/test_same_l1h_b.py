"""주문 목록의 몸을 조각으로 나눈 뒤에도, 주문이 어떤 꼴이든 옛것과 같은 줄을 그리고 똑같이 펼쳐지는지 본다."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tests.areas.order_list import test_same_l1h_a as look
from tests.areas.order_list.test_same_l1h_a import _order

ROOT = Path(__file__).resolve().parents[3]
PIECES = ROOT / "templates/order_list"
TOOLS = ROOT / "frontend/order_list/page/tools.ts"
ROLLDOWN = ROOT / "node_modules/rolldown/bin/cli.mjs"
CONFIRM = ROOT / "frontend/order_list/page/trash-confirm.ts"
OPTIONS: dict[str, Any] = {
    "없음": None,
    "빈 묶음": "{}",
    "제품명": json.dumps({"product_name": "옷장"}),
    "색상": json.dumps({"color": "흰색", "standard": "2400"}),
    "규격": json.dumps({"standard": "2400"}),
    "안쪽 제품명": json.dumps({"option_type": "direct", "details": {"product_name": "옷장", "color": "흰색", "없는 칸": "값"}}),
    "안쪽 색상": json.dumps({"option_type": "direct", "details": {"color": "흰색", "handle": ""}}),
    "안쪽 규격": json.dumps({"details": {"standard": "2400", "internal": "서랍", "misc": "기타"}}),
    "채운 칸이 여럿": json.dumps({"product_name": "옷장", "color": "흰색", "handle": "손잡이", "quote": "견적"}),
    "온라인 한 줄": json.dumps({"online_options_summary": "색상: 흰색", "product_name": "옷장"}),
    "온라인 두 줄": json.dumps({"online_options_summary": "색상: 흰색\n폭: 1200"}),
    "온라인 여러 줄": json.dumps({"online_options_summary": "색상: 흰색\n폭: 1200\n<b>높이</b>", "color": "흰색"}),
    "이름 없는 칸만": json.dumps({"memo": "메모"}),
    "목록": json.dumps(["하나", "둘", "셋", "넷", "다섯", "여섯", "일곱"]),
    "글 30자": "가" * 30,
    "글 31자": "나" * 31,
    "여러 줄 글": "첫 줄 <b>굵게</b>\n둘째 줄\n\n넷째 줄은 조금 더 길게 적는다",
}
OTHERS: dict[str, dict[str, Any]] = {
    "복사본 셋": {"customer_name": "[복사: 원본 #7] 홍길동"},
    "복사본 넷": {"customer_name": "[복사: 원본 #7] 김철수", "is_regional": True},
    "다른 주문의 복사본": {"customer_name": "[복사: 원본 #8] 이영희"},
    "번호 없는 복사본": {"customer_name": "[복사: 옛것] 이영희"},
    "우리 브랜드": {"orderer_name": "라홈"},
    "이름에 브랜드가 든 곳": {"orderer_name": "주식회사 라홈 부산", "is_regional": True},
    "다른 발주사": {"orderer_name": "다른 가구"},
    "발주사 없음": {"orderer_name": None},
    "네이버 · 협력사": {"channel_source": "NAVER", "partner_name": "협력 가구"},
    "빈 날짜": {"received_time": None, "measurement_date": None, "measurement_time": None, "scheduled_date": None,
             "manager_name": None, "payment_amount": 0},
    "비고와 해피콜": {"notes": "문 앞 <b>놓기</b>\n둘째 줄", "happy_call": "완료"},
    **{f"상태 {name}": {"status": name} for name in (
        "RECEIVED", "MEASURED", "REGIONAL_MEASURED", "SCHEDULED", "SHIPPED_PENDING", "COMPLETED", "AS_RECEIVED",
        "AS_COMPLETED", "ON_HOLD", "처음 보는 상태")},
}
SHAPES = {**{f"옵션 {name}": {"options": value} for name, value in OPTIONS.items()}, **OTHERS}


def _events(template: str, orders: list[SimpleNamespace]) -> list[look.Event]:
    return look._parse(look._draw(template, "orders/gnav_swap_shell.html", orders)).events


@pytest.mark.parametrize("shape", SHAPES)
def test_one_order_of_any_shape_draws_the_same(shape: str) -> None:
    orders = [_order(11, **SHAPES[shape])]
    new = look.in_any_order(look.without_own_files(_events("order_list/index.html", orders)))
    assert new == look.moved(_events("orders/index.html", orders))


def test_all_shapes_together_number_the_copies_the_same() -> None:
    orders = [_order(number, **values) for number, values in enumerate(SHAPES.values(), 1)]
    new = look.in_any_order(look.without_own_files(_events("order_list/index.html", orders)))
    assert new == look.moved(_events("orders/index.html", orders))
    assert [event[1] for event in new if event[1] in ("7-1", "7-2", "8-1")] == ["7-1", "7-2", "8-1"]


def test_every_moved_place_was_really_there() -> None:
    """옮겼다고 적은 것이 옛 화면에 하나도 없으면, 견주는 표가 헛돈 것이다."""
    orders = [_order(number, **values) for number, values in enumerate(SHAPES.values(), 1)]
    seen = {(event[1], *attr) for event in _events("orders/index.html", orders) for attr in event[2]}
    assert set(look.MOVED) - seen == set()


def test_the_pieces_hold_no_look_or_script_of_their_own() -> None:
    for name in ("toolbar.html", "table_head.html", "order_row.html", "options_cell.html"):
        text = (PIECES / name).read_text(encoding="utf-8")
        assert not any(word in text for word in (" style=", " onclick=", "<script", "<style", "라홈"))


def _list_script(folder: Path) -> str:
    """새 화면의 표 기능을 브라우저가 읽을 파일 하나로 묶는다."""
    start = folder / "start.ts"
    start.write_text(f"import {{ startListTools }} from {json.dumps(str(TOOLS))};\nstartListTools();\n", encoding="utf-8")
    made = subprocess.run(["node", str(ROLLDOWN), str(start), "--format", "iife", "--file", str(folder / "list.js")],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert made.returncode == 0, made.stderr
    return (folder / "list.js").read_text(encoding="utf-8")


def _drag_columns(page: Any, keep: look.Keep) -> None:
    """머리 줄의 손잡이를 마우스로 끌어 열을 넓히고 좁힌다."""
    for column in ("th.th-id", "th.th-customer-name"):
        handle = page.locator(f"{column} .resize-handle").first
        if not handle.is_visible():
            continue
        handle.scroll_into_view_if_needed()
        box = handle.bounding_box()
        page.mouse.move(box["x"] + 1, box["y"] + 5)
        page.mouse.down()
        for by in (70, -400):
            page.mouse.move(box["x"] + 1 + by, box["y"] + 5)
            keep(f"{column} 끄는 중 {by}")
        page.mouse.up()
        keep(f"{column} 놓음")


def _press_everything(page: Any, keep: look.Keep) -> None:
    """옛 화면은 적힌 스크립트로, 새 화면은 묶은 스크립트로 돌리며 단추를 차례로 누르고, 누를 때마다 모양을 적는다."""
    keep("처음")
    for turn in ("펼침", "접음"):
        for button in ("tbody .toggle-options", "tbody .toggle-notes", "#toggle-all-options", "#toggle-all-notes"):
            page.locator(button).first.evaluate("button => button.click()")
            keep(f"{button} {turn}")
    for scene in ("모두 접음", "모두 펼침"):
        page.locator("#toggle-all-options").evaluate("button => button.click()")
        page.locator("#toggle-all-notes").evaluate("button => button.click()")
        keep(scene)
    page.locator("tbody tr").nth(1).locator("td.th-address").evaluate("cell => cell.click()")
    keep("모두 펼친 채 줄을 고름")
    _drag_columns(page, keep)


@pytest.mark.parametrize("width", [1440, 390])
def test_pressing_the_buttons_looks_the_same_in_a_browser(width: int, tmp_path: Path) -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    chosen = ["옵션 안쪽 제품명", "옵션 온라인 여러 줄", "옵션 여러 줄 글", "이름에 브랜드가 든 곳", "비고와 해피콜", "옵션 없음"]
    orders = [_order(number, **{"notes": "비고 글 " * 9, **SHAPES[name]}) for number, name in enumerate(chosen, 1)]
    with sync_api.sync_playwright() as play:
        try:
            browser = play.chromium.launch()
        except sync_api.Error:
            pytest.skip("크로미움이 없다")
        old, new = (look._looks(browser, look._draw(template, "orders/layout.html", orders), width, "no-preference",
                                with_old_global=True, own_script=script, walk=_press_everything)
                    for template, script in (("orders/index.html", ""), ("order_list/index.html", _list_script(tmp_path))))
    assert old["모두 접음"] != old["모두 펼침"] != old["모두 펼친 채 줄을 고름"]
    assert old["tbody .toggle-options 펼침"] != old["처음"]
    assert width == 390 or old["th.th-id 끄는 중 70"] != old["th.th-id 놓음"] != old["모두 펼친 채 줄을 고름"]
    for scene, before in old.items():
        different = [(a, b) for a, b in zip(before, new[scene], strict=True) if a != b]
        assert not different, (scene, look._first(different[0]))


def _confirm_script() -> str:
    """새 화면의 확인 코드에서 타입만 지워 브라우저가 바로 읽게 한다."""
    made = subprocess.run(
        ["node", "-e", "const fs = require('fs'), m = require('module');"
         "process.stdout.write(m.stripTypeScriptTypes(fs.readFileSync(process.argv[1], 'utf8')))", str(CONFIRM)],
        capture_output=True, text=True, encoding="utf-8", check=True)
    return re.sub(r"^export ", "", made.stdout, flags=re.M) \
        + "\nstartTrashConfirm(document.querySelector('.order-list-container'));"


def _press_trash(browser: Any, html: str, script: str, answer: bool) -> dict[str, list[str]]:
    """휴지통 단추를 진짜로 누르고, 물은 말과 보낸 주소와 문서까지 온 누름을 적는다."""
    asked: list[str] = []
    sent: list[str] = []

    def reply(dialog: Any) -> None:
        asked.append(f"{dialog.type}: {dialog.message}")
        dialog.accept() if answer else dialog.dismiss()

    def serve(route: Any) -> None:
        request = route.request
        if request.method == "POST":
            sent.append(f"{request.url} {request.post_data}")
            route.fulfill(status=204)
        elif request.url == "http://list.test/":
            route.fulfill(body=html, content_type="text/html; charset=utf-8")
        else:
            route.abort()

    page = browser.new_page()
    page.on("dialog", reply)
    page.route("**/*", serve)
    page.goto("http://list.test/")
    if script:
        page.add_script_tag(content=script)
    page.evaluate("""() => { window.reached = [];
      document.addEventListener('click', event => window.reached.push(String(event.defaultPrevented))); }""")
    page.locator('button[data-foms-delete-reason="2"] i').evaluate("icon => icon.click()")
    page.wait_for_timeout(200)
    seen = {"물음": asked, "보냄": sent, "문서까지 옴": page.evaluate("window.reached")}
    page.close()
    return seen


@pytest.mark.parametrize("answer", [True, False], ids=["네", "아니오"])
def test_the_trash_button_asks_and_sends_the_same_in_a_browser(answer: bool) -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    orders = [_order(1), _order(2)]
    with sync_api.sync_playwright() as play:
        try:
            browser = play.chromium.launch()
        except sync_api.Error:
            pytest.skip("크로미움이 없다")
        old = _press_trash(browser, look._draw("orders/index.html", "orders/layout.html", orders), "", answer)
        new = _press_trash(browser, look._draw("order_list/index.html", "orders/layout.html", orders),
                           _confirm_script(), answer)
    assert old["물음"] == [f"confirm: {look.TRASH_QUESTION}"]
    assert len(old["보냄"]) == int(answer)
    assert new == old
