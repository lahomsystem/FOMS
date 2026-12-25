/**
 * 문장으로 고치기 — 넣기. 두 자리에서 같은 길을 쓴다.
 * - 승인 대기 화면 맨 위 한 줄 칸 [data-ds-req-form] — [분석] · Enter.
 * - 물어보기 화면의 [바뀐 내용으로 넣기] [data-ds-ask-change] — 묻는 칸의 글을 보낸다. 묻기(form 보내기 · Enter)와 섞이지 않게
 *   이 단추를 따로 눌러야만 간다. 글이 비면 단추가 잠긴다.
 *
 * POST /api/brain/change-requests {text} — 분석은 뒤에서 도는 일이라 답이 바로 온다. 보내는 동안 칸 · 단추를 잠근다(두 번 눌러도
 * 한 번만 보낸다). 답이 오면 묶음 화면으로 간다(분석을 못 한 묶음도 그 화면이 까닭을 보인다). 실패 · 가림 · 꺼짐은 서버가 준 말을
 * 칸 아래 한 줄로 보인다.
 */

import { postJson, setStatus } from '../shell/dom';
import type { Started } from './types';

interface Parts {
  url: string;
  base: string;
  status: Element | null;
  busy: () => boolean;
  text: () => string;
  lock: (on: boolean) => void;
}

const WAIT = '분석을 요청하는 중입니다. 잠시만 기다려 주세요.';
const EMPTY = '바뀐 내용을 적어 주세요.';

/** 보내기 — 끝나면 묶음 화면으로 간다. 이미 보내는 중이면 아무것도 안 한다. */
async function send(parts: Parts): Promise<void> {
  if (parts.busy()) return;
  const text = String(parts.text() || '').trim();
  if (!text) {
    setStatus(parts.status, EMPTY, 'error');
    return;
  }
  parts.lock(true);
  setStatus(parts.status, WAIT);
  const res = await postJson<Started>(parts.url, { text: text });
  if (!res.ok || !res.data || !res.data.id) {
    parts.lock(false);
    setStatus(parts.status, res.error || '처리하지 못했습니다.', 'error');
    return;
  }
  setStatus(parts.status, '분석을 요청했습니다. 결과는 수정 요청 화면에서 볼 수 있습니다.');
  window.location.assign(parts.base + encodeURIComponent(res.data.id));
}

/** 두 자리가 함께 쓰는 보내기 값 — 주소는 owner 의 data- 칸에서 읽고, 칸을 잠근 뒤 자리마다 다른 일은 onLock 이 한다. */
function partsOf(owner: HTMLElement, input: HTMLInputElement | HTMLTextAreaElement | null | undefined,
                 status: Element | null | undefined, onLock: (on: boolean) => void): Parts {
  let busy = false;
  return {
    url: String(owner.getAttribute('data-start-url')), base: String(owner.getAttribute('data-request-base')),
    status: status || null,
    busy: function () { return busy; },
    text: function () { return input ? input.value : ''; },
    lock: function (on) {
      busy = on;
      if (input) input.disabled = on;
      onLock(on);
    }
  };
}

/** 승인 대기 화면 맨 위 한 줄 칸. */
function bindForm(form: HTMLElement): void {
  const input = form.querySelector<HTMLInputElement>('[data-ds-req-text]');
  const submit = form.querySelector<HTMLButtonElement>('[data-ds-req-submit]');
  const status = form.querySelector('[data-ds-req-status]');
  const parts = partsOf(form, input, status, function (on) {
    if (submit) submit.disabled = on;
    form.setAttribute('aria-busy', on ? 'true' : 'false');
  });
  form.addEventListener('submit', function (event) {
    event.preventDefault();
    send(parts);
  });
}

/** 물어보기 화면 [바뀐 내용으로 넣기] — 묻는 칸의 글을 보낸다(묻기 단추 · Enter 와 따로). */
function bindAsk(button: HTMLButtonElement): void {
  const form = button.closest('[data-ds-ask-form]');
  const input = form && form.querySelector<HTMLTextAreaElement>('[data-ds-ask-input]');
  const status = form && form.querySelector('[data-ds-ask-status]');
  const asks = form && form.querySelector<HTMLButtonElement>('[data-ds-ask-submit]');
  let asksWas = false;  // 묻기 단추의 앞 상태(남은 수가 없으면 물어보기 화면이 잠가 둔다 — 풀 때 그대로 되돌린다)
  const empty = function (): boolean { return !String(input ? input.value : '').trim(); };
  const sync = function (): void { button.disabled = parts.busy() || empty(); };
  const parts = partsOf(button, input, status, function (on) {
    if (asks) {
      if (on) asksWas = asks.disabled;
      asks.disabled = on ? true : asksWas;
    }
    sync();
  });
  if (input) input.addEventListener('input', sync);
  button.addEventListener('click', function (event) {
    event.preventDefault();
    if (empty()) return;
    send(parts);
  });
  sync();
}

function start(): void {
  const form = document.querySelector<HTMLElement>('[data-ds-req-form]');
  if (form) bindForm(form);
  const button = document.querySelector<HTMLButtonElement>('[data-ds-ask-change]');
  if (button) bindAsk(button);
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start, { once: true });
else start();
