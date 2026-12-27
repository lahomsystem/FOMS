/** 주소의 `focus_order` 가 가리키는 주문을 화면 가운데로 옮기고 잠깐 눈에 띄게 한다. */

/** 앞에 적은 것을 먼저 찾는다. */
function placesOf(orderId: string): string[] {
  return [
    '.foms-queue-card-v2[data-order-id="' + orderId + '"]',
    '.queue-card[data-order-id="' + orderId + '"]',
    '.foms-drawing-queue-card[data-order-id="' + orderId + '"]',
    '.erp-drawing-mobile-card[data-order-id="' + orderId + '"]',
    '.erp-measurement-mobile-card[data-measurement-mobile-order-id="' + orderId + '"]',
    '.erp-history-mobile-card[data-order-id="' + orderId + '"]',
    '.erp-pro-order-card[data-order-id="' + orderId + '"]',
    'tr[data-order-id="' + orderId + '"]',
    '.erp-main-row[data-order-id="' + orderId + '"]',
  ];
}

/**
 * 눈에 보이는 것 가운데 가장 앞의 것. 보이는 것이 없으면 찾은 것 가운데 가장 앞의 것.
 * PC 화면에도 휴대폰 카드가 숨은 채 들어 있어, 그 카드를 고르면 화면이 움직이지 않고 표의 줄도 눈에 띄지 않는다.
 */
function firstShown(selectors: string[]): HTMLElement | null {
  let hidden: HTMLElement | null = null;
  for (const selector of selectors) {
    const found = document.querySelector<HTMLElement>(selector);
    // 이 카드와 줄에는 position: fixed 가 없어서, offsetParent 가 비었으면 숨은 것이다.
    if (found && found.offsetParent !== null) return found;
    hidden = hidden || found;
  }
  return hidden;
}

function focusQueueOrderCard(): void {
  const params = new URLSearchParams(window.location.search || '');
  const focusOrder = (params.get('focus_order') || '').trim();
  const card = focusOrder ? firstShown(placesOf(focusOrder)) : null;
  if (!card) {
    return;
  }

  window.requestAnimationFrame(function () {
    card.scrollIntoView({ behavior: 'smooth', block: 'center' });
    card.classList.add('is-focused', 'table-info');
    window.setTimeout(function () {
      card.classList.remove('is-focused', 'table-info');
    }, 2600);
  });
}

export function focusSoon() {
  window.setTimeout(focusQueueOrderCard, 320);
}
