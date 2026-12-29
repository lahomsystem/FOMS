/** 휴대폰 창과 PC 서랍이 똑같이 그리는 조각. */
import { html, NOTHING, type Html } from '../../shell/html';
import { orderAddress } from './links';
import { dayAndLeft, dayText, waitingDue, waitingText } from './text';
import type { Build, Payment, ScheduleRow, Tag, Unowned, Unplanned, Waiting } from './types';

/** 누를 수 있는 일이 없는 줄에 단추 대신 적는 글. */
export const NOT_MINE = '지정된 주문 담당자만 처리할 수 있습니다.';
/** AS 도면은 담당을 가리지 않으므로, 단추가 없으면 보기만 하는 계정이다. */
export const ONLY_LOOKS = '보기만 할 수 있는 계정이라 처리할 수 없습니다.';

export const NO_HOLD_RIGHT = '보류를 바꿀 권한이 없습니다.';

const SLOW_DAYS = 2;

const CHIPS: Record<Tag[0], string> = { risk: 'mytask-chip--risk', warn: 'mytask-chip--warn' };

export function orderNo(id: number): Html {
  return html`<span class="mytask-no">#${id}</span>`;
}

export function tagChip(tag?: Tag): Html {
  return tag ? html`<span class="mytask-chip ${CHIPS[tag[0]]}">${tag[1]}</span>` : NOTHING;
}

/** 보류 창을 여는 표시. 창은 주문 보류 쪽이 띄우고, 저장하면 목록만 다시 받는다. */
export function holdOpener(what: 'more' | 'free', id: number): Html {
  return html`data-hold-do="${what}" data-order-id="${id}" data-hold-keeps-page`;
}

/** AS 방문일은 CS팀이 잡으므로 여기서는 미정이라고만 적는다. */
export const NO_VISIT_DAY = html`<span class="mytask-none">방문일 미정</span>`;

/** 시공일이 없는 줄의 날짜 칸. */
export function dateBox({ id, name }: Build, today: string): Html {
  return html`<label class="mytask-date">
    <span>시공일</span>
    <input type="date" class="form-control form-control-sm erp-dashboard-date-input" min="${today}" max="9999-12-31"
      data-mytask-date data-mytask-id="${id}" aria-label="${name} 시공일">
  </label>`;
}

/** 접어 두는 한 줄. 누르면 어느 주문인지 펼친다. `opened` 에는 펼쳐 둔 줄의 이름이 들어 있다. */
function foldBox(name: string, title: Html, rows: readonly Html[], opened: ReadonlySet<string>): Html {
  const isOpen = opened.has(name);
  return html`<div class="mytask-fold">
    <button type="button" class="mytask-fold-btn" data-mytask-fold="${name}" aria-expanded="${String(isOpen)}">
      <span>${title}</span>
      <i class="fas fa-chevron-${isOpen ? 'up' : 'down'}" aria-hidden="true"></i>
    </button>
    ${isOpen ? html`<ul>${rows}</ul>` : NOTHING}
  </div>`;
}

/** 다시 받다가 실패했을 때 앞서 받은 목록 위에 두는 줄. `retry` 는 휴대폰과 PC 가 각자 쓰는 단추다. */
export function staleLine(retry: Html): Html {
  return html`<div class="mytask-stale" role="status"><span>새 목록을 불러오지 못했습니다. 앞서 받은 목록입니다.</span>${retry}</div>`;
}

export function workingBox(rows: readonly Waiting[], opened: ReadonlySet<string>): Html {
  if (!rows.length) return NOTHING;
  const slow = rows.filter(({ days }) => days !== null && days >= SLOW_DAYS).length;
  const title = html`도면팀 작업 중 <b>${rows.length}건</b>${slow ? ` · 이틀 넘음 ${slow}건` : ''}`;
  const list = rows.map((row) => html`<li>
    <b>${row.name}</b> ${orderNo(row.id)}<span class="mytask-fold-end">${[waitingDue(row), waitingText(row)].filter(Boolean).join(' · ')}</span>
  </li>`);
  return foldBox('working', title, list, opened);
}

/** 접어 둔 줄 안의 주문 하나. 누르면 주문이 열린다. */
function orderLine(id: number, name: string, end: string, on: 'phone' | 'desk'): Html {
  return html`<li><a href="${orderAddress(id, on)}">
    <b>${name}</b> ${orderNo(id)}<span class="mytask-fold-end">${end}</span>
  </a></li>`;
}

/** 관리자에게만 보이는, 챙길 담당이 없는 주문. 주문을 열어 담당을 넣으면 그 사람 목록으로 옮겨 간다. */
export function unownedBox(rows: readonly Unowned[], today: string, opened: ReadonlySet<string>, on: 'phone' | 'desk'): Html {
  if (!rows.length) return NOTHING;
  const late = rows.filter(({ due }) => due && due < today).length;
  const title = html`담당 없는 주문 <b>${rows.length}건</b>${late ? ` · 시공일 지남 ${late}건` : ''}`;
  const list = rows.map(({ id, name, manager, due }) => {
    const day = due ? `시공 ${dayAndLeft(due, today)}` : '시공일 미정';
    return orderLine(id, name, manager ? `${manager} · ${day}` : day, on);
  });
  return foldBox('unowned', title, list, opened);
}

/** 시공일이 지났는데 [시공 완료]를 안 누른 주문. */
export function lateBox(rows: readonly ScheduleRow[], opened: ReadonlySet<string>, on: 'phone' | 'desk'): Html {
  if (!rows.length) return NOTHING;
  const list = rows.map(({ id, name, date, tags }) => {
    const left = tags.map(([, text]) => text);
    return orderLine(id, name, [`시공 ${dayText(date)}`, ...left].join(' · '), on);
  });
  return foldBox('late', html`시공일 지남 · 시공 완료 전 <b>${rows.length}건</b>`, list, opened);
}

/** 시공은 끝났는데 잔금이 남은 주문. */
export function unpaidBox(rows: readonly Payment[], opened: ReadonlySet<string>, on: 'phone' | 'desk'): Html {
  if (!rows.length) return NOTHING;
  const list = rows.map(({ id, name, due, amount }) => orderLine(id, name, `시공 ${dayText(due)} · ${amount}`, on));
  return foldBox('unpaid', html`잔금 미수 · 시공 끝남 <b>${rows.length}건</b>`, list, opened);
}

/** 실측한 지 한 달이 넘도록 시공일이 없는 주문. */
export function unplannedBox(rows: readonly Unplanned[], opened: ReadonlySet<string>, on: 'phone' | 'desk'): Html {
  if (!rows.length) return NOTHING;
  const list = rows.map(({ id, name, measured }) => orderLine(id, name, measured && `실측 ${dayText(measured)}`, on));
  return foldBox('unplanned', html`시공일 미정 · 실측한 지 한 달 넘음 <b>${rows.length}건</b>`, list, opened);
}
