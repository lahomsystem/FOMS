/** 서버에 묻고 답을 읽는다. */
import { ask } from '../../shell/hub';
import type { LastSend } from './trace';

/** 서버 답에서 이 창이 읽는 칸. */
export interface Reply {
  success?: boolean;
  error?: string;
  message?: string;
  data?: ReplyData | null;
}

export interface ReplyData {
  error?: string;
  sent?: boolean;
  last?: LastSend | null;
  text?: string;
  configured?: boolean;
  eligible?: boolean;
  ineligible_reason?: string;
  files_count?: number | string;
}

export interface Answer {
  status: number;
  body: Reply | null;
}

/** 주문 등록 답에서 읽는 칸. */
export interface SubmitReply {
  success?: boolean;
  error?: string;
  fields?: string[];
  data?: { order_id?: number | string } | null;
}

/** 마법사가 내놓는 초안 손잡이. */
export interface DraftClient {
  flush?: () => Promise<unknown>;
  submitOrder?: () => Promise<{ data?: SubmitReply | null } | null>;
}

interface SendState {
  kind: string | null;
  busy: boolean;
  sendable: boolean;
  resend: boolean;
  sentPendingSubmit: boolean;
}

export const state: SendState = {
  kind: null,
  busy: false,
  sendable: false,
  resend: false,
  // 이 화면에서 발송에 성공했는데 아직 등록하지 않았는가. 발송만 하고 나가면 주문이 사라지므로
  // wizard.js 의 닫기 확인창이 이 값을 읽는다.
  sentPendingSubmit: false,
};

/**
 * 마법사 루트 엘리먼트.
 * @returns {HTMLElement|null}
 */
function root(): HTMLElement | null {
  return document.getElementById("foms-wizard-root");
}

/**
 * 현재 초안 키.
 * @returns {string} 없으면 빈 문자열.
 */
export function draftKey(): string {
  const el = root();
  return (el && el.getAttribute("data-draft-key")) || "";
}

/**
 * 응답 규약 `{success, data, error}` 를 안전하게 읽는다.
 * @param {Response} res fetch 응답.
 * @returns {Promise<{status:number, body:Object|null}>}
 */
export function readBody(res: Response): Promise<Answer> {
  return res
    .json()
    .then(function (body: Reply | null) {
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
export function errorCode(status: number, body: Reply | null): string {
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
export function flushDraft(): Promise<boolean> {
  const client = ask<DraftClient>('fomsWizardDraftClient');
  if (!client || typeof client.flush !== "function") {
    return Promise.resolve(false);
  }
  return client.flush().then(
    function (ok: unknown) {
      return !!ok;
    },
    function () {
      return false;
    }
  );
}
