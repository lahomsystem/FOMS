/** AS 기사 목록. 날짜와 지역을 고르고, 달력을 옆으로 밀어 주를 바꾼다. */
import { getData } from '../shell/api';
import { parseDay, shiftIso } from '../shell/dates';
import { pickDay } from './board-state';
import type { Board, BoardState } from './board-state';
import { render } from './board-view';
import { openDetail } from './detail';
import { toast } from './toast';

const LOAD_FAILED = '목록을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.';
const RELOAD = 'as-installer:reload';
/** 이만큼 옆으로 밀어야 주를 바꾼다(px). */
const SWIPE = 40;
/** 밀고 난 뒤 누름이 오지 않는 기기도 있어, 이 시간이 지나면 다음 누름을 받는다(ms). */
const SWIPE_CLICK = 400;
const BUTTONS = '[data-asi-day],[data-asi-view],[data-asi-state],[data-asi-region],[data-asi-nodate],[data-asi-open]';

function readBoard(root: HTMLElement): Board {
  try {
    return JSON.parse(root.dataset.asiBoard || '{}') as Board || {};
  } catch {
    return {};
  }
}

async function load(root: HTMLElement, state: BoardState, week: string | undefined): Promise<void> {
  const base = `/api/as/installer-board?view=date&state=${encodeURIComponent(state.state)}`;
  try {
    const board = await getData<Board>(week ? `${base}&week=${encodeURIComponent(week)}` : base, () => LOAD_FAILED);
    state.board = board;
    state.day = pickDay(board, state.day);
    if (!(board.regions ?? []).some(({ name }) => name === state.region)) state.region = 'all';
    render(root, state);
  } catch {
    toast(LOAD_FAILED, 'error');
  }
}

/** 달력을 옆으로 밀면 주를 바꾼다. 민 끝에 날짜가 눌린 것으로 오면 `ate()` 가 참이다. */
function bindSwipe(week: HTMLElement, moveWeek: (days: number) => void): { ate(): boolean } {
  let from: number | null = null;
  let swiped = false;
  week.addEventListener('pointerdown', (event) => {
    from = event.clientX;
    swiped = false;
  });
  week.addEventListener('pointerup', (event) => {
    if (from === null) return;
    const moved = event.clientX - from;
    from = null;
    if (Math.abs(moved) <= SWIPE) return;
    swiped = true;
    setTimeout(() => { swiped = false; }, SWIPE_CLICK);
    moveWeek(moved < 0 ? 7 : -7);
  });
  return {
    ate: () => {
      const was = swiped;
      swiped = false;
      return was;
    },
  };
}

/** 누른 단추가 고르는 것을 `state` 에 적는다. */
function choose({ dataset }: HTMLElement, state: BoardState): void {
  if (dataset.asiDay !== undefined) state.day = dataset.asiDay;
  else if (dataset.asiView !== undefined) state.view = dataset.asiView;
  else if (dataset.asiRegion !== undefined) state.region = dataset.asiRegion;
  else state.day = 'nodate';
}

function bindButtons(root: HTMLElement, state: BoardState, swipe: { ate(): boolean }): void {
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>(BUTTONS);
    if (!button) return;
    const { asiOpen, asiDay, asiState } = button.dataset;
    if (asiOpen !== undefined) {
      void openDetail(asiOpen);
      return;
    }
    if (asiState !== undefined) {
      if (state.state === asiState) return;
      state.state = asiState;
      render(root, state);
      void load(root, state, state.board.week_start);
      return;
    }
    if (asiDay !== undefined && swipe.ate()) return;
    choose(button, state);
    render(root, state);
    if (state.view === 'date') window.scrollTo(0, 0);
  });
}

/**
 * 지금 열린 목록을 다시 읽게 한다. 저장하는 사이 화면을 나갔다 왔으면 새 화면이 듣는다.
 * 새 화면의 스크립트가 아직 돌기 전이면 표시를 남겨 시작하자마자 읽게 한다.
 */
export function reloadBoard(): void {
  const root = document.querySelector<HTMLElement>('[data-asi-root]');
  if (!root) return;
  if (root.dataset.started) root.dispatchEvent(new Event(RELOAD));
  else root.dataset.reloadFirst = 'true';
}

/** 목록을 그리고 듣기 시작한다. 서버가 넣어 준 목록을 읽지 못하면 서버가 그린 그대로 두고 false 를 돌려준다. */
export function startBoard(root: HTMLElement): boolean {
  const board = readBoard(root);
  if (!parseDay(board.week_start || board.today || '')) return false;
  const state: BoardState = { board, view: 'date', state: 'open', region: 'all', day: pickDay(board, null) };
  const reload = (): void => { void load(root, state, state.board.week_start); };
  render(root, state);
  const week = root.querySelector('[data-asi-week]') as HTMLElement;
  const swipe = bindSwipe(week, (days) => { void load(root, state, shiftIso(state.board.week_start || '', days)); });
  bindButtons(root, state, swipe);
  root.addEventListener(RELOAD, reload);
  if (root.dataset.reloadFirst) reload();
  return true;
}
