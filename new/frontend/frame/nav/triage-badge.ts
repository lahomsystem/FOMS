/**
 * 메뉴의 네이버 수집 확인 대기 숫자를 화면이 뜬 뒤에 채운다.
 * 서버에서 세면 첫 화면이 늦어져서 따로 묻는다. 0 이거나 묻지 못하면 숨긴 채 둔다.
 * 폰 서랍 메뉴는 #main-content 안에 있어 화면이 바뀔 때마다 빈 자리가 새로 온다. 받은 숫자를 들고 있다가 다시 칠한다.
 */

type Page = Window & { __FOMS_NAV_TRIAGE_BADGE_BOUND?: boolean };

const page = window as unknown as Page;

const ENDPOINT = '/admin/naver-ingest/triage/pending-count';
const SELECTOR = '[data-foms-nav-triage-badge]';

let lastCount: number | null = null;

function paint(count: number): void {
  lastCount = count;
  const nodes = document.querySelectorAll<HTMLElement>(SELECTOR);
  for (let i = 0; i < nodes.length; i++) {
    if (count > 0) {
      nodes[i]!.textContent = String(count);
      nodes[i]!.hidden = false;
    } else {
      nodes[i]!.hidden = true;
    }
  }
}

function load(): void {
  if (!document.querySelector(SELECTOR)) return; // 숫자 자리가 없는 화면이면 묻지도 않는다
  fetch(ENDPOINT, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
    .then(function (res) {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.json();
    })
    .then(function (data) {
      if (!data || !data.success || !data.data) return;
      paint(Number(data.data.count) || 0);
    })
    .catch(function () {
      /* 덧붙이는 정보라 숨긴 채로 둔다 */
    });
}

function watchBadge(): void {
  document.addEventListener('foms:erp-shell-fragment-swapped', function () {
    if (lastCount === null) load();
    else paint(lastCount);
  });
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', load);
  } else {
    load();
  }
}

if (!page.__FOMS_NAV_TRIAGE_BADGE_BOUND) {
  page.__FOMS_NAV_TRIAGE_BADGE_BOUND = true;
  watchBadge();
}

export {};
