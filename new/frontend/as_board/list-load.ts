/** 화면을 열 때 찾아온 주문으로 옮겨 가고, 안내 띠를 닫은 것을 기억한다. */
import { getCardForOrder, getTableRowForOrder } from './orders';

/** 주소에 찾아온 주문(focus_order)이 있으면 그 줄이나 카드로 옮겨 가 잠깐 칠한다. */
export function scrollToFocusedOrder(): void {
  const focusOrder = new URLSearchParams(window.location.search).get('focus_order');
  if (!focusOrder) return;
  setTimeout(() => {
    const element = getTableRowForOrder(focusOrder) ?? getCardForOrder(focusOrder);
    if (!element) return;
    element.scrollIntoView({ behavior: 'smooth', block: 'center' });
    element.classList.add('table-info');
    setTimeout(() => element.classList.remove('table-info'), 2500);
  }, 400);
}

const HINT_KEY = 'foms_as_timeline_hint_dismissed';

/** 서버가 이 쿠키를 읽어 띠를 아예 그리지 않는다. 그래야 띠가 뒤늦게 사라지며 아래 단추를 밀지 않는다. */
function rememberDismissed(): void {
  try {
    document.cookie = `${HINT_KEY}=1; path=/; max-age=31536000; SameSite=Lax`;
  } catch (error) {
    console.warn('[as-dashboard] 힌트 확인 저장 실패 — 다음 방문에 다시 표시됨', error);
  }
}

/** 쿠키가 생기기 전에 닫은 사람은 브라우저 저장소에 기록이 있다. 저장소가 막혀 있으면 닫지 않은 것으로 본다. */
function wasDismissed(): boolean {
  if (document.cookie.split('; ').includes(`${HINT_KEY}=1`)) return true;
  try {
    return localStorage.getItem(HINT_KEY) === '1';
  } catch {
    return false;
  }
}

export function wireTimelineHint(): void {
  const banner = document.getElementById('as-timeline-hint');
  if (!banner) return;
  const close = (): void => {
    rememberDismissed();
    banner.remove();
  };
  if (wasDismissed()) {
    close();
    return;
  }
  banner.querySelector('.as-timeline-hint__dismiss')?.addEventListener('click', close);
}
