/**
 * 목록 옆에 주문 화면을 여는 나눠 보기. 주문 화면은 iframe 에 연다. 화면 조각을 이 문서에 끼워 넣으면
 * 주문 화면 스크립트가 준비를 못 해 [저장] · [AS 접수]가 눌리지 않는다.
 */
interface Parts {
  list: Element;
  detail: Element;
  frame: HTMLIFrameElement;
}

const CARD = '[data-foms-master-card]';
/** 요약 칸 이름. 카드의 data-* 이름과 같다. */
const SUMMARY_KEYS = ['customer', 'stage', 'phone', 'address', 'manager'];

/** 주문 화면 대신 보이는 안내 줄을 바꾼다. */
function say(detail: Element, text: string): void {
  const line = detail.querySelector('[data-foms-split-detail-placeholder] p');
  if (line) line.textContent = text;
}

function fillSummary(detail: Element, card: Element): void {
  const summary = detail.querySelector<HTMLElement>('[data-foms-split-detail-kv]');
  if (!summary) return;
  summary.hidden = false;
  for (const key of SUMMARY_KEYS) {
    const cell = summary.querySelector(`[data-foms-split-kv="${key}"]`);
    if (cell) cell.textContent = card.getAttribute(`data-${key}`) || '-';
  }
}

function markActive(list: Element, card: Element): void {
  list.querySelectorAll(`${CARD}.is-active`).forEach((other) => other.classList.remove('is-active'));
  card.classList.add('is-active');
}

/** 옆 칸은 저장한 뒤 이 화면의 주소로 돌아오므로, 고른 주문을 주소에 먼저 적는다. */
function rememberInAddress(card: Element): void {
  const url = new URL(window.location.href);
  url.searchParams.set('order', String(card.getAttribute('data-order-id')));
  window.history.replaceState({}, '', url.toString());
}

function openInPane({ detail, frame }: Parts, href: string | null): void {
  if (!href) {
    say(detail, '주문 화면을 열 권한이 없어 요약만 보여 줍니다.');
    return;
  }
  say(detail, '주문 상세 로딩 중…');
  detail.classList.remove('is-loaded');
  // src 를 바꾸면 주문을 고를 때마다 [뒤로]에 한 칸씩 쌓인다.
  (frame.contentWindow as Window).location.replace(href);
}

function onCardClick(parts: Parts, event: MouseEvent): void {
  const card = (event.target as Element).closest(CARD);
  if (!card) return;
  // Ctrl · Shift 를 누른 클릭은 새 탭 · 새 창으로 여는 손짓이라 브라우저에 맡긴다.
  if (event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  fillSummary(parts.detail, card);
  markActive(parts.list, card);
  rememberInAddress(card);
  openInPane(parts, card.getAttribute('data-detail-href'));
}

/**
 * 옆 칸 안에서 다른 화면(계산기 · 대시보드 · 로그인 …)으로 옮겨 가면 창 전체를 그 화면으로 옮긴다.
 * 칸이 옮겨 간 기록은 갈아 끼운다. 남겨 두면 [뒤로]를 눌러도 다시 그 화면으로 간다.
 */
function onFrameLoad({ detail, frame }: Parts): void {
  const at = (frame.contentWindow as Window).location;
  if (at.href === 'about:blank') return;
  if (new URLSearchParams(at.search).get('pane') === '1') {
    detail.classList.add('is-loaded');
  } else if (detail.classList.contains('is-loaded') || at.pathname === '/login') {
    window.location.replace(at.href);
  } else {
    // 주문 화면이 열리지 않고 되돌려졌다(그사이 지워진 주문 등). 창까지 옮기면 목록을 쓸 수 없다.
    say(detail, '이 주문은 열 수 없습니다. 목록을 새로 고쳐 주세요.');
  }
}

/** 빈 칸이 보이지 않게 주소의 주문이나 첫 주문을 연다. 나눠 보기가 안 보이는 창에서는 헛되이 받지 않는다. */
function selectInitial(root: HTMLElement, list: Element): void {
  if (root.offsetParent === null) return;
  const wanted = new URLSearchParams(window.location.search).get('order');
  const card = (wanted ? list.querySelector<HTMLElement>(`[data-order-id="${wanted}"]`) : null)
    ?? list.querySelector<HTMLElement>(CARD);
  card?.click();
}

function init(): void {
  const root = document.querySelector<HTMLElement>('[data-foms-split-shell]');
  if (!root) return;
  const list = root.querySelector('[data-foms-master-list]');
  const detail = root.querySelector('[data-foms-split-detail]');
  const frame = root.querySelector<HTMLIFrameElement>('[data-foms-split-frame]');
  if (!list || !detail || !frame) return;
  const parts: Parts = { list, detail, frame };
  list.addEventListener('click', (event) => onCardClick(parts, event as MouseEvent));
  frame.addEventListener('load', () => onFrameLoad(parts));
  selectInitial(root, list);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init, { once: true });
} else {
  init();
}

export {};
