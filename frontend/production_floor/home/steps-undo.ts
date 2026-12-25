/** 완료한 뒤 잠깐 동안 상태 줄에 [완료 취소]를 보인다. */

import { el } from '../lib/dom';
import { root } from '../lib/home';
import { T } from '../lib/words';
import { setStatus } from './home-page';
import { openAddress, orderHref } from './steps-row';
import { failText, saveStep, shared, type Undo } from './steps-shared';

/** 완료 취소를 보이는 시간. */
export const UNDO_MS = 8000;

const statusBox = (): Element | null => root.querySelector('[data-foms-home-status]');

export function say(text: string): void {
  statusBox()?.classList.remove('is-undo', 'is-err');
  setStatus(text);
}

/** 시간이 지나면 거둔다. 그때 취소를 저장하는 중이면 답이 올 때까지 기억해 둔다. */
function clearLater(undo: Undo): void {
  window.clearTimeout(shared.undoTimer);
  shared.undoTimer = window.setTimeout(() => {
    if (shared.undo === undo && !undo.busy) shared.undo = null;
    shared.screen?.clearUndo(undo);
  }, undo.until - Date.now());
}

function undoButton({ busy, label }: Undo): HTMLButtonElement {
  const node = document.createElement('button');
  node.type = 'button';
  node.className = 'foms-prod-home__undo';
  node.textContent = busy ? T('취소하는 중…') : T('{part} 완료 취소', { part: T(label) });
  node.setAttribute('data-foms-step-undo', '');
  node.disabled = busy;
  return node;
}

export function showUndo(): void {
  const box = statusBox();
  const { undo } = shared;
  if (!box || !undo || Date.now() >= undo.until) return;
  clearLater(undo);
  box.textContent = '';
  box.classList.remove('is-bad');
  box.classList.add('is-undo');
  box.classList.toggle('is-err', Boolean(undo.error));
  box.appendChild(el('span', null, undo.error || T('{name} {part} 완료', { name: undo.name, part: T(undo.label) })));
  box.appendChild(undoButton(undo));
}

export function clearUndo(undo: Undo): void {
  if (statusBox()?.classList.contains('is-undo') && shared.undo !== undo) say('');
}

/** 완료를 취소하고 그 주문이 골라진 화면을 다시 받는다. 못 하면 까닭을 보이고 다시 누를 시간을 준다. */
export async function cancelDone(): Promise<void> {
  const { undo } = shared;
  if (!undo || undo.busy) return;
  undo.busy = true;
  undo.error = '';
  showUndo();
  const result = await saveStep(undo, false);
  undo.busy = false;
  if (!result.ok) {
    undo.error = `${T('취소하지 못했어요.')} ${failText(result)}`;
    undo.until = Date.now() + UNDO_MS;
    shared.screen?.showUndo();
    return;
  }
  shared.undo = null;
  shared.screen?.say(T('취소했어요. {name} — 다시 {part} 줄로 가요', { name: undo.name, part: T(undo.label) }));
  openAddress(orderHref(undo.id));
}
