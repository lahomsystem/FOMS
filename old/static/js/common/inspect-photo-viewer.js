/* 검수 사진 크게 보기 — 생산(태블릿) · 출고 · 시공(기사님 폰)이 같이 쓴다(설계서 2026-12-23 검수 사진, 시안 production-inspect-photos.html 646~659줄).
 * FomsInspectViewer.open({ photos: [{url, mid, by, at, title, sub, fresh}], at, host, opener, onDelete(i) })
 *   title = "이름 #번호", sub = "도면 1/2 · 품목"(여러 도면 사진을 이어 보므로 사진마다). onDelete 가 있을 때만 [사진 지우기].
 * 옆으로 밀기 · ‹ › · 화살표 키, 사진을 누르면 확대. Esc 는 이 화면만 닫는다(아래 창은 그대로). 모양 = foms-inspect-viewer.css. */
(function () {
  'use strict';
  if (window.FomsInspectViewer) { return; }
  var now = null; // {box, roll, photos, i, opener}

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text) { node.textContent = text; }
    return node;
  }
  function button(text, label, act, cls) {
    var b = el('button', cls, text);
    b.type = 'button';
    if (label) { b.setAttribute('aria-label', label); }
    b.addEventListener('click', act);
    return b;
  }
  function caption(p) { return p.fresh ? '아직 저장하지 않은 사진' : ['검수 ' + (p.by || ''), p.at].filter(Boolean).join(' · '); }
  function put() {
    var p = now.photos[now.i];
    now.title.textContent = p.title || '';
    now.sub.textContent = p.sub || '';
    now.count.textContent = (now.i + 1) + ' / ' + now.photos.length;
    now.by.textContent = caption(p);
    now.prev.disabled = now.i === 0;
    now.next.disabled = now.i === now.photos.length - 1;
  }
  function to(n, how) {
    now.i = Math.max(0, Math.min(now.photos.length - 1, n));
    now.roll.scrollTo({ left: now.i * now.roll.clientWidth, behavior: how || 'smooth' });
    put();
  }
  function settle() {
    if (!now || !now.roll.clientWidth) { return; }
    now.i = Math.max(0, Math.min(now.photos.length - 1, Math.round(now.roll.scrollLeft / now.roll.clientWidth)));
    put();
  }
  function onKey(e) {
    if (!now || now.box.inert) { return; }
    if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); close(); return; }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); e.stopImmediatePropagation(); to(now.i + (e.key === 'ArrowLeft' ? -1 : 1)); return; }
    if (e.key !== 'Tab') { return; }
    var list = [].slice.call(now.box.querySelectorAll('button:not([disabled]), [tabindex="0"]')); // 초점은 이 화면 안에서만
    var first = list[0], last = list[list.length - 1], at = document.activeElement;
    if (!now.box.contains(at)) { e.preventDefault(); first.focus(); }
    else if (e.shiftKey && at === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && at === last) { e.preventDefault(); first.focus(); }
  }
  function onResize() { if (now) { to(now.i, 'instant'); } }
  function close(keepFocus) {
    if (!now) { return; }
    var opener = now.opener;
    now.box.remove();
    now = null;
    document.removeEventListener('keydown', onKey, true);
    window.removeEventListener('resize', onResize);
    if (keepFocus !== true && opener && document.contains(opener)) { opener.focus(); }
  }
  function slide(p) {
    var cell = el('div'), img = el('img');
    img.src = p.mid || p.url;
    img.alt = '검수 사진, 누르면 확대';
    img.addEventListener('click', function () {
      if (img.classList.toggle('is-big') && p.url && img.getAttribute('src') !== p.url) { img.src = p.url; } // 확대하면 원본으로
    });
    cell.appendChild(img);
    return cell;
  }
  function open(o) {
    var photos = (o && o.photos) || [];
    if (!photos.length) { return; }
    close(true);
    var box = el('div', 'insp-v'), top = el('div', 'insp-v__top'), head = el('div'), bot = el('div', 'insp-v__bot'), foot = el('div'), roll = el('div', 'insp-v__roll');
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-modal', 'true');
    box.setAttribute('aria-label', '검수 사진 크게 보기');
    now = { box: box, roll: roll, photos: photos, i: 0, opener: o.opener, title: el('b'), sub: el('span'), count: el('b'), by: el('span'),
      prev: button('‹', '이전 사진', function () { to(now.i - 1); }), next: button('›', '다음 사진', function () { to(now.i + 1); }) };
    if (window.FomsProdLang && window.FomsProdLang.raw) { window.FomsProdLang.raw(now.title); } // 영어 보기: 손님 이름은 그대로
    head.append(now.title, now.sub);
    top.appendChild(head);
    if (o.onDelete) { top.appendChild(button('사진 지우기', '', function () { o.onDelete(now.i); }, 'insp-v__del')); }
    var x = button('×', '닫기', close);
    top.appendChild(x);
    roll.tabIndex = 0;
    roll.setAttribute('role', 'group');
    roll.setAttribute('aria-label', '검수 사진');
    photos.forEach(function (p) { roll.appendChild(slide(p)); });
    var timer = 0; // scrollend 가 없는 사파리도 같게
    roll.addEventListener('scroll', function () { window.clearTimeout(timer); timer = window.setTimeout(settle, 120); }, { passive: true });
    foot.append(now.count, now.by);
    bot.append(now.prev, foot, now.next);
    box.append(top, roll, bot);
    box.addEventListener('click', function (e) { e.stopPropagation(); }); // 아래 화면의 누름으로 이어지지 않게
    (o.host || document.body).appendChild(box);
    document.addEventListener('keydown', onKey, true);
    window.addEventListener('resize', onResize);
    to(o.at || 0, 'instant');
    x.focus();
  }

  window.FomsInspectViewer = { open: open, close: close, box: function () { return now && now.box; } };
})();
