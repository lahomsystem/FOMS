/** 시안: 낮은 고객 줄 두 가지. 1 = 표로 세우기, 2 = 단계를 한 줄 글로. */
import { html, NOTHING, type Html } from '../../shell/html';
import { orderNo, tagChip } from './parts';
import { dayLeft, dayText } from './text';
import type { Build, Step, StepKey } from './types';

export function variant(): number { return (window as unknown as { __variant?: number }).__variant ?? 0; }

const WORDS: Record<StepKey, string> = { measure: '실측', drawing: '도면', confirm: '고객컨펌', production: '생산', build: '시공' };
const short = (iso: string): string => (iso ? `${Number(iso.slice(5, 7))}/${Number(iso.slice(8, 10))}` : '');

function cell(step: Step, today: string): Html {
  const { key, state, day, by, late } = step;
  if (state === 'done') return html`<span class="slim-c is-done" aria-label="${WORDS[key]} 끝남">✓</span>`;
  if (state === 'todo') return html`<span class="slim-c is-todo" aria-label="${WORDS[key]} 아직"></span>`;
  if (late) return html`<span class="slim-c is-late"><em>${late}일<br>늦음</em></span>`;
  if (key === 'measure') return html`<span class="slim-c is-now"><em>${short(day) || '미정'}</em></span>`;
  if (by === today) return html`<span class="slim-c is-today"><em>오늘<br>까지</em></span>`;
  return html`<span class="slim-c is-now"><em>${by && by > today ? html`${short(by)}<br>까지` : '하는 중'}</em></span>`;
}

export const slimHead: Html = html`<div class="slim-head" aria-hidden="true"><span>시공일</span><span>고객</span><span>실측</span><span>도면</span><span>컨펌</span><span>생산</span></div>`;

function word(step: Step, today: string): Html {
  const { key, state, by, day, late } = step;
  const kind = late ? 'late' : state === 'now' && by === today && key !== 'measure' ? 'today' : state;
  let more = '';
  if (late) more = ` ${late}일 늦음`;
  else if (state === 'now' && key === 'measure') more = ` ${short(day) || '미정'}`;
  else if (state === 'now' && by) more = by === today ? ' 오늘까지' : by > today ? ` ${short(by)}까지` : '';
  return html`<span class="slim-w is-${kind}">${state === 'done' ? '✓' : ''}${WORDS[key]}${more}</span>`;
}

/** 줄의 겉(누르는 단추 안에 들어갈 것). */
export function slimMain(row: Build, today: string): Html {
  const { due, name, item, balance, steps } = row;
  const left = due ? html`<b>${dayLeft(due, today)}</b><small>${dayText(due)}</small>` : html`<b>미정</b>`;
  if (variant() === 1) {
    return html`<span class="slim-day">${left}</span>
      <span class="slim-who"><b>${name}</b><small>${balance ? html`<u>잔금 ${balance}</u>` : item}</small></span>
      ${steps.filter(({ key }) => key !== 'build').map((step) => cell(step, today))}`;
  }
  return html`<span class="slim-l1"><span class="slim-day">${left}</span><b class="slim-name">${name}</b><small class="slim-item">${item}</small>${
    balance ? tagChip([row.soon ? 'risk' : 'warn', `잔금 ${balance}`]) : NOTHING}</span>
    <span class="slim-l2">${steps.map((step) => word(step, today))}</span>`;
}

export function slimMore(row: Build): Html {
  return html`<span class="slim-more">${[row.item, row.address].filter(Boolean).join(' · ')} ${orderNo(row.id)}</span>`;
}
