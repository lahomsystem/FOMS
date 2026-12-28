/**
 * 작업을 막지 않는 쪽지(수정 요청 취소 따위). 저절로 사라지지 않고 직접 닫아야 읽음이 된다.
 * 저절로 닫히면 못 본 채 사라진다.
 */

import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { type AlertData, deepLink } from './drawing-alert-data';
import { postState } from './drawing-alert-post';

const NOTICE_STACK_ID = 'foms-drawing-notices';

function ensureNoticeStack(): HTMLElement {
  const found = document.getElementById(NOTICE_STACK_ID);
  if (found) return found;
  const stack = document.createElement('div');
  stack.id = NOTICE_STACK_ID;
  stack.className = 'foms-drawing-notices';
  document.body.appendChild(stack);
  return stack;
}

function openButton(data: AlertData): Html {
  const haud = data.notification_type === 'HAUD_CONSULT_MESSAGE'
    && String(data.deep_link_url || '').indexOf('https://desk.channel.io/') === 0;
  const href = haud ? data.deep_link_url : deepLink(data);
  if (!href) return NOTHING;
  const label = data.notification_type === 'REGIONAL_ORDER_MISSING' ? '누락 주문 보기' : (haud ? '상담 열기' : '주문 열기');
  const outside = haud ? html` target="_blank" rel="noopener"` : NOTHING;
  return html`<a class="foms-drawing-notice__btn" data-role="open" href="${href}"${outside}>${label}</a>`;
}

function markup(data: AlertData): Html {
  const who = data.created_by_name || '';
  return html`
    <p class="foms-drawing-notice__h">${data.title || '도면 수정요청 취소'}</p>
    <p class="foms-drawing-notice__m">${data.message || ''}${who ? html` <span>(${who})</span>` : NOTHING}</p>
    <div class="foms-drawing-notice__a">
      ${openButton(data)}
      <button type="button" class="foms-drawing-notice__btn foms-drawing-notice__btn--ghost" data-role="close">닫기</button>
    </div>`;
}

export function addNotice(data: AlertData, key: string): void {
  const stack = ensureNoticeStack();
  const card = document.createElement('div');
  card.className = 'foms-drawing-notice';
  setHtml(card, markup(data));
  card.addEventListener('click', (event) => {
    const target = (event.target as Element).closest<HTMLElement>('[data-role]');
    if (!target) return;
    postState(key, 'read', 'drawing-notice-read');
    if (target.dataset.role === 'close') card.remove();
  });
  stack.appendChild(card);
}
