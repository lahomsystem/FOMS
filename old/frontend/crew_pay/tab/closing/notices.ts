/** 마감을 막는 까닭과 마감 뒤에 생긴 알림을 회계팀이 읽는 글로 바꾼다. 모르는 것은 서버가 준 글을 그대로 보인다. */

import type { Tab } from '../state';
import type { Block, Closing, MonthSummary, Notice, Person } from '../types';
import { monthLabel, signed, won } from '../words';

export function blockText({ code, message }: Block, { people, checked }: Closing = {}, { checks }: MonthSummary = {}): string {
  if (code === 'NOT_OVER') return '이 달이 다 지나야 마감할 수 있습니다.';
  if (code === 'NO_SETTINGS') return '시공비 설정을 먼저 저장해 주세요.';
  if (code === 'NO_PEOPLE') return '이 달에는 드릴 시공비가 없습니다.';
  if (code === 'CHECKS_LEFT' && checks) return `확인 필요가 ${won(checks)}건 남아 있습니다.`;
  if (code === 'NOT_CHECKED' && people) return `확인 끝이 안 된 기사님이 ${won(people - Number(checked))}명 있습니다.`;
  return String(message || '');
}

export function noticeText({ code, worker, month, amount, reopenable, message }: Notice): string {
  const who = worker ? `${worker} 님` : '기사님';
  const whose = `${monthLabel(month)} ${who}`;
  if (code === 'UNPAID_DIFF' && reopenable === false) {
    return `${whose}은 아직 돈을 드리지 않았습니다. 돈을 드린 것으로 표시하면 차액 ${signed(amount)}원이 다음 달 조정으로 들어갑니다.`;
  }
  if (code === 'UNPAID_DIFF') {
    return `${whose} 금액이 ${signed(amount)}원 달라졌습니다. 그 달은 아직 돈을 드리지 않았으니 마감을 풀고 고쳐 주세요.`;
  }
  if (code === 'UNSURE_DIFF') {
    return `${whose} 줄 가운데 확인 필요에 걸린 것이 있어 지난달 조정에 넣지 못했습니다. 차이가 있으면 추가 금액으로 넣어 주세요.`;
  }
  if (code === 'NEGATIVE_TOTAL') {
    return `${who}은 지난달 조정을 넣으니 합계가 ${won(amount)}원으로 0원보다 적습니다. 이번 달은 0원을 드리고, 모자란 ${won(-Number(amount))}원은 다음 달 시공비에서 '지난달 남은 금액'으로 뺍니다.`;
  }
  return String(message || '');
}

/** 한 기사님의 알림. */
export function noticesOf({ state }: Tab, person: Person): Notice[] {
  return (state.data?.closing?.notices ?? []).filter((notice) => notice.worker && notice.worker === person.worker);
}
