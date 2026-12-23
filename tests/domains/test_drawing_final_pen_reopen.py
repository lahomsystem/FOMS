"""도면팀 펜 — 저장한 장을 다시 열어 고치기(사장님 12-21 "다시 열어 고칠 수 있게").

A. 저장하면 새 줄에 표시(처음 원본 · 기록 JSON)가 붙고, 장 목록은 pen · base_url, ``?key=`` 는 전에 쓴 기록을 준다.
B. 다시 저장하면 합친 그림이 아니라 처음 원본 위에 다시 합치고, ``pen_base_key`` 는 처음 원본 그대로다.
C. 표시 없는 옛 장은 지금처럼 연다(pen False · 기록 None · 합친 그림이 바탕).
D. 기록 개수 · 크기 한도를 넘으면 413, 꼴이 틀리면 400 — 올려 둔 그림 · JSON 은 지운다.
E. 화면 JS — 펜 장은 처음 원본을 띄우고 전에 쓴 기록을 얹는다, 못 받으면 쓰지 못하게 둔다.
"""
from __future__ import annotations

import io
import json
from itertools import count

import pytest
from PIL import Image

from foms.services.orders.final_drawing_gate import final_drawing_progress, final_upload_keys
from foms.services.orders.final_pen_save import PEN_BASE_FIELD, PEN_NOTE_FIELD
from foms.services.production.drawing_note_write import MAX_OBJECTS, MAX_POINTS
from tests.domains.test_drawing_final_pen import JS, NOTE_JS, ZOOM_JS, _FAKE_DOM, _node, _png
from tests.support.asset_urls import asset_url_call
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401 — quiet · team 은 픽스처
    CapturingStorage,
    key,
    login,
    make_order,
    quiet,
    sd_of,
    team,
)

RED = (225, 29, 29, 255)
LINE = {"type": "pen", "points": [10, 10, 200, 10], "stroke": "#e11d1d", "strokeWidth": 3}


class NumberedStorage(CapturingStorage):
    """올릴 때마다 key 가 겹치지 않는 가짜 저장소(진짜 저장소처럼 ``{번호}_{이름}``)."""

    def __init__(self) -> None:
        super().__init__()
        self._seq = count(1)

    def upload_file(self, file_obj, filename, folder):
        k = f"{folder}/{next(self._seq)}_{filename}"
        self.store[k] = file_obj.read()
        return {"success": True, "key": k}


@pytest.fixture
def storage(monkeypatch):
    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "1")
    fake = NumberedStorage()
    monkeypatch.setattr("foms.services.orders.final_pen_save.get_storage", lambda: fake)
    return fake


def _order(storage, n: int = 1) -> int:
    oid = make_order(n, stage="CONFIRM", assignees=())
    for f in sd_of(oid)["drawing_current_files"]:
        storage.store[f["key"]] = _png()
    return oid


def _put(client, oid: int, sheet_key: str, *, objects=None, ink=RED, extra: dict | None = None):
    body = {"key": sheet_key, "seen_key": sheet_key}
    if objects is not None:
        body.update(objects=objects, base_w=1478, base_h=1035)
    body.update(extra or {})
    data = {"payload": (io.BytesIO(json.dumps(body).encode("utf-8")), "payload.json"),
            "ink": (io.BytesIO(_png(top_only=True, fill=ink)), "ink.png")}
    return client.put(f"/api/orders/{oid}/final-pen", data=data, content_type="multipart/form-data")


def _top_left(storage, k: str) -> tuple:
    return Image.open(io.BytesIO(storage.store[k])).convert("RGBA").getpixel((2, 2))


def _row(oid: int, k: str) -> dict:
    return next(f for f in sd_of(oid)["drawing_current_files"] if f["key"] == k)


def test_save_marks_row_and_reopen_gives_original_and_objects(client, quiet, team, storage):
    oid = _order(storage)
    original = key(oid, "s0")
    login(client, team.drawer)

    resp = _put(client, oid, original, objects=[LINE])

    assert resp.status_code == 200, resp.get_json()
    new_key = resp.get_json()["data"]["current_key"]
    row = _row(oid, new_key)
    assert row[PEN_BASE_FIELD] == original and row[PEN_NOTE_FIELD] in storage.store
    assert row["sheet_id"] == "s0"   # 신원 칸도 그대로 이어진다
    sheets = client.get(f"/api/orders/{oid}/final-pen").get_json()["data"]["sheets"]
    assert [(s["key"], s["pen"], s["base_url"], s["saved"]) for s in sheets] == [
        (new_key, True, f"/api/files/view/{original}", True)]
    note = client.get(f"/api/orders/{oid}/final-pen?key={new_key}").get_json()["data"]["note"]
    assert note == {"objects": [LINE], "base_w": 1478, "base_h": 1035}


def test_resave_composes_on_original_and_keeps_first_base(client, quiet, team, storage):
    oid = _order(storage)
    original = key(oid, "s0")
    login(client, team.drawer)
    first = _put(client, oid, original, objects=[LINE]).get_json()["data"]["current_key"]
    assert _top_left(storage, first)[:3] == RED[:3]

    resp = _put(client, oid, first, objects=[], ink=(0, 0, 0, 0))   # 다 지우고 다시 저장

    assert resp.status_code == 200, resp.get_json()
    second = resp.get_json()["data"]["current_key"]
    assert second != first and _top_left(storage, second)[:3] == (255, 255, 255)   # 첫 빨간 줄 없음 = 원본 위에 합침
    row = _row(oid, second)
    assert row[PEN_BASE_FIELD] == original
    assert client.get(f"/api/orders/{oid}/final-pen?key={second}").get_json()["data"]["note"]["objects"] == []
    assert final_drawing_progress(sd_of(oid)) == {"total": 1, "uploaded": 1, "missing": 0, "ready": True}


def test_old_sheet_without_marks_opens_as_before(client, quiet, team, storage):
    oid = _order(storage)
    login(client, team.drawer)
    first = _put(client, oid, key(oid, "s0")).get_json()["data"]["current_key"]   # 옛 화면 — objects 없음
    row = _row(oid, first)
    assert PEN_BASE_FIELD not in row and PEN_NOTE_FIELD not in row
    sheet = client.get(f"/api/orders/{oid}/final-pen").get_json()["data"]["sheets"][0]
    assert sheet["pen"] is False and "base_url" not in sheet
    assert client.get(f"/api/orders/{oid}/final-pen?key={first}").get_json()["data"]["note"] is None

    resp = _put(client, oid, first, objects=[], ink=(0, 0, 0, 0))

    assert resp.status_code == 200, resp.get_json()
    second = resp.get_json()["data"]["current_key"]
    assert _top_left(storage, second)[:3] == RED[:3]   # 옛 장은 합친 그림이 바탕
    assert _row(oid, second)[PEN_BASE_FIELD] == first


@pytest.mark.parametrize("objects, extra, status, code", [
    ([LINE] * (MAX_OBJECTS + 1), None, 413, "NOTE_TOO_LARGE"),
    ([{**LINE, "points": [1, 2] * (MAX_POINTS + 1)}], None, 413, "NOTE_TOO_LARGE"),
    ([{"type": "blob"}], None, 400, "BAD_REQUEST"),
    ([LINE], {"base_w": 0}, 400, "BAD_REQUEST"),
    ("선", None, 400, "BAD_REQUEST"),
])
def test_note_limits_refused(client, quiet, team, storage, objects, extra, status, code):
    oid = _order(storage)
    before = dict(storage.store)
    login(client, team.drawer)

    resp = _put(client, oid, key(oid, "s0"), objects=objects, extra=extra)

    assert resp.status_code == status and resp.get_json()["data"]["code"] == code
    assert storage.store == before and final_upload_keys(sd_of(oid)) == set()


def test_refused_transfer_discards_picture_and_json(client, quiet, team, storage, monkeypatch):
    oid = _order(storage)
    before = set(storage.store)
    login(client, team.drawer)
    monkeypatch.setattr("foms.api.drawing.final_pen.perform_drawing_transfer",
                        lambda *a, **k: ({"success": False, "code": "NOPE", "message": "막힘"}, 409))

    resp = _put(client, oid, key(oid, "s0"), objects=[LINE])

    assert resp.status_code == 409
    assert set(storage.store) == before   # 합친 그림 · 기록 JSON 둘 다 지웠다


def test_broken_note_json_is_500_not_empty(client, quiet, team, storage):
    oid = _order(storage)
    login(client, team.drawer)
    first = _put(client, oid, key(oid, "s0"), objects=[LINE]).get_json()["data"]["current_key"]
    storage.store[_row(oid, first)[PEN_NOTE_FIELD]] = b"{broken"

    resp = client.get(f"/api/orders/{oid}/final-pen?key={first}")

    assert resp.status_code == 500 and resp.get_json()["success"] is False   # 500 몸은 플랫폼이 고정 글로 바꾼다 — 화면은 noteFail


# ── 화면 JS(가짜 DOM 위에서 진짜 세 파일) ──
_NODE_REOPEN = _FAKE_DOM + r"""
(async () => {
  const t = tree(), box = sandbox(t.doc), out = { mounts: [] }, fail = process.argv[4] === 'fail';
  box.fetch = (u) => Promise.resolve({ json: () => Promise.resolve(u.indexOf('?key=') > 0
    ? (fail ? { success: false } : { success: true, data: { note: { objects: [{ type: 'pen' }], base_w: 1478, base_h: 900 } } })
    : { success: true, data: { sheets: [{ n: 1, key: 'merged', url: 'merged.png', base_url: 'orig.png', pen: true, is_image: true, saved: true }] } }) });
  box.FomsPenErase = { sync() {}, width() {} };
  box.FomsPenInk = { create() {
    const ink = { objs: [], get: k => (k === 'tool' ? 'pen' : 1), set() {}, canUndo: () => false, canRedo: () => false, enable() {}, fit() {},
      commitText() {}, destroy() {}, inking: () => false, dirty: () => false, objects: () => ink.objs, base: () => ({ w: 1478, h: 900 }),
      mount(list, note) { ink.objs = list.slice(); out.mounts.push([list.length, note.base_h]); return Promise.resolve(true); } };
    box.lastInk = ink; return ink; } };
  [2, 3, 1].forEach(i => vm.runInContext(fs.readFileSync(process.argv[i], 'utf8'), box));
  t.doc.fire('click', { target: t.btn }); await tick(); await tick(); await tick(); await tick();
  out.src = t.stage.querySelector('[data-pp-v-img]').src;
  out.toast = t.v.querySelector('[data-pp-ptoast]').textContent;
  out.saveOff = t.v.querySelector('[data-pp-pen="save"]').disabled;
  const N = box.FomsFinalPenNote, sheet = { key: 'merged', url: 'merged.png' };
  const sent = N.body(sheet, 'merged', box.lastInk);
  N.saved(sheet, sent, 'next');
  out.sent = sent; out.after = sheet;
  process.stdout.write(JSON.stringify(out));
})();
"""


def test_js_reopen_puts_saved_objects_on_original():
    got = _node(_NODE_REOPEN, JS, ZOOM_JS, NOTE_JS, "ok")
    assert got["src"] == "orig.png" and got["mounts"] == [[1, 900]] and got["saveOff"] is False
    assert got["sent"] == {"key": "merged", "seen_key": "merged", "objects": [{"type": "pen"}], "base_w": 1478, "base_h": 900}
    after = got["after"]
    assert (after["key"], after["url"], after["base_url"], after["pen"]) == ("next", "/api/files/view/next", "merged.png", True)
    assert after["note"]["objects"] == [{"type": "pen"}]


def test_js_reopen_note_failure_blocks_writing():
    got = _node(_NODE_REOPEN, JS, ZOOM_JS, NOTE_JS, "fail")
    assert got["mounts"] == [] and got["saveOff"] is True
    assert got["toast"] == "전에 쓴 기록을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요."


def test_note_js_size_and_safe_fetch():
    js = NOTE_JS.read_text(encoding="utf-8")
    assert len(js.splitlines()) <= 300 and len(JS.read_text(encoding="utf-8").splitlines()) <= 300
    assert ".innerHTML" not in js and ".style." not in js and "jQuery" not in js and "$(" not in js
    assert "body.success === true" in js and "catch" in js
    partial = (JS.parents[3] / "templates/drawing/partials/workbench_final_pen.html").read_text(encoding="utf-8")
    assert asset_url_call("js/drawing/foms-drawing-final-pen-note.js") in partial and "data-js-note" in partial
