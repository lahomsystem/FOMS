/**
 * 지식 카드의 제안 단추([data-brain-card]) — 고치기 · 사용 중지 · 삭제 · 옛 버전으로 되돌리기.
 *
 * - 바꾼 칸만 자료형 값으로 POST /api/brain/proposals 에 보낸다. 직원 · AI 가 보낸 것은 승인 대기로 가고, 관리자 것은 서버가 바로 반영한다.
 * - 글 확인에 걸리면 저장하지 않고 경고를 돌려주므로, 경고를 보이고 [그래도 저장]으로 같은 고침을 한 번 더 보낸다.
 * - 글은 textContent · value 로만 넣는다.
 */

import type { Display } from '../lib/types';
import { clear, el, postJson, safeJsonParse, setStatus, type Reply } from '../shell/dom';
import { problemLine } from '../shell/problem';
import { changedAfter, fieldValue, type Edits } from '../shell/review-view';
import type { Proposed } from './types';

type Box = HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
type Refused = { problems?: string[] };

interface Body {
  action: string;
  key: string | null;
  base_version: number;
  reason: string;
  after?: Edits | null;
  direct?: boolean;
  ack?: boolean;
}

const TITLES: Record<string, string> = { propose_edit: '바꿀 항목만 수정해 주세요.',
  propose_retire: '승인되면 AI가 이 지식을 더 이상 쓰지 않습니다.',
  propose_delete: '승인되면 AI와 직원 모두 이 지식을 더 이상 쓸 수 없습니다. 연결도 해제되고, 변경 이력은 남습니다.' };

let root: HTMLElement;
let form: HTMLFormElement;
let fields: HTMLElement, title: HTMLElement;
let status: HTMLElement | null, rollbackStatus: HTMLElement | null;
let key: string | null;
let version: number;
let current: Edits;
let display: Display;
let url: string;
let inboxPage: string | null;
let rollbackAction: string;
let action = 'propose_edit';
let ackFor: string | null = null;  // 경고를 보인 바로 그 고침(JSON) — 같은 고침으로 다시 누르면 [그래도 저장]으로 보낸다

/** 화면의 data-* 를 읽는다. */
function readCard(): void {
  key = root.getAttribute('data-brain-key');
  version = Number(root.getAttribute('data-brain-version'));
  current = safeJsonParse<Edits>(root.getAttribute('data-current'), {});
  display = safeJsonParse<Display>(root.getAttribute('data-display'), {});
  url = String(root.getAttribute('data-proposals-url'));
  inboxPage = root.getAttribute('data-inbox-page');
  rollbackAction = root.getAttribute('data-rollback-action') || 'item_rollback';
  fields = root.querySelector('[data-brain-propose-fields]') as HTMLElement;
  title = root.querySelector('[data-brain-propose-title]') as HTMLElement;
  status = root.querySelector('[data-brain-propose-status]');
  rollbackStatus = root.querySelector('[data-brain-rollback-status]');
}

const reasonBox = (): Box => form.querySelector<Box>('[name="reason"]')!;
const submitButton = (): HTMLButtonElement => form.querySelector<HTMLButtonElement>('[data-brain-propose-submit]')!;

/** 단추 글 — 글 고침은 화면이 정해 준 글(관리자는 [저장]) · 그 밖(사용 중지 · 삭제)은 늘 [승인 요청]. 경고를 본 뒤엔 [그래도 저장]. */
function setSubmitLabel() {
  const button = form.querySelector<HTMLButtonElement>('[data-brain-propose-submit]');
  const saveLabel = button && button.getAttribute('data-save-label');
  if (!button || !saveLabel) return;
  button.textContent = ackFor ? '그래도 저장' : (action === 'propose_edit' ? saveLabel : '승인 요청');
}

function showWarnings(data: Proposed): void {
  if (!status) return;
  clear(status);
  status.classList.remove('is-error');
  status.appendChild(document.createTextNode(data.message));
  status.appendChild(el('ul', { children: (data.warnings || []).map(function (line) {
    return el('li', { text: line });
  }) }));
}

function inputs(): Box[] {
  return Array.prototype.slice.call(form.querySelectorAll('[data-brain-field]')) as Box[];
}

function shown(value: unknown): string {
  if (value === null || value === undefined) return '';
  return Array.isArray(value) ? value.join(', ') : String(value);
}

function fill(): void {
  inputs().forEach(function (box) { box.value = shown(current[box.getAttribute('data-brain-field') as string]); });
  reasonBox().value = '';
}

function open(name: string): void {
  action = name;
  ackFor = null;
  setSubmitLabel();
  fill();
  fields.hidden = name !== 'propose_edit';
  title.textContent = TITLES[name] || '';
  form.hidden = false;
  setStatus(status, '');
  form.querySelector<HTMLElement>(name === 'propose_edit' ? '[data-brain-field="text"]' : '[name="reason"]')!.focus();
}

/** 칸 글 → 자료형 값 모음(이름 · 글은 글 그대로). */
function typedValues(): Edits {
  const values: Edits = {};
  inputs().forEach(function (box) {
    const name = box.getAttribute('data-brain-field') as string;
    const datatype = box.getAttribute('data-datatype') || 'text';
    values[name] = name === 'text' || name === 'name' ? box.value : fieldValue(datatype, box.value);
  });
  return values;
}

function done(res: Reply<Proposed, Refused>, box: HTMLElement | null): boolean {
  if (!res.ok) {  // 문제 글은 칸 이름표 · 해요체로(서버 글은 '칸 자리: 까닭' 그대로 — brain-view.js problemText)
    setStatus(box, problemLine(res.error, res.data && res.data.problems, display), 'error');
    return false;
  }
  clear(box);
  if (!box) return true;
  if (res.data.applied) {  // 관리자 저장 — 바로 반영됐으니 새 글을 보이게 다시 연다
    box.appendChild(document.createTextNode(res.data.message));
    if (typeof setTimeout === 'function') setTimeout(function () { window.location.reload(); }, 600);
    else window.location.reload();
    return true;
  }
  box.appendChild(document.createTextNode(res.data.message + ' '));
  box.appendChild(el('a', { text: '승인 대기에서 보기', attrs: { href: inboxPage } }));
  return true;
}

/** 고치기 제안에 바꾼 칸을 싣는다. 바뀐 것이 없으면 알리고 false. */
function addChanges(body: Body): boolean {
  const base: Edits = {};
  Object.keys(current).forEach(function (name) {
    base[name] = current[name] === undefined || current[name] === '' ? null : current[name];
  });
  body.after = changedAfter(base, typedValues());
  if (!body.after) {
    setStatus(status, '바뀐 항목이 없습니다.', 'error');
    return false;
  }
  body.direct = true;  // 관리자(ADMIN)면 서버가 바로 반영 — 그 밖은 그대로 승인 대기
  if (ackFor !== null && ackFor === JSON.stringify(body.after)) body.ack = true;
  return true;
}

async function submit(event: Event): Promise<void> {
  event.preventDefault();
  const body: Body = { action: action, key: key, base_version: version, reason: reasonBox().value.trim() };
  if (!body.reason) {
    setStatus(status, '사유를 적어 주세요.', 'error');
    return;
  }
  if (action === 'propose_edit' && !addChanges(body)) return;
  const button = submitButton();
  button.disabled = true;
  setStatus(status, '보내는 중…');
  const res = await postJson<Proposed, Refused>(url, body);
  button.disabled = false;
  if (res.ok && res.data && res.data.ask) {  // 글 확인에 걸림 — 아직 저장 안 됨. 경고를 보이고 같은 고침으로 한 번 더 누르게
    ackFor = JSON.stringify(body.after);
    showWarnings(res.data);
    setSubmitLabel();
    return;
  }
  if (done(res, status)) form.hidden = true;
}

async function rollbackTo(button: HTMLButtonElement): Promise<void> {
  const target = Number(button.getAttribute('data-brain-rollback-to'));
  button.disabled = true;
  setStatus(rollbackStatus, '보내는 중…');
  const res = await postJson<Proposed, Refused>(url, { action: rollbackAction, key: key, to_version: target,
                                      reason: '버전 ' + target + ' 값으로 되돌리기' });
  button.disabled = false;
  done(res, rollbackStatus);
}

function onClick(event: Event): void {
  const target = event.target as Element;
  const opener = target.closest('[data-brain-propose-open]');
  if (opener && root.contains(opener)) {
    open(opener.getAttribute('data-brain-propose-open') as string);
    return;
  }
  if (target.closest('[data-brain-propose-cancel]')) {
    form.hidden = true;
    return;
  }
  const back = target.closest<HTMLButtonElement>('[data-brain-rollback-to]');
  if (back && root.contains(back)) rollbackTo(back);
}

export function startActions(card: HTMLElement): void {
  root = card;
  const found = root.querySelector<HTMLFormElement>('[data-brain-propose-form]');
  if (!found) return;
  form = found;
  readCard();
  root.addEventListener('click', onClick);
  form.addEventListener('submit', submit);
  if (window.location.hash === '#brain-card-propose') open('propose_edit');
}
