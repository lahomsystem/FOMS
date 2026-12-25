/**
 * 물어보기 화면 — [data-ds-ask].
 *
 * - 첫 값: GET /api/brain/chat/state(물을 수 있나 · 남은 수. ADMIN 은 설정 · 빈 지식까지 — 'ds:ask-state' 사건으로 관리 칸
 *   스크립트에 넘긴다) · GET /api/brain/chat/history(내가 물은 것 — 오늘 · 지난 7일, 왼쪽 길잡이).
 * - 묻기: POST /api/brain/chat/ask {question}. 물음(서버가 준 가린 글 · 가린 갈래 · 수)과 답 카드를 아래에 잇고, 답에 erp 칸이
 *   있으면 오른쪽 '이 답이 읽은 것'을 채운다. 옆 창은 늘 그 자리에 있고 읽은 것이 없으면 빈 안내다(가운데 폭이 흔들리지 않게).
 *   답을 받으면 내 질문 목록을 다시 읽는다.
 * - 피드백: 도움 됨 · 도움 안 됨 · 틀림(+ 고칠 말) = POST /api/brain/chat/questions/<번호>/feedback.
 * - 왼쪽 줄을 누르면: 이 화면에서 물은 것이면 그 답으로, 아니면 그 질문의 물음 · 답을 다시 보인다(다시 묻지 않고 하루 수도 안
 *   줄어든다). 주소 ?question=<번호>(팀 묻기 알림이 여는 곳)도 같은 길이다.
 */

import type { Display } from '../lib/types';
import { clear, el, getJson, postJson, safeJsonParse, setStatus } from '../shell/dom';
import { feedbackBody, feedbackUrl, leftText, stateText } from './answer-view';
import { load, nodes, questionFromQuery, sendTeam } from './past';
import { icon } from '../shell/icon';
import { answerNode, fillRead, questionNode } from './turn';
import type { Answer, AskState, FeedbackResult, History, Urls } from './types';
import { askedLine, clockOf, historyLists, readView, type HistoryItem, type ReadView } from './view';

let root: HTMLElement;
let display: Display;
let urls: Urls;
let me = '';
let form: HTMLFormElement | null;
let input: HTMLTextAreaElement | null;
let submit: HTMLButtonElement | null;
let status: HTMLElement | null;
let stateLine: HTMLElement | null;
let left: HTMLElement | null;
let log: HTMLElement;
let side: HTMLElement | null;
let aside: HTMLElement | null;
let readBody: HTMLElement | null;
let readEmpty = '';
const reads: Record<string, ReadView | null> = {};
let busy = false;

const q = function <T extends Element = HTMLElement>(sel: string, base?: ParentNode | null): T | null {
  return (base || root).querySelector<T>(sel);
};

async function loadState(): Promise<void> {
  const res = await getJson<AskState>(urls.state);
  if (!res.ok) {
    setStatus(stateLine, res.error, 'error');
    return;
  }
  root.dispatchEvent(new CustomEvent('ds:ask-state', { detail: res.data }));
  setStatus(stateLine, stateText(res.data));
  if (left) left.textContent = leftText(res.data.left_today);
  if (submit) submit.disabled = !res.data.can_ask;
}

function historyButton(item: HistoryItem, full: boolean): HTMLButtonElement {
  const btn = el('button', { cls: 'f-nav-item fb-ask-item', attrs: { type: 'button', 'data-ds-ask-pick': item.id,
                                                                     title: [item.text, item.when].filter(Boolean).join(' · ') } });
  if (full) {
    btn.appendChild(el('span', { cls: 'f-col f-gap4 f-grow', children: [
      el('span', { cls: 'f-ellipsis', text: item.text }),
      el('span', { cls: 'f-row-nw f-small', children: [icon(item.icon), document.createTextNode(item.sub)] })] }));
  } else {
    btn.appendChild(icon('chat', 'f-i-muted'));
    btn.appendChild(el('span', { cls: 'f-ellipsis f-grow', text: item.text }));
  }
  return btn;
}

function renderHistory(data: History): void {
  if (!side) return;
  const lists = historyLists(data);
  const parts: [string, HistoryItem[], boolean][] = [['[data-ds-ask-today]', lists.today, true], ['[data-ds-ask-week]', lists.week, false]];
  parts.forEach(function (part) {
    const box = q(part[0], side)!;
    clear(box);
    part[1].forEach(function (item) { box.appendChild(historyButton(item, part[2])); });
  });
  q('[data-ds-ask-today-count]', side)!.textContent = String(lists.count);
  setStatus(q('[data-ds-ask-history-status]', side), lists.empty ? '아직 질문한 내용이 없습니다.' : '');
  select(log.getAttribute('data-ds-ask-current'));
}

/** 내 질문 목록을 읽는다 — 돌려주는 값은 history data(못 읽으면 null). */
async function loadHistory(): Promise<History | null> {
  if (!urls.history) return null;
  const res = await getJson<History>(urls.history);
  if (!res.ok) {
    if (side) setStatus(q('[data-ds-ask-history-status]', side), res.error, 'error');
    return null;
  }
  renderHistory(res.data);
  return res.data;
}

function select(id: string | null): void {
  log.setAttribute('data-ds-ask-current', id || '');
  if (!side) return;
  side.querySelectorAll('[data-ds-ask-pick]').forEach(function (btn) {
    const on = !!id && btn.getAttribute('data-ds-ask-pick') === String(id);
    btn.classList.toggle('is-selected', on);
    if (on) btn.setAttribute('aria-current', 'true'); else btn.removeAttribute('aria-current');
  });
}

/** 옆 창 — 그 답이 주문을 읽었으면 채우고, 아니면 빈 안내(옆 창은 늘 그 자리 — 숨기지 않는다). */
function showRead(id: string | number | null): void {
  if (!readBody) return;
  const rv = id ? reads[id] : null;
  if (rv) {
    fillRead(readBody, rv);
    return;
  }
  clear(readBody);
  readBody.appendChild(el('p', { cls: 'f-small f-muted', text: readEmpty }));
}

/** 지난 질문 하나를 다시 보인다(다시 묻지 않는다) — 이미 화면에 있으면 그리로. */
async function openPast(id: string | null): Promise<void> {
  let card = log.querySelector('[data-question="' + id + '"]');
  select(id);
  showRead(id);
  if (card) {
    if (card.scrollIntoView) card.scrollIntoView({ block: 'nearest' });
    return;
  }
  setStatus(status, '지난 질문을 불러오는 중…');
  const res = await load(urls.question, id);
  if (!res.ok) {
    setStatus(status, res.error, 'error');
    return;
  }
  setStatus(status, '');
  nodes(res.data, { display: display, items: urls.items, me: me }).forEach(function (node) { log.appendChild(node); });
  card = log.querySelector('[data-question="' + id + '"]');
  if (card && card.scrollIntoView) card.scrollIntoView({ block: 'nearest' });
}

/** 새로 받은 답의 물음 · 답 카드를 아래에 잇는다. */
function showAnswer(data: Answer, question: string, elapsed: number): void {
  setStatus(status, '');
  if (left) left.textContent = leftText(data.left_today);
  const qNode = questionNode(data.question || question, askedLine(me, clockOf(), data.masked_count), data.masked);
  qNode.setAttribute('data-question-of', String(data.id));
  const card = answerNode(data, { display: display, items: urls.items, elapsed: elapsed });
  log.appendChild(qNode);
  log.appendChild(card);
  reads[data.id] = readView(data.erp);
  showRead(data.id);
  if (input) input.value = '';
  if (card.scrollIntoView) card.scrollIntoView({ block: 'nearest' });
  log.setAttribute('data-ds-ask-current', String(data.id));
}

async function ask(question: string): Promise<void> {
  if (busy) return;
  busy = true;
  if (submit) submit.disabled = true;
  setStatus(status, '답을 찾는 중…');
  const started = window.performance ? window.performance.now() : Date.now();
  const res = await postJson<Answer>(urls.ask, { question: question });
  const elapsed = (window.performance ? window.performance.now() : Date.now()) - started;
  busy = false;
  if (submit) submit.disabled = false;
  if (!res.ok) {
    setStatus(status, res.error, 'error');
    return;
  }
  showAnswer(res.data, question, elapsed);
  await loadHistory();
}

async function sendFeedback(card: Element, choice: string | null, note: string): Promise<void> {
  const body = feedbackBody(choice, note);
  const line = q('[data-feedback-status]', card);
  if (!body) return;
  setStatus(line, '보내는 중…');
  const res = await postJson<FeedbackResult>(feedbackUrl(urls.feedback, card.getAttribute('data-question')), body);
  if (!res.ok) {
    setStatus(line, res.error, 'error');
    return;
  }
  card.querySelectorAll('[data-feedback]').forEach(function (b) {
    const on = b.getAttribute('data-feedback') === choice;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  setStatus(line, choice === 'wrong'
    ? (res.data.raised && res.data.raised.length ? '감사합니다. 여러 사람이 틀렸다고 신고해 승인 대기에 등록했습니다.'
                                                 : '감사합니다. 틀린 답 신고를 접수했습니다.')
    : '감사합니다. 의견을 기록했습니다.');
}

function onLogClick(event: MouseEvent): void {
  const target = event.target as Element;
  const card = target.closest('[data-question]');
  if (!card || !log.contains(card)) return;
  const fix = q('[data-fix]', card);
  const pick = target.closest('[data-feedback]');
  if (pick) {
    const choice = pick.getAttribute('data-feedback');
    if (choice === 'wrong') {
      fix!.hidden = false;
      q('[data-fix-note]', fix)!.focus();
      return;
    }
    fix!.hidden = true;
    sendFeedback(card, choice, '');
    return;
  }
  const send = target.closest<HTMLButtonElement>('[data-ds-ask-team-send]');
  if (send) {
    sendTeam(urls.team, card, send);
    return;
  }
  if (target.closest('[data-fix-send]')) {
    sendFeedback(card, 'wrong', (q<HTMLTextAreaElement>('[data-fix-note]', fix) || { value: '' }).value || '');
    return;
  }
  if (target.closest('a, button, textarea')) return;
  const id = card.getAttribute('data-question');
  select(id);
  showRead(id);
}

function onSideClick(event: MouseEvent): void {
  const target = event.target as Element;
  const pick = target.closest('[data-ds-ask-pick]');
  if (pick) {
    openPast(pick.getAttribute('data-ds-ask-pick'));
    return;
  }
  if (target.closest('[data-ds-ask-new]')) {
    select(null);
    showRead(null);
    setStatus(status, '');
    if (input) {
      input.value = '';
      input.focus();
    }
  }
}

function start(): void {
  loadState();
  loadHistory();
  showRead(null);
  const asked = questionFromQuery(window.location.search);
  if (asked) openPast(asked);  // 팀 묻기 알림이 여는 질문
}

/** 화면에서 쓸 자리와 주소를 찾아 둔다. */
function findParts(found: HTMLElement): void {
  root = found;
  display = safeJsonParse<Display>(root.getAttribute('data-display'), {});
  urls = { state: root.getAttribute('data-state-url')!, ask: root.getAttribute('data-ask-url')!,
           history: root.getAttribute('data-history-url'), feedback: root.getAttribute('data-feedback-url'),
           question: root.getAttribute('data-question-url'), team: root.getAttribute('data-team-url'),
           items: root.getAttribute('data-item-base') };
  me = root.getAttribute('data-me') || '';
  form = q<HTMLFormElement>('[data-ds-ask-form]');
  input = q<HTMLTextAreaElement>('[data-ds-ask-input]');
  submit = q<HTMLButtonElement>('[data-ds-ask-submit]');
  status = q('[data-ds-ask-status]');
  stateLine = q('[data-ds-ask-state]');
  left = q('[data-ds-ask-left]');
  log = q('[data-ds-ask-log]')!;
  side = document.querySelector<HTMLElement>('[data-ds-ask-side]');
  aside = document.querySelector<HTMLElement>('[data-ds-ask-aside]');
  readBody = aside && q('[data-ds-ask-read]', aside);
  readEmpty = readBody ? readBody.textContent!.trim() : '';
}

export function startAsk(found: HTMLElement): void {
  findParts(found);
  if (form) {
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      const text = String(input ? input.value : '').trim();
      if (!text) {
        setStatus(status, '질문을 적어 주세요.', 'error');
        return;
      }
      ask(text);
    });
  }
  log.addEventListener('click', onLogClick);
  if (side) side.addEventListener('click', onSideClick);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
  else start();
}

const found = document.querySelector<HTMLElement>('[data-ds-ask]');
if (found) startAsk(found);
