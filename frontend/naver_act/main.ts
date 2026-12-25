/**
 * 발송 띠의 단추를 켠다. 실측 화면의 띠와 작업대의 띠가 함께 쓴다.
 *
 * 발송은 되돌릴 수 없어 한 번 누르면 한 번만 보내야 한다. 셸이 화면을 갈아 끼울 때마다 이 파일이 다시 돌므로,
 * 문서가 아니라 띠에 붙여 떠난 화면의 듣기가 쌓이지 않게 한다.
 */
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

startScreen('.erp-naver-dispatch, .wb-bulkdispatch', '__fomsNaverBulkDispatchBound', (strip) => {
  strip.addEventListener('click', onClick);
});
