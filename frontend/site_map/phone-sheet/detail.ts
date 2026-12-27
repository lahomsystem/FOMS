/** 휴대폰에서 주문 상세를 아래 창으로 띄우기. */
import { listen } from '../../shell/listen';
import { detailPanel, mobileOn } from './state';

let detailHome: ParentNode | null = null;
let backdrop: HTMLElement | null = null;
/** 뒤로 가기로 상세를 닫을 수 있게 방문 기록을 하나 넣어 두었는지. */
let historyPushed = false;
// 본문 스크립트의 함수. connectDetail 이 채운다.
let loadPageDetail: (orderId: number) => Promise<void>;
let closePageDetail: () => void;

export function isDetailVisible(): boolean {
  return detailPanel.style.display !== 'none' && detailPanel.style.display !== '';
}

function isDetailPromoted(): boolean {
  return detailPanel.classList.contains('fmm-detail-sheet');
}

function focusDetailClose(): void {
  const btn = detailPanel.querySelector<HTMLElement>('.order-detail-header button');
  if (btn) btn.focus();
}

function ensureBackdrop(): HTMLElement {
  if (backdrop) return backdrop;
  backdrop = document.createElement('div');
  backdrop.className = 'fmm-detail-backdrop';
  backdrop.addEventListener('click', function () {
    closeOrderDetail();
  });
  return backdrop;
}

export function promoteDetail(): void {
  if (!mobileOn) return;
  if (isDetailPromoted()) { focusDetailClose(); return; }
  detailHome = detailPanel.parentNode;
  document.body.appendChild(ensureBackdrop());
  // 아래 창에 transform 이 걸려 있어, 그 안에 두면 상세가 화면이 아니라 아래 창에 맞춰진다.
  document.body.appendChild(detailPanel);
  detailPanel.classList.add('fmm-detail-sheet');
  detailPanel.setAttribute('role', 'dialog');
  detailPanel.setAttribute('aria-modal', 'true');
  detailPanel.setAttribute('aria-label', '주문 상세 정보');
  document.body.classList.add('foms-map-detail-open');
  if (!historyPushed) {
    try {
      window.history.pushState({ fomsMapDetail: 1 }, '');
      historyPushed = true;
    } catch (err) {
      console.debug('[map-mobile] pushState 실패 — 뒤로가기 닫힘 비활성', err);
    }
  }
  focusDetailClose();
}

/** 상세를 제자리로 돌려놓는다. 방문 기록은 건드리지 않는다. */
export function demoteDetail(): void {
  if (!isDetailPromoted()) return;
  detailPanel.classList.remove('fmm-detail-sheet');
  detailPanel.removeAttribute('role');
  detailPanel.removeAttribute('aria-modal');
  detailPanel.removeAttribute('aria-label');
  document.body.classList.remove('foms-map-detail-open');
  if (backdrop && backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
  if (detailHome) detailHome.appendChild(detailPanel);
}

/** 넣어 둔 방문 기록을 잊는다. 그 뒤의 뒤로 가기는 상세를 닫지 않는다. */
export function forgetHistory(): void {
  historyPushed = false;
}

/** 주문 상세를 연다. 휴대폰이면 내용을 받는 동안 이미 아래 창으로 올라와 있다. */
export function loadOrderDetail(orderId: number): Promise<void> {
  const result = loadPageDetail(orderId);
  if (mobileOn) promoteDetail();
  return result;
}

export function closeOrderDetail(): void {
  closePageDetail();
  demoteDetail();
  if (historyPushed) {
    historyPushed = false;
    try {
      window.history.back();
    } catch (err) {
      console.debug('[map-mobile] history.back 실패', err);
    }
  }
}

/** 본문 스크립트의 상세 열기 · 닫기를 받아 둔다. 휴대폰이 아니어도 loadOrderDetail · closeOrderDetail 은 이것을 부른다. */
export function connectDetail(load: typeof loadPageDetail, close: typeof closePageDetail): void {
  loadPageDetail = load;
  closePageDetail = close;
}

/** ESC 와 뒤로 가기로 상세를 닫게 한다. */
export function startDetailClosing(leaving: AbortSignal): void {
  listen(leaving, document, 'keydown', (e) => {
    if (!mobileOn || e.key !== 'Escape') return;
    if (isDetailPromoted()) closeOrderDetail();
  });
  listen(leaving, window, 'popstate', () => {
    if (!historyPushed) return;
    // 이미 뒤로 갔으니 closeOrderDetail 이 또 뒤로 가지 않게 한다.
    historyPushed = false;
    if (isDetailPromoted()) closeOrderDetail();
  });
}
