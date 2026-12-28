"""도면팀 펜 최종 저장(설계서 2026-12-19 태블릿 펜 §5 · §9 5단계, 시안 ① · ②).

A. API — 스위치 꺼짐 404 · 담당 아님 403 · 단계 아님 409 · PDF 장 400 · 저장하면 그 장이 최종 도면(올린 장 +1, 이력에 원본).
B. 전달 취소로 원본이 돌아온다.
C. 화면 — 스위치 꺼짐이면 펜 마크업 0, 켜짐이면 시안 ① 단추 순서 [펜으로 확인하고 저장] → [최종 도면 올리기] → [생산으로 넘기기].
"""
from __future__ import annotations

import copy
import io
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.final_drawing_gate import final_drawing_progress, final_upload_keys
from models import Order
from tests.support import drawing_pen_paths
from tests.support.drawing_detail_paths import pen_loads, piece_text
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401 — quiet · team 은 픽스처
    CapturingStorage,
    key,
    last_transfer,
    login,
    make_order,
    manual_key,
    quiet,
    sd_of,
    team,
)
from tests.support.drawing_tab_send_pc_helpers import _bar, _inject, _order, _page, make_people
from tests.support.policy_fixtures import policy_on  # noqa: F401 — fixture
from tests.support import drawing_detail_paths

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static" / drawing_pen_paths.PEN_SCRIPT
ZOOM_JS = ROOT / "static" / drawing_pen_paths.ZOOM_SCRIPT
NOTE_JS = ROOT / "static" / drawing_pen_paths.NOTE_SCRIPT


def _png(size=(200, 140), *, fill=(30, 60, 200, 255), top_only: bool = False) -> bytes:
    image = Image.new("RGBA", size, (0, 0, 0, 0) if top_only else (255, 255, 255, 255))
    box = [0, 0, size[0], max(1, size[1] // 20)] if top_only else [size[0] // 2, 0, size[0], size[1]]
    ImageDraw.Draw(image).rectangle(box, fill=fill)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def switch_on(monkeypatch):
    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "1")


@pytest.fixture
def storage(monkeypatch):
    """원본 그림을 가진 가짜 저장소 — 합친 그림도 여기에 올라간다."""
    fake = CapturingStorage()
    monkeypatch.setattr(drawing_pen_paths.final_pen_save, "get_storage", lambda: fake)
    return fake


def _seed_originals(fake: CapturingStorage, oid: int) -> None:
    for f in sd_of(oid)["drawing_current_files"]:
        fake.store[f["key"]] = _png()


def _put(client, oid: int, sheet_key: str, *, seen: str | None = None):
    payload = json.dumps({"key": sheet_key, "seen_key": sheet_key if seen is None else seen})
    data = {"payload": (io.BytesIO(payload.encode("utf-8")), "payload.json"),
            "ink": (io.BytesIO(_png(top_only=True, fill=(225, 29, 29, 255))), "ink.png")}
    return client.put(f"/api/orders/{oid}/final-pen", data=data, content_type="multipart/form-data")


# --------------------------------------------------------------------------- A. API


def test_switch_off_is_404_for_get_and_put(client, quiet, team, storage, monkeypatch):
    monkeypatch.delenv("FOMS_DRAWING_FINAL_PEN", raising=False)
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    login(client, team.drawer)
    assert client.get(f"/api/orders/{oid}/final-pen").status_code == 404
    assert _put(client, oid, key(oid, "s0")).status_code == 404


def test_sales_is_403(client, quiet, team, storage, switch_on):
    """도면팀이 아닌 사람(영업)은 최종 도면 단계여도 막힌다(음성 대조군)."""
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    login(client, team.sales)
    resp = _put(client, oid, key(oid, "s0"))
    body = resp.get_json()
    assert resp.status_code == 403, body
    assert body["success"] is False and body["data"]["code"] == "PEN_FORBIDDEN"
    assert client.get(f"/api/orders/{oid}/final-pen").status_code == 403


@pytest.mark.parametrize("assignees", ["drawer", "none"])
def test_any_drawing_team_saves_final_even_if_not_assignee(client, quiet, team, storage, switch_on, assignees):
    """최종 도면 단계는 도면팀 누구나 — 담당이 다른 사람이어도 · 없어도 저장된다(사장님 12-20)."""
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,) if assignees == "drawer" else ())
    _seed_originals(storage, oid)
    login(client, team.other)
    resp = _put(client, oid, key(oid, "s0"))
    assert resp.status_code == 200, resp.get_json()
    assert len(final_upload_keys(sd_of(oid))) == 1


def test_not_assigned_drawer_outside_final_step_is_403(client, quiet, team, storage, switch_on):
    """도면 단계는 지금처럼 담당 몫 — 담당 아닌 도면팀은 403(음성 대조군)."""
    oid = make_order(2, stage="DRAWING", assignees=(team.drawer.id,))
    login(client, team.other)
    resp = _put(client, oid, key(oid, "s0"))
    assert resp.status_code == 403 and resp.get_json()["data"]["code"] == "PEN_FORBIDDEN"


def test_not_final_step_is_409(client, quiet, team, storage, switch_on):
    oid = make_order(2, stage="DRAWING", assignees=(team.drawer.id,))
    login(client, team.drawer)
    resp = _put(client, oid, key(oid, "s0"))
    assert resp.status_code == 409, resp.get_json()
    assert resp.get_json()["data"]["code"] == "NOT_FINAL_STEP"
    assert client.get(f"/api/orders/{oid}/final-pen").status_code == 409


def test_pdf_sheet_is_400_and_listed_as_not_image(client, quiet, team, storage, switch_on):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,), manual=(1,))
    login(client, team.drawer)
    sheets = client.get(f"/api/orders/{oid}/final-pen").get_json()["data"]["sheets"]
    assert [(s["n"], s["is_image"], s["saved"]) for s in sheets] == [(1, True, False), (2, False, False)]
    resp = _put(client, oid, manual_key(oid, "up1"))
    assert resp.status_code == 400, resp.get_json()
    assert resp.get_json()["data"]["code"] == "NOT_AN_IMAGE"
    assert final_upload_keys(sd_of(oid)) == set()


def test_seen_key_changed_is_409(client, quiet, team, storage, switch_on):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    _seed_originals(storage, oid)
    login(client, team.drawer)
    resp = _put(client, oid, key(oid, "s0"), seen=key(oid, "old"))
    assert resp.status_code == 409 and resp.get_json()["data"]["code"] == "NOTE_CHANGED"


def test_save_makes_that_sheet_final_and_keeps_original_in_history(client, quiet, team, storage, switch_on):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    _seed_originals(storage, oid)
    original = key(oid, "s0")
    login(client, team.drawer)
    before = final_drawing_progress(sd_of(oid))

    resp = _put(client, oid, original)

    body = resp.get_json()
    assert resp.status_code == 200, body
    assert body["success"] is True and body["error"] is None
    new_key = body["data"]["current_key"]
    assert new_key.startswith(f"orders/{oid}/drawing/") and new_key in storage.store
    sd = sd_of(oid)
    progress = final_drawing_progress(sd)
    assert progress["uploaded"] == before["uploaded"] + 1 and progress["ready"] is False
    assert body["data"]["handover"] == progress
    assert sd["drawing_status"] == "CONFIRMED"
    keys = [f["key"] for f in sd["drawing_current_files"]]
    assert keys[0] == new_key and original not in keys and len(keys) == 2
    row = last_transfer(sd)
    assert row.get("final_upload") is True
    assert original in [f.get("key") for f in row.get("previous_current_files") or []]
    sheets = client.get(f"/api/orders/{oid}/final-pen").get_json()["data"]["sheets"]
    assert [s["saved"] for s in sheets] == [True, False]

    second = _put(client, oid, key(oid, "s1"))
    assert second.status_code == 200, second.get_json()
    assert second.get_json()["data"]["handover"]["ready"] is True


def test_admin_can_save(client, quiet, team, storage, switch_on):
    oid = make_order(1, stage="CONFIRM", assignees=(team.drawer.id,))
    _seed_originals(storage, oid)
    login(client, team.admin)
    assert _put(client, oid, key(oid, "s0")).status_code == 200


def test_policy_guard_lets_assigned_drawer_through(client, quiet, team, storage, switch_on, policy_on):
    oid = make_order(1, stage="CONFIRM", assignees=(team.drawer.id,))
    _seed_originals(storage, oid)
    login(client, team.sales)
    assert _put(client, oid, key(oid, "s0")).status_code == 403
    login(client, team.drawer)
    assert _put(client, oid, key(oid, "s0")).status_code == 200


@pytest.mark.parametrize("by", ["sheet", "file"])
def test_second_factory_sheet_stays_second_factory_after_pen_save(client, quiet, team, storage, switch_on, by):
    """2공장 장을 펜으로 저장해도 2공장 그대로 — 시트 신원 칸(sheet_id · sig · item_uids)도 새 줄로 이어진다.

    ``by`` = 그 장의 2공장이 시트 줄로 정해졌는지 · 파일 key 줄로 정해졌는지(둘 다 새 줄이 2공장이어야 한다).
    """
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_current_files"][1].update({"sig": "sig-s1", "item_uids": ["u-7"]})
    sd["drawing_factory"] = {"sheets": {"s1": 2} if by == "sheet" else {},
                             "files": {key(oid, "s1"): 2} if by == "file" else {}, "at": "2026-12-01T00:00:00+00:00"}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _seed_originals(storage, oid)
    login(client, team.drawer)

    resp = _put(client, oid, key(oid, "s1"))

    assert resp.status_code == 200, resp.get_json()
    new_key = resp.get_json()["data"]["current_key"]
    after = sd_of(oid)
    first, second = after["drawing_current_files"]
    assert second["key"] == new_key and (second["sheet_id"], second["sig"], second["item_uids"]) == ("s1", "sig-s1", ["u-7"])
    assert sheet_factory(after, second) == 2 and sheet_factory(after, first) == 1
    assert "sheet_id" not in last_transfer(after)["files"][0]    # 이력의 보낸 파일 줄은 그대로(취소하면 옛 줄이 돌아온다)


# --------------------------------------------------------------------------- B. 전달 취소


def test_cancel_transfer_brings_original_back(client, quiet, team, storage, switch_on):
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    _seed_originals(storage, oid)
    original = key(oid, "s0")
    login(client, team.drawer)
    assert _put(client, oid, original).status_code == 200

    resp = client.post(f"/api/orders/{oid}/cancel-transfer", json={})

    assert resp.status_code == 200, resp.get_json()
    sd = sd_of(oid)
    assert [f["key"] for f in sd["drawing_current_files"]] == [original, key(oid, "s1")]
    assert final_upload_keys(sd) == set()
    assert sd["drawing_status"] == "CONFIRMED"


# --------------------------------------------------------------------------- C. 화면


@pytest.fixture
def people():
    return make_people()


def _wait_page(client, monkeypatch, people):
    from foms.services.orders.drawing_handover_view import empty_handover_view

    oid = _order(people["drafter"]["id"], status="CONFIRMED", stage="CONFIRM", files=3)
    hv = empty_handover_view()
    hv.update(show=True, state="wait", total=3, uploaded=0, missing=3, message="최종 도면을 아직 다 올리지 않았어요.")
    _inject(monkeypatch, {"bar": _bar("approve_confirm", tone={"approve_confirm": "disabled"}),
                          "can_approve_after_confirm": True, "handover": hv})
    return oid, _page(client, people["drafter"], oid)


def test_switch_off_screen_has_no_pen_markup(client, monkeypatch, people):
    monkeypatch.delenv("FOMS_DRAWING_FINAL_PEN", raising=False)
    _oid, soup = _wait_page(client, monkeypatch, people)
    assert soup.select("[data-handover-pen]") == [] and soup.select("[data-dw-final-pen]") == []
    assert drawing_detail_paths.FINAL_PEN_SCRIPT not in str(soup)
    card = soup.select_one('[data-handover-card][data-handover-state="wait"]')
    assert "다 올리면 [생산으로 넘기기]가 켜져요" in card.get_text(" ", strip=True)


def test_p1_mockup_wait_card_pen_button_first(client, monkeypatch, people):
    """시안 ① 50-52줄 — 기다림 칸 단추 순서 · 안내 글(아직 한 장도 저장 안 함)."""
    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "1")
    oid, soup = _wait_page(client, monkeypatch, people)
    card = soup.select_one('[data-handover-card][data-handover-state="wait"]')
    buttons = card.select(".dw-fh-actions > button")
    assert [b.get_text(strip=True) for b in buttons] == ["펜으로 확인하고 저장", "최종 도면 올리기", "생산으로 넘기기"]
    pen = buttons[0]
    assert pen.has_attr("data-handover-pen") and pen["data-order-id"] == str(oid) and "dw-fh-btn--pen" in pen["class"]
    assert buttons[2].has_attr("disabled")
    assert "다 저장하면 [생산으로 넘기기]가 켜져요" in card.get_text(" ", strip=True)
    host = soup.select_one(f'[data-dw-final-pen][data-order-id="{oid}"]')
    assert host is not None and host.has_attr("hidden")


def test_ready_card_keeps_pen_button_and_host(client, monkeypatch, people):
    """12-21 핫픽스 — 다 저장한 뒤에도 [펜으로 확인하고 저장]으로 다시 열어 고친다(펜 화면 틀도 함께 그린다)."""
    from foms.services.orders.drawing_handover_view import empty_handover_view

    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "1")
    oid = _order(people["drafter"]["id"], status="CONFIRMED", stage="CONFIRM", files=3)
    hv = empty_handover_view()
    hv.update(show=True, state="ready", ready=True, total=3, uploaded=3, missing=0)
    _inject(monkeypatch, {"bar": _bar("approve_confirm"), "can_approve_after_confirm": True, "handover": hv})
    soup = _page(client, people["drafter"], oid)
    card = soup.select_one('[data-handover-card][data-handover-state="ready"]')
    labels = [b.get_text(strip=True) for b in card.select(".dw-fh-actions > *")]
    assert labels == ["최종 도면 다시 보기", "펜으로 확인하고 저장", "최종 도면 올리기", "생산으로 넘기기"]
    assert not card.select_one("[data-handover-pen]").has_attr("disabled")
    assert not card.select_one("[data-customer-approve]").has_attr("disabled")
    assert soup.select_one(f'[data-dw-final-pen][data-order-id="{oid}"]') is not None


def test_p2_mockup_pen_bar_order_and_no_inline_style():
    """시안 ② 22-41줄 — 머리 줄: 취소 · 최종 확인 · 도면 단추 · 도구 · 돋보기 · 되돌리기 · 다시 하기 · 색 · 굵기 · 배율 · [최종 도면으로 저장]."""
    text = piece_text("workbench_final_pen")
    order = ['data-pp-pen="cancel"', ">{{ '도면 수정' if pen_fix_on else '최종 확인' }}<", "data-dw-fp-sheets", "data-pp-tools", "data-pp-mag-toggle",
             'data-pp-pen="undo"', 'data-pp-pen="redo"', "data-pp-colors", "data-pp-widths", 'data-pp-pen="fit"',
             ">{{ '저장하고 공장에 보내기' if pen_fix_on else '최종 도면으로 저장' }}<"]
    spots = [text.index(s) for s in order]
    assert spots == sorted(spots)
    assert "style=" not in text and "<script>" not in text


def test_final_pen_js_size_and_safe_fetch():
    js = JS.read_text(encoding="utf-8")
    assert len(js.splitlines()) <= 300
    assert ".innerHTML" not in js and ".style." not in js and "jQuery" not in js and "$(" not in js
    assert "body.success === true" in js and "catch" in js
    assert "그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요." in js


# ── 확대 · 장 바꾸기(총괄 지시 12-19: 시안 ② [100%] = 지금 배율, 장 바꿀 때 묻지 않고 기록을 들고 있는다) ──
# 가짜 DOM 위에서 진짜 JS 두 파일을 돌린다(엔진 foms-production-pen-ink.js 는 가짜 — 이 시험은 도면 화면 쪽 길만 본다).
_FAKE_DOM = r"""
const fs = require('fs'), vm = require('vm');
const PART = /\[([\w-]+)(?:="([^"]*)")?\]/g;
function matches(el, sel) {
  return sel.split(',').some(function (one) {
    const m = one.trim().match(/^([a-z]*)((?:\[[^\]]+\])*)$/);
    if (!m || (m[1] && m[1] !== el.tag)) { return false; }
    let ok = true, g; PART.lastIndex = 0;
    while ((g = PART.exec(m[2]))) { const v = el.getAttribute(g[1]); if (v === null || (g[2] !== undefined && v !== g[2])) { ok = false; } }
    return ok;
  });
}
class El {
  constructor(tag, attrs) {
    this.tag = tag || 'div'; this.attrs = Object.assign({}, attrs || {}); this.children = []; this.parent = null;
    this.hidden = 'hidden' in this.attrs; this.disabled = false; this.textContent = ''; this.style = {}; this.on = {}; this.value = '1';
    const set = new Set(); this.classList = { add: c => set.add(c), remove: c => set.delete(c), contains: c => set.has(c),
      toggle: (c, on) => { if (on === undefined ? !set.has(c) : on) { set.add(c); } else { set.delete(c); } } };
  }
  getAttribute(k) { return k in this.attrs ? String(this.attrs[k]) : null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  hasAttribute(k) { return k in this.attrs; }
  addEventListener(t, f) { (this.on[t] = this.on[t] || []).push(f); }
  appendChild(c) { this.children.push(c); c.parent = this; return c; }
  focus() {}
  all(sel, out) { this.children.forEach(c => { if (matches(c, sel)) { out.push(c); } c.all(sel, out); }); return out; }
  querySelector(sel) { return this.all(sel, [])[0] || null; }
  querySelectorAll(sel) { return this.all(sel, []); }
  closest(sel) { let e = this; while (e) { if (matches(e, sel)) { return e; } e = e.parent; } return null; }
  getBoundingClientRect() { return this.rect || { left: 0, top: 0, width: 800, height: 560 }; }
  fire(t, e) { (this.on[t] || []).forEach(f => f(Object.assign({ target: this, preventDefault() {}, cancelable: true }, e || {}))); }
}
function tree() {
  const doc = new El('#document'); doc.head = new El('head'); doc.documentElement = new El('html');
  doc.createElement = t => new El(t);
  const body = doc.appendChild(new El('body'));
  const btn = body.appendChild(new El('button', { 'data-handover-pen': '', 'data-order-id': '7' }));
  const host = body.appendChild(new El('div', { 'data-dw-final-pen': '', 'data-order-id': '7', hidden: '' }));
  const v = host.appendChild(new El('div', { 'data-pp-viewer': '' }));
  ['data-pp-pedit', 'data-pp-pask', 'data-dw-fp-sheets', 'data-pp-colors', 'data-pp-width-range', 'data-pp-ptext', 'data-pp-ptoast']
    .forEach(k => v.appendChild(new El('div', { [k]: '' })));
  ['cancel', 'keep', 'drop', 'save', 'undo', 'redo', 'fit'].forEach(k => v.appendChild(new El('button', { 'data-pp-pen': k })));
  const stage = v.appendChild(new El('button', { 'data-pp-v-zoom': '' }));
  stage.rect = { left: 0, top: 0, width: 1000, height: 700 };
  stage.appendChild(new El('img', { 'data-pp-v-img': '', src: 'x.png' }));
  v.querySelector('[data-pp-pask]').hidden = true;
  return { doc, btn, host, v, stage };
}
function sandbox(doc) {
  const box = { console, Promise, Object, JSON, Math, Number, String, Array, Date, setTimeout, clearTimeout, document: doc };
  box.window = box; box.alert = () => {}; box.location = { reload() { box.reloaded = true; } };
  box.addEventListener = () => {}; vm.createContext(box); return box;
}
const tick = () => new Promise(r => setImmediate(r));
"""

_NODE_ZOOM = _FAKE_DOM + r"""
(async () => {
  const t = tree(), box = sandbox(t.doc), out = {};
  vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), box);
  const z = box.FomsPartsZoom, fit = t.v.querySelector('[data-pp-pen="fit"]'), img = t.stage.querySelector('[data-pp-v-img]');
  t.host.hidden = false;
  z.attach(t.v);
  out.start = fit.textContent;
  for (let i = 0; i < 6; i += 1) { t.stage.fire('wheel', { deltaY: -1, clientX: 500, clientY: 350 }); }
  out.wheel = fit.textContent; out.transform = img.style.transform;
  z.reset(); out.reset = fit.textContent; out.resetTransform = img.style.transform;
  const tap = { touches: [{ clientX: 300, clientY: 200 }] }, up = { touches: [], changedTouches: [{ clientX: 300, clientY: 200 }] };
  t.stage.fire('touchstart', tap); t.stage.fire('touchend', up); t.stage.fire('touchstart', tap); t.stage.fire('touchend', up);
  out.doubleTap = fit.textContent;
  z.reset();
  box.FomsPen = { inking: () => true }; // 펜이 닿아 있는 동안은 손짓 무시
  t.stage.fire('wheel', { deltaY: -1, clientX: 500, clientY: 350 });
  out.whileInking = fit.textContent;
  process.stdout.write(JSON.stringify(out));
})();
"""

_NODE_SHEETS = _FAKE_DOM + r"""
(async () => {
  const t = tree(), box = sandbox(t.doc), out = { mounts: [] };
  box.fetch = () => Promise.resolve({ json: () => Promise.resolve({ success: true, data: { sheets: [
    { n: 1, key: 'k1', url: 'a.png', is_image: true, saved: false }, { n: 2, key: 'k2', url: 'b.png', is_image: true, saved: false }] } }) });
  box.FomsPenErase = { sync() {}, width() {} };
  box.FomsPenInk = { create() {
    const ink = { objs: [], get: k => (k === 'tool' ? 'pen' : 1), set() {}, canUndo: () => false, canRedo: () => false, enable() {}, fit() {},
      commitText() {}, destroy() {}, inking: () => false, dirty: () => false, objects: () => JSON.parse(JSON.stringify(ink.objs)),
      mount(list) { ink.objs = list.slice(); out.mounts.push(list.length); return Promise.resolve(true); } };
    box.lastInk = ink; return ink; } };
  vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), box); // 확대 · 기록 먼저(엔진과 같이 받은 꼴)
  vm.runInContext(fs.readFileSync(process.argv[3], 'utf8'), box);
  vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), box);
  const sheet = i => t.v.querySelector('[data-dw-fp-sheet="' + i + '"]');
  const pask = t.v.querySelector('[data-pp-pask]'), pen = (k) => t.host.fire('click', { target: t.v.querySelector('[data-pp-pen="' + k + '"]') });
  t.doc.fire('click', { target: t.btn }); await tick(); await tick(); await tick();
  box.lastInk.objs = [{ type: 'pen', points: [1, 2, 3, 4], stroke: '#e11d48', strokeWidth: 3 }]; // 도면 1 에 한 줄
  t.host.fire('click', { target: sheet(1) }); await tick();
  out.askAfterSwitch = !pask.hidden; out.onSheet2 = box.lastInk.objs.length;
  t.host.fire('click', { target: sheet(0) }); await tick();
  out.backOnSheet1 = box.lastInk.objs;
  pen('cancel'); out.askOnCancel = !pask.hidden; out.openAfterAsk = !t.host.hidden;
  pen('keep'); out.keepHidesAsk = pask.hidden;
  pen('drop'); out.closedAfterDrop = t.host.hidden;
  t.doc.fire('click', { target: t.btn }); await tick(); await tick(); await tick();
  out.freshAfterDrop = box.lastInk.objs.length;
  pen('cancel'); out.closedWhenEmpty = t.host.hidden;
  process.stdout.write(JSON.stringify(out));
})();
"""


def _node(driver: str, *files: Path) -> dict:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, "-e", driver, *map(str, files)], capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_zoom_button_shows_scale_and_resets():
    """[100%] 글 = 지금 배율 — 휠 여섯 번(1.1배씩) 177%, [100%] 누름 100%, 두 번 두드리기 250%, 펜이 닿아 있으면 손짓 무시."""
    got = _node(_NODE_ZOOM, ZOOM_JS)
    assert got["start"] == "100%"
    assert got["wheel"] == "177%" and "scale(1.77" in got["transform"]
    assert got["reset"] == "100%" and got["resetTransform"] == ""
    assert got["doubleTap"] == "250%"
    assert got["whileInking"] == "100%"


def test_switching_sheets_keeps_unsaved_ink_without_asking():
    """장을 바꿀 때 묻지 않고, 돌아오면 쓴 것이 다시 보인다. [취소]는 생산 펜처럼 쓴 것이 있으면 묻고, 없으면 바로 닫는다."""
    got = _node(_NODE_SHEETS, JS, ZOOM_JS, NOTE_JS)
    assert got["askAfterSwitch"] is False and got["onSheet2"] == 0
    assert got["backOnSheet1"] == [{"type": "pen", "points": [1, 2, 3, 4], "stroke": "#e11d48", "strokeWidth": 3}]
    assert got["askOnCancel"] is True and got["openAfterAsk"] is True and got["keepHidesAsk"] is True
    assert got["closedAfterDrop"] is True and got["freshAfterDrop"] == 0 and got["closedWhenEmpty"] is True


def test_zoom_js_follows_production_feel():
    js = ZOOM_JS.read_text(encoding="utf-8")
    assert len(js.splitlines()) <= 300
    assert "var MAX = 5;" in js and "var TAP_ZOOM = 2.5;" in js and "p.inking()" in js and "t.refuse(e)" in js
    assert "ink.style.transform = img.style.transform" in js and "Math.round(s.scale * 100) + '%'" in js
    assert pen_loads("ZOOM") == []
    assert "cur.next" not in JS.read_text(encoding="utf-8")


def test_p1_mockup_hint_after_some_saved_1221(client, monkeypatch, people):
    """12-21 사장님 "목록 줄 + 안내 글만 더하기" — 시안 ① 48줄 안내 글(몇 장 저장했는지)을 목록 줄 아래에."""
    from foms.services.orders.drawing_handover_view import empty_handover_view

    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "1")
    oid = _order(people["drafter"]["id"], status="CONFIRMED", stage="CONFIRM", files=3)
    hv = empty_handover_view()
    hv.update(show=True, state="wait", total=3, uploaded=2, missing=1, message="최종 도면을 아직 다 올리지 않았어요.")
    _inject(monkeypatch, {"bar": _bar("approve_confirm", tone={"approve_confirm": "disabled"}),
                          "can_approve_after_confirm": True, "handover": hv})
    card = _page(client, people["drafter"], oid).select_one('[data-handover-card][data-handover-state="wait"]')
    hint = card.select_one("[data-handover-hint]")
    assert hint is not None
    assert hint.get_text(strip=True) == "컨펌받은 도면 3장 중 2장을 최종 도면으로 저장했어요 · 다 저장하면 [생산으로 넘기기]가 켜져요"
