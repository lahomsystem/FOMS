/** 예약금 옆의 쿠폰 그림과 한 줄 글, 눌렀을 때의 내역. 낱말과 돈 글씨와 색은 서버가 정한다. */

import { html, setHtml } from '../shell/html';
import { readBootstrap } from './dock';
import { button, el } from './lib/dom';
import type { CouponView } from './types';

/** 우리가 낸 몫이 있다 · 네이버가 냈다 · 모른다. */
const TONES = ['ours', 'naver', 'unknown'];

const ticket = (mark: string) => html`<svg viewBox="0 0 40 40" aria-hidden="true" focusable="false">
  <path fill="currentColor" d="M5 11h30a2 2 0 0 1 2 2v4a3 3 0 0 0 0 6v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4a3 3 0 0 0 0-6v-4a2 2 0 0 1 2-2z"/>
  <path stroke="#fff" stroke-width="1.6" stroke-dasharray="2.5 2.5" fill="none" d="M14 13v14"/>
  <text x="25" y="25" text-anchor="middle" font-size="13" font-weight="700" fill="#fff">${mark}</text></svg>`;

function fillBox(box: HTMLElement, view: CouponView): void {
  box.textContent = '';
  box.appendChild(el('div', 'erp-coupon-box__title', view.title || '쿠폰 내역'));
  for (const row of view.rows || []) {
    const item = el('div', 'erp-coupon-box__row');
    item.appendChild(el('span', 'erp-coupon-box__label', row.label));
    item.appendChild(el('span', 'erp-coupon-box__amount', row.amount));
    item.appendChild(el('span', 'erp-coupon-box__who', row.who));
    box.appendChild(item);
  }
  if (view.note) box.appendChild(el('div', 'erp-coupon-box__note', view.note));
  for (const [name, amount] of [['쿠폰 합계', view.total], ['우리가 낸 몫', view.ours]]) {
    if (!amount) continue;
    const sum = el('div', 'erp-coupon-box__sum');
    sum.appendChild(el('span', '', name));
    sum.appendChild(el('span', 'erp-coupon-box__amount', amount));
    box.appendChild(sum);
  }
}

/** 쿠폰을 쓰지 않은 주문이면 아무것도 그리지 않는다. */
export function showCoupon(): void {
  const icon = document.getElementById('erp-coupon-icon');
  const line = document.getElementById('erp-coupon-line');
  const box = document.getElementById('erp-coupon-box');
  if (!icon || !line || !box || icon.dataset.couponBound === '1') return;
  const view = readBootstrap()?.coupon_view;
  if (!view || !TONES.includes(view.tone)) return;
  icon.dataset.couponBound = '1';
  const tone = `erp-coupon--${view.tone}`;

  setHtml(icon, ticket(view.tone === 'unknown' ? '?' : '%'));
  icon.classList.add(tone);
  icon.hidden = false;
  const phoneRow = icon.closest<HTMLElement>('.erp-coupon-row');
  if (phoneRow) phoneRow.hidden = false;

  const more = button(`erp-coupon-line__btn ${tone}`, view.line);
  more.setAttribute('aria-controls', 'erp-coupon-box');
  line.textContent = '';
  line.appendChild(more);
  line.hidden = false;

  box.classList.add(tone);
  fillBox(box, view);
  const setOpen = (open: boolean): void => {
    box.hidden = !open;
    for (const opener of [icon, more]) opener.setAttribute('aria-expanded', String(open));
  };
  setOpen(false);
  for (const opener of [icon, more]) opener.addEventListener('click', () => setOpen(!!box.hidden));
}
