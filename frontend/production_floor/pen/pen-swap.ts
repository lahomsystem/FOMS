/** 쓰던 도면이 새 도면으로 바뀌었을 때, 판을 다시 받아 새 도면을 크게 연다. */
import { attr } from '../lib/dom';
import { board, hooks, words } from '../lib/links';
import { say } from './pen-bar';

const LOOK_MS = 300;
/** 새 도면이 오는지 이만큼 보고 그만둔다. 12초쯤이다. */
const LOOKS = 40;

/** 같은 주문의 같은 번호인데 그림이 다른 카드. 그림 도면만 크게 열 수 있다. */
function findNew(root: HTMLElement, old: Element): HTMLElement | null {
  const isNew = (card: Element): boolean => (
    ['data-order-id', 'data-no'].every((name) => attr(card, name) === attr(old, name)) && attr(card, 'data-key') !== attr(old, 'data-key'));
  const fresh = [...root.querySelectorAll('[data-pp-card]')].filter(isNew);
  return fresh.map((card) => card.querySelector<HTMLElement>('[data-pp-open]')).find((opener) => opener !== null) ?? null;
}

function tell(root: HTMLElement, text: string): void {
  const box = root.querySelector('[data-foms-home-status]');
  if (!box) return;
  box.textContent = words()?.text?.(text) ?? text;
  box.classList.remove('is-bad');
}

/** 기다리는 사이 다른 곳을 누르면 열지 않는다. */
export function openNew(old: Element, viewer: HTMLElement, text: string): void {
  const page = board();
  if (!page) {
    say(viewer, text, true);
    return;
  }
  const { root } = page;
  page.closeViewer();
  tell(root, text);
  if (!hooks()?.flowReload?.()) root.querySelector<HTMLElement>('[data-foms-home-reload]')?.click();
  let left = LOOKS;
  const stop = (): void => {
    window.clearInterval(timer);
    document.removeEventListener('pointerdown', stop, true);
  };
  const timer = window.setInterval(() => {
    const opener = findNew(root, old);
    left -= 1;
    if (opener || !left || !document.contains(root)) stop();
    if (!opener) return;
    tell(root, ''); // 같은 글이 아래 단추를 가리지 않게 한다
    opener.click();
    say(viewer, text);
  }, LOOK_MS);
  document.addEventListener('pointerdown', stop, true);
}
