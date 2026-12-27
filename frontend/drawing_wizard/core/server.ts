// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 서버와 주고받기. */
import { API_BASE, ORDER_ID } from './config';
import { wiz } from './state';
import { toast } from './toast';

/**
 * fetch → {status, data} 로 정규화. 파싱 실패도 안전 폴백.
 * @param {string} url
 * @param {Object} [opts]
 * @returns {Promise<{status:number, data:Object}>}
 */
/** 서버 오류 문구 추출: 라우트 핸들러는 `message`, write guard 403 은 `error` 만 채운다.
    한쪽만 읽으면 원인(예: CSRF 재로그인 안내)이 통째로 사라진다. */
export function serverErrorText(r, fallback) {
  const d = (r && r.data) || {};
  let msg = d.message || d.error;
  if (typeof msg === 'object' && msg) { msg = msg.message || ''; }
  return msg || fallback;
}

export function jsonFetch(url, opts) {
  opts = opts || {};
  opts.credentials = 'same-origin';
  return fetch(url, opts).then(function (resp) {
    return resp.json().then(
      function (data) { return { status: resp.status, data: data || {} }; },
      function () { return { status: resp.status, data: { success: false, message: '응답을 해석할 수 없습니다.' } }; }
    );
  });
}

/**
 * 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §3-3): 서버가 원래 시트·지난 차수 시트를
 * 저장된 그대로 지켰거나(kept) 새 시트를 버렸으면(dropped) 화면이 서버와 달라졌다. 알리고 다시 읽는다.
 * @returns {boolean} 다시 읽기로 했으면 true(호출자는 이어지는 PNG 저장을 멈춘다).
 */
export function reloadIfSheetsLocked(report) {
  if (!report || !((report.kept || []).length || (report.dropped || []).length)) { return false; }
  wiz.dirty = false;
  wiz.userDirty = false;
  toast('시공이 끝난 주문이라 원래 도면은 바뀌지 않아요. AS 시트에 그려 주세요. 화면을 다시 불러올게요.');
  window.setTimeout(function () { window.location.reload(); }, 2500);
  return true;
}

export function viewUrl(key) { return API_BASE + '/drawing-wizard/asset-raw?key=' + encodeURIComponent(key); }

let leaving = false; // 나가기 버튼 등 의도적 이탈 시 beforeunload 중복 프롬프트 억제

function exitWizard() {
  if (wiz.dirty && !confirm('저장하지 않은 변경사항이 있습니다. 저장하지 않고 나가시겠습니까?')) { return; }
  leaving = true;
  if (ORDER_ID) {
    window.location.href = '/erp/drawing-workbench/' + ORDER_ID;
  } else if (window.history.length > 1) {
    window.history.back();
  } else {
    window.location.href = '/erp/drawing-workbench';
  }
}
