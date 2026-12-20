/* 생산 도면 펜 기록 — 돋보기 칸에서 쓴 화살표 · 텍스트를 칸에서도 보이게(12-16 사장님 요청 · pen-mag.js 가 300줄 래칫에 닿아 떼어 냄).
 * pen-mag.js forward() 는 칸에서 받은 화살표 · 텍스트 펜 사건을 같은 그림 자리의 도면 쪽 사건으로 넘기고, 넘긴 직후 after() 를 부른다.
 * 화살표: 도면 쪽은 긋는 동안 pen-live 캔버스에만 그려져 칸에는 안 보였다 — 칸에도 같은 기록(굵기 ÷배율 그대로)을 젖은 층에 그린다.
 *   떼면 젖은 층을 비운다. 그 뒤는 칸이 늘 하듯 쓰는 층을 복사해 보인다(pen-mag.js paintPad).
 * 텍스트: 글 칸(data-pp-ptext)을 칸에서 찍은 자리에 띄운다. 넣는 기록 자리 · 글자 크기는 도면 쪽 그대로다
 *   (pen-ink.js openText 는 눌렀을 때 화면 자리 a.x · a.y 로 글 칸만 놓는다). 칸 오른쪽 끝에서 찍어도 글 칸이 칸 밖으로 안 나가게 민다.
 * 태블릿 앱(pen-native.js)도 칸이 켜진 동안 화살표 · 글을 칸으로 feed 하니 같은 길을 탄다. 돋보기가 꺼져 있으면 아무것도 안 한다. */
(function () {
  'use strict';
  if (window.FomsPenMagFwd) { return; }
  var NS = 'http://www.w3.org/2000/svg';

  function rect(n) { return n && typeof n.getBoundingClientRect === 'function' ? n.getBoundingClientRect() : null; }
  function wetArrow(c, o) { // 칸 젖은 화살표 — 칸 그림 맨 위 한 겹(처음 쓸 때 만든다)
    if (!c.wetC) {
      if (!c.svg || typeof document.createElementNS !== 'function') { return; }
      c.wetC = document.createElementNS(NS, 'g');
    }
    if (!o) { if (c.wetC.firstChild) { c.wetC.textContent = ''; } return; }
    if (c.wetC.parentNode !== c.svg) { c.svg.appendChild(c.wetC); }
    c.wetC.textContent = '';
    c.wetC.appendChild(c.x.draw(o, -1)); // -1 = 기록 번호가 아니다(칸 지우개가 못 잡는다 — 칸 지우개는 쓰는 층 복사에서만 찾는다)
  }
  function fitText(c) { // 글 칸이 칸 오른쪽 밖으로 나가면 왼쪽으로 민다(보이는 px → CSS px 는 글 칸 크기 비로 — 화면 크기 배율)
    var t = c.v && c.v.querySelector('[data-pp-ptext]'), a = t && !t.hidden ? rect(t) : null, b = rect(c.box);
    if (!a || !b || !(a.width > 0)) { return; }
    var over = a.right - b.right + 8;
    if (over > 0) { t.style.left = Math.max(8, (parseFloat(t.style.left) || 0) - over * (t.offsetWidth || a.width) / a.width) + 'px'; }
  }

  window.FomsPenMagFwd = {
    // c = pen-mag.js 판 하나 · e = 칸에서 받은 사건 · type = 넘긴 사건 종류 · id = 넘긴 사건 번호(FWD_ID)
    after: function (c, e, type, id) {
      var a = c && c.s ? c.s.active : null, mine = !!a && a.id === id;
      if (!c) { return; }
      wetArrow(c, mine && a.obj && (a.obj.type === 'arrow' || a.obj.type === 'rect') ? a.obj : null); // 화이트 네모도 끄는 동안 칸에
      if (mine && a.tool === 'text' && type === 'pointerdown') { a.x = e.clientX; a.y = e.clientY; } // 글 칸 자리 = 칸에서 찍은 자리
      if (type === 'pointerup') { fitText(c); }
    }
  };
})();
