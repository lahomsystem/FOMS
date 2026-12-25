/** 발송하기 전에 묻는 글과 보낸 뒤 알리는 글. */
import type { DispatchState } from './rows';

/** 서버가 발송 요청을 받고 준 답. */
export interface Queued {
  queued?: number;
  total?: number;
  limit?: number;
  /** 한 번에 보낼 수 있는 수를 넘어 나머지를 남겼는지. */
  truncated?: boolean;
  failed?: number;
}

export function confirmText(count: string): string {
  return '오늘 실측한 네이버 건 ' + count + '집을 발송처리합니다.\n\n'
    + '되돌릴 수 없습니다. 구매자에게 "배송 시작"으로 보이고,\n'
    + 'FOMS에서는 취소할 수 없게 됩니다(반품으로만 처리).\n\n'
    + '보내시겠습니까?';
}

export function retryConfirmText(): string {
  return '이 집을 다시 발송처리합니다.\n\n'
    + '되돌릴 수 없습니다. 앞선 시도가 네이버에 이미 닿았다면\n'
    + '두 번 나가지는 않지만(서버가 다시 판정합니다),\n'
    + '성공하면 FOMS에서는 취소할 수 없게 됩니다.\n\n'
    + '보내시겠습니까?';
}

export function queuedText(data: Queued): string {
  const lines = ['발송처리를 요청했습니다 — ' + data.queued + '집. 결과를 기다리는 중…'];
  if (data.truncated) {
    lines.push('대상 ' + data.total + '집 중 상한 ' + data.limit + '집까지만 보냈습니다. '
      + '남은 건은 다시 눌러 주세요.');
  }
  if (data.failed) {
    lines.push('요청하지 못한 집 ' + data.failed + '집이 있습니다.');
  }
  return lines.join(' ');
}

/** `exhausted` 는 끝나기 전에 물을 횟수를 다 쓴 것이다. 그때는 끝나지 않았다고 말해야 다 보낸 줄 알지 않는다. */
export function resultText(state: DispatchState, exhausted: boolean): string {
  if (state.state === 'done') {
    return '오늘 ' + state.sent + '집 발송처리 완료'
      + (state.last_sent_time ? ' (' + state.last_sent_time + ')' : '') + '.';
  }
  let text = '발송된 집 ' + state.sent + '집 · 남은 집 ' + state.count + '집.';
  if (state.failed) {
    text += ' 실패 ' + state.failed + '집 — 사유는 아래 목록에 있습니다.';
  }
  if (exhausted) {
    text += ' 아직 처리 중일 수 있습니다 — 잠시 뒤 새로고침해 확인하세요.';
  }
  return text;
}
