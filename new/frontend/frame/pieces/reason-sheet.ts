/**
 * 까닭을 받는 공용 창. 틀은 `templates/frame/pieces/reason_sheet.html` 이고, 여는 쪽이 `window.FomsReasonSheet.open` 을 부른다.
 * 처리기는 document 에 한 번만 달아, 화면 조각이 다시 실려도 겹치지 않는다.
 */

import type { ReasonOptions } from '../../shell/bridges/reason-sheet';
import { offer } from '../../shell/hub';
import { once } from './once';
import { renderReasons, setError, setNotice, setText, syncSelection, translated, translateShell } from './reason-view';

const SHEET = '[data-foms-reason-sheet]';

const state: { reasons: { code: string; label: string }[]; selected: string; requireDetail: boolean; onSubmit: ReasonOptions['onSubmit'] | null } = {
  reasons: [],
  selected: '',
  requireDetail: false,
  onSubmit: null,
};

const getSheet = (): HTMLElement | null => document.querySelector<HTMLElement>(SHEET);

function close(): void {
  const sheet = getSheet();
  state.onSubmit = null;
  if (!sheet) return;
  sheet.hidden = true;
  sheet.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('foms-reason-sheet-open');
}

/** 적는 칸을 비운다. 자리 글은 부를 때마다 달라서, 틀의 기본 글을 처음에 적어 두고 되돌려 쓴다. */
function resetDetail(sheet: HTMLElement, placeholder: string | undefined): void {
  const detail = sheet.querySelector<HTMLTextAreaElement>('[data-foms-reason-detail]');
  if (!detail) return;
  detail.value = '';
  if (detail.getAttribute('data-default-placeholder') === null) {
    detail.setAttribute('data-default-placeholder', detail.getAttribute('placeholder') || '');
  }
  detail.setAttribute('placeholder', placeholder || detail.getAttribute('data-default-placeholder')!);
}

function submitLabel(actionLabel: string | undefined): string {
  // 영어 화면의 [보류] 단추는 상태 이름이 아니라 '보류 걸기' 로 옮긴다.
  if (actionLabel === '보류' && translated('보류') !== '보류') return '보류 걸기';
  return actionLabel || '확인';
}

function show(sheet: HTMLElement): void {
  sheet.hidden = false;
  sheet.setAttribute('aria-hidden', 'false');
  document.body.classList.add('foms-reason-sheet-open');
  sheet.querySelector<HTMLElement>('[data-foms-reason-option]')?.focus();
}

function open(options?: ReasonOptions): void {
  const sheet = getSheet();
  if (!sheet) return;
  const asked: Partial<ReasonOptions> = options || {};
  state.reasons = Array.isArray(asked.reasons) ? asked.reasons : [];
  state.selected = state.reasons.length ? state.reasons[0]!.code : '';
  state.requireDetail = asked.requireDetail === true;
  state.onSubmit = typeof asked.onSubmit === 'function' ? asked.onSubmit : null;

  setText(sheet, '[data-foms-reason-title]', asked.title || '사유 입력');
  setText(sheet, '[data-foms-reason-detail-label]', asked.detailLabel || '상세 사유 (선택)');
  setText(sheet, '[data-foms-reason-submit]', submitLabel(asked.actionLabel));
  translateShell(sheet);
  renderReasons(sheet, state.reasons);
  setNotice(sheet, asked.notice);
  resetDetail(sheet, asked.detailPlaceholder);
  setError(sheet, '');
  show(sheet);
}

function submit(sheet: Element): void {
  if (state.reasons.length && !state.selected) {
    setError(sheet, '사유를 먼저 선택하세요.');
    return;
  }
  const field = sheet.querySelector<HTMLTextAreaElement>('[data-foms-reason-detail]');
  const detail = field ? (field.value || '').trim() : '';
  // 빈 글로 닫아 버리면 부른 쪽이 '취소' 와 '빈 까닭' 을 가리지 못한다.
  if (state.requireDetail && !detail) {
    setError(sheet, '사유를 입력하세요.');
    field?.focus();
    return;
  }
  const handler = state.onSubmit;
  const reason = state.reasons.length ? state.selected : '';
  close();
  handler?.(reason, detail);
}

function onClick(event: Event): void {
  const target = event.target as Element | null;
  if (!target || !target.closest) return;
  if (target.closest('[data-foms-reason-close]')) {
    event.preventDefault();
    close();
    return;
  }
  const sheet = target.closest(SHEET);
  if (sheet && target.closest('[data-foms-reason-submit]')) {
    event.preventDefault();
    submit(sheet);
  }
}

function onChange(event: Event): void {
  const target = event.target as Element | null;
  const sheet = target?.closest?.('[data-foms-reason-option]')?.closest(SHEET);
  if (!sheet) return;
  state.selected = syncSelection(sheet) ?? state.selected;
  setError(sheet, '');
}

once('__FOMS_REASON_SHEET_BOUND', () => {
  document.addEventListener('click', onClick);
  document.addEventListener('change', onChange);
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    const sheet = getSheet();
    if (sheet && !sheet.hidden) close();
  });
  offer('FomsReasonSheet', { open, close }, { forOldScripts: true });
});
