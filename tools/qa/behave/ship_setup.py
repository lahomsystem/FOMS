"""출고 설정에서 하는 일들. 설정의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py ship_setup --data shipment …      부르는 법은 same_actions.py 맨 위

RUNS 는 서버 하나를 이어서 쓴다. 앞 묶음이 저장한 설정이 뒤 묶음에 남는다.
"""
from __future__ import annotations

from tools.qa.behave.completion_windows import PNG
from tools.qa.behave.ship_board_wait import all_settled
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/shipment-settings"
WORKERS = f"{PAGE}?tab=workers"
PANES = ("#shipmentSettingsTabs", "#tab-settings-basic", "#tab-settings-workers", "#tab-settings-orderer-logos", "#save-status")
#: 새 화면은 줄 안에 쓴 모양을 클래스로 옮긴다. 그래서 표시는 빼고 눈에 보이는 모양으로 견준다.
LOOK = Look(
    page=PAGE,
    screen=Screen(whole=PANES, texts=("main",), history=True, styled=True,
                  unseen=("class", "style", "hidden")),
    # 브라우저가 스스로 찾는 탭 그림은 보내는 때가 그때그때 다르다.
    quiet=("/favicon.ico",),
)
SAVE, SAVE_API = "#btn-save-settings", "**/api/erp/shipment-settings"
LOGO_API = "**/api/erp/orderer-logos**"
REFUSED = '{"success":false,"error":"거절 <b>글</b>"}'
BASIC_LISTS = ("construction_time", "drawing_manager", "measurement_manager", "site_extra", "orderer_options")
WORKER_LISTS = ("construction_workers", "as_technicians", "separate_installers")
#: 로고 줄은 화면이 그려진 뒤 따로 읽어 온다.
LOGO_TAB, LOGO_ROW, LOADED = "#tab-orderer-logos", "[data-ol-id]", 1500


def fill_new_row(tab: Tab, key: str) -> None:
    """줄을 하나 더하고 보이는 칸을 모두 채운다. 이름이 겹치면 서버가 받지 않으므로 목록과 창 너비를 이름에 넣는다."""
    width = tab.page.viewport_size["width"]
    tab.click(f'.btn-add-setting[data-key="{key}"]')
    boxes = tab.page.locator(f"#list-{key} > li").last.locator("input:visible:not([type=radio])")
    for nth in range(boxes.count()):
        number = boxes.nth(nth).get_attribute("type") == "number"
        boxes.nth(nth).fill("7" if number else f" {key} {width} <b>{nth}</b> ")
    tab.snap(f"{key} 새 줄")


def edit_lists(tab: Tab, keys: tuple[str, ...]) -> None:
    """목록마다 줄을 더하고, 빈 줄을 더했다가 지우고, 저장한 뒤 다시 읽는다."""
    for key in keys:
        fill_new_row(tab, key)
        tab.click(f'.btn-add-setting[data-key="{key}"]', name=f"{key} 빈 줄")
        tab.visible(f"#list-{key} > li:last-child .btn-remove-setting").first.click()
        tab.snap(f"{key} 줄 지움")
    tab.click(SAVE, ms=1500)
    tab.reload("저장이 남았는지")


def basic(tab: Tab) -> None:
    tab.go(PAGE)
    edit_lists(tab, BASIC_LISTS)
    tab.click("#list-site_extra .btn-remove-setting", name="있던 줄 지움")
    tab.click(SAVE, ms=1500)


def workers(tab: Tab) -> None:
    """시공자 탭: 쉬는 날 달력 · 별도 시공의 종류 · 줄 더하기."""
    row = "#list-construction_workers > li:first-child"
    tab.go(WORKERS)
    for step in (".btn-cal-next", ".btn-cal-prev", ".btn-cal-prev"):
        tab.click(f"{row} {step}")
    tab.click(f"{row} .btn-cal-next", name="이번 달로")
    for name in ("쉬는 날 넣음", "쉬는 날 뺌", "다시 넣음"):
        tab.click(f'{row} .worker-cal-cell[data-date="2026-12-21"]', name=name)
    tab.click("#list-separate_installers .sep-kind", 1)
    edit_lists(tab, WORKER_LISTS)


def refused(tab: Tab) -> None:
    """저장이 안 될 때: 거절 · 다른 사람이 먼저 저장 · 끊김."""
    tab.go(PAGE)
    for name, status, body in (("거절", 403, REFUSED), ("먼저 저장됨", 409, REFUSED), ("끊김", 0, "")):
        tab.answer(SAVE_API, status, body)
        tab.click(SAVE, name=name, ms=1200)
        tab.real_answer(SAVE_API)


def two_tabs(tab: Tab) -> None:
    """화면을 연 뒤 판 번호가 바뀌어 서버가 저장을 돌려보낸다."""
    tab.go(PAGE)
    status = tab.page.evaluate(
        """async () => {
            const version = Number(document.querySelector('[data-settings-version]').dataset.settingsVersion);
            const answer = await fetch('/api/erp/shipment-settings', {method: 'POST',
                headers: {'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'If-Match': String(version)},
                body: JSON.stringify({site_extra: ['먼저 저장한 글'], settings_version: version})});
            return answer.status;
        }""")
    tab.note("먼저 저장한 답", status)
    tab.click(SAVE, name="늦은 저장", ms=1500)
    tab.reload()


def same_name(tab: Tab) -> None:
    """이미 있는 이름을 또 적어 서버가 저장을 돌려보낸다."""
    tab.go(PAGE)
    tab.click('.btn-add-setting[data-key="construction_time"]')
    boxes = tab.page.locator("#list-construction_time input")
    boxes.last.fill(boxes.first.input_value())
    tab.click(SAVE, name="겹친 이름 저장", ms=1500)


def picture(name: str, body: bytes = PNG) -> dict[str, object]:
    return {"name": name, "mimeType": "image/png", "buffer": body}


def logos(tab: Tab) -> None:
    """발주사 로고: 빈 채 더하기 · 그림 아닌 파일 · 더하기 · 이름과 그림 바꾸기 · 지우기.

    옛 화면은 로고를 더하면 틀이 화면을 새로 읽어 기본 탭으로 돌아간다. 그래서 더한 뒤마다 로고 탭을 다시 누른다.
    """
    box, submit = tab.page.locator("[data-ol-add] input[type=file]"), "[data-ol-add] button[type=submit]"
    last = tab.page.locator(LOGO_ROW).last

    def add(name: str, body: bytes = PNG) -> None:
        tab.page.locator("[data-ol-add] input[name=name]").fill(f"시험 <b>{name}</b>")
        box.set_input_files(picture("시험.png", body))
        tab.click(submit, name=name, ms=LOADED)
        tab.click(LOGO_TAB, name=f"{name} 뒤의 로고 줄", ms=LOADED)

    tab.go(PAGE)
    tab.click(LOGO_TAB, name="로고 줄", ms=LOADED)
    tab.click(submit, name="빈 채 더하기")
    add("그림 아닌 파일", b"not a picture")
    tab.answer(LOGO_API, 403, REFUSED)
    add("안 되는 더하기")
    tab.real_answer(LOGO_API)
    add("더하기")
    last.locator("input[type=text]").fill("바꾼 이름")
    last.locator("input[type=text]").press("Tab")
    tab.snap("이름 바꿈", LOADED)
    last.locator("input[type=file]").set_input_files(picture("다른.png"))
    tab.snap("그림 바꿈", LOADED)
    tab.click(f"{LOGO_ROW}:last-child .btn-outline-danger", name="지움", ms=LOADED)
    tab.reload("다시 읽음")
    tab.click(LOGO_TAB, name="지운 것이 사라졌는지", ms=LOADED)


def logos_seen(tab: Tab) -> None:
    """고칠 수 없는 계정에게는 로고 줄만 보인다."""
    tab.go(PAGE)
    tab.click(LOGO_TAB, name="로고 줄", ms=LOADED)
    tab.reload("새로고침하면 기본 탭")
    tab.click(LOGO_TAB, name="다시 연 로고 줄", ms=LOADED)


RUNS = all_settled([
    Run("admin", "pc", refused),
    Run("admin", "pc", same_name),
    Run("shipper", "phone", logos_seen),
    # 여기부터 저장한다.
    Run("admin", "pc", basic),
    Run("shipper", "pc", workers),
    Run("shipper", "phone", workers),
    Run("admin", "tablet", basic),
    Run("admin", "pc", two_tabs),
    Run("admin", "pc", logos),
    Run("admin", "phone", logos),
])
