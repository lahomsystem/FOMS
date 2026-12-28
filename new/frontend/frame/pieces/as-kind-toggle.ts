/**
 * AS 첨부의 [사진] [도면] 두 칸 단추. 틀은 `.foms-as-kind > button[data-as-kind=""|"drawing"][aria-pressed]` 이다.
 * `window.fomsAsKindValue(root)` 는 root 에서 위로 올라가며 가장 가까운 묶음을 찾아 `drawing` 이나 빈 글을 돌려준다.
 * `data-as-kind-category-select="select 의 id"` 를 단 묶음은 그 분류가 `as` 일 때만 보인다.
 */

import { offer } from '../../shell/hub';
import { once } from './once';

function findGroup(root: string | Element | null | undefined): HTMLElement | null {
  let el: Element | null | undefined = typeof root === 'string' ? document.getElementById(root) : root;
  while (el && el.nodeType === 1) {
    if (el.classList && el.classList.contains('foms-as-kind')) return el as HTMLElement;
    const hit = el.querySelector ? el.querySelector<HTMLElement>('.foms-as-kind') : null;
    if (hit) return hit;
    el = el.parentElement;
  }
  return null;
}

function valueOf(root?: string | Element | null): 'drawing' | '' {
  const group = findGroup(root);
  if (!group || group.hidden) return '';
  const on = group.querySelector('button[data-as-kind][aria-pressed="true"]');
  return on && on.getAttribute('data-as-kind') === 'drawing' ? 'drawing' : '';
}

function syncCategoryLinked(): void {
  document.querySelectorAll<HTMLElement>('.foms-as-kind[data-as-kind-category-select]').forEach((group) => {
    const select = document.getElementById(group.getAttribute('data-as-kind-category-select') as string) as HTMLSelectElement | null;
    group.hidden = !(select && select.value === 'as');
  });
}

function press(event: Event): void {
  const target = event.target as Element | null;
  const button = target && target.closest ? target.closest('.foms-as-kind button[data-as-kind]') : null;
  if (!button) return;
  button.closest('.foms-as-kind')!.querySelectorAll('button[data-as-kind]').forEach((other) => {
    other.setAttribute('aria-pressed', other === button ? 'true' : 'false');
  });
}

once('__FOMS_AS_KIND_BOUND', () => {
  offer('fomsAsKindValue', valueOf, { forOldScripts: true });
  document.addEventListener('click', press);
  document.addEventListener('change', (event) => {
    const target = event.target as Element | null;
    if (target && target.tagName === 'SELECT') syncCategoryLinked();
  });
  document.addEventListener('focusin', syncCategoryLinked);
  document.addEventListener('DOMContentLoaded', syncCategoryLinked);
  syncCategoryLinked();
});
