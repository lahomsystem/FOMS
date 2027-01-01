/* 생산 [도면 수정 요청] 창의 큰 그림 칸(사장님 2026-12-19 "고른 도면 크게") — 도면 고르기 단추 아래 칸(data-pp-rq-big)에 고른 도면을 창 너비만큼 보인다.
 * 위쪽 [도면팀에 수정 요청](data-pp-note-req)으로 열었고 그 도면에 내 펜 기록이 있으면 펜 기록이 합쳐진 그림(FomsPenOwners.penUrl),
 * 아니면 그 장 카드의 원본 그림 주소(data-view-url — 보기 JS 가 쓰는 같은 주소). 새 요청 없음.
 * 여러 장을 고르면 마지막에 누른 도면(없으면 지금 보던 장, 그다음 첫 번째). 그림이 없거나 못 읽으면 칸을 숨긴다.
 * 수정 요청 JS(drawing-request.js)와 펜 이름 단추 JS(pen-owners.js) 뒤에 싣는다 — 같은 클릭을 그 둘이 먼저 처리한 다음 그린다.
 * 셸 조각 교체로 다시 실행된다: 화면(root)마다 한 번(window.__FOMS_PROD_PARTS_BOUND.rqimage). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var box = root && root.querySelector('[data-pp-rq-big]');
  var img = box && box.querySelector('[data-pp-rq-big-img]');
  if (!root || !box || !img) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.rqimage === root) { return; }
  bound.rqimage = root;

  var last = { state: null, no: null };

  function attr(el, name) { return (el && el.getAttribute(name)) || ''; }
  function toArr(list) { return [].slice.call(list || []); }
  function current() { var b = window.FomsPartsBoard; return b && typeof b.current === 'function' ? b.current() : null; }
  function cardOf(st, opt) { // 고른 장의 카드 — key 가 없을 수 있어(sheet_id 만) 도면 번호(data-no)로도 찾는다
    var hit = function (c) {
      return !!c && attr(c, 'data-order-id') === String(st.orderId) && (opt.key ? attr(c, 'data-key') === opt.key : attr(c, 'data-no') === String(opt.no));
    };
    var now = current();
    return hit(now) ? now : (toArr(root.querySelectorAll('[data-pp-card], [data-pp-away]')).filter(hit)[0] || null);
  }
  function mainOpt(st) { // 크게 보일 도면 하나
    var picked = (st.opts || []).filter(function (o) { return st.picked && st.picked[o.no]; });
    if (!picked.length) { return null; }
    var pick = function (no) { return picked.filter(function (o) { return String(o.no) === String(no); })[0]; };
    return (last.state === st && pick(last.no)) || pick(attr(current(), 'data-no')) || picked[0];
  }
  function srcOf(st, opt) {
    var owners = window.FomsPenOwners;
    var pen = owners && typeof owners.penUrl === 'function' ? owners.penUrl(st, opt) : '';
    return pen || attr(cardOf(st, opt), 'data-big-url') || attr(cardOf(st, opt), 'data-view-url');
  }
  function hide() { box.hidden = true; img.removeAttribute('src'); }
  function render() {
    var api = window.FomsPartRequest;
    var st = api && typeof api.state === 'function' ? api.state() : null;
    var opt = st ? mainOpt(st) : null;
    var url = opt ? srcOf(st, opt) : '';
    if (!url) { hide(); return; }
    if (img.getAttribute('src') !== url) { img.setAttribute('src', url); }
    img.alt = '도면 ' + opt.no;
    box.hidden = false;
  }

  img.addEventListener('error', hide); // 못 읽으면 칸을 숨긴다
  root.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== 'function') { return; }
    var pick = t.closest('[data-pp-rq-no]');
    if (pick) {
      var api = window.FomsPartRequest;
      last = { state: api && typeof api.state === 'function' ? api.state() : null, no: attr(pick, 'data-pp-rq-no') };
    }
    if (pick || t.closest('[data-pp-v-req]') || t.closest('[data-pp-note-req]')) { Promise.resolve().then(render); } // 수정 요청 JS 가 창을 그린 뒤
  });
  window.FomsRqImage = { render: render };
})();
