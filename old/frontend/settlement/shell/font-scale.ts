/**
 * 정산 화면의 글자만 단계로 키운다. 브라우저를 줄여 놓고 쓰는 직원이 많아 따로 둔다.
 * 배율은 화면 뿌리의 CSS 변수 하나로 모든 글자에 퍼지고, 고른 단계는 이 브라우저에 남는다.
 */

import { closestTo, find, findAll, setText } from '../lib/dom';

const STEPS = [1, 1.15, 1.3, 1.5];
const DEFAULT_SCALE = 1;
const STORAGE_KEY = 'foms.settlement.fontScale';
const STEP_SELECTOR = '[data-settlement-fs-step]';

/** 저장된 배율. 단계에 없는 값이면 처음 크기로 되돌린다. */
function readSaved(): number {
  try {
    const saved = parseFloat(window.localStorage.getItem(STORAGE_KEY) ?? '');
    return STEPS.includes(saved) ? saved : DEFAULT_SCALE;
  } catch {
    return DEFAULT_SCALE; // 저장소를 막아 둔 브라우저에서는 기억만 못 한다.
  }
}

function save(scale: number): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, String(scale));
  } catch {
    return; // 저장하지 못해도 이번 화면에는 그대로 적용한다.
  }
}

/** 지금 배율. 저장소가 막혀 있어도 이어서 누를 수 있게 화면에서 먼저 읽는다. */
function currentScale(root: HTMLElement): number {
  const current = parseFloat(root.style.getPropertyValue('--s-fs'));
  return STEPS.includes(current) ? current : readSaved();
}

function directionOf(button: HTMLElement): number {
  return parseInt(button.getAttribute('data-settlement-fs-step') ?? '', 10);
}

/** 더 갈 곳이 없는 쪽 단추를 잠근다. 방금 누른 단추가 잠기면 키보드 자리를 옆 단추로 넘긴다. */
function lockEnds(root: HTMLElement, scale: number): void {
  const buttons = findAll<HTMLButtonElement>(root, STEP_SELECTOR);
  const step = STEPS.indexOf(scale);
  for (const button of buttons) {
    const locked = directionOf(button) < 0 ? step <= 0 : step >= STEPS.length - 1;
    if (locked && document.activeElement === button) buttons.find((other) => other !== button)?.focus();
    button.disabled = locked;
  }
}

function applyScale(root: HTMLElement, scale: number): void {
  root.style.setProperty('--s-fs', String(scale));
  setText(find(root, '[data-settlement-fs-now]'), `${Math.round(scale * 100)}%`);
  lockEnds(root, scale);
}

function moveBy(root: HTMLElement, direction: number): void {
  const next = STEPS[STEPS.indexOf(currentScale(root)) + direction];
  if (next === undefined) return;
  save(next);
  applyScale(root, next);
}

/** 크기 단추를 잇고, 지난번에 고른 크기로 맞춘다. */
export function setUpFontScale(root: HTMLElement): void {
  root.addEventListener('click', (event) => {
    const button = closestTo(event, STEP_SELECTOR);
    if (button) moveBy(root, directionOf(button));
  });
  applyScale(root, readSaved());
}
