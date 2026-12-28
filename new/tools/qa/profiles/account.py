"""로그인 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 로그인의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile, BehaveRun
from tools.qa.page_steps import fill

#: 로그인한 채로 열리는 이 구역의 화면. 로그인 · 가입 · 재설정 화면은 로그인하면 열리지 않아 눌러 보는 묶음이 본다.
PAGE = "/profile"
ROOT = ".login-container, .register-container, .reset-container, #main-content:has(#current_password)"

#: 현재 비밀번호 없이 새 것만 적음 · 확인이 다름 · 확인까지 같지만 현재 비밀번호가 틀림. 어느 것도 비밀번호를 바꾸지 않는다.
PRESSES = (
    fill("#new_password", "Qa!switch-2026"),
    fill("#confirm_password", "Qa!switch-0000"),
    fill("#confirm_password", "Qa!switch-2026"),
    fill("#current_password", "wrong-password"),
)

PROFILE = AreaProfile(
    page=PAGE,
    root=ROOT,
    fixture="account",
    tests="account.txt",
    new_mark="dist/account-",
    api=(ApiRun("pages", "account.txt"),),
    presses=PRESSES,
    phone_presses=PRESSES,
    behave=(
        BehaveRun("login", "account", ("login_logout", "login_wrong", "login_locked", "next_address")),
        BehaveRun("requests", "account", ("signup", "password_reset")),
        BehaveRun("me", "account", ("profile_edit", "switch_user")),
    ),
)
