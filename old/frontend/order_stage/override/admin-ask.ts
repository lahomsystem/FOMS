/** 막힌 일을 관리자가 까닭을 적고 넘기게 한다. */
import { askReason as openReasonSheet } from '../../shell/bridges/reason-sheet';
import { offer } from '../../shell/hub';
import type { OrderPage, RetryRequest, RetryResult } from './types';

const SHEET_SEL = '[data-foms-reason-sheet]';

// 사유를 받아 다시 보낼 수 있는 거부 코드. 이 밖은 손대지 않는다.
const RETRYABLE_CODES = [
  'USE_CS_COMPLETE',
  'INVALID_STAGE',
  'QUEST_INCOMPLETE',
  'HOLD_ACTIVE',
  'AS_ACTIVE',
  'COMMAND_REQUIRED',
  'DRAWING_STATUS',
  'EVIDENCE_MISSING',
  'OVERRIDE_BLOCK',
  // 공정 네 칸을 다 못 채운 제작 완료. 관리자만 사유를 적고 넘긴다. 서버 GATE_STEPS_INCOMPLETE 와 같은 글자다.
  'STEPS_INCOMPLETE',
  // 도면을 고치는 중인 제작 완료. 관리자만 사유를 적고 넘긴다. 서버 GATE_DRAWING_REVISING 과 같은 글자다.
  'DRAWING_REVISING',
  // 최종 도면을 다 올리기 전에 생산으로 넘기기. 관리자만 사유를 적고 넘긴다. 서버 GATE_FINAL_DRAWING_PENDING 과 같은 글자다.
  'FINAL_DRAWING_PENDING'
];

export function canOverride(): boolean {
  return String((window as OrderPage).MY_ROLE || '').toUpperCase() === 'ADMIN';
}

function isRetryable(code: string | null | undefined): boolean {
  const c = String(code || '').trim().toUpperCase();
  if (!c) {
    return false;
  }
  return RETRYABLE_CODES.indexOf(c) !== -1;
}

// 다시 보낼 때는 본문에 사유가 더해진다. 같은 열쇠로 다른 내용을 보내면 서버가 409 로
// 거절하므로 열쇠를 새로 만든다.
function newIdempotencyKey(): string {
  try {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') {
      return window.crypto.randomUUID();
    }
  } catch (_) { /* 구형 브라우저는 아래 대체 경로 */ }
  return 'ovr-' + Date.now() + '-' + Math.random().toString(16).slice(2, 10);
}

function cloneHeaders(headers: Record<string, string> | null | undefined): Record<string, string> {
  const out: Record<string, string> = {};
  Object.entries(headers || {}).forEach(function ([name, value]) {
    if (name.toLowerCase() === 'idempotency-key') {
      return;
    }
    out[name] = value;
  });
  if (!out['Content-Type']) {
    out['Content-Type'] = 'application/json';
  }
  return out;
}

function cloneBody(body: object | null | undefined): Record<string, unknown> {
  return body && typeof body === 'object' ? { ...body } : {};
}

/**
 * 사유 시트를 띄우고 사용자가 적은 사유를 돌려준다. 취소하면 빈 글이고, 이 화면에 시트가 없으면 null 이다.
 * 시트는 취소를 알려 주지 않아서 hidden 속성이 바뀌는지 지켜본다.
 */
function askReason({ title, message }: Pick<RetryRequest, 'title' | 'message'>): Promise<string | null> {
  return new Promise(function (resolve) {
    let settled = false;
    let observer: MutationObserver | null = null;

    function finish(value: string): void {
      if (settled) {
        return;
      }
      settled = true;
      if (observer) {
        observer.disconnect();
      }
      resolve(value);
    }

    const sheet = document.querySelector<HTMLElement>(SHEET_SEL);
    const opened = openReasonSheet({
      title: title || '관리자 권한으로 진행',
      actionLabel: '사유 적고 강제 진행',
      reasons: null,
      detailLabel: message ? '사유(필수) — ' + message : '사유(필수)',
      // 시트가 빈 사유를 받지 않으므로, 아래에서 빈 글로 끝나는 것은 취소뿐이다.
      requireDetail: true,
      onSubmit: function (_reason, detail) {
        finish(String(detail || '').trim());
      }
    });
    if (!sheet || !opened) {
      resolve(null);
      return;
    }

    observer = new MutationObserver(function () {
      if (sheet.hidden) {
        finish('');
      }
    });
    observer.observe(sheet, { attributes: true, attributeFilter: ['hidden'] });
  });
}

/**
 * 서버가 막았을 때 부른다. 관리자면 사유를 물어 딱 한 번 다시 보낸다.
 */
export function retry<Answer extends { success?: boolean }>(options: RetryRequest): Promise<RetryResult<Answer>> {
  if (!canOverride()) {
    return Promise.resolve({ retried: false, reason: 'not-admin' });
  }
  if (!isRetryable(options.code)) {
    return Promise.resolve({ retried: false, reason: 'not-retryable' });
  }
  if (!document.querySelector(SHEET_SEL)) {
    return Promise.resolve({ retried: false, reason: 'no-sheet' });
  }

  return askReason({ title: options.title, message: options.message }).then(function (reason): RetryResult<Answer> | Promise<RetryResult<Answer>> {
    if (reason === null) {
      return { retried: false, reason: 'no-sheet' };
    }
    if (!reason) {
      return { retried: false, reason: 'cancelled' };
    }

    const headers = cloneHeaders(options.headers);
    headers['Idempotency-Key'] = newIdempotencyKey();
    const body = cloneBody(options.body);
    body.admin_override = true;
    body.override_reason = reason;
    if (Object.prototype.hasOwnProperty.call(body, 'idempotency_key')) {
      body.idempotency_key = headers['Idempotency-Key'];
    }

    return sendOnce<Answer>(options, headers, body, reason);
  });
}

// 한 번만 다시 보낸다. 또 막히면 그 답을 그대로 돌려준다.
function sendOnce<Answer extends { success?: boolean }>(
  options: RetryRequest,
  headers: Record<string, string>,
  body: Record<string, unknown>,
  reason: string,
): Promise<RetryResult<Answer>> {
  return fetch(options.url, {
    method: String(options.method || 'POST').toUpperCase(),
    headers: headers,
    body: JSON.stringify(body)
  })
    .then(function (res) {
      return res.json()
        .catch(function () { return null; })
        .then(function (data: Answer | null): RetryResult<Answer> {
          const ok = !!(res.ok && data && data.success);
          return {
            retried: true,
            ok: ok,
            status: res.status,
            data: data,
            reason: reason
          };
        });
    })
    .catch(function (err): RetryResult<Answer> {
      return {
        retried: true,
        ok: false,
        status: 0,
        data: null,
        reason: reason,
        error: String((err && err.message) || err || '네트워크 오류')
      };
    });
}

export function startAdminOverride(): void {
  offer('FomsAdminOverride', {
    canOverride: canOverride,
    retry: retry,
    RETRYABLE_CODES: RETRYABLE_CODES.slice()
  }, { forOldScripts: true });
}
