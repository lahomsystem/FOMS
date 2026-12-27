/** 목록의 줄과 휴대폰 카드를 누르면 그 주문의 상세 화면으로 간다. */
import { isPressKey } from './go';
import type { Listen } from './listen';

/** 제 할 일이 따로 있는 것. 이것을 누르면 상세 화면으로 가지 않는다. */
const CONTROLS = 'a, button, input, select, label';
const CARD_CONTROLS = `${CONTROLS}, .foms-drawing-queue-card__actions`;
const MOBILE_CARD = '.erp-drawing-mobile-card';

function isOn(e: Event, selector: string): boolean {
  return Boolean((e.target as Element).closest(selector));
}

function goToCard(card: Element): void {
  const href = card.getAttribute('data-href');
  if (href) window.location.href = href;
}

/** 줄 안의 링크를 대신 눌러 준다. 그래야 셸이 화면만 갈아 끼운다. */
function openRow(row: Element): void {
  const link = row.querySelector<HTMLAnchorElement>('a.js-row-link');
  if (link) link.click();
  else goToCard(row);
}

function onClick(e: Event): void {
  const mobileCard = (e.target as Element).closest(MOBILE_CARD);
  if (mobileCard) {
    if (!isOn(e, CARD_CONTROLS)) goToCard(mobileCard);
    return;
  }
  const row = (e.target as Element).closest('.erp-workbench-row');
  if (row && !isOn(e, CONTROLS)) openRow(row);
}

function onKeydown(e: KeyboardEvent): void {
  if (!isPressKey(e)) return;
  const mobileCard = (e.target as Element).closest(MOBILE_CARD);
  if (!mobileCard || isOn(e, CONTROLS)) return;
  e.preventDefault();
  goToCard(mobileCard);
}

export function bindRowNavigation(): void {
  document.addEventListener('click', onClick); // perf-ok: dashboard-main.ts 의 bindOnce 가 탭마다 한 번만 부른다
  document.addEventListener('keydown', onKeydown); // perf-ok: dashboard-main.ts 의 bindOnce 가 탭마다 한 번만 부른다
}

/** 카드마다 따로 듣는다. 문서에서도 듣지만 같은 주소로 가므로 결과는 하나다. */
export function bindMobileCards(listen: Listen): void {
  document.querySelectorAll('.mobile-order-card[data-href]').forEach((card) => {
    listen(card, 'click', (e) => {
      if (!isOn(e, CARD_CONTROLS)) goToCard(card);
    });
    listen<KeyboardEvent>(card, 'keydown', (e) => {
      if (!isPressKey(e) || isOn(e, CARD_CONTROLS)) return;
      e.preventDefault();
      goToCard(card);
    });
  });
}
