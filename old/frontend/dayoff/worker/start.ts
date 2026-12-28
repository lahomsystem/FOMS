/** 휴무 창을 여는 길과, 화면이 바뀔 때 표시를 새로 고치는 때. */
import { DayoffBook } from './data';
import { closeOnEscape } from './layers';
import { paintMarks } from './marks';
import { MyDayoffs } from './mine';
import { RequestSheet } from './sheet';

const OPEN_BUTTON = '[data-foms-dayoff-open]';
const SCREEN_CHANGED = ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped'];
/** 화면을 옮길 때마다 묻지 않고, 받은 지 1분이 지났을 때만 다시 받는다. */
const FRESH_FOR = 60_000;

type WithDrawer = Window & {
  bootstrap?: { Offcanvas?: { getInstance(element: Element): { hide(): void } | null } };
};

function hideMenuDrawer(): void {
  const drawer = document.getElementById('erp-mobile-menu-drawer');
  if (drawer) (window as unknown as WithDrawer).bootstrap?.Offcanvas?.getInstance(drawer)?.hide();
}

/** 알림에서 온 주소(`?dayoff=mine`)가 열라는 창. 새로 고쳤을 때 또 열리지 않게 주소에서 지운다. */
function takeWantedWindow(): string | null {
  const url = new URL(window.location.href);
  const wanted = url.searchParams.get('dayoff');
  if (!wanted || !document.querySelector(OPEN_BUTTON)) return null;
  url.searchParams.delete('dayoff');
  try {
    window.history.replaceState(window.history.state, '', url.toString());
  } catch (error) {
    // 주소를 고치지 못해도 창은 연다.
    console.error('주소에서 휴무 표시를 지우지 못했습니다.', error);
  }
  return wanted;
}

/** 휴무 단추가 있는 화면에서만 받는다. */
function loadWhenOld(book: DayoffBook): () => void {
  let askedAt = 0;
  return () => {
    if (!document.querySelector(OPEN_BUTTON) || Date.now() - askedAt < FRESH_FOR) return;
    askedAt = Date.now();
    void book.load();
  };
}

export function startWorkerDayoff(): void {
  const book = new DayoffBook(paintMarks);
  const sheet: RequestSheet = new RequestSheet(book, () => void mine.open());
  const mine: MyDayoffs = new MyDayoffs(book, () => void sheet.open());
  const refresh = loadWhenOld(book);
  const showMarks = (): void => paintMarks(book.info);

  document.addEventListener('click', (event) => {
    const { target } = event;
    if (!(target instanceof Element)) return;
    if (target.closest(OPEN_BUTTON)) {
      event.preventDefault();
      hideMenuDrawer();
      void sheet.open();
      return;
    }
    sheet.press(target);
    mine.press(target);
  });
  document.addEventListener('keydown', closeOnEscape);
  SCREEN_CHANGED.forEach((name) => document.addEventListener(name, () => {
    refresh();
    showMarks();
  }));
  window.addEventListener('pageshow', showMarks);

  refresh();
  const wanted = takeWantedWindow();
  if (wanted) void (wanted === 'mine' ? mine : sheet).open();
}
