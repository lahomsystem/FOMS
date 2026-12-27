/** 태블릿 상세의 'AI 제안' 상자. 상자는 서버가 그리고 여기서는 승인과 거절을 보낸다. */

import { type Answer, API, kept, postJson } from './graft-cells-data';
import { all, scanSoon } from './graft-cells-paint';

type Button = HTMLElement & { disabled?: boolean };

function boxStatus(box: Element, text: string | null | undefined, isError: boolean): void {
  const line = box.querySelector('[data-graft-status]');
  if (!line) return;
  line.textContent = text || '';
  line.classList.toggle('is-error', !!isError);
}

const proposalUrl = (box: Element, act: string): string => `${API}/proposals/${box.getAttribute('data-graft-box')}/${act}`;

/** 결정이 끝난 상자는 단추를 거두고, 그 주문의 칩을 다시 묻는다. */
function settled(box: Element, text: string | null): void {
  all('[data-graft-act], .foms-graft-box__acts a', box).forEach((button) => { button.hidden = true; });
  const reasons = box.querySelector<HTMLElement>('[data-graft-reasons]');
  if (reasons) reasons.hidden = true;
  boxStatus(box, text, false);
  all('[data-graft-slot][data-graft-done]').forEach((node) => {
    const item = kept.known[node.getAttribute('data-graft-slot') as string];
    if (item && String(item.id) === box.getAttribute('data-graft-box')) node.hidden = true;
  });
  kept.badge = null;
  kept.badgeAsk = null;
  scanSoon();
}

function approveRefused(box: Element, button: Button, answer: Answer): void {
  const code = answer.data && answer.data.code;
  if (code === 'ACTION_BASE_CHANGED') {
    button.hidden = true;
    boxStatus(box, '제안 뒤 주문이 바뀌었어요 — 다시 봐 주세요', true);
    return;
  }
  if (code === 'ACTION_NOT_OPEN') {
    settled(box, answer.error);
    return;
  }
  boxStatus(box, (answer.data && answer.data.reason) || answer.error, true);
}

async function approve(box: Element, button: Button): Promise<void> {
  const base = box.getAttribute('data-graft-base');
  button.disabled = true;
  boxStatus(box, '승인하는 중…', false);
  const answer = await postJson(proposalUrl(box, 'approve'), { base_version: /^\d+$/.test(base || '') ? Number(base) : null });
  button.disabled = false;
  if (answer.ok) settled(box, (answer.data && answer.data.message) || '승인했어요 — 실행됐어요.');
  else approveRefused(box, button, answer);
}

async function reject(box: Element, button: Button): Promise<void> {
  button.disabled = true;
  const answer = await postJson(proposalUrl(box, 'reject'), { code: button.getAttribute('data-graft-code') });
  button.disabled = false;
  if (answer.ok) {
    settled(box, '거절했어요 — 같은 제안은 다시 오지 않아요.');
    return;
  }
  boxStatus(box, answer.error, true);
}

export function onBoxClick(event: Event): void {
  const target = event.target as Element | null;
  const button = target && target.closest ? target.closest<Button>('[data-graft-act]') : null;
  const box = button ? button.closest('[data-graft-box]') : null;
  if (!button || !box || button.disabled) return;
  // 상세 시트나 줄 누름으로 번지지 않게 한다.
  event.preventDefault();
  event.stopPropagation();
  const act = button.getAttribute('data-graft-act');
  if (act === 'approve') approve(box, button);
  else if (act === 'reject') reject(box, button);
  else if (act === 'reject-open') {
    const reasons = box.querySelector<HTMLElement>('[data-graft-reasons]');
    if (reasons) reasons.hidden = !reasons.hidden;
    button.setAttribute('aria-expanded', reasons && !reasons.hidden ? 'true' : 'false');
  }
}
