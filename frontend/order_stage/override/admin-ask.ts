/** 막힌 일을 관리자가 까닭을 적고 넘기게 한다. */
import { offer } from '../../shell/hub';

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
  // 제작 완료 검수 전(공정 4칸 미완, 2026-11-21) — 관리자만 사유 적고 넘긴다. 서버 GATE_STEPS_INCOMPLETE 와 같은 글자.
  'STEPS_INCOMPLETE',
  // 제작 완료 도면 고치는 중(2026-11-25 "제작 완료도 막기") — 보류처럼 관리자만 사유 적고 넘긴다. 서버 GATE_DRAWING_REVISING.
  'DRAWING_REVISING',
  // 최종 도면을 다 올리기 전 생산으로 넘기기(2026-12-15) — 관리자만 사유 적고 넘긴다. 서버 GATE_FINAL_DRAWING_PENDING.
  'FINAL_DRAWING_PENDING'
];

function canOverride() {
  return String(window.MY_ROLE || '').toUpperCase() === 'ADMIN';
}

function isRetryable(code) {
  const c = String(code || '').trim().toUpperCase();
  if (!c) {
    return false;
  }
  return RETRYABLE_CODES.indexOf(c) !== -1;
}

// 재시도 본문은 원래 본문과 달라진다 — 같은 멱등 키를 다시 쓰면 서버가
// request_hash 불일치로 409 를 낸다. 그래서 키를 새로 만든다.
function newIdempotencyKey() {
  try {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') {
      return window.crypto.randomUUID();
    }
  } catch (_) { /* 구형 브라우저는 아래 대체 경로 */ }
  return 'ovr-' + Date.now() + '-' + Math.random().toString(16).slice(2, 10);
}

function cloneHeaders(headers) {
  const out = {};
  const src = headers || {};
  Object.keys(src).forEach(function (k) {
    if (String(k).toLowerCase() === 'idempotency-key') {
      return;
    }
    out[k] = src[k];
  });
  if (!out['Content-Type']) {
    out['Content-Type'] = 'application/json';
  }
  return out;
}

function cloneBody(body) {
  const out = {};
  if (body && typeof body === 'object') {
    Object.keys(body).forEach(function (k) {
      out[k] = body[k];
    });
  }
  return out;
}

/**
 * 사유 시트를 띄우고 사용자가 적은 사유를 돌려준다(취소하면 빈 문자열).
 * 시트에는 취소 콜백이 없어서 hidden 속성 변화를 지켜본다.
 */
function askReason(opts) {
  return new Promise(function (resolve) {
    const sheet = document.querySelector(SHEET_SEL);
    if (!sheet || !window.FomsReasonSheet || typeof window.FomsReasonSheet.open !== 'function') {
      resolve(null);
      return;
    }
    let settled = false;
    let observer = null;

    function finish(value) {
      if (settled) {
        return;
      }
      settled = true;
      if (observer) {
        observer.disconnect();
      }
      resolve(value);
    }

    let label = '사유(필수)';
    if (opts.message) {
      label = label + ' — ' + opts.message;
    }

    window.FomsReasonSheet.open({
      title: opts.title || '관리자 권한으로 진행',
      actionLabel: '사유 적고 강제 진행',
      reasons: null,
      detailLabel: label,
      // 빈 사유 제출은 시트가 막는다 — 그래야 아래 hidden 감시가 오직 '취소' 만 잡는다.
      requireDetail: true,
      onSubmit: function (_reason, detail) {
        finish(String(detail || '').trim());
      }
    });

    if (typeof window.MutationObserver === 'function') {
      observer = new window.MutationObserver(function () {
        if (sheet.hidden) {
          finish('');
        }
      });
      observer.observe(sheet, { attributes: true, attributeFilter: ['hidden'] });
    }
  });
}

/**
 * 거부 응답을 받은 호출부가 부르는 재시도 진입점.
 * @param {Object} opts url·method·headers·body·code·message·title
 * @returns {Promise<Object>} {retried, ok, status, data, reason}
 */
function retry(opts) {
  const options = opts || {};
  if (!canOverride()) {
    return Promise.resolve({ retried: false, reason: 'not-admin' });
  }
  if (!isRetryable(options.code)) {
    return Promise.resolve({ retried: false, reason: 'not-retryable' });
  }
  if (!document.querySelector(SHEET_SEL)) {
    return Promise.resolve({ retried: false, reason: 'no-sheet' });
  }

  return askReason({ title: options.title, message: options.message }).then(function (reason) {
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

    return sendOnce(options, headers, body, reason);
  });
}

// 딱 한 번만 다시 보낸다. 또 거부면 그대로 돌려준다(2차 재시도 없음).
function sendOnce(options, headers, body, reason) {
  return fetch(options.url, {
    method: String(options.method || 'POST').toUpperCase(),
    headers: headers,
    body: JSON.stringify(body)
  })
    .then(function (res) {
      return res.json()
        .catch(function () { return null; })
        .then(function (data) {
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
    .catch(function (err) {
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
