/** 보내지 않기로 한 저장을 직원에게 알리고 지우기. */

import { device } from './device';
import type { NotSentState, SavedWrite } from './device-types';
import { bodyOf } from './old-drafts';

/** `old` 는 하루가 지난 것, `unknown` 은 누가 적었는지 모르는 것이다. */
export type Notice = NotSentState | 'old' | 'unknown';
export type Notices = Map<number, Notice>;

function customerName(saved: SavedWrite): string {
  return String(bodyOf(saved).payload?.data?.customer_name || '').trim();
}

/** 어느 주문인지. 이름을 모르면 '적던 주문' 이라고 적는다. */
function whichOrders(saves: SavedWrite[]): string {
  const names = [...new Set(saves.map(customerName).filter(Boolean))];
  return names.length ? `${names.join(', ')} 님 주문을` : '적던 주문을';
}

function notSavedText(saves: SavedWrite[], notices: Notices): string {
  const pick = (...wanted: Notice[]): SavedWrite[] => saves.filter(({ id }) => wanted.includes(notices.get(id) as Notice));
  const failed = pick('conflict', 'refused');
  const old = pick('old');
  // 사람 표시가 없는 것은 남의 것일 수 있어 이름을 적지 않는다.
  const unknown = pick('unknown');
  return [
    failed.length && `저장하지 못한 내용이 ${failed.length}건 있습니다. ${whichOrders(failed)} 확인해 주세요.`,
    old.length && `하루가 지난 내용 ${old.length}건은 저장하지 않았습니다. ${whichOrders(old)} 확인하고, 빠진 내용이 있으면 다시 적어 주세요.`,
    unknown.length && `예전에 저장하지 못한 내용 ${unknown.length}건은 누가 적었는지 알 수 없어 저장하지 않았습니다.`,
  ].filter(Boolean).join('\n');
}

/** [확인]을 받은 뒤에 지운다. 충돌한 것은 열어서 고를 수 있게 하루 동안 남긴다. */
export async function tellNotSaved(notices: Notices): Promise<void> {
  if (document.visibilityState !== 'visible' || !notices.size) return;
  const left = (await device.all()).filter(({ id }) => notices.has(id));
  if (!left.length) return;
  window.alert(notSavedText(left, notices));
  await Promise.all(left.map(({ id }) => (notices.get(id) === 'conflict' ? device.mark(id, { told: true }) : device.remove(id))));
}
