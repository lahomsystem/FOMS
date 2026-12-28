"""로그인 · 가입 신청 · 비밀번호 재설정 요청 · 내 정보 · 다른 사람으로 보기에서 하는 일들. 로그인의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py account --old . --new . --data account --as admin    부르는 법은 same_actions.py 맨 위

준비물 역할 계정의 비밀번호는 서버를 띄울 때마다 달라 화면에 적을 수 없다. 그래서 들어갈 때는 관리자 계정을 쓰고,
비밀번호를 바꾸는 장면은 그 자리에서 만든 계정으로 한다. 자료는 묶음마다 되돌아가지 않아, 새 계정은 화면 너비마다 따로 만든다.
"""
from __future__ import annotations

import os

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.fixtures import LOGIN_PASSWORD, LOGIN_USER
from tools.qa.page_text import Screen

# 준비물 서버는 시계가 멈춰 있어 횟수 한도가 풀리지 않는다. 묶음을 이어 돌리면 화면과 상관없는 한도에 걸려 넓혀 둔다.
# 로그인에 여러 번 틀려 잠기는 것은 이 값과 상관없다.
os.environ.setdefault("FOMS_ACCOUNT_REQUEST_RATE_LIMIT", "1000 per hour")
os.environ.setdefault("FLASK_DEFAULT_RATE_LIMITS", "100000 per hour")

PAGE = "/profile"
LOOK = Look(page=PAGE, screen=Screen(
    whole=(".login-container", ".register-container", ".reset-container", "#main-content:has(#current_password)", ".layout-flash"),
    texts=("#userDropdown",), unseen=("class", "style"), styled=True, history=True), quiet=("favicon", "/api/"), rest=1200)

NEW_PASSWORD = "Qa-pass-2026"
NEXT_PASSWORD = "Qa-pass-2027x"
WRONG_PASSWORD = "wrong-pass-1"
LOGIN_SEND = ".login-container button[type=submit]"
REGISTER_SEND = ".register-container button[type=submit]"
RESET_SEND = ".reset-container button[type=submit]"
PROFILE_SEND = "#main-content:has(#current_password) button[type=submit]"
ADD_SEND = "form:has(#role) button[type=submit]"


def _width(tab: Tab) -> int:
    return tab.page.viewport_size["width"]


def _land(tab: Tab, name: str, ms: int = 2500) -> None:
    """들어간 뒤의 첫 화면은 다른 구역의 것이라, 늦게 오는 읽기의 수와 차례는 보지 않는다."""
    tab.snap(name, ms, merge="")


def _anonymous(tab: Tab, path: str, name: str = "처음") -> None:
    """로그인을 지우고 주소를 연다. 앞 화면이 늦게 보내는 요청이 안내 글을 남기지 않게 먼저 빈 화면으로 간다."""
    tab.page.goto("about:blank")
    tab.context.clear_cookies()
    tab.go(path, name)


def _unchecked(tab: Tab) -> None:
    """브라우저의 칸 검사를 끄고 서버의 안내 글을 받는다."""
    tab.page.evaluate("document.querySelectorAll('form').forEach(form => { form.noValidate = true; })")


def _fill(tab: Tab, values: dict[str, str]) -> None:
    for name, value in values.items():
        tab.page.locator(f"#{name}").fill(value)


def _send(tab: Tab, button: str, values: dict[str, str], name: str, checked: bool = True) -> None:
    """칸을 채우고 보낸 뒤 적는다. `checked` 가 아니면 브라우저의 칸 검사를 끄고 보낸다."""
    _fill(tab, values)
    if not checked:
        _unchecked(tab)
    if tab.press(button, ms=0):
        _land(tab, name, 1800)


def _sign_in(tab: Tab, user: str, password: str, name: str) -> None:
    _send(tab, LOGIN_SEND, {"username": user, "password": password}, name)


def _from_menu(tab: Tab, item: str, name: str) -> None:
    """오른쪽 위 내 이름을 눌러 펼치고 한 줄을 누른다."""
    if tab.press("#userDropdown", ms=600) and tab.press(item, ms=0):
        _land(tab, name)


def login_logout(tab: Tab) -> None:
    """들어가야 열리는 화면에서 로그인 화면으로 갔다가, 들어가고 나온다."""
    _anonymous(tab, "/profile", "로그인하지 않고 내 정보")
    _sign_in(tab, LOGIN_USER, LOGIN_PASSWORD, "로그인 성공")
    _from_menu(tab, "form[action='/logout'] button", "로그아웃")
    tab.go("/profile", "로그아웃한 뒤 내 정보")
    tab.go("/login", "그냥 로그인 화면")
    _sign_in(tab, LOGIN_USER, LOGIN_PASSWORD, "갈 곳 없이 로그인")
    tab.page.goto(tab.base + "/login", wait_until="load")
    _land(tab, "들어간 채로 로그인 주소")


def login_wrong(tab: Tab) -> None:
    """빈칸 · 틀린 비밀번호 · 없는 아이디 · 막아 둔 계정."""
    _anonymous(tab, "/login")
    _send(tab, LOGIN_SEND, {}, "빈칸으로", checked=False)
    _send(tab, LOGIN_SEND, {"username": "qa_sales"}, "비밀번호 없이", checked=False)
    _sign_in(tab, "qa_sales", WRONG_PASSWORD, "틀린 비밀번호")
    _sign_in(tab, f"qa_none_{_width(tab)}", WRONG_PASSWORD, "없는 아이디")
    _sign_in(tab, "qa_inactive", WRONG_PASSWORD, "막아 둔 계정")


def login_locked(tab: Tab) -> None:
    """없는 아이디로 여러 번 틀려 잠긴다. 진짜 계정은 건드리지 않는다. 다른 아이디는 그대로 들어간다."""
    _anonymous(tab, "/login")
    user = f"qa_locked_{_width(tab)}"
    for times in range(1, 10):
        _sign_in(tab, user, WRONG_PASSWORD, f"{times}번 틀림")
    _anonymous(tab, "/login", "다시 열기")
    _sign_in(tab, LOGIN_USER, LOGIN_PASSWORD, "다른 아이디는 들어감")


def next_address(tab: Tab) -> None:
    """들어간 뒤 `next` 주소로 간다. 바깥을 가리키는 주소는 첫 화면으로 간다."""
    for label, target in (("안쪽 주소", "/profile"), ("첫 화면 주소", "/"), ("바깥 주소", "https://example.com/x"),
                          ("빗금 둘", "//example.com/x"), ("거꾸로 빗금", "/%5Cexample.com")):
        _anonymous(tab, f"/login?next={target}", f"{label} 로그인 화면")
        _sign_in(tab, LOGIN_USER, LOGIN_PASSWORD, f"{label} 로 들어감")


def signup(tab: Tab) -> None:
    """가입 신청. 잘못 적은 칸을 하나씩 보낸 뒤 신청하고, 승인 전에 들어가 본다."""
    _anonymous(tab, "/login")
    tab.click(".auth-links a[href='/register']", name="회원가입 누름", ms=1500)
    user = f"qa_join_{_width(tab)}"
    good = {"username": user, "name": "홍길동", "password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD}
    _send(tab, REGISTER_SEND, {}, "빈칸으로", checked=False)
    _send(tab, REGISTER_SEND, {**good, "username": "a"}, "짧은 아이디", checked=False)
    _send(tab, REGISTER_SEND, {**good, "confirm_password": NEXT_PASSWORD}, "확인이 다름")
    _send(tab, REGISTER_SEND, {**good, "password": "abc", "confirm_password": "abc"}, "약한 비밀번호")
    _send(tab, REGISTER_SEND, {**good, "username": "qa_sales"}, "이미 있는 아이디")
    tab.page.select_option("#team", "SALES")
    _send(tab, REGISTER_SEND, good, "가입 신청")
    _sign_in(tab, user, NEW_PASSWORD, "승인 전에 로그인")


def password_reset(tab: Tab) -> None:
    """비밀번호 재설정 요청. 있는 아이디와 없는 아이디의 답이 같아야 한다. 들어간 채로 열면 내 정보로 간다."""
    _anonymous(tab, "/login")
    link = ".auth-links a[href='/password-reset/request']"
    tab.click(link, name="재설정 요청 누름", ms=1500)
    _send(tab, RESET_SEND, {}, "빈칸으로", checked=False)
    for user, name in (("qa_nobody", "없는 아이디"), ("qa_sales", "있는 아이디"), ("qa_sales", "또 요청")):
        tab.go("/password-reset/request", f"{name} 화면")
        _send(tab, RESET_SEND, {"username": user}, name)
    _sign_in(tab, LOGIN_USER, LOGIN_PASSWORD, "로그인")
    tab.go("/password-reset/request", "들어간 채로 재설정 주소")
    tab.go("/register", "들어간 채로 가입 주소")


def _make_account(tab: Tab, user: str) -> None:
    """관리자가 사용자 관리에서 계정을 하나 만든다(이 장면만 쓴다)."""
    tab.page.goto(tab.base + "/admin/users/add", wait_until="load")
    _fill(tab, {"username": user, "password": NEW_PASSWORD, "name": "김철수"})
    tab.page.select_option("#role", "STAFF")
    tab.page.select_option("#team", "SALES")
    tab.press(ADD_SEND, ms=1500)
    tab.forget()


def _change(tab: Tab, name: str, current: str, new: str, again: str, label: str, checked: bool = True) -> None:
    tab.go("/profile", f"{label} 앞")
    values = {"name": name, "current_password": current, "new_password": new, "confirm_password": again}
    _send(tab, PROFILE_SEND, values, label, checked)


def profile_edit(tab: Tab) -> None:
    """내 정보에서 이름과 비밀번호를 고치고, 새 비밀번호로 다시 들어간다."""
    user = f"qa_self_{_width(tab)}"
    _make_account(tab, user)
    _anonymous(tab, "/login")
    _sign_in(tab, user, NEW_PASSWORD, "새 계정 로그인")
    _change(tab, "이영희", "", "", "", "이름만 고침")
    _change(tab, "", "", "", "", "이름을 비움", checked=False)
    _change(tab, "이영희", WRONG_PASSWORD, NEXT_PASSWORD, NEXT_PASSWORD, "현재 비밀번호 틀림")
    _change(tab, "이영희", NEW_PASSWORD, NEXT_PASSWORD, NEW_PASSWORD, "새 비밀번호 확인이 다름", checked=False)
    _change(tab, "이영희", NEW_PASSWORD, "abc", "abc", "약한 새 비밀번호")
    _change(tab, "이영희", "", NEXT_PASSWORD, "", "새 비밀번호만 적음", checked=False)
    _change(tab, "이영희", NEW_PASSWORD, NEXT_PASSWORD, NEXT_PASSWORD, "비밀번호 바꿈")
    tab.go("/profile", "바꾼 뒤에도 로그인")
    _anonymous(tab, "/login", "나갔다 다시")
    _sign_in(tab, user, NEW_PASSWORD, "옛 비밀번호")
    _sign_in(tab, user, NEXT_PASSWORD, "새 비밀번호")


def switch_user(tab: Tab) -> None:
    """관리자가 다른 사람으로 보았다가 돌아온다. 생산팀은 생산 첫 화면으로 간다."""
    for who in ("qa_sales", "qa_production"):
        tab.go("/profile", f"{who} 로 보기 앞")
        _from_menu(tab, f"form[action^='/switch-user/'] button:has-text('({who})')", f"{who} 로 보기")
        tab.go("/profile", f"{who} 의 내 정보")
        _from_menu(tab, "form[action='/switch-back'] button", f"{who} 에서 돌아옴")


ACTS = (login_logout, login_wrong, login_locked, next_address, signup, password_reset, profile_edit, switch_user)
RUNS = [Run("admin", size, act) for size in ("pc", "tablet", "phone") for act in ACTS]
