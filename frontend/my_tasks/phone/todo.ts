/** 할 일 탭: AS 도면 확인 · 고객 컨펌 · 잔금 · 보류 확인 · 시공비 문의 · 도면팀 작업 중. */
import { html, NOTHING, type Html } from '../../shell/html';
import { orderAddress, phoneAddress } from '../lib/links';
import { openRow } from '../lib/open-row';
import { holdOpener, NO_HOLD_RIGHT, NOT_MINE, ONLY_LOOKS, orderNo, workingBox } from '../lib/parts';
import {
  asDrawingName, cameText, confirmLeft, confirmSub, dayAndLeft, dayLeft, dayText, drawingName, holdWhy, isSentOnce, payAbout, sentHow,
} from '../lib/text';
import type { AsDrawing, Confirm, DrawingFile, HoldCheck, MyTasks, PayInquiry, Payment } from '../lib/types';
import { callLink, section } from './row';

interface TodoRow {
  key: string;
  id: number;
  name: string;
  phone: string;
  isLate?: boolean;
  left: Html;
  right: string;
  sub: string;
  /** 펼쳤을 때 보일 것. */
  body: () => Html;
}

/** 단추 이름 · 색 · 그림 · 글. */
type Button = [act: string, tone: string, icon: string, text: string];

const PRIMARY = ' foms-drawing-action-bar__btn--primary';
const WARN = ' foms-drawing-action-bar__btn--warn';
const SUCCESS = ' foms-drawing-action-bar__btn--success';

const AS_BUTTONS: Record<AsDrawing['can'][number], Button> = {
  revise: ['as-revise', WARN, 'fa-pen', '수정 요청'],
  confirm: ['as-confirm', SUCCESS, 'fa-check', '확인'],
};
const SENT_BUTTONS: Record<Confirm['can'][number], Button> = {
  send: ['resend', '', 'fa-paper-plane', '다시 보내기'],
  revise: ['revise', WARN, 'fa-pen', '수정 요청'],
  confirm: ['confirm', SUCCESS, 'fa-check', '고객컨펌 완료'],
};
const UNSENT_BUTTONS: Record<Confirm['can'][number], Button> = {
  revise: ['revise', '', 'fa-undo', '수정 요청'],
  send: ['send', PRIMARY, 'fa-paper-plane', '고객에게 보내기'],
  confirm: ['confirm', '', 'fa-check', '고객컨펌 완료'],
};

function todoRow({ key, id, name, phone, isLate = false, left, right, sub, body }: TodoRow): Html {
  const isOpen = openRow() === key;
  const state = `${isLate ? ' foms-tower__field--risk is-late' : ''}${isOpen ? ' is-open' : ''}`;
  return html`<div class="foms-tower__field mytask-row${state}" data-mytask-key="${key}">
    <button type="button" class="foms-tower__field-main" data-mytask-toggle aria-expanded="${String(isOpen)}">
      <span class="foms-tower__field-time">${left}</span>
      <span class="foms-tower__field-body">
        <span class="foms-tower__field-line">
          <span class="foms-tower__field-name">${name} ${orderNo(id)}</span>
          <span class="foms-tower__field-amt">${right}</span>
        </span>
        <span class="foms-tower__field-addr">${sub}</span>
      </span>
    </button>
    ${callLink(name, phone)}
    ${isOpen ? html`<div class="mytask-open">${body()}</div>` : NOTHING}
  </div>`;
}

function picture(act: string, id: number, label: string, files: readonly DrawingFile[]): Html {
  const [first] = files;
  if (!first) return NOTHING;
  return html`<button type="button" class="mytask-pic" data-mytask-act="${act}" data-mytask-id="${id}" aria-label="${label} 크게 보기">
    <img src="${first.thumb}" alt="${label}">
    <span class="mytask-pic-hint">
      <i class="fas fa-search-plus" aria-hidden="true"></i> 크게 보기${files.length > 1 ? ` · ${files.length}장` : ''}</span>
  </button>`;
}

/** 할 수 있는 일의 단추만 그린다. 아래에 [주문 열기]가 늘 붙는다. */
function actions(id: number, buttons: readonly Button[], whyNot: string): Html {
  const list = buttons.map(([act, tone, icon, text]) => html`<button type="button"
    class="foms-drawing-action-bar__btn${tone}" data-mytask-act="${act}" data-mytask-id="${id}">
    <i class="fas ${icon}" aria-hidden="true"></i><span>${text}</span>
  </button>`);
  return html`${list.length ? html`<div class="mytask-acts">${list}</div>` : html`<p class="mytask-fact">${whyNot}</p>`}
    <a class="mytask-order" href="${orderAddress(id, 'phone')}">주문 열기 →</a>`;
}

function pick<Can extends string>(buttons: Record<Can, Button>, can: readonly Can[]): Button[] {
  return (Object.keys(buttons) as Can[]).filter((name) => can.includes(name)).map((name) => buttons[name]);
}

function asRow(row: AsDrawing, today: string): Html {
  const [day, time] = cameText(row.came_at, today);
  const drawing = asDrawingName(row.round);
  return todoRow({
    key: `as:${row.id}`, id: row.id, name: row.name, phone: row.phone,
    left: html`${day}<small>${time}</small>`,
    right: `방문 ${row.visit ? dayText(row.visit) : '미정'}`,
    sub: row.what,
    body: () => html`${picture('as-zoom', row.id, `${row.name} ${drawing}`, row.files)}
      <p class="mytask-fact"><b>${drawing}</b> · ${row.visit ? `방문 ${dayAndLeft(row.visit, today)}` : '방문일 미정'}</p>
      ${actions(row.id, pick(AS_BUTTONS, row.can), ONLY_LOOKS)}`,
  });
}

/** 내 일정에서 고객 컨펌을 기다리는 줄을 펼쳤을 때의 도면과 단추. */
export function confirmBody(row: Confirm): Html {
  const drawing = drawingName(row.round);
  const how = sentHow(row);
  return html`${picture('zoom', row.id, `${row.name} ${drawing}`, row.files)}
    <p class="mytask-fact"><b>${drawing}</b>${how ? ` · ${how}` : ''}</p>
    ${confirmActions(row)}`;
}

function confirmActions(row: Confirm): Html {
  return actions(row.id, pick(isSentOnce(row) ? SENT_BUTTONS : UNSENT_BUTTONS, row.can), NOT_MINE);
}

function confirmRow(row: Confirm, today: string): Html {
  const drawing = drawingName(row.round);
  return todoRow({
    key: `cf:${row.id}`, id: row.id, name: row.name, phone: row.phone, isLate: row.late,
    left: html`${confirmLeft(row)}`,
    right: `시공 ${row.due ? dayText(row.due) : '미정'}`,
    sub: confirmSub(row),
    body: () => html`${picture('zoom', row.id, `${row.name} ${drawing}`, row.files)}
      <p class="mytask-fact"><b>${drawing}</b> · ${row.due ? `시공 ${dayAndLeft(row.due, today)}` : '시공일 미정'}</p>
      ${confirmActions(row)}`,
  });
}

function paymentRow({ id, name, phone, amount, due, item }: Payment, today: string): Html {
  const call = phone && html`<a class="foms-drawing-action-bar__btn${PRIMARY}" href="${phoneAddress(phone)}">
    <i class="fas fa-phone" aria-hidden="true"></i><span>전화</span>
  </a>`;
  return todoRow({
    key: `pay:${id}`, id, name, phone,
    left: html`${dayLeft(due, today)}`,
    right: `잔금 ${amount}`,
    sub: `시공 ${dayText(due)} · ${item}`,
    body: () => html`<p class="mytask-fact">고객 연락 · 입금 확인이 필요합니다. 입금이 확인되면 목록에서 빠집니다.</p>
      <div class="mytask-acts">${call}<a class="foms-drawing-action-bar__btn" href="${orderAddress(id, 'phone')}">
        <i class="fas fa-file-alt" aria-hidden="true"></i><span>주문 열기</span>
      </a></div>`,
  });
}

const holdButtons = ({ id }: HoldCheck): Html => html`<div class="mytask-acts">
  <button type="button" class="foms-drawing-action-bar__btn" ${holdOpener('more', id)}>
    <i class="fas fa-clock" aria-hidden="true"></i><span>더 기다리기</span>
  </button>
  <button type="button" class="foms-drawing-action-bar__btn${SUCCESS}" ${holdOpener('free', id)}>
    <i class="fas fa-play" aria-hidden="true"></i><span>보류 풀기</span>
  </button></div>`;

function holdRow(row: HoldCheck, today: string): Html {
  return todoRow({
    key: `hold:${row.id}`, id: row.id, name: row.name, phone: row.phone, isLate: row.late,
    left: html`${dayLeft(row.check_date, today)}`,
    right: `시공 ${row.due ? dayText(row.due) : '미정'}`,
    sub: holdWhy(row),
    body: () => html`<p class="mytask-fact"><b>${dayText(row.check_date)}</b>에 다시 확인하기로 한 주문입니다.</p>
      ${row.memo ? html`<p class="mytask-fact">${row.memo}</p>` : NOTHING}
      ${row.can ? holdButtons(row) : html`<p class="mytask-fact">${NO_HOLD_RIGHT}</p>`}
      <a class="mytask-order" href="${orderAddress(row.id, 'phone')}">주문 열기 →</a>`,
  });
}

function holdSection(rows: readonly HoldCheck[], today: string): Html {
  const late = rows.filter((row) => row.late).length;
  const alert = late ? html`<b>확인일 지남 ${late}건</b> — 더 기다릴지 보류를 풀지 골라 주세요` : NOTHING;
  return section(`보류 확인 ${rows.length}건`, '확인일 빠른 순', alert, rows.map((row) => holdRow(row, today)));
}

function confirmSection(rows: readonly Confirm[], today: string): Html {
  const late = rows.filter((row) => row.late).length;
  const alert = late ? html`<b>늦음 ${late}건</b> — 이틀 넘게 컨펌이 안 끝났습니다` : NOTHING;
  return section(`고객 컨펌 ${rows.length}건`, '시공일 빠른 순', alert, rows.map((row) => confirmRow(row, today)));
}

/** 답은 시공비 화면에서 적는다. 그래서 펼치지 않고, 누르면 바로 그 시공비 줄로 간다. */
function payInquiryRow(row: PayInquiry, today: string): Html {
  const [day, time] = cameText(row.came_at, today);
  return html`<div class="foms-tower__field mytask-row">
    <a class="foms-tower__field-main mytask-go" href="${row.url}">
      <span class="foms-tower__field-time">${day}<small>${time}</small></span>
      <span class="foms-tower__field-body">
        <span class="foms-tower__field-line">
          <span class="foms-tower__field-name">${row.worker} 기사님</span>
          <span class="foms-tower__field-amt">${row.reason}</span>
        </span>
        <span class="foms-tower__field-addr">${[payAbout(row), row.message].filter(Boolean).join(' · ')}</span>
      </span>
    </a>
  </div>`;
}

export function todoList({
  today, as_drawings: drawings, confirms, payments, holds, pay_inquiries: asked, waiting,
}: MyTasks, opened: ReadonlySet<string>): Html {
  const isDone = !drawings.length && !confirms.length && !payments.length && !holds.length && !asked.length;
  return html`${asked.length
    ? section(`기사님 시공비 문의 ${asked.length}건`, '먼저 온 순', NOTHING, asked.map((row) => payInquiryRow(row, today))) : NOTHING}
    ${drawings.length
    ? section(`AS 도면 확인 ${drawings.length}건`, '방문일 빠른 순', NOTHING, drawings.map((row) => asRow(row, today))) : NOTHING}
    ${confirms.length ? confirmSection(confirms, today) : NOTHING}
    ${payments.length
      ? section(`잔금 미수 · 시공 임박 ${payments.length}건`, '', NOTHING, payments.map((row) => paymentRow(row, today))) : NOTHING}
    ${holds.length ? holdSection(holds, today) : NOTHING}
    ${isDone ? html`<div class="foms-tower__empty foms-tower__empty--ok">✓ 할 일을 모두 마쳤습니다.</div>` : NOTHING}
    ${workingBox(waiting, opened)}`;
}
