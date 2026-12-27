/** PC 화면의 [고치기]와 [그만 고치기]. 쿠키를 심거나 지우고 화면을 다시 받으면, 고칠 수 있는지는 서버가 정한다. */

import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';

const COOKIE = 'foms_prod_edit';
const EDIT = 'data-foms-prod-edit';

/** 단추마다 화면에 온 때. */
const shownAt = new WeakMap<Element, number>();

const secondsSince = (start: number): number => Math.max(0, Math.floor((Date.now() - start) / 1000));

/**
 * 고치기를 켠 시각(초). 기기 시계가 틀려도 서버가 시간을 바로 재게, 서버가 단추에 적어 준 시각에 그 뒤 흐른 시간을 더한다.
 * 언제 왔는지 모르는 단추는 흐른 시간을 0 으로 본다. 서버 시각보다 앞서면 서버가 받아 주지 않는다.
 */
function startedAt(button: Element): number {
  const served = parseInt(attr(button, `${EDIT}-now`), 10);
  if (Number.isNaN(served)) return Math.floor(Date.now() / 1000);
  return served + secondsSince(shownAt.get(button) ?? Date.now());
}

function writeCookie(button: Element): void {
  const tail = `;path=/erp/production;SameSite=Lax${window.location.protocol === 'https:' ? ';Secure' : ''}`;
  const value = attr(button, EDIT) === 'on' ? String(startedAt(button)) : ';max-age=0';
  document.cookie = `${COOKIE}=${value}${tail}`;
}

function onClick(event: MouseEvent): void {
  const button = (event.target as Element).closest<HTMLButtonElement>(`[${EDIT}]`);
  if (!button || button.disabled) return;
  event.preventDefault();
  button.disabled = true;
  try {
    writeCookie(button);
  } catch {
    button.disabled = false; // 쿠키를 못 쓰는 브라우저에서는 보기만 한다.
    return;
  }
  window.location.reload();
}

/** 첫 화면과 작업 시트에 모두 실리므로 뿌리를 받는다. */
export function startEdit(root: HTMLElement): void {
  for (const button of document.querySelectorAll(`[${EDIT}]`)) shownAt.set(button, Date.now());
  document.addEventListener('click', onClick);
  stopWhenRemoved(root, [() => document.removeEventListener('click', onClick)]);
}
