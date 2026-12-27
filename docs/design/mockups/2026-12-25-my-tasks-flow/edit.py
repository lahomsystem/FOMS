import io,os
B=os.path.dirname(os.path.abspath(__file__))+'/frontend/my_tasks/'
def sub(f,*prs):
    s=io.open(B+f,encoding='utf-8',newline='').read().replace('\r\n','\n')
    for a,b in prs:
        assert s.count(a)==1,(f,a[:70],s.count(a)); s=s.replace(a,b)
    io.open(B+f,'w',encoding='utf-8',newline='').write(s)
def new(f,s): io.open(B+f,'w',encoding='utf-8',newline='').write(s)
sub('lib/types.ts',('export interface MyTasks {\n','''/** 단계 하나: 실측 · 도면 · 고객컨펌 · 생산 · 시공. */
export interface Step {
  key: 'measure' | 'drawing' | 'confirm' | 'production' | 'build';
  state: 'done' | 'now' | 'todo';
  /** 끝난 단계는 끝난 날, 실측과 시공은 가기로 한 날. */
  day: string;
  /** 시공일에 맞추려면 끝나야 하는 날. */
  by: string;
  /** 며칠 늦었는지. */
  late: number;
  /** 누가 했는지. */
  who: string;
  /** 지금 무엇을 하고 있는지. */
  note: string;
}

/** 고객 한 줄: 주문이 어디까지 왔는지. */
export interface Build {
  id: number; name: string; phone: string; item: string; address: string;
  due: string;
  balance: string;
  steps: Step[];
  /** 이 줄에서 누를 수 있는 일. */
  act: '' | 'measure' | 'confirm';
  can_set: boolean;
}

export interface MyTasks {
  builds: Build[];
  unbuilt: Build[];
'''))
new('lib/track.ts','''/** 고객 줄의 진행 단계: 실측 → 도면 → 고객컨펌 → 생산 → 시공. */
import { html, NOTHING, type Html } from '../../shell/html';
import { dayText } from './text';
import type { Build, Step, Tag } from './types';

export const STEP_WORDS: Record<Step['key'], string> = {
  measure: '실측', drawing: '도면', confirm: '고객컨펌', production: '생산', build: '시공',
};

const short = (iso: string): string => (iso ? `${Number(iso.slice(5, 7))}/${Number(iso.slice(8, 10))}` : '');

export function nowStep({ steps }: Build): Step | undefined {
  return steps.find(({ state }) => state === 'now');
}

/** 줄 오른쪽 위 딱지. 늦었으면 빨강, 오늘까지면 노랑이고 여유가 있으면 붙이지 않는다. */
export function paceTag(row: Build, today: string): Tag | undefined {
  const step = nowStep(row);
  if (!step) return undefined;
  if (step.late) return ['risk', `${STEP_WORDS[step.key]} ${step.late}일 늦음`];
  if (step.by === today) return ['warn', `${STEP_WORDS[step.key]} 오늘까지`];
  return undefined;
}

function under(step: Step): string {
  if (step.state === 'done') return short(step.day) || '끝남';
  if (step.key === 'build') return short(step.day) || '미정';
  if (step.late) return `${step.late}일 늦음`;
  if (step.key === 'measure') return short(step.day) || '미정';
  if (step.by) return `~${short(step.by)}`;
  return step.state === 'now' ? '하는 중' : '';
}

const look = (step: Step): string => (step.state === 'now' && step.late ? 'late' : step.state);

/** 안 1: 단계 이름과 날짜가 늘 보인다. */
export function track({ steps }: Build): Html {
  return html`<span class="mytask-track">${steps.map((step) => html`<span class="mytask-step is-${look(step)}">
    <i aria-hidden="true">${step.state === 'done' ? '✓' : ''}</i><b>${STEP_WORDS[step.key]}</b><small>${under(step)}</small>
  </span>`)}</span>`;
}

/** 안 2: 색 막대와 지금 단계 한 마디. */
export function slimTrack(row: Build): Html {
  const step = nowStep(row);
  const text = !step ? '' : step.state === 'now' && step.key === 'build' ? '시공만 남음' : `지금 ${STEP_WORDS[step.key]}${step.by && !step.late ? ` · ${short(step.by)}까지` : ''}`;
  return html`<span class="mytask-slim"><span class="mytask-slim-bar">${row.steps.map((one) => html`<i class="is-${look(one)}"></i>`)}</span><small>${text}</small></span>`;
}

/** 안 2 를 펼쳤을 때: 언제 누가 끝냈는지 위에서 아래로. */
export function history({ steps }: Build): Html {
  return html`<ul class="mytask-history">${steps.map((step) => html`<li class="is-${look(step)}">
    <i aria-hidden="true">${step.state === 'done' ? '✓' : ''}</i><b>${STEP_WORDS[step.key]}</b>
    <span>${step.state === 'done' ? [dayText(step.day), step.who].filter(Boolean).join(' · ') : step.state === 'now' ? step.note : step.key === 'build' ? (step.day ? dayText(step.day) : '미정') : step.by ? `${dayText(step.by)}까지` : ''}</span>
  </li>`)}</ul>`;
}

/** 지금 무엇이 걸려 있고 언제까지 끝나야 하는지 한 문장. */
export function nowText(row: Build): Html {
  const step = nowStep(row);
  if (!step) return NOTHING;
  const word = STEP_WORDS[step.key];
  if (step.key === 'build') return html`<b>${word}</b> · ${step.note}`;
  const limit = !step.by ? '' : step.late
    ? `${dayText(step.by)}까지 끝났어야 합니다. ${step.late}일 늦었습니다.`
    : `${dayText(step.by)}까지 끝나야 시공일에 맞습니다.`;
  return html`<b>${word}</b> · ${step.note}${limit ? html`<br>${limit}` : NOTHING}`;
}
''')
sub('phone/todo.ts',
('function confirmRow(row: Confirm','''/** 고객 컨펌 줄을 펼쳤을 때의 도면과 단추. */
export function confirmBody(row: Confirm): Html {
  const drawing = drawingName(row.round);
  return html`${picture('zoom', row.id, `${row.name} ${drawing}`, row.files)}
    <p class="mytask-fact"><b>${drawing}</b> · ${confirmSub(row)}</p>
    ${actions(row.id, pick(isSentOnce(row) ? SENT_BUTTONS : UNSENT_BUTTONS, row.can), NOT_MINE)}`;
}

function confirmRow(row: Confirm'''))
new('phone/schedule.ts','''/** 내 일정 탭: 시공일 빠른 순으로 고객마다 한 줄. 단계와 처리 단추가 줄 안에 있다. */
import { html, NOTHING, type Html } from '../../shell/html';
import { confirmOf } from '../lib/board';
import { orderAddress, phoneAddress } from '../lib/links';
import { openRow } from '../lib/open-row';
import { dateBox, lateBox, orderNo, tagChip, unownedBox, unpaidBox, unplannedBox } from '../lib/parts';
import { dayLeft, dayText, kindWord } from '../lib/text';
import { history, nowStep, nowText, paceTag, slimTrack, track } from '../lib/track';
import type { Build, MyTasks, ScheduleKind, ScheduleRow, UndatedRow } from '../lib/types';
import { callLink, section } from './row';
import { confirmBody } from './todo';

const MARKS: Record<ScheduleKind, string> = {
  construction: 'foms-tower__mark--construction', measurement: 'foms-tower__mark--measure', as: 'foms-tower__mark--as',
};
const isSlim = (): boolean => (window as unknown as { __variant?: number }).__variant === 2;

function dotted(...texts: string[]): string {
  return texts.filter(Boolean).join(' · ');
}

function button(act: string, tone: string, icon: string, text: string, id: number): Html {
  return html`<button type="button" class="foms-drawing-action-bar__btn${tone}" data-mytask-act="${act}" data-mytask-id="${id}"><i class="fas ${icon}" aria-hidden="true"></i><span>${text}</span></button>`;
}

function body(row: Build): Html {
  const confirm = row.act === 'confirm' ? confirmOf(row.id) : undefined;
  const call = row.phone && html`<a class="foms-drawing-action-bar__btn" href="${phoneAddress(row.phone)}"><i class="fas fa-phone" aria-hidden="true"></i><span>고객 전화</span></a>`;
  const go = html`<a class="mytask-order" href="${orderAddress(row.id, 'phone')}">주문 열기 →</a>`;
  return html`${isSlim() ? history(row) : NOTHING}
    <p class="mytask-fact">${nowText(row)}</p>
    ${row.balance ? html`<p class="mytask-fact"><b>잔금 ${row.balance}</b> · 아직 입금이 확인되지 않았습니다.</p>` : NOTHING}
    ${confirm ? html`<div class="mytask-gap">${confirmBody(confirm)}</div>` : html`<div class="mytask-acts">
      ${row.act === 'measure' ? button('measured', ' foms-drawing-action-bar__btn--success', 'fa-check', '실측 완료', row.id) : NOTHING}${call}</div>${go}`}`;
}

function buildRow(row: Build, today: string): Html {
  const key = `build:${row.id}`;
  const isOpen = openRow() === key;
  const isLate = Boolean(nowStep(row)?.late);
  const undated = { kind: 'construction' as const, id: row.id, name: row.name, item: '', can_set: true };
  return html`<div class="foms-tower__field mytask-row mytask-build${isLate ? ' foms-tower__field--risk is-late' : ''}${isOpen ? ' is-open' : ''}" data-mytask-key="${key}">
    <button type="button" class="foms-tower__field-main" data-mytask-toggle aria-expanded="${String(isOpen)}">
      <span class="foms-tower__field-time">${row.due ? dayLeft(row.due, today) : '미정'}<small>${row.due ? dayText(row.due) : ''}</small></span>
      <span class="foms-tower__field-body">
        <span class="foms-tower__field-line"><span class="foms-tower__field-name">${row.name} ${orderNo(row.id)}</span>${tagChip(paceTag(row, today))}</span>
        <span class="foms-tower__field-line"><span class="foms-tower__field-addr">${dotted(row.item, row.address)}</span>${row.balance ? tagChip([row.due && dayLeft(row.due, today).length < 4 && row.due <= '2026-12-29' ? 'risk' : 'warn', `잔금 ${row.balance}`]) : NOTHING}</span>
      </span>
      ${isSlim() ? slimTrack(row) : track(row)}
    </button>
    ${callLink(row.name, row.phone)}
    ${row.can_set ? html`<div class="mytask-setday">${dateBox(undated, today)}</div>` : NOTHING}
    ${isOpen ? html`<div class="mytask-open">${body(row)}</div>` : NOTHING}
  </div>`;
}

function visitRow(row: ScheduleRow, today: string): Html {
  return html`<div class="foms-tower__field mytask-plan" data-mytask-key="${row.kind}:${row.id}">
    <a class="foms-tower__field-main" href="${orderAddress(row.id, 'phone')}">
      <span class="foms-tower__field-time">${dayLeft(row.date, today)}<small>${dayText(row.date)}</small></span>
      <span class="foms-tower__field-body">
        <span class="foms-tower__field-line"><span class="foms-tower__field-name"><i class="foms-tower__mark ${MARKS[row.kind]}" aria-hidden="true"></i> ${kindWord(row.kind)} · ${row.name} ${orderNo(row.id)}</span>${tagChip(row.tags[0])}</span>
        <span class="foms-tower__field-line"><span class="foms-tower__field-addr">${dotted(row.item, row.address)}</span></span>
      </span>
    </a>${callLink(row.name, row.phone)}
  </div>`;
}

function undatedRow(row: UndatedRow, today: string): Html {
  return html`<div class="foms-tower__field mytask-plan mytask-undated" data-mytask-key="${row.kind}:${row.id}">
    <a class="foms-tower__field-main" href="${orderAddress(row.id, 'phone')}">
      <span class="foms-tower__field-time">미정</span>
      <span class="foms-tower__field-body"><span class="foms-tower__field-line"><span class="foms-tower__field-name"><i class="foms-tower__mark ${MARKS[row.kind]}" aria-hidden="true"></i> ${kindWord(row.kind)} · ${row.name} ${orderNo(row.id)}</span></span>
      <span class="foms-tower__field-line"><span class="foms-tower__field-addr">${row.item}</span></span></span>
    </a>${dateBox(row, today)}
  </div>`;
}

export function scheduleList(data: MyTasks, opened: ReadonlySet<string>): Html {
  const { today, overdue, unpaid_after: unpaid, schedule, undated, unplanned, unowned, builds, unbuilt } = data;
  const late = builds.filter((row) => nowStep(row)?.late).length;
  const visits = schedule.filter(({ kind }) => kind !== 'construction');
  const asLeft = undated.filter(({ kind }) => kind === 'as');
  return html`${unownedBox(unowned, today, opened, 'phone')}
    ${builds.length ? section(`시공 ${builds.length}건`, '시공일 빠른 순', late ? html`<b>늦음 ${late}건</b> — 시공일에 맞추려면 서둘러야 합니다` : NOTHING, builds.map((row) => buildRow(row, today))) : NOTHING}
    ${unbuilt.length ? section(`시공일 미정 ${unbuilt.length}건`, '', NOTHING, unbuilt.map((row) => buildRow(row, today))) : NOTHING}
    ${visits.length || asLeft.length ? section(`실측 · AS ${visits.length + asLeft.length}건`, '날짜 빠른 순', NOTHING, [...visits.map((row) => visitRow(row, today)), ...asLeft.map((row) => undatedRow(row, today))]) : NOTHING}
    ${lateBox(overdue, opened, 'phone')}
    ${unpaidBox(unpaid, opened, 'phone')}
    ${unplannedBox(unplanned, opened, 'phone')}`;
}
''')
sub('lib/parts.ts',('import type { Payment, Tag,','import type { Payment, ScheduleRow, Tag,'),
('/** 시공은 끝났는데 잔금이 남은 주문. */','''/** 시공일이 지났는데 [시공 완료]가 안 눌린 주문. */
export function lateBox(rows: readonly ScheduleRow[], opened: ReadonlySet<string>, on: 'phone' | 'desk'): Html {
  if (!rows.length) return NOTHING;
  const list = rows.map(({ id, name, date, tags }) => orderLine(id, name, `시공 ${dayText(date)}${tags[0] ? ` · ${tags[0][1]}` : ''}`, on));
  return foldBox('late', html`시공일 지남 · 시공 완료 전 <b>${rows.length}건</b>`, list, opened);
}

/** 시공은 끝났는데 잔금이 남은 주문. */'''))
new('actions/measured.ts','''/** 실측을 마쳤다고 하고 도면 단계로 넘기는 창. */
import { html } from '../../shell/html';
import { send } from './call';
import { makeDialog, onSubmit, openDialog, questionBody, submit } from './dialog';

export function askMeasured(id: number, name: string, pressed: HTMLElement): void {
  const dialog = makeDialog({
    size: 'modal-sm',
    body: questionBody(`${name} 고객 실측을 완료하고 도면 단계로 넘길까요?`),
    submit: html`<button type="button" class="btn btn-primary" data-first data-mytask-submit>실측 완료</button>`,
  });
  onSubmit(dialog, () => void submit(dialog, () => send(`/api/orders/${id}/quest/approve`, {}), '도면 단계로 넘겼습니다.'));
  openDialog(dialog, pressed);
}

/** 시안에서만 쓴다. 고객에게 보내기 · 고객컨펌 완료 · 수정 요청은 지금 '할 일'의 창이 그대로 뜬다. */
export function askLike(id: number, text: string, go: string, tail: string, done: string, pressed: HTMLElement): void {
  const dialog = makeDialog({
    size: 'modal-sm', body: questionBody(text),
    submit: html`<button type="button" class="btn btn-primary" data-first data-mytask-submit>${go}</button>`,
  });
  onSubmit(dialog, () => void submit(dialog, () => send(`/api/orders/${id}/${tail}`, {}), done));
  openDialog(dialog, pressed);
}
''')
sub('actions/start.ts',
("import { type CustomerAct, followCustomerDone, isCustomerLoading, openCustomer } from './customer';\n","import { askLike, askMeasured } from './measured';\nimport { currentBoard } from '../lib/board';\n"),
("import { askRevision } from './revision';\n",""),
("  const customer = (act: CustomerAct): Open => withRow(confirmOf, (row, pressed) => void openCustomer(root, row, act, pressed));\n",
"""  void root;
  const like = (text: string, go: string, tail: string, done: string): Open => withRow(confirmOf, (row, pressed) => askLike(row.id, `${row.name} ${text}`, go, tail, done, pressed));
  const nameOf = (id: number) => { const d = currentBoard().data; return [...d?.builds ?? [], ...d?.unbuilt ?? []].find((one) => one.id === id)?.name ?? ''; };
"""),
("    send: customer('send'),\n    resend: customer('resend'),\n    confirm: customer('confirm'),\n    revise: withRow(confirmOf, askRevision),\n",
"""    send: like('고객에게 도면을 보낼까요?', '보내기', 'mock-send', '고객에게 보냈습니다.'),
    resend: like('고객에게 도면을 다시 보낼까요?', '다시 보내기', 'mock-send', '고객에게 다시 보냈습니다.'),
    confirm: like('고객컨펌을 완료할까요?', '고객컨펌 완료', 'confirm-drawing-receipt', '고객컨펌을 완료했습니다.'),
    revise: like('도면을 고쳐 달라고 할까요?', '수정 요청', 'request-revision', '수정 요청 전송 완료'),
    measured: (id, pressed) => askMeasured(id, nameOf(id), pressed),
"""),
("isDialogOpen() || isCustomerLoading()","isDialogOpen()"),("  followCustomerDone();\n",""))
sub('desk/todo.ts',('function confirmRow(row: Confirm, today','''/** 고객 컨펌 줄의 작은 그림과 단추. */
export function confirmTools(row: Confirm): { picture: Html; buttons: Html } {
  return { picture: picture('zoom', row.id, row.name, row.files), buttons: buttons(row.id, isSentOnce(row) ? SENT : UNSENT, row.can, NOT_MINE) };
}

function confirmRow(row: Confirm, today'''),('function orderLink(','export function orderLink('))
new('desk/schedule.ts','''/** 서랍의 '내 일정': 시공일 빠른 순으로 고객마다 한 줄. */
import { html, NOTHING, type Html } from '../../shell/html';
import { confirmOf } from '../lib/board';
import { orderAddress } from '../lib/links';
import { dateBox, lateBox, tagChip, unownedBox, unpaidBox, unplannedBox } from '../lib/parts';
import { confirmSub, dayAndLeft, dayText, kindWord } from '../lib/text';
import { nowStep, nowText, paceTag, slimTrack, track } from '../lib/track';
import type { Build, MyTasks, ScheduleKind, ScheduleRow, Tag, UndatedRow } from '../lib/types';
import { dotted, item, who } from './item';
import { confirmTools, orderLink } from './todo';

const MARKS: Record<ScheduleKind, string> = {
  construction: 'mytask-mark--construction', measurement: 'mytask-mark--measurement', as: 'mytask-mark--as',
};
const isSlim = (): boolean => (window as unknown as { __variant?: number }).__variant === 2;

function title({ kind, id, name }: ScheduleRow | UndatedRow): Html {
  const link = html`<a class="mytask-go" href="${orderAddress(id, 'desk')}">${who(id, name)}</a>`;
  return html`<i class="mytask-mark ${MARKS[kind]}" aria-hidden="true"></i> ${kindWord(kind)} ${link}`;
}

function buildRow(row: Build, today: string): Html {
  const confirm = row.act === 'confirm' ? confirmOf(row.id) : undefined;
  const tools = confirm && confirmTools(confirm);
  const tags = [paceTag(row, today), row.balance ? ['warn', `잔금 ${row.balance}`] as Tag : undefined];
  const undated = { kind: 'construction' as const, id: row.id, name: row.name, item: '', can_set: true };
  const due = row.due ? html`<span class="dwrd-due">시공 ${dayAndLeft(row.due, today)}</span>` : html`<span class="dwrd-due">시공일 미정</span>`;
  return html`<div class="mytask-build${nowStep(row)?.late ? ' is-late' : ''}">${item({
    title: who(row.id, row.name),
    badge: html`<span class="mytask-chips">${tags.map((tag) => tagChip(tag))}</span>`,
    line: dotted(due, row.item, row.address),
    actions: html`${isSlim() ? slimTrack(row) : track(row)}
      <div class="mytask-now"><p class="mytask-fact">${nowText(row)}${confirm ? html`<br>${confirmSub(confirm)}` : NOTHING}</p>${tools ? tools.picture : NOTHING}</div>
      <div class="mytask-desk-acts">${orderLink(row.id)}${tools ? tools.buttons : NOTHING}
      ${row.act === 'measure' ? html`<button type="button" class="dwrd-ab dwrd-ab--ok" data-mytask-act="measured" data-mytask-id="${row.id}">실측 완료</button>` : NOTHING}
      ${row.can_set ? dateBox(undated, today) : NOTHING}</div>`,
  })}</div>`;
}

function visitRow(row: ScheduleRow, today: string): Html {
  return item({ title: title(row), badge: html`<span class="mytask-chips">${row.tags.map((tag) => tagChip(tag))}</span>`, line: dotted(html`<span class="dwrd-due">${dayAndLeft(row.date, today)}</span>`, row.item, row.address) });
}

function dayHead(text: string): Html {
  return html`<div class="dwrd-sec mytask-day">${text}</div>`;
}

export function scheduleBody(data: MyTasks, opened: ReadonlySet<string>): Html {
  const { today, overdue, unpaid_after: unpaid, schedule, undated, unplanned, unowned, builds, unbuilt } = data;
  const late = builds.filter((row) => nowStep(row)?.late).length;
  const visits = schedule.filter(({ kind }) => kind !== 'construction');
  const asLeft = undated.filter(({ kind }) => kind === 'as');
  void dayText;
  return html`${unownedBox(unowned, today, opened, 'desk')}
    ${builds.length ? dayHead(`시공 ${builds.length} · 시공일 빠른 순${late ? ` · 늦음 ${late}` : ''}`) : NOTHING}
    ${builds.map((row) => buildRow(row, today))}
    ${unbuilt.length ? dayHead(`시공일 미정 ${unbuilt.length}`) : NOTHING}
    ${unbuilt.map((row) => buildRow(row, today))}
    ${visits.length || asLeft.length ? dayHead(`실측 · AS ${visits.length + asLeft.length}`) : NOTHING}
    ${visits.map((row) => visitRow(row, today))}
    ${asLeft.map((row) => item({ title: title(row), badge: dateBox(row, today), line: dotted(row.item) }))}
    <div class="mytask-folds">${lateBox(overdue, opened, 'desk')}${unpaidBox(unpaid, opened, 'desk')}${unplannedBox(unplanned, opened, 'desk')}</div>`;
}
''')
io.open(B+'css/shared.css','a',encoding='utf-8').write('''
/* 진행 단계 */
.mytask-track { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); flex: 1 0 100%; width: 100%; margin-top: 8px; }
.mytask-step { position: relative; display: grid; justify-items: center; gap: 1px; min-width: 0; text-align: center; }
.mytask-step::before { content: ''; position: absolute; top: 9px; right: calc(50% + 12px); left: calc(-50% + 12px); height: 3px; border-radius: 2px; background: #c7d2fe; }
.mytask-step:first-child::before { display: none; }
.mytask-step.is-done::before, .mytask-step.is-now::before, .mytask-step.is-late::before { background: #34d399; }
.mytask-step i { display: grid; place-items: center; width: 21px; height: 21px; border: 2px solid #a5b4fc; border-radius: 50%; background: #fff; font-size: 12px; font-style: normal; font-weight: 800; line-height: 1; color: #fff; }
.mytask-step.is-done i { border-color: #10b981; background: #10b981; }
.mytask-step.is-now i { border-color: #4c51bf; background: #4c51bf; box-shadow: 0 0 0 4px #e0e7ff; }
.mytask-step.is-late i { border-color: #dc2626; background: #dc2626; box-shadow: 0 0 0 4px #fee2e2; }
.mytask-step b { margin-top: 3px; font-size: calc(12.5px * var(--foms-fs, 1)); font-weight: 700; color: var(--foms-text-secondary, #475569); white-space: nowrap; }
.mytask-step small { font-size: calc(12px * var(--foms-fs, 1)); font-weight: 600; color: var(--foms-text-secondary, #64748b); white-space: nowrap; }
.mytask-step.is-done b, .mytask-step.is-done small { color: #047857; }
.mytask-step.is-now b, .mytask-step.is-now small { color: #3730a3; font-weight: 800; }
.mytask-step.is-late b, .mytask-step.is-late small { color: #b91c1c; font-weight: 800; }
.mytask-slim { display: flex; align-items: center; gap: 10px; flex: 1 0 100%; width: 100%; margin-top: 6px; }
.mytask-slim-bar { display: grid; grid-template-columns: repeat(5, 1fr); gap: 3px; flex: 1; }
.mytask-slim-bar i { height: 7px; border-radius: 4px; background: #e0e7ff; }
.mytask-slim-bar .is-done { background: #10b981; }
.mytask-slim-bar .is-now { background: #4c51bf; }
.mytask-slim-bar .is-late { background: #dc2626; }
.mytask-slim small { font-size: calc(12.5px * var(--foms-fs, 1)); font-weight: 700; color: var(--foms-text-secondary, #475569); white-space: nowrap; }
.mytask-history { margin: 6px 0 0; padding: 0; list-style: none; }
.mytask-history li { position: relative; display: grid; grid-template-columns: 24px 74px 1fr; align-items: center; gap: 6px; padding: 5px 0; font-size: calc(13.5px * var(--foms-fs, 1)); }
.mytask-history li + li::before { content: ''; position: absolute; left: 9px; bottom: calc(50% + 11px); height: calc(100% - 22px); width: 3px; background: #c7d2fe; }
.mytask-history li.is-done + li::before { background: #34d399; }
.mytask-history i { display: grid; place-items: center; width: 21px; height: 21px; border: 2px solid #a5b4fc; border-radius: 50%; font-size: 12px; font-style: normal; font-weight: 800; color: #fff; }
.mytask-history .is-done i { border-color: #10b981; background: #10b981; }
.mytask-history .is-now i { border-color: #4c51bf; background: #4c51bf; }
.mytask-history .is-late i { border-color: #dc2626; background: #dc2626; }
.mytask-history .is-late b, .mytask-history .is-late span { color: #b91c1c; font-weight: 700; }
''')
io.open(B+'css/phone.css','a',encoding='utf-8').write('''
.mytask-build > .foms-tower__field-main { flex-wrap: wrap; padding-bottom: 10px; }
.mytask-build .foms-tower__field-body { flex: 1 1 0; }
.mytask-build .foms-tower__field-time, .mytask-plan .foms-tower__field-time { flex: 0 0 calc(62px * var(--foms-fs, 1)); width: calc(62px * var(--foms-fs, 1)); }
.mytask-build .foms-tower__field-time small, .mytask-plan .foms-tower__field-time small { display: block; white-space: nowrap; }
.mytask-build.is-late .foms-tower__field-time, .mytask-build.is-late .foms-tower__field-time small { color: inherit; }
.mytask-setday { flex: 1 0 100%; border-top: 1px solid var(--foms-border-subtle, #e2e8f0); }
.mytask-setday .mytask-date { flex-direction: row; align-items: center; justify-content: space-between; padding: 6px 12px; font-size: calc(13px * var(--foms-fs, 1)); }
.mytask-gap { margin-top: 10px; }
''')
io.open(B+'css/desk.css','a',encoding='utf-8').write('''
.mytask-desk .mytask-build.is-late .dwrd-it { border-color: #fca5a5; }
.mytask-desk .mytask-build .dwrd-it-acts { display: block; }
.mytask-desk .mytask-now { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 8px; }
.mytask-desk .mytask-now .mytask-fact { margin: 0; font-size: calc(13px * var(--foms-fs, 1)); }
.mytask-desk .mytask-desk-acts { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 10px; }
.mytask-desk .mytask-desk-acts .mytask-date { margin-left: auto; }
.mytask-desk .mytask-folds { display: grid; gap: 8px; margin-top: 14px; }
''')
sub('lib/place.ts',("  if (window.self !== window.top) return 'none';\n","  if (window.self !== window.top) return window.innerWidth < 992 ? 'phone' : 'desk';\n"))
