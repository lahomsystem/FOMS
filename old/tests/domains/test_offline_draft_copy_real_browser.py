"""마법사 초안의 기기 사본은 서버가 그 내용을 받았다고 답할 때만 지워지는지 진짜 크롬으로 본다."""

from __future__ import annotations

import json
import time

import pytest

from tests.domains._offline_save_site import (  # noqa: F401 - 고정값(fixture)은 이름으로 쓰인다
    DRAFT_API,
    ORDER_API,
    RECORDS,
    again,
    alerts_of,
    browser,
    ctx,
    kept_words,
    left,
    open_page,
    rec,
    site,
    status_of,
    toasts_of,
    type_words,
    vanish,
)

CONFLICT_WORD = "저장하지 못한 내용이 1건 있습니다. 적던 주문을 확인해 주세요."


def _leave_offline_copy(ctx, site, words: str = "하나 둘") -> None:
    """서버에는 "하나", 기기에는 words 가 남은 채 마법사가 닫힌 모습을 만든다."""
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    ctx.set_offline(True)
    type_words(page, words)
    assert kept_words(page) == [words]
    vanish(page)
    ctx.set_offline(False)
    site.seen.clear()


def _next_screen(ctx, site):
    """마법사가 아닌 화면을 열고, 큐가 남은 것을 다 살필 때까지 기다린다."""
    said: list[str] = []
    page = open_page(ctx, site, said=said)
    again(page, ctx)
    return page, said


@pytest.mark.parametrize("trouble", ["logged_out", "html"])
def test_words_survive_when_the_server_refuses_for_now(ctx, site, trouble) -> None:
    """로그인이 풀렸거나 서버가 다시 켜지는 동안(502) 적고 닫아도, 다음에 들어오면 저장된다."""
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    setattr(site, trouble, True)
    type_words(page, "하나 둘")
    assert status_of(page) == "저장 안 됨"
    assert page.evaluate("document.getElementById('foms-wizard-autosave').classList.contains('is-warning')")
    page.goto(site.url + "/page")
    assert kept_words(page) == ["하나 둘"]
    page.close()
    setattr(site, trouble, False)
    page, said = _next_screen(ctx, site)
    assert site.notes() == "하나 둘"
    assert (kept_words(page), said) == ([], [])


def test_lost_answer_then_closed_is_not_a_conflict(ctx, site) -> None:
    """서버는 저장했는데 답만 못 받고, 더 적은 뒤 닫았다."""
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    site.lose = True
    type_words(page, "하나 둘")
    site.lose = False
    ctx.set_offline(True)
    type_words(page, "하나 둘 셋")
    assert kept_words(page) == ["하나 둘 셋"]
    vanish(page)
    ctx.set_offline(False)
    page, said = _next_screen(ctx, site)
    assert site.notes() == "하나 둘 셋"
    assert (kept_words(page), said) == ([], [])


def test_lost_answer_while_open_never_asks(ctx, site) -> None:
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    site.lose = True
    type_words(page, "하나 둘")
    site.lose = False
    assert kept_words(page) == ["하나 둘"]
    type_words(page, "하나 둘 셋")
    page.wait_for_timeout(300)
    assert site.notes() == "하나 둘 셋"
    assert page.evaluate("window.conflicts") == 0
    assert kept_words(page) == []


@pytest.mark.parametrize("trouble", ["503", "slow"])
def test_reopened_wizard_offers_the_copy_it_could_not_send(ctx, site, trouble) -> None:
    """다시 열 때 서버가 못 받거나 4초 넘게 답이 없으면, 서버의 옛 글 대신 기기 사본을 보여 준다."""
    _leave_offline_copy(ctx, site)
    if trouble == "503":
        site.answers[DRAFT_API] = 503
    else:
        site.slow = 6
    page = open_page(ctx, site, "/wizard?ask")
    assert page.evaluate("[offered.kept, offered.payload.data.notes]") == [True, "하나 둘"]
    assert kept_words(page) == ["하나 둘"]
    site.answers.clear()
    site.slow = 0
    page.evaluate("client.applyRemote(offered)")
    type_words(page, "하나 둘 넷")
    page.wait_for_timeout(500)
    assert page.evaluate("window.conflicts") == 0
    assert site.notes() == "하나 둘 넷"
    assert kept_words(page) == []


def test_closing_while_waiting_for_an_answer_keeps_the_words(ctx, site) -> None:
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    site.answers[DRAFT_API] = 503  # 붙잡혀 있던 요청이 끝내 저장되지 않은 것과 같다
    page.evaluate("() => { window.fetch = () => new Promise(() => {}); }")
    type_words(page, "하나 둘")
    page.close()
    site.answers.clear()
    page, said = _next_screen(ctx, site)
    assert site.notes() == "하나 둘"
    assert (kept_words(page), said) == ([], [])


def _late_first_save(ctx, site) -> None:
    """첫 저장의 답을 못 받아 표식이 없는 사본이 남고, 그사이 다른 기기가 같은 초안을 고쳤다."""
    page = open_page(ctx, site, "/wizard")
    site.lose = True
    type_words(page, "옛 글")
    site.lose = False
    vanish(page)
    site.written_elsewhere("다른 기기의 새 글")


def test_late_first_save_does_not_cover_newer_words(ctx, site) -> None:
    _late_first_save(ctx, site)
    page, said = _next_screen(ctx, site)
    assert site.notes() == "다른 기기의 새 글"
    assert said == [CONFLICT_WORD]
    assert kept_words(page) == ["옛 글"]
    site.seen.clear()
    again(page, ctx)
    assert (site.seen, len(said)) == ([], 1)  # 다시 보내지도, 또 알리지도 않는다


@pytest.mark.parametrize("told_before", [True, False])
@pytest.mark.parametrize("choice", ["theirs", "mine", "later"])
def test_conflicting_copy_is_chosen_when_opened(ctx, site, told_before, choice) -> None:
    _late_first_save(ctx, site)
    if told_before:
        _next_screen(ctx, site)[0].close()
    page = open_page(ctx, site, "/wizard")
    assert page.input_value("#f") == "옛 글"
    assert page.evaluate("[conflicts, theirs.payload.data.notes]") == [1, "다른 기기의 새 글"]
    assert kept_words(page) == ["옛 글"]
    if choice == "theirs":
        page.evaluate("client.applyRemote(theirs)")
        expected = ("다른 기기의 새 글", [])
    elif choice == "mine":
        page.evaluate("client.updatedAt = theirs.updated_at; client.flush()")
        expected = ("옛 글", [])
    else:
        expected = ("다른 기기의 새 글", ["옛 글"])
    page.wait_for_timeout(500)
    again(page, ctx)
    assert (site.notes(), kept_words(page)) == expected
    assert page.evaluate("window.conflicts") == 1


def test_later_is_asked_once_until_new_words(ctx, site) -> None:
    """연 채로 부딪힌 뒤 "나중에"를 고르면, 새로 적을 때까지 다시 묻지 않고 사본도 남는다."""
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    site.written_elsewhere("다른 기기의 새 글")
    type_words(page, "하나 둘")
    assert page.evaluate("window.conflicts") == 1
    page.locator("#f").blur()
    again(page, ctx)
    assert page.evaluate("window.conflicts") == 1
    assert kept_words(page) == ["하나 둘"]
    type_words(page, "하나 둘 셋")
    assert page.evaluate("window.conflicts") == 2
    assert kept_words(page) == ["하나 둘 셋"]


def test_words_typed_before_opening_ends_are_saved_after(ctx, site) -> None:
    _leave_offline_copy(ctx, site)
    site.slow = 3
    page = ctx.new_page()
    page.goto(site.url + "/wizard?ask")
    page.fill("#f", "새로 적음")
    page.wait_for_timeout(1500)
    assert [s["body"]["payload"]["data"]["notes"] for s in site.seen] == ["하나 둘"]
    site.slow = 0
    page.wait_for_timeout(3500)
    assert site.notes() == "새로 적음"
    assert page.evaluate("window.conflicts") == 0
    assert kept_words(page) == []


def test_leaving_before_opening_ends_keeps_the_words(ctx, site) -> None:
    """지난번 사본을 살피는 동안 새로 적고 떠나면 둘 다 남고, 다음에 열 때 어느 쪽을 쓸지 묻는다."""
    _leave_offline_copy(ctx, site)
    site.slow = 3
    page = ctx.new_page()
    page.goto(site.url + "/wizard?ask")
    page.fill("#f", "새로 적음")
    site.page_slow = 0.2  # 진짜 인터넷만큼. 0초 만에 다음 화면이 오면 떠나는 화면이 기기에 다 적기 전에 닫힌다
    page.goto(site.url + "/page")
    assert kept_words(page) == ["하나 둘", "새로 적음"]
    page.close()
    site.slow = 0
    page = open_page(ctx, site, "/wizard?ask")
    assert page.evaluate("[window.conflicts, f.value, theirs.payload.data.notes]") == [1, "새로 적음", "하나 둘"]


def test_old_order_form_autosave_is_dropped_quietly(ctx, site) -> None:
    page = open_page(ctx, site)
    said = alerts_of(page)
    left(page, [{**rec("x", 1), "url": ORDER_API}])
    again(page, ctx)
    assert (left(page), said, site.seen, page.evaluate("toasts")) == ([], [], [], [])


def test_nothing_is_deleted_before_the_person_says_ok(ctx, site) -> None:
    page, other = open_page(ctx, site), open_page(ctx, site)
    waiting: list = []
    page.on("dialog", lambda dialog: waiting.append(dialog))
    body = json.dumps({"payload": {"data": {"customer_name": "시험손님가"}}})
    left(other, [rec("old", 25, subject="7", body=body)])
    page.evaluate("setTimeout(() => dispatchEvent(new Event('online')), 50)")
    other.wait_for_timeout(700)
    assert [d.message for d in waiting] == [
        "하루가 지난 내용 1건은 저장하지 않았습니다. 시험손님가 님 주문을 확인하고, 빠진 내용이 있으면 다시 적어 주세요."
    ]
    assert len(left(other)) == 1
    waiting[0].accept()
    other.wait_for_timeout(500)
    assert left(other) == []


def test_closing_the_wizard_says_nothing_on_the_next_screen(ctx, site) -> None:
    """멀쩡할 때: 세 번 적으면 세 번 가고, 닫은 뒤 늦은 저장은 많아야 한 번이며 알림은 없다."""
    page = open_page(ctx, site, "/wizard")
    said = alerts_of(page)
    for words in ("하나", "둘", "셋"):
        type_words(page, words)
    assert [s["body"]["payload"]["data"]["notes"] for s in site.seen] == ["하나", "둘", "셋"]
    page.fill("#f", "넷")
    page.goto(site.url + "/page")
    page.wait_for_timeout(2500)
    assert site.notes() == "넷"
    assert len([s for s in site.seen if s["late"]]) <= 1
    assert (toasts_of(page), said, kept_words(page)) == ("", [], [])


def test_words_the_server_already_has_are_not_announced(ctx, site) -> None:
    """저장은 됐는데 사본만 못 지우고 닫힌 경우: 다음 화면이 말없이 지운다."""
    _leave_offline_copy(ctx, site)
    site.drafts["k1"] = {"updated_at": "t9", "payload": {"schema_version": 1, "step": 1, "data": {"notes": "하나 둘"}}}
    page, said = _next_screen(ctx, site)
    assert len(site.seen) == 1
    assert (toasts_of(page), said, kept_words(page)) == ("", [], [])


def test_badge_counts_only_my_own(ctx, site) -> None:
    page = open_page(ctx, site)
    left(page, [rec("1", 1, subject="7"), rec("2", 1, subject="8"), rec("3", 1)])
    assert page.evaluate("fomsSyncPendingCount()") == 1


def test_forgetting_up_to_a_number_leaves_the_newer_copy(ctx, site) -> None:
    page = open_page(ctx, site)
    left(page, [rec("1", 1, subject="7", key="k"), rec("2", 1, subject="7", key="k")])
    first = left(page)[0]["id"]
    page.evaluate("(id) => fomsOfflineForget('k', id)", first)
    assert [r["url"] for r in left(page)] == ["/save/2"]


def test_registering_waits_until_the_copy_is_gone(ctx, site) -> None:
    page = open_page(ctx, site, "/wizard")
    site.answers[DRAFT_API] = 503
    type_words(page, "하나")
    assert kept_words(page) == ["하나"]
    assert page.evaluate(f"async () => {{ await client.submitOrder(); return ({RECORDS})(); }}") == []


def test_without_locks_nothing_false_is_said(ctx, site) -> None:
    ctx.add_init_script("Object.defineProperty(navigator, 'locks', {value: undefined})")
    wizard, other = open_page(ctx, site, "/wizard"), open_page(ctx, site)
    said = [alerts_of(wizard), alerts_of(other)]
    type_words(wizard, "하나")
    ctx.set_offline(True)
    type_words(wizard, "둘")
    ctx.set_offline(False)
    wizard.wait_for_timeout(1200)
    assert site.notes() == "둘"
    assert wizard.evaluate("window.conflicts") == 0
    assert said == [[], []]
    assert kept_words(wizard) == []


def test_old_sync_script_does_not_stop_the_wizard(ctx, site) -> None:
    """브라우저에 남은 옛 sync.js 와 새 파일이 섞여도 마법사는 그대로 저장한다."""
    ctx.route("**/sync.js", lambda r: r.fulfill(content_type="text/javascript", body=(
        "window.looked = true; window.fomsOfflineEnabled = () => true;"
        "window.fomsOfflineEnqueueRequest = () => Promise.resolve();")))
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(site.url + "/wizard")
    page.wait_for_function("window.loaded === true")
    type_words(page, "하나")
    assert (site.notes(), errors) == ("하나", [])
    assert page.evaluate("client.deleteDraft()") is True
    assert (site.drafts, errors) == ({}, [])


def test_opening_never_waits_forever(ctx, site) -> None:
    _leave_offline_copy(ctx, site)
    site.slow = 8
    began = time.monotonic()
    open_page(ctx, site, "/wizard?ask")
    assert time.monotonic() - began < 7
