/** 화면 아래 알림 글. */
import { toastMs } from '../frame/chrome';
import { add, remove, reuse, type ToastOptions } from '../frame/toast';
import type { Reply } from './answer';
import { els } from './els';
import { serverErrorText } from './server';

/** 알림을 띄운다. 글이 길수록 오래 떠 있고, 오류 알림은 × 를 누를 때까지 남는다. 같은 글을 합치고 쌓는 일은 `frame/toast.ts` 가 한다. */
export function toast(msg: unknown, opts?: ToastOptions | null): HTMLElement | undefined {
  opts = opts || {};
  const ms = toastMs(msg);
  if (reuse(msg, opts, ms)) { return; }
  if (opts.error) { return errorToast(msg, opts.retry); }
  const t = document.createElement('div');
  t.className = 'dws-toast';
  t.textContent = String(msg || '');
  add(els.toastHost, t, msg, opts, ms);
  return;
}

function errorToast(msg: unknown, retry: ToastOptions['retry']): HTMLElement {
  const t = document.createElement('div');
  t.className = 'dws-toast dws-toast-error';
  t.setAttribute('role', 'alert');
  const text = document.createElement('span');
  text.className = 'dws-toast-text';
  text.textContent = String(msg || '');
  t.appendChild(text);
  function close(): void {
    if (remove(t)) { return; }
    // 쌓기 목록에서 이미 빠진 알림이다. 사라지는 중에 단추를 또 눌렀을 때다.
    t.classList.remove('dws-toast-show');
    setTimeout(function () { if (t.parentNode) { t.parentNode.removeChild(t); } }, 240);
  }
  if (typeof retry === 'function') {
    const rb = document.createElement('button');
    rb.type = 'button';
    rb.className = 'dws-toast-retry';
    rb.textContent = '다시 시도';
    rb.addEventListener('click', function () { close(); retry(); });
    t.appendChild(rb);
  }
  const xb = document.createElement('button');
  xb.type = 'button';
  xb.className = 'dws-toast-close';
  xb.setAttribute('aria-label', '닫기');
  xb.textContent = '×';
  xb.addEventListener('click', close);
  t.appendChild(xb);
  return add(els.toastHost, t, msg, { error: true, retry: retry }, 0);
}

/** 실패한 까닭과 다음에 할 일. 답이 없으면(`r` 이 비면) 인터넷이 끊긴 것이고, 있으면 상태 번호로 가른다. */
export function failureText(what: string, r: Reply | null | undefined): string {
  if (!r) { return what + ' — 인터넷 연결이 끊겼거나 불안정합니다. 연결을 확인한 뒤 다시 시도하세요.'; }
  const st = r.status || 0;
  const detail = serverErrorText(r, '');
  if (st === 401 || st === 403) { return what + ' — 권한이 없거나 로그인이 만료되었습니다(' + st + '). ' + (detail ? detail + ' ' : '') + '새로고침 후 다시 로그인하세요.'; }
  if (st === 413) { return what + ' — 파일이 너무 큽니다(413). 더 작은 파일로 다시 시도하세요.'; }
  if (st >= 500) { return what + ' — 서버 오류입니다(' + st + '). 잠시 후 다시 시도하세요.' + (detail ? ' (' + detail + ')' : ''); }
  return what + (detail ? ' — ' + detail : ' (' + st + ')') + ' — 내용을 확인한 뒤 다시 시도하세요.';
}
