/** 휴대폰 현황판에서 누르는 것을 받는다. 셸이 본문을 갈아 끼우면 새 현황판에서 다시 시작한다. */
import { stopWhenRemoved } from '../../shell/screen';
import { startScreen } from '../../shell/start';
import { loadMonth, reloadMonth } from './calendar';
import { listenForColors } from './colors';
import { closeSheet, loadDay, openSheet, pickField, stepDay } from './day-sheet';
import { isMineOnly, readTower, type Tower } from './tower';

const TOWER = '[data-foms-tower]';
const MINE_CHANGED = 'foms:erp-mine-only-changed';

function onTowerClick(tower: Tower, target: Element): void {
  const tile = target.closest<HTMLElement>('[data-foms-day-tile]');
  const iso = tile && tile.getAttribute('data-iso');
  if (iso) {
    openSheet(tower, iso, tile);
    return;
  }
  const monthButton = target.closest<HTMLButtonElement>('[data-foms-cal-month]');
  if (monthButton && !monthButton.disabled) {
    void loadMonth(tower, monthButton.getAttribute('data-foms-cal-month'));
  }
}

function onSheetClick(tower: Tower, target: Element): void {
  if (target.closest('[data-foms-sheet-close]')) {
    closeSheet(tower);
    return;
  }
  const step = target.closest('[data-foms-day-step]');
  if (step && tower.iso) {
    stepDay(tower, parseInt(step.getAttribute('data-foms-day-step') || '', 10) || 0);
    return;
  }
  const tab = target.closest('[data-foms-day-tab]');
  if (tab) {
    pickField(tower, tab.getAttribute('data-foms-day-tab') || 'all');
  }
}

function setMine(tower: Tower, active: boolean): void {
  tower.mine = active;
  tower.sheet.setAttribute('data-tower-mine', active ? '1' : '0');
  reloadMonth(tower);
  if (!tower.sheet.hidden) {
    void loadDay(tower);
  }
}

/** '내 작업만 보기'는 현황판 밖에 있어 문서에서 듣는다. 다른 화면으로 옮기면 그만 듣는다. */
function followMineOnly(tower: Tower): void {
  const onChanged = (event: Event): void => {
    const { detail } = event as CustomEvent<{ active?: boolean } | null>;
    if (tower.root.isConnected) {
      setMine(tower, detail ? !!detail.active : isMineOnly());
    }
  };
  document.addEventListener(MINE_CHANGED, onChanged);
  stopWhenRemoved(tower.root, [() => document.removeEventListener(MINE_CHANGED, onChanged)]);
}

function start(root: HTMLElement): void {
  listenForColors();
  const sheet = root.querySelector<HTMLElement>('[data-foms-day-ops]');
  if (!sheet) {
    return;
  }
  // 셸의 erp_mobile_early_tap.html 이 이 표시를 보고, 준비되기 전에 누른 날짜를 다시 눌러 준다.
  root.dataset.fomsTowerBound = '1';
  const tower = readTower(root, sheet);
  root.addEventListener('click', (event) => onTowerClick(tower, event.target as Element));
  sheet.addEventListener('click', (event) => onSheetClick(tower, event.target as Element));
  sheet.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      closeSheet(tower);
    }
  });
  // 칸 색 기준을 저장하면 보고 있는 달을 다시 받아 색을 바로 바꾼다.
  root.addEventListener('foms:tower-calendar-reload', () => reloadMonth(tower));
  followMineOnly(tower);
}

function startTower(): void {
  if (!document.querySelector(TOWER)) {
    // 시트를 연 채 다른 화면으로 가면 화면이 밀리지 않게 잠근 것만 남는다.
    document.body.classList.remove('foms-tower-sheet-open');
    return;
  }
  startScreen(TOWER, '__FOMS_MOBILE_TOWER_BOUND', start);
}

/** 셸이 이 파일을 여러 번 돌려도 갈아 끼우는 신호는 한 번만 듣는다. */
function followSwaps(): void {
  const page = document.documentElement;
  if (page.dataset.phoneTower) return;
  page.dataset.phoneTower = 'listening';
  document.addEventListener('foms:main-content-swapped', startTower);
}

followSwaps();
startTower();
