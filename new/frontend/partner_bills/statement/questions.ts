/** 협력사가 금액을 물은 글과 우리 답. */
import { el, part } from '../lib/dom';
import { act, button, input, status, type Page } from './page';
import type { Question } from './types';

export function drawQuestions(page: Page): void {
  const questions = page.stmt.questions || [];
  const box = part(page.root, '[data-pse-questions]');
  box.textContent = '';
  box.hidden = !questions.length;
  if (box.hidden) return;
  box.appendChild(el('h2', 'h6', '협력사 금액 문의'));
  questions.forEach(function (q) { box.appendChild(questionRow(page, q)); });
}

function questionRow(page: Page, q: Question): HTMLElement {
  const item = el('div', 'foms-pse__question');
  item.appendChild(el('div', 'small text-muted', q.line + ' · ' + q.asked_by + ' · ' + q.asked_at));
  item.appendChild(el('div', null, q.text));
  const reply = input('foms-pse__reason', q.answer, '문의 답');
  reply.placeholder = '답 (협력사에게 보임)';
  item.appendChild(reply);
  item.appendChild(button(q.answer ? '답 고치기' : '답 보내기', '', async function () {
    if (await act(page, '/questions/' + q.id + '/answer', { text: reply.value })) status(page, '답을 보냈습니다.');
  }));
  return item;
}
