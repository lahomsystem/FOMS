/** 보낸 기록 칩을 그린다. 이력 창과 함께 쓰는 시각 글과 이름표도 여기 있다. */

declare global {
  interface Window { erpAlimtalkReasonLabel?: (code: unknown) => string }
}

/** 주문에 남아 있는 마지막 발송 기록. */
export interface SentRecord {
  sent_at?: string | null;
  error?: string | null;
  channel?: string | null;
  channel_checked_at?: string | null;
  message_id?: string | null;
  sent_by?: number | string | null;
  sent_by_name?: string | null;
  /** 공유 링크에만 있다. SHARE_KIND_LABELS 의 열쇠. */
  kind?: string | null;
}

type ChipState = 'none' | 'sent' | 'text' | 'failed';

/** 카톡이 안 되어 문자로 대신 보냈을 때 발송 업체가 알려 주는 값. erp-send-trace.js 에도 같은 값이 있다. */
const TEXT_CHANNELS = ['SMS', 'LMS', 'MMS'];

/** 이 화면에 이력 창이 있는지 본다. 태블릿 실측 화면에는 없다. */
function hasPanel(): boolean {
  return !!document.getElementById('erpAlimtalkTraceModal');
}

function isTextChannel(channel: string | null | undefined): boolean {
  return TEXT_CHANNELS.indexOf(String(channel || '').toUpperCase()) !== -1;
}

/** 못 보낸 까닭의 글. 주문 화면은 보내기 스크립트가, 태블릿은 실측 화면이 걸어 둔 함수를 부른다. */
export function shownReason(code: string | null | undefined): string {
  if (typeof window.erpAlimtalkReasonLabel === 'function') {
    return window.erpAlimtalkReasonLabel(code);
  }
  return String(code || '알 수 없는 오류');
}

/**
 * 서버가 준 시각을 밀리초로 바꾼다. 읽을 수 없으면 NaN 이다.
 * 시간대가 없는 글은 두 가지다. 가운데가 빈칸이면 이력 API 가 준 한국 시각이고, 'T' 이면 주문에 남은 UTC 시각이다.
 */
export function parseWhen(value: string | null | undefined): number {
  if (!value) return NaN;
  const raw = String(value).trim();
  if (/(Z|[+-]\d{2}:?\d{2})$/.test(raw)) return new Date(raw).getTime();
  const kst = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}(:\d{2}(\.\d+)?)?)$/.exec(raw);
  if (kst) return new Date(kst[1] + 'T' + kst[2] + '+09:00').getTime();
  return new Date(raw + 'Z').getTime();
}

/** 한국 시각 `MM-DD HH:MM`. 읽을 수 없으면 빈 글자다. 칩이 좁아 연도와 초는 뺀다. */
export function formatWhen(value: string | null | undefined): string {
  if (!value) return '';
  const ms = parseWhen(value);
  if (isNaN(ms)) return '';
  const date = new Date(ms);
  const parts = new Intl.DateTimeFormat('ko-KR', {
    timeZone: 'Asia/Seoul',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(date);
  const pick = function (type: string): string {
    const found = parts.find(function (p) { return p.type === type; });
    return found ? found.value : '';
  };
  const day = pick('month') + '-' + pick('day');
  const clock = pick('hour') + ':' + pick('minute');
  return day + ' ' + clock;
}

function chipState(record: SentRecord | null): ChipState {
  if (!record || (!record.sent_at && !record.error)) return 'none';
  if (record.error) return 'failed';
  return isTextChannel(record.channel) ? 'text' : 'sent';
}

/** 칩에 글 한 토막을 붙인다. 앞에 다른 토막이 있으면 가운뎃점으로 가른다. */
function appendPart(chip: HTMLElement, text: string, className: string): void {
  if (!text) return;
  if (chip.childElementCount > 1) {
    const sep = document.createElement('span');
    sep.className = 'erp-alimtalk-trace__sep';
    sep.textContent = '·';
    chip.appendChild(sep);
  }
  const node = document.createElement('span');
  node.className = className;
  node.textContent = text;
  chip.appendChild(node);
}

/** 앞의 동그라미만 든 칩. 이력 창이 없는 화면에서는 눌러도 열릴 것이 없으므로 단추로 만들지 않는다. */
function startChip(tone: ChipState | 'share', mark: string, clickable: boolean): HTMLElement {
  const chip = document.createElement(clickable ? 'button' : 'span');
  if (clickable) {
    (chip as HTMLButtonElement).type = 'button';
    chip.setAttribute('data-erp-alimtalk-trace-open', '1');
  }
  chip.className = 'erp-alimtalk-trace erp-alimtalk-trace--' + tone;
  chip.setAttribute('data-foms-no-autodismiss', '1');

  const dot = document.createElement('span');
  dot.className = 'erp-alimtalk-trace__dot';
  dot.setAttribute('aria-hidden', 'true');
  dot.textContent = mark;
  chip.appendChild(dot);
  return chip;
}

function chipLabel(state: ChipState, compact: boolean): string {
  if (state === 'failed') return '발송 실패';
  if (state === 'text') return '문자로 보냄';
  if (state === 'sent') return compact ? '보냄' : '예약 안내 보냄';
  return '아직 안 보냄';
}

/** 칩에 마우스를 올리면 나오는 글. 할 말이 없으면 빈 글자다. */
function chipTitle(state: ChipState, clickable: boolean): string {
  if (state === 'none') {
    return '아직 실측 예약 안내를 보내지 않았습니다.' + (clickable ? ' 눌러서 발송 이력을 봅니다.' : '');
  }
  return clickable ? '눌러서 알림톡 발송 이력을 봅니다.' : '';
}

/** 실측 예약 안내 칩. 안 보냈을 때도 그린다. 자리가 비면 보냈는지 알 수 없는 것으로 보인다. compact 는 좁은 화면이라 보낸 사람을 뺀다. */
export function buildChip(record: SentRecord | null, compact: boolean): HTMLElement {
  const state = chipState(record);
  const clickable = hasPanel();
  const chip = startChip(state, state === 'failed' ? '!' : (state === 'none' ? '' : '✓'), clickable);
  appendPart(chip, chipLabel(state, compact), 'erp-alimtalk-trace__label');

  if (state === 'failed') {
    // 손님이 안내를 못 받은 상태라 까닭을 접지 않고 바로 보인다.
    appendPart(chip, shownReason(record!.error), 'erp-alimtalk-trace__reason');
  } else if (state !== 'none') {
    appendPart(chip, formatWhen(record!.sent_at), 'erp-alimtalk-trace__when');
    if (!compact) {
      const who = record!.sent_by_name || (record!.sent_by ? '' : '자동 발송');
      appendPart(chip, who, 'erp-alimtalk-trace__who');
    }
  }

  const title = chipTitle(state, clickable);
  if (title) chip.title = title;
  return chip;
}

export const SHARE_KIND_LABELS: Record<string, string> = { drawing: '도면 링크', estimate: '계약서 링크', bundle: '도면·계약서 링크' };

function shareLabel(record: SentRecord): string {
  const kindLabel = SHARE_KIND_LABELS[record.kind as string] || '링크';
  const via = record.channel === 'sms' ? '문자' : '알림톡';
  return record.error ? kindLabel + ' 발송 실패' : kindLabel + ' ' + via + ' 보냄';
}

/** 공유 링크 칩. 링크는 모든 주문에 보내는 것이 아니어서, 안 보냈으면 만들지 않고 null 을 돌려준다. */
export function buildShareChip(record: SentRecord | null, compact: boolean): HTMLElement | null {
  if (!record || (!record.sent_at && !record.error)) return null;
  const failed = !!record.error;
  const clickable = hasPanel();
  const chip = startChip(failed ? 'failed' : 'share', failed ? '!' : '✓', clickable);
  chip.setAttribute('data-erp-share-trace', '1');
  appendPart(chip, shareLabel(record), 'erp-alimtalk-trace__label');

  if (failed) {
    appendPart(chip, shownReason(record.error), 'erp-alimtalk-trace__reason');
  } else {
    appendPart(chip, formatWhen(record.sent_at), 'erp-alimtalk-trace__when');
    if (!compact) {
      appendPart(chip, record.sent_by_name || '', 'erp-alimtalk-trace__who');
    }
  }
  chip.title = (failed
    ? '고객에게 공유 링크를 보내지 못했습니다.'
    : '고객에게 공유 링크를 보낸 기록입니다.')
    + (clickable ? ' 눌러서 발송 이력을 봅니다.' : '');
  return chip;
}
