/** 지금 화면을 새로 읽어도 직원이 하던 일이 사라지지 않는지 본다. */
import { hasUnsavedEdits, isTextEntry, watchEdits } from './edited-fields';
import { countWrites, isWriting } from './write-counter';

const QUIET_MS = 30 * 1000;
const TOUCHES = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart', 'scroll'];

/**
 * 열린 창. `aria-modal="false"` 인 창은 태블릿 오른쪽에 늘 붙어 있는 칸처럼 뒤를 막지 않으므로 뺀다.
 * 그 칸이 붙어 있지 않고 밀려 나와 주문을 보여 주는 동안은 열린 창으로 친다.
 */
const OPEN_WINDOWS = [
  'dialog[open]', '.modal.show', '.offcanvas.show', '[aria-modal="true"]',
  '[role="dialog"]:not([aria-modal="false"])', '[role="alertdialog"]:not([aria-modal="false"])',
  '.foms-tablet-sheet.is-open:not(.foms-tablet-sheet--docked)',
].join(', ');
/** 창이 열린 동안 html 이나 body 에 붙는 class. */
const OPEN_CLASS = /(^|\s)(modal-open|[\w-]+-open|[\w-]+-lock)(?=\s|$)/;

export type UnsafeReason = 'hidden' | 'offline' | 'printing' | 'active' | 'saving' | 'typing' | 'unsaved' | 'busy' | 'overlay';

let lastTouchedAt = 0;
let printing = false;

function isOnScreen({ width, height, left, top, right, bottom }: DOMRect): boolean {
  if (width < 1 || height < 1) return false;
  return right > 0 && bottom > 0 && left < window.innerWidth && top < window.innerHeight;
}

/** 닫힌 창은 숨기지 않고 화면 밖으로 밀어 두기도 하므로 자리까지 본다. */
function isShown(element: Element): boolean {
  if (element.closest('[hidden], [aria-hidden="true"], [inert]')) return false;
  if (!isOnScreen(element.getBoundingClientRect())) return false;
  const { display, visibility, opacity } = window.getComputedStyle(element);
  return display !== 'none' && visibility !== 'hidden' && Number(opacity) !== 0;
}

function hasOpenWindow(): boolean {
  const classes = `${document.documentElement.className} ${document.body.className}`;
  return OPEN_CLASS.test(classes) || Array.from(document.querySelectorAll(OPEN_WINDOWS)).some(isShown);
}

const isBusy = (): boolean =>
  !!document.querySelector('[aria-busy="true"]') || document.body.classList.contains('is-nav-loading');

/** 위에서부터 차례로 보고 처음 걸린 까닭을 알린다. */
const REASONS: readonly [UnsafeReason, () => boolean][] = [
  ['hidden', () => document.visibilityState !== 'visible'],
  ['offline', () => navigator.onLine === false],
  ['printing', () => printing],
  ['active', () => Date.now() - lastTouchedAt < QUIET_MS],
  ['saving', isWriting],
  ['typing', () => isTextEntry(document.activeElement)],
  ['unsaved', hasUnsavedEdits],
  ['busy', isBusy],
  ['overlay', hasOpenWindow],
];

/** 새로 읽으면 안 되는 까닭. 읽어도 되면 빈 글이다. */
export function unsafeReason(): UnsafeReason | '' {
  return REASONS.find(([, applies]) => applies())?.[0] ?? '';
}

export function watchWork(): void {
  countWrites();
  for (const name of TOUCHES) {
    document.addEventListener(name, () => { lastTouchedAt = Date.now(); }, { passive: true, capture: true });
  }
  watchEdits();
  window.addEventListener('beforeprint', () => { printing = true; });
  window.addEventListener('afterprint', () => { printing = false; });
}
