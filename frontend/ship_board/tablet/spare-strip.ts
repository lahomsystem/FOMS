/** 날짜마다 남은 자수를 보이는 띠를 여닫는다. 열어 둔 것은 이 브라우저에 남는다. */
import { listenOnDocument } from '../lib/listen';

const TOGGLE = '[data-ship-cap-toggle]';
const KEY = 'foms.shipment.capStripOpen';

/** 저장소가 막힌 브라우저에서도 화면을 다시 받은 뒤까지 이어지게 따로 적어 둔다. */
let last = false;

function remembered(): boolean {
  try {
    last = window.localStorage.getItem(KEY) === '1';
  } catch (error) {
    console.warn('남은 자수 띠를 열어 두었는지 읽지 못했습니다.', error);
  }
  return last;
}

function remember(open: boolean): void {
  last = open;
  try {
    if (open) window.localStorage.setItem(KEY, '1');
    else window.localStorage.removeItem(KEY);
  } catch (error) {
    console.warn('남은 자수 띠를 열어 둔 것을 기억하지 못했습니다.', error);
  }
}

export function startSpareStrip(root: HTMLElement): void {
  const show = (open: boolean): void => {
    root.classList.toggle('is-ship-cap-open', open);
    for (const button of root.querySelectorAll(TOGGLE)) button.setAttribute('aria-expanded', String(open));
  };
  const restore = (): void => show(remembered());

  listenOnDocument(root, {
    click: ({ target }) => {
      const button = target instanceof Element && target.closest(TOGGLE);
      if (!button) return;
      const open = button.getAttribute('aria-expanded') !== 'true';
      remember(open);
      show(open);
    },
    'foms:erp-shell-fragment-swapped': restore,
    'foms:main-content-swapped': restore,
  });
  restore();
}
