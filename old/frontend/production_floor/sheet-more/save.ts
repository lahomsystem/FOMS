/** 공장이나 날짜마다 있는 [제작 완료] · [완료 취소] 단추가 함께 쓰는 확인 창과 저장. 결과는 시트의 알림 줄에 적는다. */

import { words } from '../lib/links';
import { sendPlain } from '../lib/send-plain';
import { sheetParts } from '../lib/sheet-links';
import { sheetRoot } from '../lib/sheet-root';
import { T } from '../lib/words';
import { OFFLINE } from '../lib/write';

const status = sheetRoot?.querySelector<HTMLElement>('[data-foms-sheet-status]');

export function say(text: string, bad: boolean): void {
  if (status) {
    status.textContent = text;
    status.classList.toggle('is-bad', bad);
  } else if (bad && text) window.alert(text);
}

async function save(button: HTMLButtonElement, action: string, body: object): Promise<void> {
  button.disabled = true;
  say(T('저장하는 중…'), false);
  const refusal = await sendPlain(`/api/orders/${encodeURIComponent(sheetRoot?.getAttribute('data-order-id') ?? '')}/production/${action}`, body);
  if (refusal === null) {
    // 단계와 단추를 서버가 다시 그린다.
    window.location.reload();
    return;
  }
  button.disabled = false;
  say(refusal || T(OFFLINE), true);
}

/** 단추에 적힌 일을 할지 묻고, 그러겠다고 하면 저장한다. 확인 창이 이미 떠 있으면 아무 일도 하지 않는다. */
export function askAndSave(button: HTMLButtonElement, action: string, body: object): void {
  if (button.disabled) return;
  const label = (button.textContent ?? '').trim();
  // 영어 화면은 단추 글이 이미 영어다.
  const title = words()?.on?.() ? `${label}?` : `${label}할까요?`;
  const go = (): void => { void save(button, action, body); };
  const box = document.querySelector<HTMLElement>('[data-foms-sheet-confirm]');
  const parts = sheetParts();
  if (box && parts) {
    if (box.hidden) parts.confirm({ title, yes: label, no: '닫기', opener: button, go });
  } else if (window.confirm(title)) go();
}
