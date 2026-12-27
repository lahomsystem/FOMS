/**
 * 주간 띠를 좌우로 밀어 주를 바꾼다. 띠가 손가락을 따라 움직이고, 충분히 밀면 밀려 나간 뒤 숨은 링크를 누른다.
 * 덜 밀면 제자리로 돌아온다.
 */
import { stopWhenRemoved } from '../../shell/screen';
import { kept } from '../lib/kept';

const WEEK_SWIPE_PX = 60;
const AXIS_PX = 8;
const LEAVE_MS = 220;
const SWALLOW_MS = 400;
const OFFSET = '--fld-week-drag';
/** 띠를 민 뒤 따라오는 누름을 언제까지 무시할지. 그사이 새 주가 그려져도 이어진다. */
const swallow = kept('constructionHomeWeekSwallow', { until: 0 });

interface Drag {
  strip: HTMLElement;
  x: number;
  y: number;
  dx: number;
  axis: '' | 'x' | 'y';
}

function dragFrom(event: TouchEvent): Drag | null {
  const touch = event.touches[0];
  if (!touch || event.touches.length !== 1) return null;
  const strip = (event.target as Element).closest?.<HTMLElement>('[data-fld-week]');
  if (!strip || strip.classList.contains('is-leaving')) return null;
  return { strip, x: touch.clientX, y: touch.clientY, dx: 0, axis: '' };
}

function follow(drag: Drag, touch: Touch): void {
  const dx = touch.clientX - drag.x;
  const dy = touch.clientY - drag.y;
  if (!drag.axis) {
    if (Math.abs(dx) < AXIS_PX && Math.abs(dy) < AXIS_PX) return;
    drag.axis = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y';
    if (drag.axis === 'x') drag.strip.classList.remove('is-settling');
  }
  if (drag.axis !== 'x') return;
  drag.dx = dx;
  drag.strip.classList.add('is-dragging');
  drag.strip.style.setProperty(OFFSET, `${dx}px`);
}

function letGo(root: HTMLElement, { strip, dx, axis }: Drag): void {
  if (axis !== 'x') return;
  swallow.until = Date.now() + SWALLOW_MS;
  strip.classList.remove('is-dragging');
  const link = Math.abs(dx) > WEEK_SWIPE_PX
    ? root.querySelector<HTMLElement>(dx > 0 ? '[data-fld-week-prev]' : '[data-fld-week-next]')
    : null;
  if (!link) {
    strip.classList.add('is-settling');
    strip.style.setProperty(OFFSET, '0px');
    return;
  }
  strip.classList.add('is-leaving');
  strip.style.setProperty(OFFSET, `${(dx > 0 ? 1 : -1) * strip.offsetWidth}px`);
  window.setTimeout(() => link.click(), LEAVE_MS);
}

/** 뒤로 가기로 되살아난 화면이면 밀려 나간 띠를 제자리에 둔다. */
function putBack(root: HTMLElement): void {
  for (const strip of root.querySelectorAll<HTMLElement>('[data-fld-week].is-leaving')) {
    strip.classList.remove('is-leaving', 'is-settling', 'is-dragging');
    strip.style.removeProperty(OFFSET);
  }
}

function swallowClick(event: Event): void {
  if (Date.now() > swallow.until || !(event.target as Element).closest('[data-fld-week]')) return;
  event.preventDefault();
  event.stopPropagation();
}

/** 손가락 이벤트는 문서에서 듣는다. 두 번째 손가락이 화면 밖에 닿아도 밀기를 그만둬야 한다. */
export function bindWeek(root: HTMLElement): void {
  let drag: Drag | null = null;
  const start = (event: TouchEvent): void => { drag = dragFrom(event); };
  const move = (event: TouchEvent): void => {
    const touch = event.touches[0];
    if (drag && touch && event.touches.length === 1) follow(drag, touch);
  };
  const end = (): void => {
    const done = drag;
    drag = null;
    if (done) letGo(root, done);
  };
  const onShow = (): void => putBack(root);
  document.addEventListener('touchstart', start, { passive: true });
  document.addEventListener('touchmove', move, { passive: true });
  document.addEventListener('touchend', end);
  document.addEventListener('touchcancel', end);
  window.addEventListener('pageshow', onShow);
  root.addEventListener('click', swallowClick, true);
  stopWhenRemoved(root, [
    () => document.removeEventListener('touchstart', start),
    () => document.removeEventListener('touchmove', move),
    () => document.removeEventListener('touchend', end),
    () => document.removeEventListener('touchcancel', end),
    () => window.removeEventListener('pageshow', onShow),
  ]);
}
