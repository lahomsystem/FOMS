/** 주문의 지난 일을 창으로 보여 준다. */

interface Bootstrap {
  Modal?: unknown;
  Offcanvas?: { getOrCreateInstance(element: Element): { show(): void } };
}

declare global {
  interface Window {
    __FOMS_TL_SHEET_BOUND?: boolean;
  }
}

const SHEET_ID = 'foms-order-timeline-sheet';
// 같은 창에 두 번 겹쳐 받지 않게 막는 표시.
let loading = false;

function offcanvas(): Bootstrap['Offcanvas'] {
  const loaded: Bootstrap | undefined = window.bootstrap;
  return loaded?.Offcanvas;
}

function hasOffcanvas(): boolean {
  return !!offcanvas();
}

// 불러오는 동안 보여 주는 뼈대(세 줄과 글).
function buildSkeleton(rows: number): HTMLElement {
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

function openSheet(id: string): void {
  if (!hasOffcanvas()) return;
  const sheet = document.getElementById(SHEET_ID);
  if (!sheet) return;
  // 바로 위에서 있는 것을 확인했다.
  offcanvas()!.getOrCreateInstance(sheet).show();
  loadTimeline(id);
}

function loadTimeline(id: string): void {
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
    .catch(function (err: unknown) {
      console.error('order timeline load error:', err);
      body.innerHTML = '<div class="foms-tl-sheet__error">'
        + '<i class="fas fa-exclamation-circle" aria-hidden="true"></i> 타임라인을 불러오지 못했습니다.</div>';
    })
    .finally(function () { loading = false; });
}

// 큐 카드의 여는 단추. 카드 이동이나 화면 틀의 듣기보다 먼저 가로채 창만 연다.
function onOpenClick(e: Event): void {
  if (!(e.target instanceof Element)) return;
  const trigger = e.target.closest('[data-foms-tl-open]');
  if (!trigger) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  const id = trigger.getAttribute('data-foms-tl-open');
  if (id == null || id === '') return;
  openSheet(id);
}

// 받아 온 내용의 접기 · 펼치기. 이동이 아니라서 다른 듣기는 막지 않는다.
function onToggleClick(e: Event): void {
  if (!(e.target instanceof Element)) return;
  const toggle = e.target.closest('[data-tl-toggle]');
  if (!toggle) return;
  e.preventDefault();
  const card = toggle.closest('.fos-tl-card');
  if (card) card.classList.toggle('is-open');
}

export function startTimelineSheet(): void {
  if (window.__FOMS_TL_SHEET_BOUND) return;
  window.__FOMS_TL_SHEET_BOUND = true; // noqa: FOMS1 — 옛 스크립트도 이 이름을 보고 한 번만 묶는다
  document.addEventListener('click', onOpenClick, true); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
  document.addEventListener('click', onToggleClick); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
}
