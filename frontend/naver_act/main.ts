/**
 * 발송 띠의 단추를 켠다. 실측 화면의 띠와 작업대의 띠가 함께 쓴다.
 *
 * 작업대는 일을 하나 마칠 때마다 화면을 통째로 다시 받아 띠도 새로 그린다. 그래서 누름을 띠가 아니라 문서에서 듣는다.
 * 발송은 되돌릴 수 없어 한 번 누르면 한 번만 보내야 한다. 이 파일은 셸이 화면을 갈아 끼울 때마다 다시 돌므로,
 * 앞서 단 듣기를 떼고 새로 단다.
 */
import { ask, offer } from '../shell/hub';
import type { Stop } from '../shell/screen';
import { startScreen } from '../shell/start';
import { retryOne, runBulk } from './bulk_dispatch';

function onClick(event: Event): void {
  if (!(event.target instanceof Element)) return;
  const bulk = event.target.closest<HTMLButtonElement>('[data-naver-bulk-dispatch-run]');
  if (bulk && !bulk.disabled) {
    event.preventDefault();
    void runBulk(bulk);
    return;
  }
  const retry = event.target.closest<HTMLButtonElement>('[data-naver-dispatch-retry]');
  if (retry && !retry.disabled) {
    event.preventDefault();
    void retryOne(retry);
  }
}

const STOP = 'stopNaverDispatch';

startScreen('.erp-naver-dispatch, .wb-bulkdispatch', '__fomsNaverBulkDispatchBound', () => {
  ask<Stop>(STOP)?.();
  document.addEventListener('click', onClick);
  offer<Stop>(STOP, () => document.removeEventListener('click', onClick));
});
