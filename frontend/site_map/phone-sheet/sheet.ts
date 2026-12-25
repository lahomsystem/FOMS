/** 휴대폰 아래 창 켜고 끄기. */
import { closeOrderDetail, connectDetail, demoteDetail, forgetHistory, isDetailVisible, loadOrderDetail, promoteDetail, startDetailClosing } from './detail';
import { setSnap, snap, startDrag, storedSnap } from './drag';
import { TAP_MS, TAP_SLOP, findParts, header, mapLeft, mobileOn, mq, panel, setMobileOn } from './state';

/** 본문 스크립트가 넘겨주는 함수. */
export interface PageDetail {
  /** 상세 칸을 보이고 내용을 받아 채운다. 칸은 기다리지 않고 바로 보여야 한다. */
  loadOrderDetail: typeof loadOrderDetail;
  closeOrderDetail: typeof closeOrderDetail;
  /** 목록에서 주문을 고른다. */
  selectOrder: (orderId: number) => void;
}

/** 지도를 누르기 시작한 자리와 때. */
let mapTap: { x: number; y: number; t: number } | null = null;
let selectOrder: PageDetail['selectOrder'];

/** 휴대폰 너비면 아래 창을 켜고, 넓어지면 끈다. */
function syncGate(): void {
  const on = mq.matches;
  if (on === mobileOn) return;
  setMobileOn(on);
  if (on) {
    header.setAttribute('role', 'button');
    header.setAttribute('tabindex', '0');
    setSnap(storedSnap(), false);
    if (isDetailVisible()) promoteDetail();
    return;
  }
  demoteDetail();
  forgetHistory();
  panel.classList.remove('fmm-snap-peek', 'fmm-snap-half', 'fmm-snap-full', 'fmm-dragging');
  panel.style.removeProperty('--fmm-drag-y');
  header.removeAttribute('role');
  header.removeAttribute('tabindex');
  header.removeAttribute('aria-expanded');
}

function onMapTapEnd(e: PointerEvent): void {
  const start = mapTap;
  mapTap = null;
  if (!mobileOn || !start) return;
  if (Date.now() - start.t > TAP_MS) return;
  if (Math.abs(e.clientX - start.x) > TAP_SLOP || Math.abs(e.clientY - start.y) > TAP_SLOP) return;
  if ((e.target as Element).closest('.foms-kmap-popup, .foms-kmap-routecalc, .foms-kmap-pill, button, a, input, select')) return;
  if (snap !== 'peek') setSnap('peek');
}

/** 지도의 빈 자리를 누르면 창을 가장 낮게 내린다. */
function startMapTap(leaving: AbortSignal): void {
  mapLeft?.addEventListener('pointerdown', (e) => {
    mapTap = { x: e.clientX, y: e.clientY, t: Date.now() };
  }, { signal: leaving });
  mapLeft?.addEventListener('pointerup', onMapTapEnd, { signal: leaving });
}

/** 지도 핀의 창에서 '주문 상세 보기'를 눌렀을 때. 휴대폰이면 아래 창도 끝까지 올린다. */
export function openDetail(orderId: number): void {
  selectOrder(Number(orderId));
  if (mobileOn) setSnap('full');
}

/**
 * 아래 창을 켠다. 본문 스크립트가 문서에 ESC 를 단 뒤에 부른다.
 * 먼저 부르면 ESC 한 번에 여기서 상세를 닫고, 이어서 본문이 상세가 없는 줄 알고 지도까지 닫는다.
 */
export function startPhoneSheet(page: PageDetail, leaving: AbortSignal): void {
  connectDetail(page.loadOrderDetail, page.closeOrderDetail);
  selectOrder = page.selectOrder;
  if (!findParts()) return;
  startDrag(leaving);
  startMapTap(leaving);
  startDetailClosing(leaving);
  mq.addEventListener('change', syncGate, { signal: leaving });
  syncGate();
}
