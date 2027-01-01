/** 공장마다 있는 상차 완료 단추. 한 번 누르면 확인을 묻고, 정해진 시간 안에 또 누르면 보고한다. */
import { holdFocus } from '../lib/focus';
import { sheetEl } from '../list/parts';
import { attr, el, facText, hm } from './nodes';
import type { FactoryData, FactoryGroup } from './requests';

const ARM_MS = 3200;
let timer: number | null = null;

function loadButton(g: FactoryGroup): HTMLButtonElement {
  const b = attr(attr(el('button', 'foms-btn foms-btn--primary foms-packing-depart foms-pf__load foms-pf__load--' + g.factory),
    'data-pf-load', g.factory), 'aria-live', 'polite');
  b.type = 'button';
  if (g.loaded) {
    b.disabled = true;
    b.classList.add('foms-packing-depart--done');
    return facText(b, g.label + ' 상차 완료 ' + hm(g.loaded.at) + (g.loaded.by_name ? ' ' + g.loaded.by_name : ''));
  }
  b.disabled = !g.can_check || g.checked < g.total || g.made === false;
  return facText(b, g.label + ' 상차 완료');
}

/** 단추를 먼저 모두 놓고, 다 만들지 않아 꺼 둔 공장은 그 까닭을 아래에 적는다. */
export function actions(d: FactoryData): HTMLDivElement {
  const bar = el('div', 'foms-packing-actions foms-pf__acts');
  const groups = d.groups || [];
  groups.forEach((g) => bar.appendChild(loadButton(g)));
  groups.forEach((g) => {
    if (!g.loaded && g.can_check && g.made === false) {
      bar.appendChild(facText(attr(el('p', 'foms-pf__why'), 'data-pf-why', g.factory), g.label + ' 제작 완료 뒤에 상차 완료할 수 있어요.'));
    }
  });
  return bar;
}

/** 확인을 묻던 단추를 처음 글로 되돌린다. */
export function disarm(): void {
  if (timer) {
    clearTimeout(timer);
    timer = null;
  }
  document.querySelectorAll('[data-pf-load][data-armed="true"]').forEach((b) => {
    b.setAttribute('data-armed', 'false');
    b.classList.remove('foms-packing-depart--armed');
    facText(b, b.getAttribute('data-pf-text') || b.textContent);
  });
}

export function arm(btn: HTMLButtonElement, send: (factory: number) => void): void {
  if (btn.disabled) return;
  const isSecond = btn.getAttribute('data-armed') === 'true';
  disarm();
  if (isSecond) {
    holdFocus(sheetEl(), btn);
    btn.disabled = true;
    btn.textContent = '처리 중...';
    send(Number(btn.getAttribute('data-pf-load')));
    return;
  }
  btn.setAttribute('data-pf-text', btn.textContent || '');
  btn.setAttribute('data-armed', 'true');
  btn.classList.add('foms-packing-depart--armed');
  btn.textContent = '한 번 더 탭해 확정';
  timer = window.setTimeout(disarm, ARM_MS);
}
