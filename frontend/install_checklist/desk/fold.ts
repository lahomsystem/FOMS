/** 체크리스트 칸 접기. 접어 둔 것은 이 브라우저가 기억한다. */
import { board, type Redraw } from './board';

const KEY = 'foms-install-checklist-folded';
/** 이보다 좁으면 도면이 가려지므로 접어서 시작한다. */
const NARROW = '(max-width: 900px)';

function wasFolded(): boolean {
  try {
    return window.localStorage.getItem(KEY) === '1';
  } catch {
    return false; // 저장소를 막아 둔 브라우저에서는 펴서 시작한다.
  }
}

export function fold(isFolded: boolean, redraw: Redraw): void {
  board.isFolded = isFolded;
  try {
    window.localStorage.setItem(KEY, isFolded ? '1' : '0');
  } catch {
    // 기억하지 못할 뿐 접기는 된다.
  }
  redraw();
}

/** 자재표 계산 칸도 오른쪽에 열린다. 그 칸이 열리면 접고, 닫히면 쓰던 대로 되돌린다. */
export function followCalc(redraw: Redraw): void {
  board.isFolded = wasFolded() || window.matchMedia(NARROW).matches;
  const calc = document.getElementById('dws-calc');
  if (!calc) return;
  new MutationObserver(() => {
    board.isFolded = !calc.hidden || wasFolded();
    redraw();
  }).observe(calc, { attributes: true, attributeFilter: ['hidden'] });
}
