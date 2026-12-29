/** 휴무 신청을 여는 길 · 받아 주기 · 안 됨과, 화면이 바뀔 때 다시 받는 때. */
import { RequestBook, sendApprove, sendReject } from './data';
import { reasonBox, useReadyReason } from './reject-sheet';
import { calendarPainter } from './worker-calendar';
import {
  closeLayer, closePop, closeTopWindow, openList, openReject, paintWindows, SETTINGS, showToast, togglePop,
} from './windows';

const PLACES = `[data-fdo-admin-open],[data-fdo-admin-bar],${SETTINGS}`;
const DECIDE_PLACES = `[data-fdo-pop],[data-fdo-layer="admin-list"],${SETTINGS}`;
const SCREEN_CHANGED = ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'];
/** 화면을 옮길 때마다 묻지 않고, 받은 지 1분이 지났을 때만 다시 받는다. */
const FRESH_FOR = 60_000;
/** 컴퓨터 창은 열 때 이만큼 지났으면 다시 받는다. */
const FRESH_IN_POP = 15_000;
const FAILURE_SHOWN_FOR = 4000;

type WithBootstrap = Window & {
  bootstrap?: { Tab?: { getOrCreateInstance(element: Element): { show(): void } } };
};
type Press = [selector: string, act: (hit: HTMLElement) => void];

/** 누른 곳에 맞는 첫 일만 한다. 맞는 것이 없으면 false 다. */
function pressFirst(target: Element, presses: Press[]): boolean {
  return presses.some(([selector, act]) => {
    const hit = target.closest<HTMLElement>(selector);
    if (hit) act(hit);
    return hit !== null;
  });
}

/** 두 번 보내지 않게 단추를 잠근다. 안 됐으면 다시 누를 수 있게 풀고 까닭을 알린다. */
async function sendOnce(button: HTMLButtonElement, send: () => Promise<string | null>): Promise<boolean> {
  button.disabled = true;
  const problem = await send();
  if (problem === null) return true;
  button.disabled = false;
  showToast(problem, FAILURE_SHOWN_FOR);
  return false;
}

async function approve(book: RequestBook, button: HTMLButtonElement): Promise<void> {
  if (button.disabled) return;
  if (!await sendOnce(button, () => sendApprove(button.getAttribute('data-fdo-approve') ?? ''))) return;
  showToast('받아 주었습니다. 기사님 달력에 휴무가 들어갑니다.');
  if (document.querySelector(SETTINGS)) {
    // 받아 주면 설정 판 번호가 바뀐다. 옛 판으로 저장하다 부딪히지 않게 화면을 새로 읽는다.
    setTimeout(() => window.location.reload(), 900);
    return;
  }
  await book.load();
}

async function reject(book: RequestBook, button: HTMLButtonElement): Promise<void> {
  if (button.disabled) return;
  const box = reasonBox(button);
  const reason = box?.value.trim() ?? '';
  if (!reason) {
    box?.focus();
    return;
  }
  if (!await sendOnce(button, () => sendReject(button.getAttribute('data-fdo-send-reject') ?? '', reason))) return;
  closeLayer('admin-reject');
  showToast('안 됨으로 보냈습니다. 기사님 화면에 까닭이 보입니다.');
  await book.load();
}

/** 신청 창에서 온 주소(`?tab=workers`)면 설정의 시공자 탭을 연다. */
function openWorkersTab(): void {
  const tab = document.getElementById('tab-workers');
  if (!tab || new URL(window.location.href).searchParams.get('tab') !== 'workers') return;
  (window as unknown as WithBootstrap).bootstrap?.Tab?.getOrCreateInstance(tab).show();
}

/** 휴무 취소 알림에서 온 주소(`?dayoff=past`)인지 본다. 새로 고쳤을 때 또 열리지 않게 주소에서 지운다. */
function takePastWish(): boolean {
  const url = new URL(window.location.href);
  if (url.searchParams.get('dayoff') !== 'past') return false;
  url.searchParams.delete('dayoff');
  try {
    window.history.replaceState(window.history.state, '', url.toString());
  } catch (error) {
    // 주소를 고치지 못해도 목록은 연다.
    console.error('주소에서 지난 신청 표시를 지우지 못했습니다.', error);
  }
  return true;
}

/** 지난 신청을 펼친다. 설정의 시공자 칸이 없는 화면이면 목록 창을 연다. */
async function showPast(book: RequestBook, paint: () => void): Promise<void> {
  book.past = [];
  await book.load();
  if (document.querySelector(SETTINGS)) return;
  openList();
  paint();
  // 기다리는 신청이 많아도 지난 신청부터 보이게 내린다.
  document.querySelector('[data-fdo-layer="admin-list"] [data-fdo-past]')?.scrollIntoView({ block: 'start' });
}

/** 누름 하나를 맡는다. 어느 창에도 들지 않는 곳을 누르면 컴퓨터 창을 닫는다. */
function pressHandler(book: RequestBook, paint: () => void): (target: Element) => void {
  const decisions: Press[] = [
    ['[data-fdo-approve]', (hit) => void approve(book, hit as HTMLButtonElement)],
    ['[data-fdo-reject]', (hit) => {
      const request = book.find(hit.getAttribute('data-fdo-reject'));
      if (request) openReject(request);
    }],
    ['[data-fdo-past]', () => void book.togglePast()],
  ];
  const presses: Press[] = [
    ['[data-fdo-admin-bar]', () => {
      openList();
      paint();
    }],
    ['[data-fdo-admin-open]', (hit) => {
      if (!togglePop(hit)) return;
      paint();
      if (book.age() > FRESH_IN_POP) void book.load();
    }],
    ['[data-fdo-pop-close]', closePop],
    ['[data-fdo-admin-back]', () => closeLayer('admin-list')],
    ['[data-fdo-reject-close]', () => closeLayer('admin-reject')],
    ['[data-fdo-chip]', useReadyReason],
    ['[data-fdo-send-reject]', (hit) => void reject(book, hit as HTMLButtonElement)],
  ];
  return (target) => {
    if (pressFirst(target, presses)) return;
    if (target.closest(DECIDE_PLACES)) pressFirst(target, decisions);
    else if (!target.closest('[data-fdo-layer]')) closePop();
  };
}

export function startAdminDayoff(): void {
  const paintCalendar = calendarPainter(() => book.waiting);
  const paint = (): void => {
    paintWindows(book);
    paintCalendar();
  };
  const book: RequestBook = new RequestBook(paint);
  const press = pressHandler(book, paint);
  const refresh = (): void => {
    if (document.querySelector(PLACES)) {
      if (takePastWish()) void showPast(book, paint);
      else if (book.age() < FRESH_FOR) paint();
      else void book.load();
    }
    openWorkersTab();
  };

  document.addEventListener('click', ({ target }) => {
    if (target instanceof Element) press(target);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeTopWindow();
  });
  SCREEN_CHANGED.forEach((name) => document.addEventListener(name, () => {
    closePop();
    refresh();
  }));
  refresh();
  // 탭을 여는 bootstrap 이 늦게 실렸을 수 있어, 다 실린 뒤 한 번 더 연다.
  window.addEventListener('load', openWorkersTab);
}
