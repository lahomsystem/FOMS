/** 항목 옆 [복사] 단추. 값을 클립보드에 담고 결과를 잠깐 알린다. */

import { ask } from '../../shell/hub';
import { once } from './once';

const BOX_ID = 'foms-kv-copy-toast';

function makeBox(): HTMLElement {
  const made = document.createElement('div');
  made.id = BOX_ID;
  made.className = 'foms-inline-toast';
  document.body.appendChild(made);
  return made;
}

/** 안내 글 도구가 없는 화면에서는 글 상자를 직접 띄운다. */
function toast(message: string): void {
  const show = ask<(text: string) => void>('fomsShowToast');
  if (show) {
    show(message);
    return;
  }
  const box = document.getElementById(BOX_ID) || makeBox();
  box.textContent = message;
  box.classList.add('is-visible');
  setTimeout(() => { box.classList.remove('is-visible'); }, 1800);
}

function copy(button: Element): void {
  const value = button.getAttribute('data-copy-value') || '';
  if (!value) return;
  if (!navigator.clipboard?.writeText) {
    toast('클립보드 미지원');
    return;
  }
  navigator.clipboard.writeText(value)
    .then(() => { toast(`${button.getAttribute('data-copy-label') || '값'} 복사됨`); })
    .catch(() => { toast('복사 실패'); });
}

once('__FOMS_KV_COPY_BOUND', () => {
  document.addEventListener('click', (ev) => {
    const button = (ev.target as Element).closest('[data-copy-value]');
    if (button) copy(button);
  });
});
