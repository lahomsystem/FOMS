/** 서랍의 '할 일': AS 도면 확인 · 고객 컨펌 · 잔금 · 보류 확인 · 시공비 문의 · 도면팀 작업 중. */
import { html, NOTHING, type Html } from '../../shell/html';
import { orderAddress } from '../lib/links';
import { holdOpener, NO_HOLD_RIGHT, NOT_MINE, ONLY_LOOKS, workingBox } from '../lib/parts';
import { cameText, confirmBadge, dayAndLeft, dayLeft, holdWhy, isSentOnce, payAbout } from '../lib/text';
import type { AsDrawing, Confirm, DrawingFile, HoldCheck, MyTasks, PayInquiry, Payment } from '../lib/types';
import { dotted, item, who } from './item';

type Tone = 'new' | 'open' | 'late';
type ButtonTone = 'open' | 'warn' | 'ok';

interface Button {
  act: string;
  /** 이 일을 할 수 있어야 단추를 둔다. */
  needs: string;
  tone: ButtonTone;
  text: string;
}

const BADGES: Record<Tone, string> = { new: 'dwrd-st--new', open: 'dwrd-st--open', late: 'mytask-st--late' };
const BUTTONS: Record<ButtonTone, string> = { open: 'dwrd-ab--open', warn: 'mytask-ab--warn', ok: 'dwrd-ab--ok' };

const REVISE: Button = { act: 'revise', needs: 'revise', tone: 'warn', text: '수정 요청' };
const CONFIRM: Button = { act: 'confirm', needs: 'confirm', tone: 'ok', text: '고객컨펌 완료' };
const SENT: Button[] = [{ act: 'resend', needs: 'send', tone: 'open', text: '다시 보내기' }, REVISE, CONFIRM];
const UNSENT: Button[] = [REVISE, { act: 'send', needs: 'send', tone: 'open', text: '고객에게 보내기' }, CONFIRM];
const AS_BUTTONS: Button[] = [
  { act: 'as-revise', needs: 'revise', tone: 'warn', text: '수정 요청' },
  { act: 'as-confirm', needs: 'confirm', tone: 'ok', text: '확인' },
];

function badge(tone: Tone, text: string): Html {
  return text ? html`<span class="dwrd-st ${BADGES[tone]}">${text}</span>` : NOTHING;
}

/** 줄 오른쪽 작은 그림. 누르면 크게 본다. */
function picture(act: 'zoom' | 'as-zoom', id: number, name: string, files: readonly DrawingFile[]): Html {
  const first = files[0];
  if (!first) return NOTHING;
  const many = files.length > 1 ? ` ${files.length}장` : '';
  return html`<button type="button" class="dwrd-pen mytask-pen" data-mytask-act="${act}" data-mytask-id="${id}"
    aria-label="${name} 도면${many} 크게 보기"><span class="dwrd-pen-thumb mytask-pen-thumb"><img src="${first.thumb}" alt=""></span></button>`;
}

export function orderLink(id: number, isAs = false): Html {
  return html`<a class="dwrd-ab dwrd-ab--open mytask-desk-order" href="${orderAddress(id, 'desk', isAs)}">주문 열기</a>`;
}

function buttons(id: number, list: readonly Button[], can: readonly string[], whyNot: string): Html {
  if (!can.length) return html`<span class="mytask-not-mine">${whyNot}</span>`;
  const shown = list.filter(({ needs }) => can.includes(needs)).map(({ act, tone, text }) => html`<button type="button"
    class="dwrd-ab ${BUTTONS[tone]}" data-mytask-act="${act}" data-mytask-id="${id}">${text}</button>`);
  return html`${shown}`;
}

function asRow(row: AsDrawing, today: string): Html {
  const visit = row.visit ? `방문 ${dayAndLeft(row.visit, today)}` : '방문일 미정';
  return item({
    title: who(row.id, row.name),
    badge: badge('new', row.came_at ? cameText(row.came_at, today).join(' ') : ''),
    line: dotted(row.round, html`<span class="dwrd-visit">${visit}</span>`),
    text: row.what,
    picture: picture('as-zoom', row.id, row.name, row.files),
    actions: html`${orderLink(row.id, true)}${buttons(row.id, AS_BUTTONS, row.can, ONLY_LOOKS)}`,
  });
}

function confirmButtons(row: Confirm): Html {
  return buttons(row.id, isSentOnce(row) ? SENT : UNSENT, row.can, NOT_MINE);
}

/** 내 일정에서 고객 컨펌을 기다리는 줄에 붙이는 작은 그림과 단추. */
export function confirmTools(row: Confirm): { picture: Html; buttons: Html } {
  return { picture: picture('zoom', row.id, row.name, row.files), buttons: confirmButtons(row) };
}

function dueDay(due: string, today: string): Html {
  return html`<span class="dwrd-due">${due ? `시공 ${dayAndLeft(due, today)}` : '시공일 미정'}</span>`;
}

function confirmRow(row: Confirm, today: string): Html {
  return item({
    title: who(row.id, row.name),
    badge: badge(row.late ? 'late' : 'new', confirmBadge(row)),
    line: dotted(row.round, dueDay(row.due, today)),
    text: row.sub,
    picture: picture('zoom', row.id, row.name, row.files),
    actions: html`${orderLink(row.id)}${confirmButtons(row)}`,
  });
}

function paymentRow(row: Payment, today: string): Html {
  const due = row.due ? html`<span class="dwrd-due">시공 ${dayAndLeft(row.due, today)}</span>` : '';
  return item({
    title: who(row.id, row.name),
    badge: badge('open', `잔금 ${row.amount}`),
    line: dotted(due, row.item, row.phone),
    actions: orderLink(row.id),
  });
}

const holdButtons = ({ id }: HoldCheck): Html => html`<button type="button" class="dwrd-ab ${BUTTONS.open}" ${holdOpener('more', id)}>더 기다리기</button>
  <button type="button" class="dwrd-ab ${BUTTONS.ok}" ${holdOpener('free', id)}>보류 풀기</button>`;

function holdRow(row: HoldCheck, today: string): Html {
  return item({
    title: who(row.id, row.name),
    badge: badge(row.late ? 'late' : 'new', row.late ? `확인일 ${dayLeft(row.check_date, today)}` : '오늘 확인'),
    line: dotted(dueDay(row.due, today), row.item, row.phone),
    text: [holdWhy(row), row.memo].filter(Boolean).join(' · '),
    actions: html`${orderLink(row.id)}${row.can ? holdButtons(row) : html`<span class="mytask-not-mine">${NO_HOLD_RIGHT}</span>`}`,
  });
}

function payInquiryRow(row: PayInquiry, today: string): Html {
  return item({
    title: html`${row.worker} 기사님`,
    badge: badge('new', cameText(row.came_at, today).join(' ')),
    line: dotted(row.reason, payAbout(row)),
    text: row.message,
    actions: html`<a class="dwrd-ab ${BUTTONS.open}" href="${row.url}">답하러 가기</a>`,
  });
}

function section(title: string, rows: readonly Html[], isLate = false): Html {
  if (!rows.length) return NOTHING;
  return html`<div class="dwrd-sec ${isLate ? 'dwrd-sec--late' : ''}">${title}</div>${rows}`;
}

function asBox(rows: readonly AsDrawing[], today: string): Html {
  if (!rows.length) return NOTHING;
  return html`<div class="dwrd-as-box">
    <div class="dwrd-as-head">AS 도면 확인 ${rows.length}</div>${rows.map((row) => asRow(row, today))}
  </div>`;
}

export function todoBody(data: MyTasks, opened: ReadonlySet<string>): Html {
  const { today, as_drawings: drawings, confirms, payments, holds, pay_inquiries: asked, waiting } = data;
  const late = confirms.filter((row) => row.late).length;
  const lateHolds = holds.filter((row) => row.late).length;
  const isDone = !drawings.length && !confirms.length && !payments.length && !holds.length && !asked.length;
  return html`${section(`기사님 시공비 문의 ${asked.length}`, asked.map((row) => payInquiryRow(row, today)))}
    ${asBox(drawings, today)}
    ${section(`고객 컨펌 ${confirms.length}${late ? ` · 이틀 넘음 ${late}` : ''}`, confirms.map((row) => confirmRow(row, today)), late > 0)}
    ${section(`잔금 미수 · 시공 임박 ${payments.length}`, payments.map((row) => paymentRow(row, today)))}
    ${section(`보류 확인 ${holds.length}${lateHolds ? ` · 확인일 지남 ${lateHolds}` : ''}`, holds.map((row) => holdRow(row, today)), lateHolds > 0)}
    ${isDone ? html`<div class="dwrd-empty">할 일을 모두 마쳤습니다.</div>` : NOTHING}
    ${workingBox(waiting, opened)}`;
}
