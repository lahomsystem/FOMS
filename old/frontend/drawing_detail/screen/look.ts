/** 상세 화면에서 보는 자리를 바꾸는 작은 일들: 제품 고르기, 알림이 짚은 카드로 옮기기, 기록 내려받기. */
import { byId, type Detail } from './page';

/** 화면이 자리를 잡은 뒤에 옮긴다. */
const FOCUS_AFTER = 180;
const FOCUSED_FOR = 2600;

/** 왼쪽에서 고른 제품의 칸만 보인다. */
export function startItems(): void {
  const shell = document.querySelector('.dw-items-md');
  const rail = shell?.querySelector('.item-rail__list');
  const cards = Array.from(shell?.querySelectorAll<HTMLElement>('[data-dw-card-index]') ?? []);
  if (!shell || !rail || !cards.length) return;
  rail.addEventListener('click', ({ target }) => {
    const chosen = (target as Element).closest<HTMLElement>('.rail-item');
    if (!chosen) return;
    const index = Number(chosen.dataset.dwRailIndex);
    cards.forEach((card) => card.classList.toggle('d-none', Number(card.dataset.dwCardIndex) !== index));
    shell.querySelectorAll<HTMLElement>('.rail-item').forEach((item) => {
      const isOn = Number(item.dataset.dwRailIndex) === index;
      item.classList.toggle('is-selected', isOn);
      item.setAttribute('aria-selected', String(isOn));
    });
  });
}

/** 알림이 짚은 기록, 공장 요청, 눈에 띄게 표시한 카드의 차례로 찾는다. */
function focusTarget(eventId: string): Element | null {
  const safeId = eventId.replace(/:/g, '-');
  const chosen = eventId ? byId(`event-${safeId}`) ?? byId(`request-${safeId}`) : null;
  return chosen ?? document.querySelector('[data-dfr-focus]') ?? document.querySelector('.dw-highlight');
}

function focusOn(target: Element): void {
  const folded = target.closest<HTMLDetailsElement>('details.dw-secondary-collapse');
  if (folded) folded.open = true;
  target.scrollIntoView({ behavior: 'smooth', block: 'center' });
  target.classList.add('dw-highlight-focus');
  setTimeout(() => target.classList.remove('dw-highlight-focus'), FOCUSED_FOR);
}

export function startFocus(): void {
  const eventId = (new URLSearchParams(window.location.search).get('event_id') ?? '').trim();
  setTimeout(() => {
    const target = focusTarget(eventId);
    if (target) focusOn(target);
  }, FOCUS_AFTER);
}

export function downloadHistory({ orderId, history }: Detail): void {
  const blob = new Blob([JSON.stringify(history || [], null, 2)], { type: 'application/json;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `drawing-history-order-${orderId}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

