"""펜 기록 · 자재 · 검수 사진을 쓰던 중에 알람을 확인하면, 쓰던 것을 버리고 옮길지 먼저 묻는다."""

from __future__ import annotations

from tests.domains.test_floor_alarm_js import FLOOR_CSS, _floor, _read

NEW_CSS = "frontend/production_floor/css/floor-alarm.css"

# 창을 만들고 치우고 초점을 옮기는 데 필요한 것만 가짜 DOM 에 더한다.
DOM = r"""
const keys = [], waits = [];
globalThis.setTimeout = (fn, ms) => { later.push(fn); waits.push(ms || 0); return later.length; };
const plain = document.createElement;
function alive(el) { el.isConnected = true; el.focus = () => { document.activeElement = el; }; return el; }
document.createElement = () => {
  const el = alive(plain());
  el.remove = () => { el.isConnected = false; document.body.children.splice(document.body.children.indexOf(el), 1); };
  return el;
};
document.body = makeEl({});
const pad = alive(makeEl({})); document.activeElement = pad;
window.addEventListener = (t, fn) => { if (t === 'keydown') keys.push(fn); };
window.removeEventListener = (t, fn) => { if (t === 'keydown') keys.splice(keys.indexOf(fn), 1); };
function box() { const w = document.body.children[0]; if (!w) return null;
  const c = w.children[0], row = c.children[2]; return {title: c.children[0].textContent, stay: row.children[0], move: row.children[1]}; }
function press(key) { const e = {key, stopped: false, preventDefault() {}, stopPropagation() { this.stopped = true; }};
  keys.slice().forEach((fn) => fn(e)); return e.stopped; }
function runLater() { later.splice(0).forEach((f) => f()); }
function asks() { return calls.filter((c) => c.url === '/api/production/alarms/pending').length; }
route('/api/production/alarms/pending', () => Resp(200, {success: true, data: {urgent: [], notices: []}}));
let dirty = true;
window.fomsUnsaved = {broken: () => { throw new Error('x'); }, pen: () => dirty};
loadSources(); await flush();
function ackUrgent(id, order) { emit('foms:urgent-acked', U(id, 'PRODUCTION_FLOOR_STOP_HOLD', order)); runLater(); }
"""


def test_쓰던_것이_있으면_옮기지_않고_묻고_계속_쓰기면_그대로_남는다() -> None:
    r = _floor(DOM + r"""
const before = asks();
ackUrgent(1, 5);
const b = box(), first = {title: b.title, stay: b.stay.textContent, move: b.move.textContent,
  href: window.location.href, focused: document.activeElement === b.stay, asked: asks() - before};
b.stay.click(); await flush();
out({first, gone: box() === null, keys: keys.length, back: document.activeElement === pad, stillDirty: window.fomsUnsaved.pen(),
  asked: asks() - before, href2: window.location.href});
""")
    assert r["first"] == {"title": "쓰던 내용이 아직 저장되지 않았어요.", "stay": "계속 쓰기", "move": "저장하지 않고 이동",
                          "href": "", "focused": True, "asked": 0}
    assert r["gone"] and r["keys"] == 0 and r["back"] and r["stillDirty"]
    assert r["asked"] == 1 and r["href2"] == ""  # 밀려 있던 나머지 알람은 이어 받는다


def test_저장하지_않고_이동이면_그_주문으로_가고_브라우저가_또_묻지_않는다() -> None:
    r = _floor(DOM + r"""
ackUrgent(1, 5);
ackUrgent(2, 6);
const windows = document.body.children.length;
box().move.click();
const quiet = Object.keys(window.fomsUnsaved).length, wait = waits[waits.length - 1];
runLater();
out({windows, went: window.location.href, quiet, wait, kept: window.fomsUnsaved.pen()});
""")
    assert r["windows"] == 1 and r["went"] == "/erp/production/home?order=6"  # 묻는 사이 확인한 나중 알람의 주문
    assert r["quiet"] == 0 and r["wait"] == 3000 and r["kept"] is True  # 가지 못했으면 다시 지킨다


def test_쓰던_것이_없으면_지금처럼_바로_간다() -> None:
    r = _floor(DOM + "dirty = false; ackUrgent(1, 5); out({asked: box() !== null, went: window.location.href});")
    assert r["asked"] is False and r["went"] == "/erp/production/home?order=5"


def test_띠를_눌러도_묻는다() -> None:
    r = _floor(DOM + r"""
sock.erp_notification(Object.assign(N(21, 7), {floor_notice: true}));
band().goBtn.click(); await flush();
out({title: (box() || {}).title, href: window.location.href, writes: writes()});
""")
    assert r["title"] == "쓰던 내용이 아직 저장되지 않았어요." and r["href"] == ""
    assert r["writes"] == ["/erp/api/notifications/21/ack", "/erp/api/notifications/21/read"]  # 확인은 그대로 처리된다


def test_Esc_는_계속_쓰기이고_뒤의_도면_창까지_닫지_않는다() -> None:
    r = _floor(DOM + r"""
ackUrgent(1, 5);
press('Tab'); const onMove = document.activeElement === box().move;
const other = press('a');
byId['foms-urgent-alert'] = makeEl({}); const passed = press('Escape'), open = box() !== null; delete byId['foms-urgent-alert'];
const stopped = press('Escape');
out({onMove, other, passed, open, stopped, gone: box() === null, href: window.location.href});
""")
    assert r["onMove"] and r["other"] and r["stopped"] and r["gone"] and r["href"] == ""
    assert r["passed"] is False and r["open"] is True  # 위에 긴급 창이 떠 있으면 그 창의 누름이다


def test_묻는_창_모양은_옛_화면과_새_화면이_같다() -> None:
    old, new = (css[css.index(".foms-floor-leave {"):] for css in (_read(FLOOR_CSS), _read(NEW_CSS)))
    assert old == new and "z-index: 105900" in old and "min-height: 64px" in old
