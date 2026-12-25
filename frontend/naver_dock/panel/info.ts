/** 받는 사람 · 결제 · 쿠폰 · 배송메모. */

import type { Dock } from '../dock';
import { button, el, formatAmount } from '../lib/dom';

interface Fact {
  name: string;
  text: string;
  canCopy?: boolean;
  className?: string;
}

/** 거부된 반품은 주문도 결제도 살아 있으므로 경고로 그리지 않는다. */
function buildClaim(dock: Dock): HTMLElement {
  const className = 'naver-dock-claim' + (dock.claimMoneyBack ? '' : ' naver-dock-claim--settled');
  return el('div', className, (dock.claimMoneyBack ? '⚠ 네이버 ' : '네이버 ') + dock.claimLabel);
}

function buildWho(dock: Dock): HTMLElement {
  const who = el('div', 'naver-dock-who');
  who.appendChild(el('span', 'naver-dock-who-name', `수취인 ${dock.recipientName}`));
  if (dock.ordererDiffers) who.appendChild(el('span', 'naver-dock-who-diff', `주문자 다름 · ${dock.ordererName}`));
  return who;
}

/** 쿠폰을 안 썼어도 적는다. 줄이 없으면 안 쓴 것인지 모르는 것인지 알 수 없다. */
function couponFact(dock: Dock): Fact {
  if (!dock.couponCount) return { name: '쿠폰', text: '사용 안 함' };
  const burden = dock.couponSellerBurden ? `(판매자 부담 ${formatAmount(dock.couponSellerBurden)})` : '(전액 네이버 부담)';
  return { name: '쿠폰', text: `${dock.couponCount}장 −${formatAmount(dock.couponDiscount)} ${burden}` };
}

/** 추가결제는 출고가에 더할 돈이고, 재결제는 환불한 뒤 다시 받은 돈이라 더하면 두 번 센다. 그래서 줄을 나눈다. */
function extraPaymentFacts({ extraPaymentAddon: addon, extraPaymentRepay: repay }: Dock): Fact[] {
  const facts: Fact[] = [];
  if (addon.count) facts.push({ name: '추가결제', text: `${addon.count}건 · ${formatAmount(addon.total)} (반영은 수동)` });
  if (repay.count) {
    facts.push({
      name: '재결제',
      text: `${repay.count}건 · ${formatAmount(repay.total)}`
        + ' — 지금 받은 결제입니다. 옛 결제는 환불됐으니 출고가·잔금은 이 금액 기준으로 보세요(더하지 마세요)',
      className: 'naver-dock-fact-warn',
    });
  }
  return facts;
}

function factsOf(dock: Dock): Fact[] {
  const facts: Fact[] = [];
  if (dock.recipientTel2) facts.push({ name: '보조 연락처', text: dock.recipientTel2, canCopy: true });
  if (dock.paidAt || dock.payMeans) facts.push({ name: '결제', text: [dock.paidAt, dock.payMeans].filter(Boolean).join(' · ') });
  if (dock.discount) facts.push({ name: '할인', text: formatAmount(dock.discount) });
  return [...facts, couponFact(dock), ...extraPaymentFacts(dock)];
}

function buildFact(fact: Fact): HTMLElement {
  const row = el('div', 'naver-dock-fact' + (fact.className ? ` ${fact.className}` : ''));
  row.appendChild(el('span', 'naver-dock-fact-k', fact.name));
  row.appendChild(el('span', 'naver-dock-fact-v', fact.text));
  if (fact.canCopy) row.appendChild(copyButton('📋', fact.text));
  return row;
}

function copyButton(label: string, value: string): HTMLButtonElement {
  const copy = button('naver-dock-copy', label);
  copy.setAttribute('data-naver-dock-copy', value);
  return copy;
}

function buildMemo(memo: string): HTMLElement {
  const box = el('div', 'naver-dock-memo');
  const head = el('div', 'naver-dock-memo-hd', '📮 배송메모');
  head.appendChild(copyButton('📋 복사', memo));
  box.appendChild(head);
  box.appendChild(el('div', 'naver-dock-memo-body', memo));
  return box;
}

/** 보여 줄 것이 하나도 없으면 null 이다. */
export function buildInfo(dock: Dock): HTMLElement | null {
  const hasFacts = !!(dock.recipientTel2 || dock.paidAt || dock.payMeans || dock.discount
    || dock.extraPaymentCount || dock.couponCount);
  if (!dock.recipientName && !dock.shippingMemo && !dock.claimLabel && !hasFacts) return null;
  const info = el('div', 'naver-dock-info');
  if (dock.claimLabel) info.appendChild(buildClaim(dock));
  if (dock.recipientName) info.appendChild(buildWho(dock));
  for (const fact of factsOf(dock)) info.appendChild(buildFact(fact));
  if (dock.shippingMemo) info.appendChild(buildMemo(dock.shippingMemo));
  return info;
}

/** 네이버에서 받은 돈. 목록을 내려도 보이도록 목록 밖에 둔다. 낱말과 돈 글씨는 서버가 만든다. */
export function buildDepositCard(dock: Dock): HTMLElement | null {
  const hint = dock.depositHint;
  if (!hint?.relation_label || !hint.live_total_display) return null;
  const card = el('div', 'naver-dock-deposit');
  card.appendChild(el('div', 'naver-dock-deposit-hd', hint.relation_label));
  card.appendChild(el('div', 'naver-dock-deposit-won', hint.live_total_display));
  return card;
}
