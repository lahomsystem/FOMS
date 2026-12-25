/**
 * 문장으로 고치기 묶음 화면 — [data-ds-req]. 화면은 서버가 그리고, 이 스크립트는 누름만 받는다.
 * - [빼기] [data-ds-req-skip] — 줄을 뺄 줄로 표시(다시 누르면 되살림 · aria-pressed). 모두 빼면 [이대로 고치기]가 잠긴다.
 * - [이대로 고치기] — POST …/apply {skip: [뺀 줄 번호]}.
 * - [버리기] · [이 묶음 되돌리기] — 한 번 누르면 무엇이 되는지 한 줄 + 확인 단추가 열리고, 확인을 눌러야 POST …/discard · …/revert.
 * - 물음 [답하기] — POST …/answer {text}(다시 분석 — 뒤에서 도는 일이라 답은 바로 오고 화면이 '분석 중'을 다시 읽는다).
 * 성공하면 이 화면을 다시 읽어 보고를 그린다. 실패는 서버가 준 말을 한 줄로. 분석 중 묶음이면 몇 초 뒤 다시 읽는다.
 * 보내는 동안 다른 단추는 모두 잠근다(두 번 눌러도 한 번만). 글은 textContent 로만 넣는다.
 */

import { postJson, setStatus } from '../shell/dom';

type Control = HTMLButtonElement | HTMLInputElement;

const WAITS: Record<string, string> = { apply: '반영하는 중…', discard: '폐기하는 중…', revert: '되돌리는 중…',
                answer: '다시 분석을 요청하는 중입니다. 잠시만 기다려 주세요.' };

let box: HTMLElement;
let status: HTMLElement | null;
let applyButton: HTMLButtonElement | null;
let skips: HTMLElement[] = [];
let answerInput: HTMLInputElement | null;
let busy = false;

/** 뺀 줄 번호(오름차순 수). */
export function skipList(buttons: Element[]): number[] {
  return buttons.filter(function (b) { return b.getAttribute('aria-pressed') === 'true'; })
    .map(function (b) { return Number(b.getAttribute('data-ds-req-skip')); })
    .sort(function (a, b) { return a - b; });
}

function allControls(): Control[] {
  return Array.from(box.querySelectorAll<Control>('button, [data-ds-req-answer]'));
}

/** 보내는 동안 모든 단추 · 칸을 잠그고, 끝나면(실패) 앞 상태로 되돌린다. */
function lock(on: boolean): void {
  busy = on;
  box.setAttribute('aria-busy', on ? 'true' : 'false');
  allControls().forEach(function (node) {
    if (on) {
      node.setAttribute('data-ds-req-was', node.disabled ? '1' : '0');
      node.disabled = true;
    } else {
      node.disabled = node.getAttribute('data-ds-req-was') === '1';
      node.removeAttribute('data-ds-req-was');
    }
  });
}

async function send(act: string, body?: object): Promise<void> {
  if (busy) return;
  const url = String(box.getAttribute('data-' + act + '-url'));
  lock(true);
  setStatus(status, WAITS[act] as string);
  const res = await postJson(url, body || {});
  if (!res.ok) {
    lock(false);
    syncApply();
    setStatus(status, res.error, 'error');
    return;
  }
  setStatus(status, '완료했습니다. 화면을 다시 불러옵니다.');
  window.location.reload();
}

/** 모두 뺐으면 [이대로 고치기]를 잠근다. */
function syncApply(): void {
  if (!applyButton || busy) return;
  const none = skips.length > 0 && skipList(skips).length === skips.length;
  applyButton.disabled = none;
  if (none) setStatus(status, '모든 항목을 제외했습니다. 반영할 항목을 하나 이상 남겨 주세요.');
  else if (status && !status.classList.contains('is-error')) setStatus(status, '');
}

function toggleSkip(button: HTMLElement): void {
  const on = button.getAttribute('aria-pressed') !== 'true';
  const line = button.closest<HTMLElement>('[data-ds-req-line]')!;
  button.setAttribute('aria-pressed', on ? 'true' : 'false');
  const text = button.querySelector('[data-ds-req-skip-text]');
  if (text) text.textContent = on ? '다시 포함' : '제외';
  button.setAttribute('aria-label', line.getAttribute('data-ds-req-line') + '번 항목 ' + (on ? '다시 포함' : '제외'));
  line.classList.toggle('is-skipped', on);
  const note = line.querySelector<HTMLElement>('[data-ds-req-skipped]');
  if (note) note.hidden = !on;
  syncApply();
}

function openConfirm(wrap: Element, open: boolean): void {
  const ask = wrap.querySelector<HTMLElement>('[data-ds-req-ask]')!;
  const sure = wrap.querySelector<HTMLElement>('[data-ds-req-sure]')!;
  ask.hidden = open;
  sure.hidden = !open;
  if (open) wrap.querySelector<HTMLElement>('[data-ds-req-do]')!.focus();
  else ask.focus();
}

function onClick(event: Event): void {
  const target = event.target as Element | null;
  if (!target || !target.closest || busy) return;
  const skip = target.closest<HTMLElement>('[data-ds-req-skip]');
  if (skip) { toggleSkip(skip); return; }
  if (target.closest('[data-ds-req-apply]')) { send('apply', { skip: skipList(skips) }); return; }
  const wrap = target.closest('[data-ds-req-confirm]');
  if (wrap && target.closest('[data-ds-req-ask]')) { openConfirm(wrap, true); return; }
  if (wrap && target.closest('[data-ds-req-no]')) { openConfirm(wrap, false); return; }
  const go = target.closest('[data-ds-req-do]');
  if (go) send(String(go.getAttribute('data-ds-req-do')));
}

function onAnswer(event: Event): void {
  event.preventDefault();
  const text = String(answerInput ? answerInput.value : '').trim();
  if (!text) {
    setStatus(status, '답을 적어 주세요.', 'error');
    return;
  }
  send('answer', { text: text });
}

/** 묶음 화면 하나를 켠다. */
export function startRequest(found: HTMLElement): void {
  box = found;
  status = box.querySelector('[data-ds-req-act-status]');
  applyButton = box.querySelector('[data-ds-req-apply]');
  skips = Array.from(box.querySelectorAll<HTMLElement>('[data-ds-req-skip]'));
  const answerForm = box.querySelector('[data-ds-req-answer-form]');
  answerInput = box.querySelector('[data-ds-req-answer]');
  box.addEventListener('click', onClick);
  if (answerForm) answerForm.addEventListener('submit', onAnswer);
  if (box.getAttribute('data-ds-req-status-code') === 'analyzing') {
    window.setTimeout(function () { window.location.reload(); }, 5000);  // 다른 창에서 분석 중 — 끝나면 보고가 그려진다
  }
}

const found = document.querySelector<HTMLElement>('[data-ds-req]');
if (found) startRequest(found);
