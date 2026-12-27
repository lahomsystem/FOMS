// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 화면 아래 알림 글. */
import { els } from './els';
import { serverErrorText } from './server';

/**
 * 토스트. 최소 4초, 긴 글은 글자 수만큼 더 오래 떠 있다(최대 12초, wizard-chrome.js toastMs).
 * 예전 2.6초는 읽기 전에 사라졌다(2026-10-25 평가 보통-6).
 * opts.error=true 면 오류 토스트: 닫기(×)를 누를 때까지 남고, opts.retry(함수)가 있으면 '다시 시도' 버튼을 단다.
 * 쌓기(wizard-toast.js, 2026-10-25 실화면 QA): 같은 글이 떠 있으면 새로 쌓지 않고 '(n)'으로 합치고, opts.key 가 같은
 * 알림(일괄 저장 'n/N 처리 중')은 그 하나를 고쳐 쓰며, 한 번에 3개까지만 보인다. 모달 창이 열려 있으면 그 창 위에 띄운다.
 */
export function toast(msg, opts) {
  opts = opts || {};
  const ms = window.FomsWizardChrome ? window.FomsWizardChrome.toastMs(msg) : 4000;
  const T = window.FomsWizardToast;
  if (T && T.reuse(msg, opts, ms)) { return; }
  if (opts.error) { return errorToast(msg, opts.retry); }
  const t = document.createElement('div');
  t.className = 'dws-toast';
  t.textContent = String(msg || '');
  if (T) { T.add(els.toastHost, t, msg, opts, ms); return; }
  els.toastHost.appendChild(t);   // (wizard-toast.js 를 못 받았을 때만 — 예전처럼 쌓인다)
  requestAnimationFrame(function () { t.classList.add('dws-toast-show'); });
  setTimeout(function () {
    t.classList.remove('dws-toast-show');
    setTimeout(function () { if (t.parentNode) { t.parentNode.removeChild(t); } }, 240);
  }, ms);
}

function errorToast(msg, retry) {
  const T = window.FomsWizardToast;
  const t = document.createElement('div');
  t.className = 'dws-toast dws-toast-error';
  t.setAttribute('role', 'alert');
  const text = document.createElement('span');
  text.className = 'dws-toast-text';
  text.textContent = String(msg || '');
  t.appendChild(text);
  function close() {
    if (T && T.remove(t)) { return; }   // 쌓기 목록에서도 뺀다(같은 글 오류가 사라진 알림에 합쳐지지 않게)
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
  if (T) { return T.add(els.toastHost, t, msg, { error: true, retry: retry }, 0); }
  els.toastHost.appendChild(t);
  requestAnimationFrame(function () { t.classList.add('dws-toast-show'); });
  return t;
}

/** 실패 원인 + 다음 행동 문구. 네트워크 끊김(응답 없음)과 서버 오류(상태 코드)를 가른다. */
export function failureText(what, r) {
  if (!r) { return what + ' — 인터넷 연결이 끊겼거나 불안정합니다. 연결을 확인한 뒤 다시 시도하세요.'; }
  const st = r.status || 0;
  const detail = serverErrorText(r, '');
  if (st === 401 || st === 403) { return what + ' — 권한이 없거나 로그인이 만료되었습니다(' + st + '). ' + (detail ? detail + ' ' : '') + '새로고침 후 다시 로그인하세요.'; }
  if (st === 413) { return what + ' — 파일이 너무 큽니다(413). 더 작은 파일로 다시 시도하세요.'; }
  if (st >= 500) { return what + ' — 서버 오류입니다(' + st + '). 잠시 후 다시 시도하세요.' + (detail ? ' (' + detail + ')' : ''); }
  return what + (detail ? ' — ' + detail : ' (' + st + ')') + ' — 내용을 확인한 뒤 다시 시도하세요.';
}
