"""시공비 화면에서 누르고 적는 장면. 보는 법은 `tab.py`, 부르는 법은 `same_actions.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

이름은 셋으로 시작한다: office_(사무실이 보고 고치는 것) · close_(확인 끝부터 마감 풀기까지) · phone_(기사님의 '내 시공비').
묶음은 서버 하나에서 차례로 돌아 앞에서 저장한 것이 뒤에 남는다. 그래서 묶음마다 다른 달을 쓰고, 폰 화면을 막는 묶음은 맨 뒤에 둔다.
"""
from __future__ import annotations

from typing import Any

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen
from tools.qa.profiles.crew_pay import API, CLOSE_PANEL, MINE, OPEN_WORKER, PAGE, TAB, UNSEEN

ROOTS = ("#foms-settle-ip-root", ".foms-ip-page")
LOOK = Look(page=PAGE, screen=Screen(whole=ROOTS, texts=ROOTS, unseen=UNSEEN, history=True, styled=True), quiet=("/api/notices", "notif", "favicon"), rest=1000)
#: 저장 요청을 보내고 받은 답을 [번호, 거절한 까닭] 으로 돌려준다.
SEND = """async ([method, url, body]) => {
    const answer = await fetch(url, {method, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    return [answer.status, (await answer.json()).error || ''];
}"""
OK, CLOSE_DIALOG = "[data-settlement-ip-dok]", "[data-settlement-ip-dclose]"
REASON = "[data-settlement-ip-dbody] textarea"
CHECK = "[data-settlement-ip-rows] [data-settlement-ip-check]"


def act(name: str) -> str:
    return f'[data-settlement-ip-act="{name}"]'


def of(worker: str) -> str:
    """그 기사님의 내역 창을 여는 단추."""
    return f'{OPEN_WORKER}:has-text("{worker}")'


def send(tab: Tab, name: str, method: str, path: str, body: Any) -> None:
    """화면을 거치지 않고 저장 요청을 보내고 답을 적는다."""
    tab.note(name, tab.page.evaluate(SEND, [method, API + path, body]))


def write(tab: Tab, target: str, text: str) -> None:
    tab.visible(target).first.fill(text)


def give_reason(tab: Tab, text: str) -> None:
    """까닭을 묻는 창에 적고 확인을 누른다."""
    write(tab, REASON, text)
    tab.click(OK, name=f"까닭: {text}")


def office_look(tab: Tab) -> None:
    """마감 전 달을 거르고, 찾고, 일 · 연으로 바꿔 본다."""
    tab.go(f"{TAB}&ip_month=2026-10")
    for target in ('[data-settlement-ip-view="unchecked"]', '[data-settlement-ip-view="all"]', "[data-settlement-ip-charts-toggle]"):
        tab.click(target)
    write(tab, "[data-settlement-ip-q]", "나래")
    tab.snap("이름으로 찾음")
    write(tab, "[data-settlement-ip-q]", "없는사람")
    tab.snap("찾는 사람이 없음")
    write(tab, "[data-settlement-ip-q]", "")
    tab.snap("찾기를 지움")
    for mode in ("day", "year", "month"):
        tab.click(f'[data-settlement-ip-mode="{mode}"]')
    for quick in ("this", "prev"):
        tab.click(f'[data-settlement-ip-quick="{quick}"]')


def office_workers(tab: Tab) -> None:
    """마감 전 달과 돈을 드린 달에서 기사님 내역 창을 차례로 연다."""
    for month in ("2026-10", "2026-08"):
        tab.go(f"{TAB}&ip_month={month}", f"{month} 처음")
        for nth in range(min(16, tab.page.locator(OPEN_WORKER).count())):
            tab.click(OPEN_WORKER, nth, name=f"{month} 내역 {nth}", ms=500)
            tab.press(CLOSE_PANEL, ms=200)


def office_issues(tab: Tab) -> None:
    """확인 필요 화면을 열어 남은 것을 모두 펼친다."""
    tab.go(f"{TAB}&ip_month=2026-10")
    tab.click("[data-settlement-ip-issues-for]", name="확인 필요", ms=2200)
    tab.click_each(".s-ipi-more", 8, ms=300)
    tab.reload()


def card(code: str) -> str:
    """확인 필요 화면에서 그 종류의 카드."""
    return f'.s-ipi-card[data-code="{code}"]:not(.is-fixed)'


def office_fix(tab: Tab) -> None:
    """확인 필요 카드에서 바로 고친다. 고르지 않고 눌러 거절도 받아 본다."""
    tab.go(f"{TAB}&ip_month=2026-10")
    tab.click("[data-settlement-ip-issues-for]", name="확인 필요", ms=2200)
    for code, button in (("NO_CATEGORY", "분류 정하기"), ("NO_WORKER", "시공자 정하기"), ("ZERO_UNITS", "자수 넣기"), ("AS_CHECK", "금액 정하기")):
        tab.click(f'{card(code)} button:has-text("{button}")', name=f"고르지 않고 {button}", ms=1500)
    tab.pick(f"{card('NO_CATEGORY')} select", 1)
    tab.press(f"{card('NO_CATEGORY')} .s-ipi-rule input", ms=100)
    tab.click(f'{card("NO_CATEGORY")} button:has-text("분류 정하기")', name="이 한 건만 분류 정함", ms=2500)
    tab.press(f"{card('NO_WORKER')} .s-ipi-who-box", 0, ms=100)
    tab.click(f"{card('NO_WORKER')} .s-ipi-who-box", 1, name="두 명 고름")
    tab.click(f'{card("NO_WORKER")} button:has-text("시공자 정하기")', name="두 명으로 정함", ms=2500)
    tab.pick(f"{card('ZERO_UNITS')} select", 1)
    write(tab, f"{card('ZERO_UNITS')} input", "2.4")
    tab.click(f'{card("ZERO_UNITS")} button:has-text("자수 넣기")', name="자수 넣음", ms=2500)
    tab.pick(f"{card('AS_CHECK')} select", 1)
    tab.click(f'{card("AS_CHECK")} button:has-text("금액 정하기")', name="AS 금액 정함", ms=2500)
    tab.click(f'{card("AS_CHECK")} button:has-text("안 갔음")', name="안 갔음", ms=2500)
    tab.reload()


def office_detail(tab: Tab) -> None:
    """내역 창에서 금액 · 운임 · 추가 금액을 고치고 되돌린다. 체크도 넣었다 뺀다."""
    tab.go(f"{TAB}&ip_month=2026-10")
    tab.click(of("나래"), name="나래 내역")
    panel = "[data-settlement-ip-panel]"
    for button in ("시공비 직접 고치기", "운임 직접 고치기", "추가 금액 넣기", "금액 직접 넣기"):
        target = f'{panel} button:is(:text-is("{button}"), [title*="{button}"], [aria-label*="{button}"])'
        if tab.click(target, name=button):
            tab.click(OK, name=f"{button}: 빈 채로 저장")
            tab.click(CLOSE_DIALOG, name=f"{button}: 그만둠")
    tab.click(f'{panel} input[type="checkbox"]', name="체크", ms=1500)
    tab.click(f'{panel} input[type="checkbox"]', name="체크 풀기", ms=1500)
    tab.reload()


def office_advance(tab: Tab) -> None:
    """가불을 적고 지운다."""
    tab.go(f"{TAB}&ip_month=2026-10")
    tab.click(of("나래"), name="나래 내역")
    tab.click(".s-ipa-open", name="가불 적기")
    write(tab, ".s-ipa-in--amt", "120000")
    write(tab, ".s-ipa-in--memo", "먼저 드림")
    tab.click(".s-ipa-box .s-ipa-btn--p", name="가불 저장", ms=1800)
    tab.click(".s-ipa-row .s-ipa-btn--sm", name="가불 지우기", ms=1800)
    tab.reload()


def office_twice(tab: Tab) -> None:
    """똑같은 추가 금액 · 가불 · 확인 끝을 잇달아 두 번 보낸다. 두 번째는 막히거나 한 번만 남아야 한다."""
    tab.go(f"{TAB}&ip_month=2026-10")
    extra = {"kind": "EXTRA", "work_date": "2026-10-20", "worker_name": "보람", "label": "주차비", "amount": 7000, "reason": "주차"}
    advance = {"kind": "ADVANCE", "work_date": "2026-10-20", "worker_name": "보람", "amount": 50000, "reason": "먼저 드림"}
    for name, body in (("추가 금액", extra), ("가불", advance)):
        for turn in ("첫 번째", "두 번째"):
            send(tab, f"{name} {turn}", "POST", "/entries", body)
    tab.reload("두 번 보낸 뒤")
    tab.click(of("보람"), name="보람 내역")


def office_settings(tab: Tab) -> None:
    """설정을 고쳐 저장하고, 그사이 낡은 화면에서 또 저장해 409 를 받는다."""
    tab.go(f"{TAB}&ip_month=2026-10")
    tab.click("[data-settlement-ip-settings-open]", name="설정")
    tab.page.evaluate("""async () => {
        const answer = await fetch('/api/installer-pay/settings');
        window.__old = (await answer.json()).data;
    }""")
    write(tab, "[data-ip-payday]", "15")
    write(tab, "[data-ip-phone]", "02-000-1234")
    tab.snap("고치고 저장 전")
    tab.click("[data-ip-phone-box] [data-ip-save]", name="저장", ms=1800)
    stale = tab.page.evaluate("() => ({base_version: window.__old.version, settings: window.__old.settings})")
    send(tab, "낡은 설정", "PUT", "/settings", stale)
    tab.click("[data-settlement-ip-settings-back]", name="돌아가기")
    tab.reload()


def close_stale(tab: Tab) -> None:
    """내역이 바뀐 줄 모르는 낡은 화면에서 확인 끝을 누른다."""
    def old_print(answer: Any) -> Any:
        for person in answer["data"]["people"]:
            person["fingerprint"] = "0" * 64
        return answer

    tab.edit_answer("**/api/installer-pay/month?*", old_print)
    tab.go(f"{TAB}&ip_month=2026-09")
    tab.real_answer("**/api/installer-pay/month?*")
    tab.click(f"{CHECK}:not(:checked)", name="낡은 화면에서 확인 끝", ms=1800)
    tab.reload()


def close_month(tab: Tab) -> None:
    """확인 끝 → 마감 → 돈 드림 → 되돌리기 → 마감 풀기."""
    tab.go(f"{TAB}&ip_month=2026-09")
    for _ in range(tab.page.locator(f"{CHECK}:not(:checked)").count()):
        tab.click(f"{CHECK}:not(:checked)", name="확인 끝", ms=1500)
    tab.click(act("close"), name="마감", ms=1800)
    send(tab, "또 마감", "POST", "/closings", {"month": "2026-09"})
    tab.click(act("paid"), name="돈 드림")
    tab.click(CLOSE_DIALOG, name="그만둠")
    tab.press(act("paid"))
    tab.click(OK, name="돈 드림으로 표시", ms=1800)
    tab.click(act("paid-undo"), name="되돌리기")
    give_reason(tab, "잘못 눌렀음")
    tab.click(act("reopen"), name="마감 풀기")
    give_reason(tab, "금액을 고치려고")
    tab.reload()


def close_accounting(tab: Tab) -> None:
    """회계는 돈 드림까지 하고, 마감 풀기와 되돌리기는 하지 못한다."""
    tab.go(f"{TAB}&ip_month=2026-07")
    tab.click(act("paid-all"), name="모두 돈 드림")
    tab.click(OK, name="모두 표시", ms=2200)
    send(tab, "회계가 마감 풀기", "POST", "/closings/2026-07/reopen", {"reason": "고칠 것이 있음"})
    tab.reload()


def phone_mine(tab: Tab) -> None:
    """달을 옮겨 가며 날마다 펼치고, 줄 하나와 달 전체를 문의한다."""
    for month in ("2026-08", "2026-09", "2026-10"):
        tab.go(f"{MINE}?month={month}", f"{month} 처음")
        tab.click_each(".foms-ip__day > summary", 12)
    if not tab.visible(".foms-ip__ask").count():  # 펼쳐져 있던 날은 위에서 눌러 접혔다
        tab.press(".foms-ip__day > summary")
    tab.click("[data-ip-ask]:not([data-ip-month])", name="줄 문의 창")
    tab.click('[data-ip-reason="OTHER"]')
    write(tab, "[data-ip-message]", "이 줄을 다시 봐 주세요")
    tab.click("[data-ip-send]", name="줄 문의 보냄", ms=1500)
    tab.reload()
    tab.click("[data-ip-ask][data-ip-month]", name="달 문의 창")
    tab.key("Escape")
    tab.click("[data-ip-ask][data-ip-month]", name="달 문의 창 다시")
    write(tab, "[data-ip-message]", "빠진 날이 있습니다")
    tab.click("[data-ip-send]", name="달 문의 보냄", ms=1500)
    tab.reload()


def phone_others(tab: Tab) -> None:
    """마감한 달과 이번 달을 본다. 계정이 안 붙은 직원에게는 안내 글만 보인다."""
    for month in ("2026-07", "2026-08", "2026-10", "2026-12"):
        tab.go(f"{MINE}?month={month}", f"{month} 처음")


def phone_shut(tab: Tab) -> None:
    """사무실이 기사님 폰 화면을 막는다."""
    tab.go(TAB)
    tab.click("[data-settlement-ip-settings-open]", name="설정")
    tab.click('[data-ip-phone-box] input[type=radio][value="hidden"]', name="보이지 않게 고름")
    tab.click("[data-ip-phone-box] [data-ip-save]", name="저장", ms=1800)


def phone_hidden(tab: Tab) -> None:
    """막힌 뒤 기사님 화면. 마감한 달과 마감 전 달이 모두 막힌다."""
    for month in ("2026-08", "2026-09", "2026-10"):
        tab.go(f"{MINE}?month={month}", f"{month} 처음")


RUNS = [
    *(Run("admin", "pc", scene) for scene in (office_look, office_workers, office_issues, office_advance, office_twice, office_fix, office_detail, office_settings)),
    Run("admin", "pc", close_stale), Run("admin", "pc", close_month), Run("accounting", "pc", close_accounting),
    Run("installer", "phone", phone_mine), Run("installer2", "phone", phone_others), Run("unlinked", "phone", phone_others),
    Run("admin", "pc", phone_shut), Run("installer", "phone", phone_hidden)]
