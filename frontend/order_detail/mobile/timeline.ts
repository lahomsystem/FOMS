/** 주문의 지난 일을 창으로 보여 준다. */

const SHEET_ID = 'foms-order-timeline-sheet';
// 동일 시트로의 중복 fetch 를 막는 module 스코프 로딩 플래그.
let loading = false;

function hasOffcanvas() {
  return !!(window.bootstrap && window.bootstrap.Offcanvas);
}

// 로딩 스켈레톤(3행 + 텍스트 폴백) — createElement 조립. 시트 body(.foms-tl-sheet
// 스코프)에 주입되며 스타일은 foms-order-timeline.css 의 .fos-skeleton* 이식본이 담당한다.
function buildSkeleton(rows) {
  const wrap = document.createElement('div');
  wrap.className = 'fos-skeleton-wrap';
  wrap.setAttribute('data-foms-tl-sheet-loading', '');
  wrap.setAttribute('role', 'status');
  wrap.setAttribute('aria-label', '불러오는 중');
  for (let i = 0; i < rows; i++) {
    const sk = document.createElement('div');
    sk.className = 'fos-skeleton';
    const dot = document.createElement('span');
    dot.className = 'fos-skeleton__dot';
    const lines = document.createElement('span');
    lines.className = 'fos-skeleton__lines';
    const a = document.createElement('span');
    a.className = 'sk sk--a';
    const b = document.createElement('span');
    b.className = 'sk sk--b';
    lines.appendChild(a);
    lines.appendChild(b);
    sk.appendChild(dot);
    sk.appendChild(lines);
    wrap.appendChild(sk);
  }
  const fb = document.createElement('span');
  fb.className = 'fos-skeleton-text';
  fb.textContent = '불러오는 중...';
  wrap.appendChild(fb);
  return wrap;
}

function openSheet(id) {
  if (!hasOffcanvas()) return;
  const sheet = document.getElementById(SHEET_ID);
  if (!sheet) return;
  window.bootstrap.Offcanvas.getOrCreateInstance(sheet).show();
  loadTimeline(id);
}

function loadTimeline(id) {
  const body = document.querySelector('[data-foms-tl-sheet-body]');
  if (!body) return;
  if (loading) return;
  loading = true;
  body.textContent = '';
  body.appendChild(buildSkeleton(3));

  fetch('/api/foms/fragment/order/' + encodeURIComponent(id) + '/timeline', {
    headers: { 'Accept': 'text/html' },
    credentials: 'same-origin'
  })
    .then(function (res) {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.text();
    })
    .then(function (html) {
      body.innerHTML = html;
    })
    .catch(function (err) {
      console.error('order timeline load error:', err);
      body.innerHTML = '<div class="foms-tl-sheet__error">'
        + '<i class="fas fa-exclamation-circle" aria-hidden="true"></i> 타임라인을 불러오지 못했습니다.</div>';
    })
    .finally(function () { loading = false; });
}

export function startTimelineSheet(): void {
  if (window.__FOMS_TL_SHEET_BOUND) return;
  window.__FOMS_TL_SHEET_BOUND = true;

  // ---- 트리거(큐 카드 버튼) — capture 위임 -----------------------------------
  // 카드 네비/erp-shell 의 capture nav listener 보다 먼저 가로채 시트만 연다
  // (mobile-notification.js 의 capture 위임 패턴과 동일).
  document.addEventListener('click', function (e) {
    if (!e.target || !e.target.closest) return;
    var trigger = e.target.closest('[data-foms-tl-open]');
    if (!trigger) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    var id = trigger.getAttribute('data-foms-tl-open');
    if (id == null || id === '') return;
    openSheet(id);
  }, true);

  // ---- 주입된 fragment(order_timeline_sheet_body) 아코디언 토글 — 일반 bubble ----
  // data-tl-toggle 의 유일한 배선이다(시트 body 는 fetch 로 주입되므로 document 위임).
  // 시트 내부 토글은 nav 가 아니므로 stopImmediatePropagation 은 하지 않는다.
  document.addEventListener('click', function (e) {
    if (!e.target || !e.target.closest) return;
    var toggle = e.target.closest('[data-tl-toggle]');
    if (!toggle) return;
    e.preventDefault();
    var card = toggle.closest('.fos-tl-card');
    if (card) card.classList.toggle('is-open');
  });
}
