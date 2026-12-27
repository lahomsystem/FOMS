/** 불량 알리기 창에 보이는 것과, 창이 열려 있는 동안 고른 것. */

import { attr } from '../lib/dom';
import { T } from '../lib/words';

/** 창을 열 때마다 새로 만든다. */
export interface Report {
  box: HTMLElement;
  /** 불량을 알릴 작업 시트. 첫 화면에는 여럿 있을 수 있다. */
  page: HTMLElement;
  opener: HTMLElement;
  orderId: string;
  /** 다시 눌러도 같은 불량을 두 번 적지 않게 하는 열쇠. */
  key: string;
  reason: string;
  photo: File | null;
  /** 고른 사진을 창에 보여 주는 임시 주소. */
  preview: string;
  /** 이미 올린 사진. 다시 알릴 때 또 올리지 않는다. */
  uploaded: { photo: File; id: unknown } | null;
  busy: boolean;
  closed: boolean;
}

const REASON = 'data-foms-defect-report-reason';
const MEMO = 'memo';
const MEMO_MAX = 100;

/** 창 안의 자리. `name` 은 `data-foms-defect-report-…` 의 뒷말이다. */
export const part = <E extends HTMLElement = HTMLElement>({ box }: Report, name: string): E | null => (
  box.querySelector<E>(`[data-foms-defect-report-${name}]`));

function newKey(): string {
  // randomUUID 는 크롬 92 · 사파리 15.4 부터 있다.
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `dfx-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function newReport(box: HTMLElement, page: HTMLElement, opener: HTMLElement): Report {
  return {
    box, page, opener, orderId: attr(page, 'data-order-id'), key: newKey(),
    reason: '', photo: null, preview: '', uploaded: null, busy: false, closed: false,
  };
}

export function showError(report: Report, text: string): void {
  const line = part(report, 'error');
  if (!line) return;
  line.textContent = text;
  line.hidden = !text;
}

/** `label` 은 보내는 동안 [알리기]에 적을 글이다. 비우면 다시 누를 수 있다. */
export function setBusy(report: Report, label: string): void {
  report.busy = label !== '';
  const send = part(report, 'send');
  if (send) send.textContent = label || T('알리기');
  const panel = report.box.querySelector('[role="dialog"]');
  if (report.busy) panel?.setAttribute('aria-busy', 'true');
  else panel?.removeAttribute('aria-busy');
  const memo = part<HTMLInputElement>(report, MEMO);
  if (memo) memo.readOnly = report.busy;
}

export function chooseReason(report: Report, reason: string): void {
  report.reason = reason;
  report.box.querySelectorAll(`[${REASON}]`).forEach((chip) => {
    chip.setAttribute('aria-pressed', String(reason !== '' && attr(chip, REASON) === reason));
  });
  const send = part(report, 'send');
  if (reason) send?.removeAttribute('aria-disabled');
  else send?.setAttribute('aria-disabled', 'true');
}

export function forgetPreview(report: Report): void {
  if (report.preview) URL.revokeObjectURL(report.preview);
  report.preview = '';
}

export function setPhoto(report: Report, photo: File | null): void {
  forgetPreview(report);
  report.photo = photo;
  report.preview = photo ? URL.createObjectURL(photo) : '';
  const holder = part(report, 'preview');
  if (holder) holder.hidden = !photo;
  const image = part<HTMLImageElement>(report, 'img');
  if (photo) image?.setAttribute('src', report.preview);
  else image?.removeAttribute('src');
}

/** 메모는 한 줄이다. 빈칸이 이어지면 하나로 줄인다. */
export const memoOf = (report: Report): string => (
  (part<HTMLInputElement>(report, MEMO)?.value ?? '').split(/\s+/).filter(Boolean).join(' ').slice(0, MEMO_MAX));

/** 지난번에 고른 것을 모두 비운다. */
export function clearWindow(report: Report): void {
  const who = part(report, 'who');
  if (who) who.textContent = [attr(report.opener, 'data-foms-defect-name'), `#${report.orderId}`].filter(Boolean).join(' ');
  for (const name of [MEMO, 'file']) {
    const field = part<HTMLInputElement>(report, name);
    if (field) field.value = '';
  }
  showError(report, '');
  setBusy(report, '');
  setPhoto(report, null);
  chooseReason(report, '');
}
