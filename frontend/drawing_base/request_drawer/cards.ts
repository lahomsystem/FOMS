/** 서랍의 줄 카드와 묶음을 그린다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { confirmable, headHtml, isAs, okTitle, visitHtml } from './as';
import type { Filters, Group, Item } from './item';
import { dueLabel, groups, isDateChange, isLate } from './rows';

export const SOURCES: Record<string, string> = {
  urgent: '긴급', factory: '공장', sales: '영업', partner: '협력사', as: 'AS', remake: '재시공', deadline: '마감', date: '시공일',
};
const STATUSES: Record<string, string> = {
  open: '미완료', done: '반영 완료', cancel: '요청 취소됨', new: '확인 전', seen: '확인함',
};

function topHtml(it: Item): Html {
  const status = isAs(it) && it.status === 'done' ? '완료' : STATUSES[it.status];
  return html`<div class="dwrd-it-top"><span class="dwrd-src dwrd-src--${it.src}">${SOURCES[it.src] || ''}</span>
    <span class="dwrd-it-title">${it.title}</span>
    ${status ? html`<span class="dwrd-it-st"><span class="dwrd-st dwrd-st--${it.status}">${status}</span></span>` : NOTHING}</div>`;
}

/** 어느 주문을 누가 언제 보냈는지와 날짜. AS 는 시공일 대신 방문일을 적는다. */
function orderHtml(it: Item, today: string, showDue: boolean): Html {
  const customer = it.customer ? ` ${it.customer}` : '';
  const name = it.order_id != null ? html`<b>#${it.order_id}${customer}</b> · ` : NOTHING;
  const who = [it.who, it.at_text].filter(Boolean).join(' · ');
  const due = showDue && it.due ? html` · <span class="dwrd-due">${dueLabel(it, today)}</span>` : NOTHING;
  return html`<div class="dwrd-it-ord">${name}${who}${isAs(it) ? visitHtml(it) : due}</div>`;
}

function textHtml(it: Item): Html {
  if (!it.target && !it.text) return NOTHING;
  const target = it.target ? html`<span class="dwrd-target">대상: ${it.target}</span>` : NOTHING;
  return html`<div class="dwrd-it-txt">${target}${it.text || ''}</div>`;
}

function subHtml({ sub }: Item): Html {
  if (!sub || !sub[1]) return NOTHING;
  return html`<div class="dwrd-it-sub ${sub[0] === 'ok' ? 'is-ok' : 'is-note'}">${sub[1]}</div>`;
}

function actionsHtml(it: Item): Html {
  const ok = isLate(it) || confirmable(it) || isDateChange(it)
    ? html`<button type="button" class="dwrd-ab dwrd-ab--ok" data-dwrd-dismiss="${it.id}" title="${okTitle(it)}">확인</button>`
    : NOTHING;
  return html`<div class="dwrd-it-acts">
    <button type="button" class="dwrd-ab dwrd-ab--open" data-dwrd-open="${it.id}">작업실에서 열기 →</button>${ok}</div>`;
}

function penHtml({ pen }: Item): Html | null {
  if (!pen || !pen.url) return null;
  const name = `펜 기록${pen.by ? ` · ${pen.by}` : ''}`;
  return html`<a class="dwrd-pen" href="${pen.url}" target="_blank" rel="noopener" title="${name} 크게 보기">
    <div class="dwrd-pen-thumb"><img src="${pen.thumb || pen.url}" alt="${name}" loading="lazy"></div>
    <span class="dwrd-pen-tag">펜 기록</span><div class="dwrd-pen-nm">${name}</div></a>`;
}

function card(it: Item, today: string, showDue = false): Html {
  const pen = penHtml(it);
  const main = html`<div class="dwrd-it-main">
    ${topHtml(it)}${orderHtml(it, today, showDue)}${textHtml(it)}${subHtml(it)}${actionsHtml(it)}</div>`;
  return html`<div class="dwrd-it${it.unseen ? ' is-unseen' : ''}" data-dwrd-item="${it.id}">
    ${pen ? html`<div class="dwrd-it-row">${main}${pen}</div>` : main}</div>`;
}

function sectionHead({ kind, items }: Group, today: string): Html {
  if (kind === 'as-done') return NOTHING;
  if (kind === 'late') return html`<div class="dwrd-sec dwrd-sec--late">시공일 지남</div>`;
  return html`<div class="dwrd-sec">${kind === 'due' ? dueLabel(items[0]!, today) : '시공일 미정'}</div>`;
}

function groupHtml(group: Group, today: string): Html {
  const { kind, items } = group;
  const cards = items.map((it) => card(it, today, kind === 'date' || kind === 'urgent' || kind === 'late'));
  if (kind === 'date') {
    return html`<div class="dwrd-date-box"><div class="dwrd-date-head">시공일 변경 ${items.length}건</div>${cards}</div>`;
  }
  if (kind === 'urgent') {
    return html`<div class="dwrd-urgent-box"><div class="dwrd-ub-head">⚠ 긴급 ${items.length}건 — 먼저 봐 주세요</div>${cards}</div>`;
  }
  if (kind === 'as') return html`<div class="dwrd-as-box">${headHtml(items)}${cards}</div>`;
  return html`${sectionHead(group, today)}${cards}`;
}

export function listHtml(items: Item[], filters: Filters, today: string): Html {
  const made = groups(items, filters);
  if (!made.length) return html`<div class="dwrd-empty">볼 요청 · 알림이 없어요.</div>`;
  return html`${made.map((group) => groupHtml(group, today))}`;
}
