/** 안 됨으로 보내기 전에 까닭을 적는 창. */
import type { Html } from '../../shell/html';
import { html } from '../../shell/html';
import type { DayoffRequest } from './data';
import { plainDates } from './words';

export function rejectSheet(request: DayoffRequest): Html {
  return html`
    <div class="fdo-dim" data-fdo-reject-close></div>
    <div class="fdo-sheet fdo-sheet--short" role="dialog" aria-modal="true" aria-label="안 됨으로 보내기">
      <div class="fdo-grab"></div>
      <p class="fdo-sh-t"><span>${request.worker_name} · ${plainDates(request)} 안 됨</span></p>
      <div class="fdo-label">까닭(기사님께 보입니다)</div>
      <input class="fdo-memo" type="text" maxlength="200" data-fdo-reason aria-label="까닭" placeholder="까닭을 한 줄 적어 주세요">
      <div class="fdo-chips">
        <button type="button" class="fdo-pill" data-fdo-chip>그날 시공이 많습니다</button>
        <button type="button" class="fdo-pill" data-fdo-chip>이미 쉬는 기사님이 많습니다</button>
      </div>
      <button type="button" class="fdo-btn fdo-btn--send-no" data-fdo-send-reject="${request.id}">안 됨으로 보내기</button>
    </div>`;
}

export function reasonBox(button: Element): HTMLInputElement | null {
  return button.closest('[data-fdo-layer]')?.querySelector<HTMLInputElement>('[data-fdo-reason]') ?? null;
}

/** 자주 쓰는 까닭을 눌러 입력칸에 넣는다. 이어서 고쳐 쓸 수 있다. */
export function useReadyReason(chip: Element): void {
  const box = reasonBox(chip);
  if (!box) return;
  box.value = chip.textContent ?? '';
  box.focus();
}
