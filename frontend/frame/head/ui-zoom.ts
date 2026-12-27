/** 화면 크기 조절기. 70~130% 를 10% 씩 바꾼다. 첫 그림 전에 배율을 붙이는 일은 머리의 줄 안 스크립트가 맡는다. */
import { onPercentPress, savePercent, showPercent } from './percent-control';
import { whenRead } from './ready';

const NAME = 'data-foms-ui-zoom';
const STYLE = '--foms-ui-zoom';
const MIN = 70;
const MAX = 130;
const STEP = 10;
const root = document.documentElement;

function currentPercent(): number {
  const zoom = parseFloat(root.getAttribute(NAME) || '');
  return zoom > 0 ? Math.round(zoom * 100) : 100;
}

function render(): void {
  const percent = currentPercent();
  showPercent(NAME, { percent, atLeast: percent <= MIN, atMost: percent >= MAX });
}

function apply(wanted: number): void {
  const percent = Math.max(MIN, Math.min(MAX, Math.round(wanted / STEP) * STEP));
  if (percent === 100) {
    root.removeAttribute(NAME);
    root.style.removeProperty(STYLE);
  } else {
    root.setAttribute(NAME, String(percent / 100));
    root.style.setProperty(STYLE, String(percent / 100));
  }
  savePercent(root.getAttribute('data-foms-ui-zoom-key'), percent, 100);
  render();
  // 크기를 재 두는 화면들이 새 배율로 다시 재게 한다.
  window.dispatchEvent(new Event('resize'));
}

export function startUiZoom(): void {
  onPercentPress(NAME, (steps) => apply(steps === null ? 100 : currentPercent() + STEP * steps));
  whenRead(render);
}
