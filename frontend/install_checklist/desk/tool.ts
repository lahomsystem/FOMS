/** 도면에서 자리를 받는 상태. 마법사의 다른 도구와 함께 켜지지 않게 한다. */
import { board, NEW, type Redraw, type Wizard } from './board';

const ACTIVE = 'dws-seg-active';
/** 마법사가 도구를 바꾸는 글쇠. */
const TOOL_KEYS = /^Key[VTPEUI]$/;

const button = (id: string): HTMLElement | null => document.getElementById(id);

function showActive(): void {
  const isOn = board.waiting === NEW;
  button('dws-btn-check')?.classList.toggle(ACTIVE, isOn);
  if (isOn) button('dws-btn-select')?.classList.remove(ACTIVE);
}

export function waitForSpot(wizard: Wizard, waiting: string, redraw: Redraw): void {
  const isSame = board.waiting === waiting;
  // 마법사가 [선택]을 켜며 도구 줄을 다시 칠하므로 먼저 부른다.
  wizard.setTool('select');
  board.waiting = isSame ? null : waiting;
  showActive();
  redraw();
}

export function stopWaiting(redraw: Redraw): void {
  if (board.waiting === null) return;
  const wasNew = board.waiting === NEW;
  board.waiting = null;
  showActive();
  if (wasNew) button('dws-btn-select')?.classList.add(ACTIVE);
  redraw();
}

function isTyping(): boolean {
  const { activeElement: at } = document;
  return at instanceof HTMLTextAreaElement || at instanceof HTMLInputElement || (at instanceof HTMLElement && at.isContentEditable);
}

export function listenToTools(wizard: Wizard, redraw: Redraw): void {
  button('dws-btn-check')?.addEventListener('click', () => waitForSpot(wizard, NEW, redraw));
  document.addEventListener('click', (event) => {
    const other = (event.target as Element).closest('.dws-seg-btn:not(#dws-btn-check)');
    if (!other || board.waiting === null) return;
    board.waiting = null;
    button('dws-btn-check')?.classList.remove(ACTIVE);
    redraw();
  });
  document.addEventListener('keydown', (event) => {
    const isTool = TOOL_KEYS.test(event.code) && !event.ctrlKey && !event.metaKey && !event.altKey && !isTyping();
    if (event.key === 'Escape' || isTool) stopWaiting(redraw);
  }, { capture: true });
}
