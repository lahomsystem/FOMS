/** 명세서를 내려받는 동안 띄우는 알림. */

import { toast } from '../../../shell/shared-scripts';
import { make } from '../dom';

const SHOWN_MS = 2400;
/** 공통 스크립트와 함께 쓰는 알림 칸. 먼저 만든 쪽의 것을 이어 쓴다. */
const BOX_ID = 'foms-kv-copy-toast';

function addBox(): HTMLElement {
  const box = make('div', 'foms-inline-toast');
  box.id = BOX_ID;
  return document.body.appendChild(box);
}

/** 공통 알림이 없는 화면에서 공통 함수를 부르면 눌러야 닫히는 창이 뜬다. 그때는 칸을 직접 띄운다. */
export function notify(text: string): void {
  if (typeof window.fomsShowToast === 'function') {
    toast(text);
    return;
  }
  const box = document.getElementById(BOX_ID) ?? addBox();
  box.textContent = text;
  box.classList.add('is-visible');
  window.setTimeout(() => { box.classList.remove('is-visible'); }, SHOWN_MS);
}
