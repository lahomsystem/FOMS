"""주문 고치기 화면에서 파일을 올리고 지우는 일들. 첨부 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py attachments --data files_share …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import base64

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PICKER = "#erp-attachments-input"
GALLERY = "#erp-attachments-gallery"
#: 화면 전체가 아니라 첨부 칸만 본다. 나머지는 주문 구역이 견준다.
LOOK = Look(page="/edit/1", screen=Screen(whole=(GALLERY, "#erp-attachments-status"), texts=("#erp-attachments-status",)), rest=2500)
PHOTO = '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>'
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAgAAAAGCAIAAABxZ0isAAAAFUlEQVR42mOsWHCCARtgYsAB6CEBABlZAezuBfWiAAAAAElFTkSuQmCC")
#: 여러 장은 한꺼번에 올라가 끝나는 차례가 그때그때 다르다. 마무리만 고른 차례대로 보낸다.
IN_TURN = """const send = window.fetch, names = ['둘.png', '셋.png', '넷.png'];
window.fetch = async (url, options) => {
  const turn = String(url).endsWith('/complete') ? names.findIndex((name) => options.body.includes(name)) : 0;
  if (turn > 0) await new Promise((done) => setTimeout(done, turn * 900));
  return send(url, options);
};"""
#: 올리는 스크립트가 줄마다 무작위 이름을 붙인다. 두 화면에서 같은 이름이 나오게 차례대로 뽑는다.
STEADY = "let turn = 0; Math.random = () => (turn = (turn * 16807 + 7) % 2147483647) / 2147483647;"
SERVER_ERROR = '{"success": false, "data": null, "error": "시험"}'


def _open(tab: Tab) -> None:
    def ready(one: Tab) -> None:
        one.page.add_init_script(IN_TURN)
        one.page.add_init_script(STEADY)
        one.answer("**/api/files/**", 200, PHOTO, "image/svg+xml")

    tab.new_page("/edit/1?open=erp-order", ready, ms=4000)
    tab.forget()


def _choose(tab: Tab, name: str, *files: str, category: str = "measurement") -> None:
    """종류를 고르고 파일을 올린다. 파일은 이름만 다른 작은 그림이다."""
    tab.page.evaluate("(value) => { document.getElementById('erp-attachments-category').value = value; }", category)
    kinds = {"heic": "image/heic", "txt": "text/plain"}
    tab.page.set_input_files(PICKER, [
        {"name": file, "mimeType": kinds.get(file.rsplit(".", 1)[1].lower(), "image/png"), "buffer": PNG} for file in files])
    tab.snap(name, 4500)


def upload(tab: Tab) -> None:
    """한 장, 여러 장, 종류를 바꿔 한 장."""
    _open(tab)
    _choose(tab, "한 장", "하나.png")
    _choose(tab, "세 장", "둘.png", "셋.png", "넷.png")
    _choose(tab, "도면", "도면.png", category="drawing")


def upload_odd(tab: Tab) -> None:
    """줄이지 못해 그대로 올리는 아이폰 사진, 받지 않는 파일, 제품 줄에 올린 사진."""
    _open(tab)
    _choose(tab, "아이폰 사진", "IMG_0001.HEIC")
    _choose(tab, "글 파일", "메모.txt")
    tab.page.locator(".erp-item-attachments-input").first.set_input_files(
        [{"name": "제품.png", "mimeType": "image/png", "buffer": PNG}])
    tab.snap("제품에 한 장", 3500)


def upload_by_form(tab: Tab) -> None:
    """저장소로 바로 보내다 끊기면 서버를 거쳐 올린다. 자리마다 한 번씩 끊는다."""
    _open(tab)
    for name, address in (("묶음 표를 못 받음", "**/api/upload/session/batch"), ("표를 못 받음", "**/api/upload/session**"),
                          ("저장소가 끊김", "**/qa-storage/**"), ("마무리가 끊김", "**/attachments/complete")):
        tab.answer(address, 0, "")
        _choose(tab, name, "끊김.png")
        tab.real_answer(address)


def refused(tab: Tab) -> None:
    """서버가 지우기도 올리기도 받지 않다가 다시 받는다. 휴대폰은 지우기 단추가 크게 보는 창 안에 있다."""
    _open(tab)
    _choose(tab, "먼저 한 장", "지울 것.png")
    trash = f"{GALLERY} [onclick^='erpDeleteAttachment']"
    if not tab.page.locator(trash).count():
        tab.click(f"{GALLERY} .erp-attachment-tile", name="크게 보기", ms=2500)
        trash = "#erp-attachment-preview-delete"
    tab.answer("**/attachments/*", 500, SERVER_ERROR)
    tab.click(trash, name="지우지 못함", ms=2500)
    tab.real_answer("**/attachments/*")
    tab.click(trash, name="지우기", ms=2500)
    tab.answer("**/api/upload/**", 500, SERVER_ERROR)
    tab.page.route("**/api/orders/1/attachments", lambda route: route.fulfill(
        status=500, body=SERVER_ERROR, content_type="application/json") if route.request.method == "POST" else route.continue_())
    _choose(tab, "올리지 못함", "실패.png")


RUNS = [Run("admin", size, act) for act in (upload, upload_odd, upload_by_form, refused) for size in ("pc", "phone")]
