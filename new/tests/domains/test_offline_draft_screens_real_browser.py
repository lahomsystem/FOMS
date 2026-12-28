"""기기에 남은 초안 사본을 실제 마법사 화면과 이어쓰기 목록이 바르게 다루는지 진짜 크롬으로 본다."""

from __future__ import annotations

import json
import re

import pytest

from tests.domains._offline_save_site import (  # noqa: F401 - 고정값(fixture)은 이름으로 쓰인다
    DRAFT_API,
    ROOT,
    alerts_of,
    browser,
    ctx,
    left,
    open_page,
    rec,
    site,
)

WIZARD_CSS = ROOT / "static/css/components/foms-wizard.css"
SHELL = (ROOT / "templates/orders/wizard/wizard_shell.html").read_text(encoding="utf-8")
DIALOGS = re.search(r'(<div class="foms-wizard__recover-toast".*?)\{% include', SHELL, re.S).group(1)
REAL_WIZARD = f"""
<style>#foms-wizard-recover, #foms-wizard-conflict {{ display: none }} .is-visible, .is-open {{ display: block !important }}</style>
<div id="foms-wizard-root" data-draft-key="k1" data-initial-step="1">
  <span id="foms-wizard-autosave"></span>
  <input id="wiz-customer-name" data-wizard-field="customer_name">
  <input id="wiz-address" data-wizard-field="address">
  <button id="foms-wizard-prev">이전</button><button id="foms-wizard-next">다음</button>
  {DIALOGS}
</div>
<script src="/draft.js"></script><script src="/draft-device.js"></script><script src="/wizard.js"></script>
"""
RESUME = """
<div id="foms-draft-resume"><button id="foms-draft-resume-bar"><span class="foms-draft-resume__count"></span></button>
<div id="foms-draft-resume-sheet"></div></div><script src="/draft_resume.js"></script>
"""


def _copy(name: str, **more: object) -> dict:
    body = {"draft_key": "k1", "step": 1, "payload": {"schema_version": 1, "step": 1, "data": {"customer_name": name}}}
    return rec("x", 1, url=DRAFT_API, subject="7", key="order-draft:k1", body=json.dumps(body), **more) | {
        "method": "PUT"}


def _open_real_wizard(ctx, site, copy: dict):
    site.pages["/real"] = REAL_WIZARD
    page = open_page(ctx, site)
    left(page, [copy])
    page.goto(site.url + "/real")
    return page


def test_recover_strip_says_unsaved_words_remain(ctx, site) -> None:
    site.answers[DRAFT_API] = 503
    page = _open_real_wizard(ctx, site, _copy("시험손님가"))
    page.wait_for_selector("#foms-wizard-recover.is-visible")
    assert "저장하지 못한 내용이 있습니다." in page.inner_text("#foms-wizard-recover")
    site.answers.clear()
    page.click("#foms-wizard-recover-btn")
    assert page.input_value("#wiz-customer-name") == "시험손님가"
    page.wait_for_timeout(1800)
    assert site.drafts["k1"]["payload"]["data"]["customer_name"] == "시험손님가"
    assert left(page) == []


def test_recover_button_keeps_its_word_on_one_line(ctx) -> None:
    """안내 글이 여러 줄로 넘어가도 [복구] 두 글자는 한 줄에 있다."""
    page = ctx.new_page()
    page.set_viewport_size({"width": 390, "height": 844})
    page.set_content(f"<style>{WIZARD_CSS.read_text('utf-8')}</style>{DIALOGS}")
    page.eval_on_selector("#foms-wizard-recover", """el => {
        el.classList.add("is-visible");
        el.querySelector("span").textContent = "저장하지 못한 내용이 있습니다. ".repeat(4);
    }""")
    lines = page.eval_on_selector("#foms-wizard-recover-btn", """el => {
        const range = document.createRange();
        range.selectNodeContents(el);
        return range.getClientRects().length;
    }""")
    assert lines == 1


@pytest.mark.parametrize("choice, on_server, copies", [
    ("remote", "시험손님나", 0), ("mine", "시험손님가", 0), ("dismiss", "시험손님나", 1)])
def test_conflict_window_decides_the_copy(ctx, site, choice, on_server, copies) -> None:
    site.drafts["k1"] = {"updated_at": "t9", "payload": {"data": {"customer_name": "시험손님나"}}}
    page = _open_real_wizard(ctx, site, _copy("시험손님가"))
    page.wait_for_selector("#foms-wizard-conflict.is-open")
    assert page.input_value("#wiz-customer-name") == "시험손님가"
    assert len(left(page)) == 1
    page.click(f"[data-conflict={choice}]")
    page.wait_for_timeout(1800)
    assert site.drafts["k1"]["payload"]["data"]["customer_name"] == on_server
    assert len(left(page)) == copies
    assert not page.is_visible("#foms-wizard-conflict")


@pytest.mark.parametrize("status, copies", [(200, 0), (503, 1)])
def test_deleting_from_the_list_drops_the_copy_only_when_deleted(ctx, site, status, copies) -> None:
    site.pages["/list"] = RESUME
    site.drafts["k1"] = {"updated_at": "t1", "payload": {"data": {}}}
    ctx.route("**/order-draft/list", lambda r: r.fulfill(json={
        "success": True, "data": {"drafts": [{"draft_key": "k1", "customer_name": "시험손님가", "step": 1}]}}))
    page = open_page(ctx, site, "/list")
    alerts_of(page)
    page.wait_for_selector(".foms-draft-resume__delete")
    left(page, [_copy("시험손님가", state="conflict", told=True)])
    site.answers[DRAFT_API] = status
    page.click(".foms-draft-resume__delete")
    page.wait_for_timeout(600)
    assert len(left(page)) == copies
