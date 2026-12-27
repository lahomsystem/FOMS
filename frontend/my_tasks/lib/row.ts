/** 내 일정의 고객 줄. 단계 이름은 머리 줄에 한 번만 적고, 줄마다 단계의 상태만 칸으로 보인다. 휴대폰과 PC 가 같이 쓴다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { orderNo } from './parts';
import { dayLeft, dayText } from './text';
import { isLate, shortDay, STEP_WORDS } from './track';
import type { Build, Step } from './types';

type Look = 'is-done' | 'is-now' | 'is-today' | 'is-late' | 'is-todo';

/** 단계 칸 하나: 색 · 화면을 읽어 주는 말 · 칸에 적는 글. */
type Cell = [look: Look, spoken: string, shown: Html | string];

const HEAD = html`<div class="mytask-cols mytask-cols-head" aria-hidden="true">
  <span>시공일</span><span>고객</span><span>실측</span><span>도면</span><span>컨펌</span><span>생산</span></div>`;

/** 지금 단계의 글. 실측은 가기로 한 날을, 나머지는 끝나야 하는 날을 적는다. */
function nowCell({ key, day, by, late }: Step, today: string): Cell {
  if (late) return ['is-late', `${late}일 늦음`, html`${late}일<br>늦음`];
  if (key === 'measure') return ['is-now', shortDay(day) || '미정', shortDay(day) || '미정'];
  if (by === today) return ['is-today', '오늘까지', html`오늘<br>까지`];
  return by > today ? ['is-now', `${shortDay(by)}까지`, html`${shortDay(by)}<br>까지`] : ['is-now', '하는 중', '하는 중'];
}

function cellOf(step: Step, today: string): Cell {
  if (step.state === 'now') return nowCell(step, today);
  return step.state === 'done' ? ['is-done', '끝남', '✓'] : ['is-todo', '아직', ''];
}

function stepCell(step: Step, today: string): Html {
  const [look, spoken, shown] = cellOf(step, today);
  return html`<span class="mytask-cell ${look}" role="img" aria-label="${STEP_WORDS[step.key]} ${spoken}"><em>${shown}</em></span>`;
}

/** 줄에서 늘 보이는 것. 시공은 왼쪽 시공일이 대신하므로 칸을 두지 않고, 받을 잔금이 있으면 제품 자리에 적는다. */
function face({ due, name, item, balance, steps }: Build, today: string): Html {
  return html`<span class="mytask-when"><b>${due ? dayLeft(due, today) : '미정'}</b>${due ? html`<small>${dayText(due)}</small>` : NOTHING}</span>
    <span class="mytask-name"><b>${name}</b><small>${balance ? html`<strong>잔금 ${balance}</strong>` : item}</small></span>
    ${steps.filter(({ key }) => key !== 'build').map((step) => stepCell(step, today))}`;
}

export interface Row {
  build: Build;
  isOpen: boolean;
  /** 줄을 누르면 펼치게 하는 표시. 휴대폰과 PC 가 다르다. */
  toggle: Html;
  /** 펼쳤을 때 보일 것. */
  body: () => Html;
}

export function buildKey({ id }: Build): string {
  return `build:${id}`;
}

function buildRow({ build, isOpen, toggle, body }: Row, today: string): Html {
  return html`<div class="mytask-build${isLate(build) ? ' is-late' : ''}${isOpen ? ' is-open' : ''}" data-mytask-key="${buildKey(build)}">
    <button type="button" class="mytask-cols mytask-face" ${toggle} aria-expanded="${String(isOpen)}">${face(build, today)}</button>
    ${isOpen ? html`<div class="mytask-open">${body()}</div>` : NOTHING}
  </div>`;
}

export function buildTable(rows: readonly Row[], today: string): Html {
  return html`<div class="mytask-table">${HEAD}${rows.map((row) => buildRow(row, today))}</div>`;
}

/** 펼친 줄의 첫 글: 제품 · 주소 · 주문 번호. */
export function placeText({ id, item, address }: Build): Html {
  return html`<span class="mytask-place">${[item, address].filter(Boolean).join(' · ')} ${orderNo(id)}</span>`;
}
