"""인터넷이 끊긴 동안 누른 저장이 다시 이어졌을 때 제대로 가는지 진짜 크롬으로 본다."""

from __future__ import annotations

import json

import pytest

from tests.domains._offline_save_site import (  # noqa: F401 - 고정값(fixture)은 이름으로 쓰인다
    DRAFT_API,
    OFFLINE_TEXT,
    ORDER_API,
    again,
    alerts_of,
    browser,
    ctx,
    kept_words,
    left,
    open_page,
    press,
    rec,
    site,
    toasts_of,
    type_words,
    vanish,
)


def test_saves_go_once_in_order_and_never_again(ctx, site) -> None:
    page = open_page(ctx, site)
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    ctx.set_offline(True)
    press(page, "1", "2", "3")
    assert len(left(page)) == 3
    ctx.set_offline(False)
    page.wait_for_timeout(700)
    assert site.paths() == ["/save/1", "/save/2", "/save/3"]
    assert {(s["csrf"], s["late"]) for s in site.seen} == {("TOK", "1")}
    assert left(page) == []
    assert "인터넷이 끊긴 동안 적은 내용 3건을 저장했습니다." in toasts_of(page)
    again(page, ctx)
    assert len(site.seen) == 3
    assert errors == []


def test_plain_and_wrapped_headers_are_both_kept_without_old_csrf(ctx, site) -> None:
    page = open_page(ctx, site)
    ctx.set_offline(True)
    page.evaluate("""async () => {
      const kinds = [new Headers({'X-A': '1', 'X-CSRF-Token': 'OLD'}), [['X-A', '1']], {'X-A': '1', 'x-csrf-token': 'OLD'}];
      for (const headers of kinds) {
        await fomsOfflineEnqueueRequest('/save/h', {method: 'POST', headers, body: '{}'});
      }
    }""")
    kept = left(page)
    assert [{k.lower(): v for k, v in r["headers"].items()} for r in kept] == [{"x-a": "1"}] * 3
    ctx.set_offline(False)
    page.wait_for_timeout(700)
    assert [s["csrf"] for s in site.seen] == ["TOK"] * 3


def test_old_unknown_and_other_peoples_saves_are_not_sent(ctx, site) -> None:
    page = open_page(ctx, site)
    said = alerts_of(page)
    named = {name: json.dumps({"payload": {"data": {"customer_name": name}}}) for name in ("시험손님가", "시험손님나")}
    left(page, [
        rec("mine-old", 25, subject="7", body=named["시험손님가"]), rec("mine", 1, subject="7"),
        rec("nobody", 1, body=named["시험손님나"]), rec("other", 1, subject="8", body=named["시험손님나"]),
        rec("other-old", 25, subject="8", body=named["시험손님나"]),
    ])
    again(page, ctx)
    assert site.paths() == ["/save/mine"]
    assert [r["url"] for r in left(page)] == ["/save/other"]
    assert said == [
        "하루가 지난 내용 1건은 저장하지 않았습니다. 시험손님가 님 주문을 확인하고, 빠진 내용이 있으면 다시 적어 주세요.\n"
        "예전에 저장하지 못한 내용 1건은 누가 적었는지 알 수 없어 저장하지 않았습니다."
    ]
    assert "인터넷이 끊긴 동안 적은 내용 1건을 저장했습니다." in toasts_of(page)


@pytest.mark.parametrize("status", [400, 404, 409, 410])
def test_refused_save_is_dropped_with_a_word(ctx, site, status) -> None:
    page = open_page(ctx, site)
    said = alerts_of(page)
    site.answers["/save/1"] = status
    left(page, [rec("1", 1, subject="7"), rec("2", 1, subject="7")])
    again(page, ctx)
    assert site.paths() == ["/save/1", "/save/2"]
    assert left(page) == []
    assert said == ["저장하지 못한 내용이 1건 있습니다. 적던 주문을 확인해 주세요."]


@pytest.mark.parametrize("status", [500, 503, 429, 408])
def test_server_trouble_keeps_saves_for_next_time(ctx, site, status) -> None:
    page = open_page(ctx, site)
    site.answers["/save/1"] = status
    left(page, [rec("1", 1, subject="7"), rec("2", 1, subject="7")])
    again(page, ctx)
    assert set(site.paths()) == {"/save/1"}
    assert len(left(page)) == 2
    assert "저장했습니다" not in toasts_of(page)
    site.answers.clear()
    site.seen.clear()
    again(page, ctx)
    assert site.paths() == ["/save/1", "/save/2"]
    assert left(page) == []


@pytest.mark.parametrize("method, how", [("POST", True), ("PUT", True), ("POST", "page")])
def test_logged_out_keeps_saves_and_stops(ctx, site, method, how) -> None:
    page = open_page(ctx, site)
    site.logged_out = how
    left(page, [rec("1", 1, subject="7", method=method), rec("2", 1, subject="7")])
    again(page, ctx)
    assert len(left(page)) == 2
    assert "저장했습니다" not in toasts_of(page)
    site.logged_out = False
    again(page, ctx)
    assert site.paths() == ["/save/1", "/save/2"]


def test_leftovers_go_when_the_screen_is_opened(ctx, site) -> None:
    page = open_page(ctx, site)
    left(page, [rec("1", 1, subject="7")])
    page.reload()
    page.wait_for_function("window.toasts.length > 0", timeout=8000)
    assert site.paths() == ["/save/1"]


def test_two_tabs_send_only_once(ctx, site) -> None:
    one, two = open_page(ctx, site), open_page(ctx, site)
    one.wait_for_timeout(500)
    ctx.set_offline(True)
    press(one, "1", "2", "3")
    ctx.set_offline(False)
    one.wait_for_timeout(900)
    two.wait_for_timeout(300)
    assert site.paths() == ["/save/1", "/save/2", "/save/3"]


def test_screens_that_did_not_ask_keep_todays_message(ctx, site) -> None:
    page = open_page(ctx, site)
    ctx.set_offline(True)
    for headers in ("{}", "new Headers({'Content-Type': 'application/json'})"):
        got = page.evaluate(
            f"() => fomsMutationFetch('/save/1', {{method: 'POST', headers: {headers}, body: '{{}}'}})")
        assert (got["ok"], got["kind"], got["message"]) == (False, "network", OFFLINE_TEXT)
    assert left(page) == []


def test_wizard_keeps_newest_draft_and_saves_it_itself(ctx, site) -> None:
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    assert site.notes() == "하나"
    ctx.set_offline(True)
    type_words(page, "둘")
    type_words(page, "셋")
    kept = left(page)
    assert [r.get("key") for r in kept] == ["order-draft:k1"]
    assert json.loads(kept[0]["body"])["payload"]["data"]["notes"] == "셋"
    assert "이 기기에 보관했습니다" in toasts_of(page)
    assert page.inner_text("#foms-wizard-autosave") == "기기에 보관됨"
    ctx.set_offline(False)
    page.wait_for_timeout(800)
    assert site.notes() == "셋"
    assert all(s["late"] is None for s in site.seen)
    assert left(page) == []
    type_words(page, "넷")
    assert site.notes() == "넷"
    assert page.evaluate("window.conflicts") == 0
    assert "저장했습니다" not in toasts_of(page)


def test_another_tab_leaves_an_open_wizards_draft_alone(ctx, site) -> None:
    """마법사 탭이 못 보내는 사이 다른 탭이 큐를 보내도 마법사의 초안은 건드리지 않는다."""
    wizard, other = open_page(ctx, site, "/wizard"), open_page(ctx, site)
    type_words(wizard, "하나")
    site.answers[DRAFT_API] = 503
    ctx.set_offline(True)
    type_words(wizard, "둘")
    ctx.set_offline(False)
    other.wait_for_timeout(800)
    assert [s["late"] for s in site.seen if s["late"]] == []
    site.answers.clear()
    again(wizard, ctx)
    assert site.notes() == "둘"
    assert wizard.evaluate("window.conflicts") == 0


@pytest.mark.parametrize("act", ["submitOrder", "deleteDraft"])
def test_finished_draft_is_not_sent_later(ctx, site, act) -> None:
    page = open_page(ctx, site, "/wizard")
    ctx.set_offline(True)
    type_words(page, "하나")
    assert len(left(page)) == 1
    # 다시 이어진 신호가 오기 전에 바로 누른 경우까지 보려고, 신호를 막아 둔다.
    page.evaluate("window.addEventListener('online', (e) => e.stopImmediatePropagation(), true)")
    site.answers[DRAFT_API] = 503
    ctx.set_offline(False)
    page.wait_for_timeout(500)
    site.answers.clear()
    site.seen.clear()
    page.evaluate(f"client.{act}()")
    page.wait_for_timeout(300)
    assert left(page) == []
    page.goto(site.url + "/page")
    page.wait_for_timeout(700)
    assert [s for s in site.seen if s["late"]] == []
    assert site.drafts == {}


def test_wizard_says_not_saved_when_logged_out(ctx, site) -> None:
    page = open_page(ctx, site, "/wizard")
    site.logged_out = True
    type_words(page, "하나")
    assert page.inner_text("#foms-wizard-autosave") == "저장 안 됨"
    assert "로그인이 풀려 이 기기에 보관했습니다. 다시 로그인하면 저장합니다." in toasts_of(page)
    assert kept_words(page) == ["하나"]


def test_reopened_wizard_sends_kept_draft_before_reading(ctx, site) -> None:
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    ctx.set_offline(True)
    type_words(page, "둘")
    vanish(page)
    site.seen.clear()
    ctx.set_offline(False)
    page = open_page(ctx, site, "/wizard")
    assert page.input_value("#f") == "둘"
    assert [s["late"] for s in site.seen] == ["1"]
    assert left(page) == []


def test_order_form_saves_its_latest_words_once_when_back_online(ctx, site) -> None:
    """PC 주문 입력은 기기에 따로 모으지 않고, 이어지면 지금 양식을 한 번 저장한다."""
    page = open_page(ctx, site, "/order")
    ctx.set_offline(True)
    for words in ("하나", "둘"):
        page.fill("#erp-notes", words)
        page.locator("#erp-notes").blur()
        page.wait_for_timeout(200)
    assert left(page) == []
    ctx.set_offline(False)
    page.wait_for_timeout(700)
    assert [(s["path"], s["body"]["notes"]) for s in site.seen] == [(ORDER_API, "둘")]
    again(page, ctx)
    assert len(site.seen) == 1


def test_coming_back_while_a_send_is_failing_tries_again(ctx, site) -> None:
    """보내던 것이 끊겨 실패하는 사이 다시 이어지면, 1분을 기다리지 않고 바로 다시 보낸다."""
    page = open_page(ctx, site)
    left(page, [rec("1", 1, subject="7")])
    page.evaluate("""() => {
      const real = window.fetch, back = () => window.dispatchEvent(new Event('online'));
      window.fetch = () => new Promise((_, no) => setTimeout(() => {
        window.fetch = real; no(new TypeError('cut'));
      }, 300));
      back();
      setTimeout(back, 150);
    }""")
    page.wait_for_timeout(1000)
    assert site.paths() == ["/save/1"]
