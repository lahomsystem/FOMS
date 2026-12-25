/** 서버에 묻고 답을 읽는다. */

export const state = {
  kind: null,
  busy: false,
  sendable: false,
  resend: false,
  // 이 화면에서 발송이 성공했는데 아직 등록하지 않은 상태인가.
  // 발송만 하고 이탈해 주문이 통째로 유실된 사고가 있었다(2026-09-10, 초안 푸시 54건 중 3건).
  // wizard.js 의 닫기 확인창이 이 값을 읽는다.
  sentPendingSubmit: false,
};

/**
 * 마법사 루트 엘리먼트.
 * @returns {HTMLElement|null}
 */
function root() {
  return document.getElementById("foms-wizard-root");
}

/**
 * 현재 초안 키.
 * @returns {string} 없으면 빈 문자열.
 */
export function draftKey() {
  const el = root();
  return (el && el.getAttribute("data-draft-key")) || "";
}

/**
 * 응답 규약 `{success, data, error}` 를 안전하게 읽는다.
 * @param {Response} res fetch 응답.
 * @returns {Promise<{status:number, body:Object|null}>}
 */
export function readBody(res) {
  return res
    .json()
    .then(function (body) {
      return { status: res.status, body: body };
    })
    .catch(function () {
      return { status: res.status, body: null };
    });
}

/**
 * HTTP 상태에서 사유 코드를 유도한다(라우트 미배포 404, 500 등).
 * @param {number} status HTTP 상태 코드.
 * @param {Object|null} body 응답 본문.
 * @returns {string} 사유 코드.
 */
export function errorCode(status, body) {
  if (body && body.error) {
    return String(body.error);
  }
  if (body && body.data && body.data.error) {
    return String(body.data.error);
  }
  if (status === 404) {
    return "not_found";
  }
  if (status === 403) {
    return "forbidden";
  }
  if (status >= 500) {
    return "server_error";
  }
  return "network";
}

/**
 * 현재 폼 상태를 초안 서버에 강제로 굳힌다(디바운스 대기분 포함).
 *
 * 본문은 서버가 저장본으로 조립하므로 flush 실패 시 발송을 진행하면 낡은 내용이
 * 고객에게 나간다 — 실패는 곧 중단이다.
 *
 * @returns {Promise<boolean>} 굳히기 성공 여부.
 */
export function flushDraft() {
  const client = window.fomsWizardDraftClient;
  if (!client || typeof client.flush !== "function") {
    return Promise.resolve(false);
  }
  return client.flush().then(
    function (ok) {
      return !!ok;
    },
    function () {
      return false;
    }
  );
}
