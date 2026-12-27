/** 출발 보고 단추와 보고한 때. 잘못 누르지 않게 두 번 눌러야 보고한다. */
import { isEnglish, raw, whenText } from '../lib/words';
import { q } from './parts';
import { state } from './requests';

/** 이 시간 안에 한 번 더 누르지 않으면 처음으로 돌아간다. */
const DEPART_ARM_MS = 3200;
export const DEPART_LABEL = '상차 완료 → 출발 보고';
let departTimer: number | null = null;

export function setDepartLabel(btn: Element, text: string): void {
  const label = q(btn, '[data-foms-packing-depart-label]');
  if (label) label.textContent = text;
}

export function resetDepartArm(btn: Element): void {
  if (departTimer) {
    clearTimeout(departTimer);
    departTimer = null;
  }
  btn.setAttribute('data-armed', 'false');
  btn.classList.remove('foms-packing-depart--armed');
}

function renderDepartedText(status: HTMLElement, departedAt: string | null | undefined, name: string | null | undefined): void {
  if (!departedAt) {
    status.textContent = '';
    status.hidden = true;
    return;
  }
  const when = whenText(departedAt);
  const by = name ? ' · ' + name : '';
  const english = isEnglish();
  status.textContent = '출발 보고됨' + (when ? ' · ' + when : '') + (english ? '' : by);
  // 영어 보기에서는 직원 이름이 번역되지 않게 따로 담는다.
  if (by && english) raw(status.appendChild(document.createElement('span'))).textContent = by;
  status.hidden = false;
}

function renderDepartButton(btn: HTMLButtonElement, allChecked: boolean, departed: boolean): void {
  resetDepartArm(btn);
  btn.disabled = departed || !state.canCheck || !allChecked;
  btn.classList.toggle('foms-packing-depart--done', departed);
  setDepartLabel(btn, departed ? '출발 보고 완료' : DEPART_LABEL);
}

export function renderDepart(el: Element, checked: number, total: number, departedAt?: string | null, departedByName?: string | null): void {
  const status = q(el, '[data-foms-packing-departed]');
  if (status) renderDepartedText(status, departedAt, departedByName);
  const btn = q<HTMLButtonElement>(el, '[data-foms-packing-depart]');
  if (btn) renderDepartButton(btn, total > 0 && checked === total, !!departedAt);
}

/** 한 번 누르면 다시 누르라고 알리고, 이어서 또 누르면 `submit` 을 부른다. */
export function armDepart(btn: HTMLButtonElement, submit: (btn: HTMLButtonElement) => void): void {
  if (btn.disabled) return;
  if (btn.getAttribute('data-armed') === 'true') {
    submit(btn);
    return;
  }
  btn.setAttribute('data-armed', 'true');
  btn.classList.add('foms-packing-depart--armed');
  setDepartLabel(btn, '한 번 더 탭해 확정');
  if (departTimer) clearTimeout(departTimer);
  departTimer = window.setTimeout(() => {
    resetDepartArm(btn);
    setDepartLabel(btn, DEPART_LABEL);
  }, DEPART_ARM_MS);
}
