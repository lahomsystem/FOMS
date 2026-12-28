"""기기 저장소나 스크립트가 말을 듣지 않아도 저장이 멈추지 않고 적은 글이 남는지 진짜 크롬으로 본다."""

from __future__ import annotations

import json

import pytest

from tests.domains._offline_save_site import (  # noqa: F401 - 고정값(fixture)은 이름으로 쓰인다
    DRAFT_API,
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

UNKNOWN = "예전에 저장하지 못한 내용 {}건은 누가 적었는지 알 수 없어 저장하지 않았습니다."
OLD = "하루가 지난 내용 1건은 저장하지 않았습니다. 시험손님가 님 주문을 확인하고, 빠진 내용이 있으면 다시 적어 주세요."
KEPT = "서버에 저장하지 못해 이 기기에 보관했습니다. 잠시 뒤 다시 저장합니다."
NOT_KEPT = "저장되지 않았습니다. 잠시 뒤 다시 저장합니다."
# 진짜 화면의 차례. 배지를 맡은 foms-write.js 가 큐보다 먼저 돈다.
APP_ORDER = "".join(f"<script defer src='/{name}'></script>"
                    for name in ("foms-write.js", "sync.js", "offline-queue.js"))
WATCH_BADGE = """window.badges = [];
  setInterval(() => {
    const el = document.querySelector('[data-foms-sync-badge]'), text = el ? el.textContent : '';
    if (text !== (badges.at(-1) || '')) badges.push(text);
  }, 20)"""


def _draft(words: str, hours: float = 1, match: str | None = "t1", **more: object) -> dict:
    """새 코드로 바뀌기 전 화면이 넣은 꼴의 초안. 누가 적었는지와 이름표(key)가 없다."""
    body = {"draft_key": "k1", "step": 1,
            "payload": {"schema_version": 1, "step": 1, "data": {"notes": words, "customer_name": "시험손님가"}}}
    headers = {"Content-Type": "application/json", **({"X-If-Match": match} if match else {})}
    return rec("x", hours, url=DRAFT_API, body=json.dumps(body), headers=headers, **more) | {"method": "PUT"}


def _on_server(site, words: str) -> None:
    site.clock += 1
    site.drafts["k1"] = {"updated_at": f"t{site.clock}", "payload": json.loads(_draft(words)["body"])["payload"]}


def _look(ctx, site, records: list[dict]):
    """기기에 records 가 남은 채 다시 이어진 화면. 뜬 알림 글도 함께 준다."""
    page = open_page(ctx, site)
    said = alerts_of(page)
    left(page, records)
    again(page, ctx)
    return page, said


def _seconds(page, work: str) -> list:
    """work 의 결과와 걸린 초. 5초 안에 끝나지 않으면 결과가 None 이다."""
    return page.evaluate(f"""async () => {{
        const began = Date.now(), late = new Promise((done) => setTimeout(done, 5000, null));
        const got = await Promise.race([{work}, late]);
        return [got, (Date.now() - began) / 1000];
    }}""")


@pytest.mark.parametrize("since_opening", [True, False])
def test_saving_goes_on_when_the_device_store_never_answers(ctx, site, since_opening) -> None:
    site.stuck = since_opening
    page = open_page(ctx, site, "/wizard")
    page.evaluate("window.stuck = true")
    type_words(page, "하나")
    assert (site.notes(), status_of(page)) == ("하나", "✓ 자동저장됨")
    site.answers[DRAFT_API] = 503
    type_words(page, "하나 둘")
    page.wait_for_timeout(1000)
    assert (status_of(page), toasts_of(page)) == ("저장 안 됨", NOT_KEPT)
    site.answers.clear()
    type_words(page, "하나 둘 셋")
    assert (site.notes(), status_of(page)) == ("하나 둘 셋", "✓ 자동저장됨")


@pytest.mark.parametrize("work", ["client.submitOrder().then((r) => r.data.success)", "client.deleteDraft()"])
def test_registering_and_deleting_end_when_the_device_store_never_answers(ctx, site, work) -> None:
    site.stuck = True
    site.written_elsewhere("하나")
    page = open_page(ctx, site, "/wizard")
    assert page.input_value("#f") == "하나"
    done, seconds = _seconds(page, work)
    assert (done, site.drafts) == (True, {})
    assert seconds < 1.5


def test_queue_works_again_after_the_device_store_was_stuck(ctx, site) -> None:
    page = open_page(ctx, site)
    left(page, [rec("1", 1, subject="7")])
    page.evaluate("window.stuck = true")
    again(page, ctx)
    page.wait_for_timeout(1000)
    assert site.seen == []
    page.evaluate("window.stuck = false")
    again(page, ctx)
    assert site.paths() == ["/save/1"]
    assert left(page) == []


def test_words_kept_on_the_device_are_said_so(ctx, site) -> None:
    page = open_page(ctx, site, "/wizard")
    site.answers[DRAFT_API] = 503
    type_words(page, "하나")
    assert (status_of(page), toasts_of(page), kept_words(page)) == ("저장 안 됨", KEPT, ["하나"])


@pytest.mark.parametrize("hours, sent", [(25, []), (23, ["적어 둔 글"])])
def test_day_old_copy_is_offered_when_its_draft_is_opened(ctx, site, hours, sent) -> None:
    """하루가 지난 사본은 그 초안을 바로 열어도 저절로 가지 않고 [복구]할지 묻는다. 하루가 안 됐으면 저절로 간다."""
    _on_server(site, "서버에 있던 글")
    other = open_page(ctx, site)
    copy = _draft("적어 둔 글", hours, subject="7", key="order-draft:k1")
    left(other, [copy | {"headers": {"x-if-match": site.drafts["k1"]["updated_at"]}}])
    other.close()
    page = open_page(ctx, site, "/wizard?ask")
    said = alerts_of(page)
    page.wait_for_timeout(1500)
    assert [s["body"]["payload"]["data"]["notes"] for s in site.seen] == sent
    assert page.evaluate("offered.payload.data.notes") == "적어 둔 글"
    assert site.notes() == (sent[0] if sent else "서버에 있던 글")
    page.evaluate("client.applyRemote(offered)")
    type_words(page, "적어 둔 글에 더 적음")
    page.wait_for_timeout(500)
    assert (site.notes(), kept_words(page), said) == ("적어 둔 글에 더 적음", [], [])


@pytest.mark.parametrize("told", [True, False])
def test_conflicting_copy_is_let_go_after_a_day(ctx, site, told) -> None:
    """고르지 않은 충돌 사본도 하루가 지나면 한 번 알리고 지워, 배지가 영영 남지 않는다."""
    mine = {"subject": "7", "key": "order-draft:k1", "state": "conflict", "told": told}
    page, said = _look(ctx, site, [_draft("하나", 25, **mine)])
    assert (said, left(page), site.seen) == ([OLD], [], [])
    assert page.evaluate("fomsSyncPendingCount()") == 0
    again(page, ctx)
    assert said == [OLD]


def test_conflicting_copy_stays_quietly_within_a_day(ctx, site) -> None:
    mine = {"subject": "7", "key": "order-draft:k1", "state": "conflict", "told": True}
    page, said = _look(ctx, site, [_draft("하나", 23, **mine)])
    assert (said, len(left(page)), site.seen) == ([], 1, [])


@pytest.mark.parametrize("first_was_sent", [False, True])
def test_drafts_from_a_screen_opened_before_the_change_are_saved(ctx, site, first_was_sent) -> None:
    """옛 화면은 저장마다 하나씩 쌓았고, 옛 코드가 첫 것만 이미 보냈을 수도 있다."""
    _on_server(site, "하나")
    if first_was_sent:
        _on_server(site, "하나 둘")
    page, said = _look(ctx, site, [_draft("하나 둘"), _draft("하나 둘 셋")])
    assert (site.notes(), said, left(page)) == ("하나 둘 셋", [], [])
    assert "인터넷이 끊긴 동안 적은 내용 1건을 저장했습니다." in toasts_of(page)


@pytest.mark.parametrize("on_server", [None, "다른 글"])
def test_old_draft_the_server_does_not_take_is_told_without_a_name(ctx, site, on_server) -> None:
    """남의 초안이면 서버가 410 으로, 그사이 달라졌으면 409 로 답한다."""
    for words in ["하나", on_server] if on_server else []:
        _on_server(site, words)
    page, said = _look(ctx, site, [_draft("하나 둘"), _draft("하나 둘 셋")])
    assert (site.notes(), said, left(page)) == (on_server, [UNKNOWN.format(2)], [])


@pytest.mark.parametrize("copy", [_draft("하나 둘", 25), _draft("하나 둘", match=None)])
def test_old_draft_that_cannot_be_judged_is_not_sent(ctx, site, copy) -> None:
    _on_server(site, "하나")
    page, said = _look(ctx, site, [copy])
    assert (site.seen, said, left(page)) == ([], [UNKNOWN.format(1)], [])


def test_old_draft_waits_while_the_server_is_down(ctx, site) -> None:
    _on_server(site, "하나")
    site.answers[DRAFT_API] = 503
    page, said = _look(ctx, site, [_draft("하나 둘"), _draft("하나 둘 셋")])
    assert (said, len(left(page))) == ([], 2)
    site.answers.clear()
    again(page, ctx)
    assert (site.notes(), said, left(page)) == ("하나 둘 셋", [], [])


def test_copy_that_could_not_be_read_is_asked_next_time(ctx, site) -> None:
    """기기 사본을 못 읽어 서버 글로 [복구]하고 이어 적어도, 사본은 남아 다음에 열 때 묻는다."""
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    ctx.set_offline(True)
    type_words(page, "하나 둘")
    vanish(page)
    ctx.set_offline(False)
    site.stuck = True
    page = open_page(ctx, site, "/wizard")
    assert page.input_value("#f") == "하나"
    page.evaluate("window.stuck = false")
    page.evaluate("client.applyRemote(offered)")
    page.wait_for_timeout(300)
    assert kept_words(page) == ["하나 둘"]
    type_words(page, "하나 셋")
    assert (site.notes(), kept_words(page)) == ("하나 셋", ["하나 둘"])
    page.close()
    site.stuck = False
    page = open_page(ctx, site, "/wizard?ask")
    assert page.evaluate("[window.conflicts, f.value, theirs.payload.data.notes]") == [1, "하나 둘", "하나 셋"]


def test_second_tab_does_not_delete_the_first_tabs_copy(ctx, site) -> None:
    first = open_page(ctx, site, "/wizard")
    type_words(first, "하나")
    site.answers[DRAFT_API] = 503
    type_words(first, "하나 둘")
    site.answers.clear()
    second = open_page(ctx, site, "/wizard")
    assert second.input_value("#f") == "하나"
    second.wait_for_timeout(300)
    assert kept_words(second) == ["하나 둘"]


@pytest.mark.parametrize("missing", [
    ("draft-device.js",), ("offline-queue.js",), ("draft-device.js", "offline-queue.js")])
def test_wizard_works_without_the_device_scripts(ctx, site, missing) -> None:
    """기기 사본을 맡은 파일을 받지 못해도 불러오기 · 저장 · 버리기 · 등록은 그대로 된다."""
    site.missing = missing
    site.written_elsewhere("하나")
    page = ctx.new_page()
    page.goto(site.url + "/wizard")
    page.wait_for_function("window.loaded === true")
    assert page.input_value("#f") == "하나"
    type_words(page, "하나 둘")
    assert (site.notes(), status_of(page)) == ("하나 둘", "✓ 자동저장됨")
    assert page.evaluate("client.deleteDraft()") is True
    assert site.drafts == {}
    type_words(page, "하나 셋")
    assert site.notes() == "하나 셋"
    assert page.evaluate("client.submitOrder().then((r) => r.data.success)") is True
    assert site.drafts == {}
    page.close()
    assert site.drafts == {}


def _open_with_badge(ctx, site, page=None):
    """머리에 배지가 있는 화면을 진짜 차례대로 연다. 배지에 떴던 글은 window.badges 에 모인다."""
    site.scripts = APP_ORDER
    site.pages["/page"] = "<span data-foms-sync-badge hidden></span>"
    page = page or ctx.new_page()
    page.add_init_script(WATCH_BADGE)
    page.goto(site.url + "/page")
    return page


def _leave_while_saving(ctx, site):
    """적자마자 다른 화면으로 넘어간다. 떠나며 보낸 저장의 답은 3초 뒤에 온다."""
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    site.slow = 3
    page.fill("#f", "하나 둘")
    return _open_with_badge(ctx, site, page)


def test_badge_never_shows_when_the_save_sent_on_leaving_arrives(ctx, site) -> None:
    page = _leave_while_saving(ctx, site)
    page.wait_for_timeout(300)
    for target, event in [("window", "online"), ("document", "visibilitychange")]:
        page.evaluate(f"{target}.dispatchEvent(new Event('{event}'))")
    page.wait_for_function("window.looked === true")
    page.wait_for_timeout(500)
    assert (site.notes(), left(page), page.evaluate("badges")) == ("하나 둘", [], [])


def test_badge_shows_when_the_save_could_not_be_sent(ctx, site) -> None:
    site.answers["/save/1"] = 503
    page = _open_with_badge(ctx, site)
    page.wait_for_function("window.looked === true")
    left(page, [rec("1", 1, subject="7")])
    page.reload()
    page.wait_for_function("badges.length > 0")
    page.wait_for_timeout(500)
    assert page.evaluate("badges") == ["전송 실패"]


@pytest.mark.parametrize("reason", ["offline", "no queue"])
def test_badge_shows_at_once_when_nothing_can_be_sent(ctx, site, reason) -> None:
    page = _open_with_badge(ctx, site)
    page.wait_for_function("window.looked === true")
    left(page, [rec("1", 1, subject="7")])
    if reason == "offline":
        page.add_init_script("Object.defineProperty(navigator, 'onLine', { get: () => false })")
    else:
        site.missing = ("offline-queue.js",)
    page.reload()
    page.wait_for_timeout(700)
    assert (page.evaluate("badges"), site.seen) == (["대기 1건"], [])


def test_badge_shows_when_the_connection_drops(ctx, site) -> None:
    page = _open_with_badge(ctx, site)
    page.wait_for_function("window.looked === true")
    left(page, [rec("1", 1, subject="7")])
    ctx.set_offline(True)
    page.wait_for_timeout(300)
    assert page.evaluate("badges") == ["대기 1건"]


@pytest.mark.parametrize("missing, told", [((), "기기에 보관됨"), (("draft-device.js",), "저장 안 됨")])
def test_words_typed_while_offline_are_sent_once_when_connected(ctx, site, missing, told) -> None:
    """기기 사본을 맡은 파일이 없어도 저장 안 된 것을 알리고, 다시 이어지면 한 번만 보낸다."""
    site.missing = missing
    page = open_page(ctx, site, "/wizard")
    type_words(page, "하나")
    ctx.set_offline(True)
    type_words(page, "하나 둘")
    assert status_of(page) == told
    ctx.set_offline(False)
    page.wait_for_timeout(700)
    assert (site.notes(), status_of(page), len(site.seen)) == ("하나 둘", "✓ 자동저장됨", 2)


@pytest.mark.parametrize("missing", [(), ("draft-device.js",)])
def test_words_the_server_could_not_take_are_sent_when_looked_at_again(ctx, site, missing) -> None:
    site.missing = missing
    page = open_page(ctx, site, "/wizard")
    site.answers[DRAFT_API] = 503
    type_words(page, "하나")
    assert status_of(page) == "저장 안 됨"
    site.answers.clear()
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(500)
    assert (site.notes(), len(site.seen)) == ("하나", 2)
