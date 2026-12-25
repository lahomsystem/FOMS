/**
 * 승인 대기의 '정해 주실 것' 질문 카드.
 *
 * 엇갈림 · 질문 제안 하나를 "어느 쪽이 맞습니까?"로 묻는다. 답은 한 번에 저장한다(POST …/proposals/<번호>/answer 한 번 — 서버가
 * 고침 제안 · 반영 · 카드 닫기 · 적은 글 남기기를 한꺼번에 한다).
 * - 왼쪽(회사 지식)이 맞음 = code 'knowledge_right'(글 없음).
 * - 오른쪽(다른 곳 글)이 맞음 = code 'outside_right' + 적은 글(새 지식 글 전체). 칸에는 바깥 글이 미리 들어간다. 단 카드가 생긴 뒤
 *   지식이 바뀌었으면(about.changed_since) 지금 지식 글만 넣고 그 사실을 한 줄로 알린다 — 그 밤의 바깥 글에는 걷어낸 옛 내용이
 *   있을 수 있다.
 * - 둘 다 맞음 = code 'both_right' + 적은 한 줄(서버가 지식 글 끝에 붙인다).
 * 두 칸 아래에는 저장 전에 '바뀌는 곳'(빠지는 글 · 들어가는 글)을 보인다. 결정 시간(view_ms)은 카드를 보인 때부터 누를 때까지
 * 잰다. 서버가 금액 알림(saved 거짓)을 돌려주면 그 한 줄을 보이고, 같은 글로 한 번 더 누르면 money_ok 를 실어 저장한다.
 * 결정한 사람과 확인은 서버가 다시 본다. PC · 폰 모두 같은 카드다. 글은 textContent 만 쓴다.
 */

import { el, postJson, setStatus } from '../shell/dom';
import { button, statusLine } from './kit';
import { admin, scrub } from './plain';
import type { About, InboxCard, InboxChange, InboxUrls } from './types';
import { offer } from './undo';
import { outsideDraft, textDiff } from './view';

const CODES: Record<string, string> = { knowledge: 'knowledge_right', 'outside-save': 'outside_right',
                                        'direct-save': 'outside_right', 'both-save': 'both_right' };
const SAID: Record<string, string> = { knowledge: '회사 지식이 맞는 것으로', 'outside-save': '다른 곳의 내용이 맞는 것으로',
                                       'both-save': '둘 다 맞는 것으로', 'direct-save': '직접 쓴 말로 고친 것으로' };
const STALE_HELP = '이 제안이 만들어진 뒤 지식이 수정되었습니다. 현재 내용을 확인하고 바꿀 부분만 수정해 주세요.';
const PART = { same: 'span', del: 'del', add: 'ins' } as const;

type Field = HTMLInputElement | HTMLTextAreaElement;

/** 답을 보낼 때 화면 본체에서 받는 것. */
export interface AnswerDeps {
  urls: Pick<InboxUrls, 'proposals'>;
  findView(changeId: number | string): InboxChange | null | undefined;
  reload(): Promise<unknown>;
  done(text: string): void;
}

interface AnswerBody {
  code: string | undefined;
  view_ms: number;
  text?: string;
  base_version?: number | null;
  money_ok?: boolean;
}

interface Made {
  problem: string;
  body?: AnswerBody;
}

interface Saved {
  saved?: boolean;
  message?: string;
  edit?: number | null;
}

function answerButton(text: string, answered: string, cls?: string): HTMLButtonElement {
  const b = button(text, null, cls || '');
  b.setAttribute('data-ds-answer', answered);
  return b;
}

function side(head: string, text: string): HTMLDivElement {
  return el('div', { cls: 'f-col f-gap4', children: [el('span', { cls: 'f-h6', text: head }),
                                                     el('p', { cls: 'f-quote', text: text || '' })] });
}

/**
 * 바뀌는 곳 — 저장하면 들어갈 글(newText 와 같은 셈)을 지금 지식 글과 견줘, 빠지는 글은 빨강 + 가운데 줄 · 들어가는 글은
 * 초록 + 밑줄로 보인다(색을 못 가려도 읽히게). 바뀌는 것이 없으면 한 줄만.
 */
function showChange(kind: string, box: Element, about: About | null | undefined): void {
  const out = box.querySelector('[data-ds-answer-change="' + kind + '"]');
  if (!out || !about) return;
  const after = newText(kind + '-save', box, about);
  out.textContent = '';
  if (!after || after === about.text) {
    out.appendChild(el('p', { cls: 'f-help', text: '아직 바뀌는 부분이 없습니다.' }));
    return;
  }
  const line = el('p', { cls: 'fb-change__text' });
  textDiff(about.text, after).forEach(function (part) {
    line.appendChild(el(PART[part.kind], { cls: 'fb-change__' + part.kind, text: part.text }));
  });
  out.appendChild(el('span', { cls: 'f-label', text: '바뀌는 부분: 빨간 줄이 그어진 글은 빠지고, 초록 밑줄 글이 들어갑니다.' }));
  out.appendChild(line);
}

/** 칸에 미리 넣을 글. 카드가 생긴 뒤 지식이 바뀌었으면 그 밤의 바깥 글을 붙이지 않는다 — 걷어낸 옛 내용이 다시 들어간다. */
function draftOf(kind: string, about: About | null, sentence: string | undefined, stale: boolean): { text: string; mixed: boolean } {
  if (kind === 'both' || (kind === 'direct' && !about)) return { text: '', mixed: false };
  return kind === 'direct' || stale ? { text: about!.text, mixed: false } : outsideDraft(sentence, about!.text);
}

function inputOf(kind: string): Field {
  const outside = kind !== 'both';
  const direct = kind === 'direct';
  return el(outside ? 'textarea' : 'input', { cls: 'f-input', attrs: {
    'data-ds-answer-text': kind, rows: outside ? 3 : null, type: outside ? null : 'text', maxlength: outside ? null : 200,
    'aria-label': direct ? '맞는 말 직접 쓰기' : outside ? '새 회사 지식 내용' : '어떤 경우인지 한 줄 입력' } });
}

function labelText(kind: string): string {
  if (kind === 'both') return '고객에게 안내할 문장으로 적어 주세요. 지식 내용 끝에 덧붙여집니다.';
  return kind === 'direct' ? '맞는 말을 직접 적어 주세요(AI와 직원이 이 내용으로 안내합니다)' : '새 내용(AI와 직원이 이 내용으로 안내합니다)';
}

function saveText(kind: string): string {
  if (kind === 'both') return '덧붙이기';
  return kind === 'direct' ? '이 말로 저장' : '이 내용으로 수정';
}

/** 적는 동안 잠깐 멈출 때마다 바뀌는 곳을 다시 그린다. */
function redrawOnInput(input: Field, kind: string, box: Element, about: About | null): void {
  let timer: ReturnType<typeof setTimeout> | undefined;
  input.addEventListener('input', function () {
    clearTimeout(timer);
    timer = setTimeout(function () { showChange(kind, box, about); }, 150);
  });
}

/** kind: outside(오른쪽이 맞음) · direct(맞는 말 직접 쓰기) · both. */
function editor(kind: string, about: About | null, sentence?: string): HTMLDivElement {
  const box = el('div', { cls: 'f-col fb-edit', attrs: { 'data-ds-answer-box': kind } });
  box.hidden = true;
  const input = inputOf(kind);
  const stale = kind === 'outside' && !!about && about.changed_since === true;
  const draft = draftOf(kind, about, sentence, stale);
  input.value = draft.text;
  box.appendChild(el('label', { cls: 'f-field', children: [el('span', { cls: 'f-label', text: labelText(kind) }), input] }));
  const help = stale ? STALE_HELP : draft.mixed ? '현재 내용 뒤에 다른 곳의 내용을 붙였습니다. 틀린 예전 문장은 지워 주세요.' : '';
  if (help) box.appendChild(el('p', { cls: 'f-help', text: help }));
  box.appendChild(el('div', { cls: 'f-col f-gap4 fb-change', attrs: { 'data-ds-answer-change': kind, 'aria-live': 'polite' } }));
  box.appendChild(el('div', { cls: 'f-actions', children: [answerButton(saveText(kind), kind + '-save', 'f-btn-primary')] }));
  showChange(kind, box, about);
  redrawOnInput(input, kind, box, about);
  return box;
}

/** 쉬운 말로 바꾼 글(없으면 그대로) — 걷어 낸 원래 글은 admin 목록에 모은다. */
function plainText(text: string, originals: string[]): string {
  const out = scrub(text) || text;
  if (out !== text && text) originals.push(text);
  return out;
}

/** 왼쪽 = 회사 지식, 오른쪽 = 다른 곳 내용. 관련 지식을 못 찾으면 가짜 왼쪽 · 오른쪽을 그리지 않는다. */
function sides(box: Element, card: InboxCard, about: About | null, originals: string[]): void {
  if (!about) {
    box.appendChild(el('p', { cls: 'f-help', text: '이어진 회사 지식을 찾지 못했습니다. 맞는 말을 직접 쓰거나, 보류해 두고 지식 화면에서 고쳐 주세요.' }));
    return;
  }
  box.appendChild(el('p', { cls: 'f-h6', text: card.type === 'conflict' ? '어느 쪽이 맞습니까?' : '이렇게 정리해도 될까요?' }));
  box.appendChild(el('div', { cls: 'fb-pair', children: [
    side("왼쪽: 회사 지식 '" + about.title + "'", about.text),
    side('오른쪽: 다른 곳에 적힌 내용', plainText(card.main.sentence || '', originals))] }));
}

function answerBar(about: About | null): HTMLDivElement {
  const bar = el('div', { cls: 'f-actions' });
  if (about) {
    bar.appendChild(answerButton('왼쪽이 맞음', 'knowledge'));
    bar.appendChild(answerButton('오른쪽이 맞음', 'outside'));
  }
  bar.appendChild(answerButton('맞는 말 직접 쓰기', 'direct'));
  if (about) bar.appendChild(answerButton('둘 다 맞음', 'both'));
  bar.appendChild(button('보류', 'later', 'f-btn-minimal', 'time'));
  return bar;
}

/** 질문 카드 하나 — li(data-card-id · data-change-id 는 act 가 찾는 꼴 그대로). */
export function build(card: InboxCard): HTMLLIElement {
  const view = card.main;
  const about = (view.about || [])[0] || null;
  const originals: string[] = [];
  const li = el('li', { cls: 'f-card f-card-compact f-col fb-icard', attrs: { 'data-card-id': card.id } });
  const box = el('div', { cls: 'f-col fb-prop', attrs: { 'data-change-id': view.id,
                                                         'data-shown-at': Math.round(performance.now()) } });
  const title = plainText(card.title || card.name || '', originals);
  box.appendChild(el('span', { cls: 'f-strong', text: title }));
  sides(box, card, about, originals);
  box.appendChild(answerBar(about));
  if (about) box.appendChild(editor('outside', about, view.sentence));
  if (about) box.appendChild(editor('both', about));
  box.appendChild(editor('direct', about));
  const more = admin(originals);
  if (more) box.appendChild(more);
  box.appendChild(statusLine());
  li.appendChild(box);
  return li;
}

/** 사람이 적은 글(앞뒤 빈칸 뺌) — 서버에 보내는 글. */
function typedText(kind: string, box: Element): string {
  const input = box.querySelector<Field>('[data-ds-answer-text="' + kind.replace('-save', '') + '"]');
  return input ? input.value.trim() : '';
}

/** 저장하면 들어갈 지식 글(서버와 같은 셈 — 바뀌는 곳 · 바뀐 글 없음 확인용). */
function newText(kind: string, box: Element, about: About): string {
  const value = typedText(kind, box);
  if (!value) return '';
  return kind === 'both-save' ? about.text.replace(/\s+$/, '') + '\n' + value : value;
}

function viewMs(box: Element): number {
  return Math.max(0, Math.round(performance.now() - Number(box.getAttribute('data-shown-at') || 0)));
}

function lock(box: Element, on: boolean): void {
  Array.from(box.querySelectorAll<HTMLButtonElement>('[data-ds-answer]')).forEach(function (b) { b.disabled = on; });
}

function fail(box: Element, status: Element | null, text: string | null): void {
  lock(box, false);
  setStatus(status, text || '처리하지 못했습니다. 다시 눌러 주세요.', 'error');
}

/** 보낼 본문 — 고칠 글이 있는 답은 적은 글 · 다루는 지식 판. {problem: 실패 글(없으면 빈 글), body}. */
function answerBody(kind: string, box: Element, about: About | undefined): Made {
  const body: AnswerBody = { code: CODES[kind], view_ms: viewMs(box) };
  if (kind === 'knowledge') return { problem: '', body: body };
  const after = about ? newText(kind, box, about) : typedText(kind, box);
  if (!after || (about && after === about.text)) return { problem: '바뀐 내용이 없습니다. 내용을 적어 주세요.' };
  body.text = typedText(kind, box);
  if (about) body.base_version = about.version;
  if (box.getAttribute('data-ds-money-ok') === body.text) body.money_ok = true;  // 금액 알림을 본 뒤 같은 글로 다시 누름
  return { problem: '', body: body };
}

/** 누른 답의 적는 칸 하나만 펼친다. */
function openBox(kind: string, box: Element, view: InboxChange): void {
  Array.from(box.querySelectorAll<HTMLElement>('[data-ds-answer-box]')).forEach(function (b) {
    b.hidden = b.getAttribute('data-ds-answer-box') !== kind;
  });
  showChange(kind, box, (view.about || [])[0]);
}

/** 답을 서버 동작 하나(answer_question)로 한 번에 저장한다. */
async function save(kind: string, box: Element, view: InboxChange, deps: AnswerDeps): Promise<void> {
  const status = box.querySelector('[data-ds-prop-status]');
  lock(box, true);
  const made = answerBody(kind, box, (view.about || [])[0]);
  if (made.problem) { fail(box, status, made.problem); return; }
  if (kind !== 'knowledge') setStatus(status, '회사 지식을 수정하는 중…');
  const res = await postJson<Saved>(deps.urls.proposals + '/' + view.id + '/answer', made.body!);
  if (!res.ok) { fail(box, status, res.error); return; }
  if (res.data && res.data.saved === false) {  // 금액 알림 — 아무것도 저장하지 않았다. 같은 글로 다시 누르면 저장
    box.setAttribute('data-ds-money-ok', made.body!.text || '');
    lock(box, false);
    setStatus(status, res.data.message!);
    return;
  }
  const title = box.querySelector('.f-strong');
  await deps.reload();
  deps.done(SAID[kind] + ' 결정했습니다.');
  offer({ id: view.id, edit: (res.data && res.data.edit) || null, title: title ? title.textContent : '' });
}

/** 답 단추 하나 — 적는 칸을 펼치거나 저장한다. */
export async function answer(pressed: Element, deps: AnswerDeps): Promise<void> {
  const box = pressed.closest('[data-change-id]');
  const view = box && deps.findView(box.getAttribute('data-change-id')!);
  if (!box || !view) return;
  const kind = pressed.getAttribute('data-ds-answer')!;
  if (kind === 'outside' || kind === 'direct' || kind === 'both') {
    openBox(kind, box, view);
    return;
  }
  await save(kind, box, view, deps);
}
