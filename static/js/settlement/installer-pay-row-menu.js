/**
 * 정산 대시보드 · 탭 "설치 시공비" — 내역 창에서 줄마다 흩어진 단추를 [⋯] 하나에 모은다(사장님 12-27 "모든 버튼들을 미니멀하고 심플하게").
 *
 * 시공자 바꾸기 · 이 품목 빼기 · 되돌리기 · 시공자 직접 처리 · 직접 넣은 줄 고치기/지우기는 저마다의 파일이 만들고,
 * 여기서는 만들어진 단추를 제품 칸 오른쪽 위 [⋯] 안으로 옮기기만 한다(누르면 하는 일은 그대로).
 * 바로 눌러야 하는 것(금액 밑줄 · + 추가 · 추가 금액 빼기 · 자수 넣기 · 정하기)은 제자리에 둔다. 단추가 하나뿐인 지운 품목 줄(칸 하나)도 그대로 둔다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  var ITEM_CELL = 2;   // 날짜 · 주문 · 제품 — 체크 칸을 붙이기 전이라 셋째 칸
  var BUTTONS = '.s-ipp-undo, .s-ipm-btns button';

  function shut(menu) {
    menu.classList.remove('is-open', 'is-up');
    menu.querySelector('.s-ipp-more').setAttribute('aria-expanded', 'false');
    menu.querySelector('.s-ipp-menulist').hidden = true;
  }

  function shutOthers(keep) {
    var open = [].slice.call(document.querySelectorAll('.s-ipp-menu.is-open')).filter(function (m) { return m !== keep; });
    open.forEach(shut);
    return open.length;
  }

  function show(menu, list) {
    menu.classList.add('is-open');
    menu.querySelector('.s-ipp-more').setAttribute('aria-expanded', 'true');
    list.hidden = false;
    var body = menu.closest('.s-ipp-panelbody');   // 창 아래로 넘치면 위로 연다
    if (body && list.getBoundingClientRect().bottom > body.getBoundingClientRect().bottom) menu.classList.add('is-up');
  }

  function rowMenu(buttons) {
    var menu = el('span', 's-ipp-menu'), more = el('button', 's-ipp-more', '⋯'), list = el('span', 's-ipp-menulist');
    more.type = 'button';
    more.title = '이 줄 고치기';
    more.setAttribute('aria-label', '이 줄 고치기');
    more.setAttribute('aria-expanded', 'false');
    list.hidden = true;
    buttons.forEach(function (b) { b.className = 's-ipp-menuitem'; list.appendChild(b); });
    more.addEventListener('click', function () {
      if (menu.classList.contains('is-open')) shut(menu); else show(menu, list);
    });
    list.addEventListener('click', function () { shut(menu); });
    return add(menu, more, list);
  }

  /** installer-pay-detail.js 가 줄을 다 끼운 뒤, 체크 칸을 붙이기 전에 부른다. */
  P.rowMenus = function (body) {
    [].slice.call(body.querySelectorAll('.s-ipp-row, .s-ipm-row')).forEach(function (tr) {
      var buttons = [].slice.call(tr.querySelectorAll(BUTTONS)), cell = tr.children[ITEM_CELL];
      if (!cell || !buttons.length) return;
      cell.classList.add('s-ipp-hasmenu');
      cell.insertBefore(rowMenu(buttons), cell.firstChild);
    });
  };

  if (!P.rowMenuBound) {
    P.rowMenuBound = true;
    document.addEventListener('click', function (e) { shutOthers(e.target.closest ? e.target.closest('.s-ipp-menu') : null); });
    // Esc 는 먼저 [⋯] 만 닫는다 — 내역 창까지 닫히지 않게 앞에서 받는다
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && shutOthers(null)) e.stopPropagation(); }, true);
  }

  P.rowMenu = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
