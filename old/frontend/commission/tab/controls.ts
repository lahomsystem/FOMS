/** 위 줄의 프리랜서 · 달 · 기준 조작을 듣는다. */

import { monthOk } from './format';
import { reload } from './load';
import type { Basis, Tab } from './state';

export function bindControls(tab: Tab): void {
  const { els, state, root } = tab;
  els.user.addEventListener('change', () => {
    state.userId = els.user.value;
    reload(tab);
    tab.parts.closings.load();
  });
  els.month.addEventListener('change', () => {
    if (!monthOk(els.month.value)) return;
    state.month = els.month.value;
    reload(tab);
  });
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest?.('[data-settlement-cm-basis]');
    if (!button || !root.contains(button)) return;
    const basis = button.getAttribute('data-settlement-cm-basis') as Basis;
    if (basis === state.basis) return;
    state.basis = basis;
    reload(tab);
  });
}
