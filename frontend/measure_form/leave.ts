/** 화면을 떠날 때 남은 입력을 저장한다. */
import { savePending } from './save';
import { state } from './state';

/** 떠난 뒤 다시 보내는 횟수. 서버가 거절하는 입력을 끝없이 보내지 않게 한다. */
const MAX_RETRIES = 3;

/** 실측 화면이 다시 열려 있는가. 그사이 다시 보내면, 새로 연 화면에서 같은 주문을 저장할 때 제 저장끼리 부딪힌다. */
function isOpenAgain(): boolean {
  return !!document.querySelector(".foms-tablet-measure-split");
}

/**
 * 다른 앱으로 가거나, 창을 닫거나, 다른 화면으로 옮기면 아직 저장하지 않은 것을 바로 보낸다.
 * 떠나면서 보낸 저장이 실패했으면 다음 기회에 다시 보낸다. 저장이 끝나면 듣기를 거둔다.
 */
export function startSaving(leaving: AbortSignal): void {
  const done = new AbortController();
  let retries = 0;
  const send = (): void => {
    savePending().then(function () {
      const isLeft = !!state && state.dirty && !state.conflict;
      if (leaving.aborted && (!isLeft || retries >= MAX_RETRIES)) done.abort();
    });
  };
  const sendAgain = (): void => {
    if (leaving.aborted) {
      if (isOpenAgain() || (state && state.saving)) return;
      retries += 1;
    }
    send();
  };
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "hidden") sendAgain();
  }, { signal: done.signal });
  window.addEventListener("pagehide", sendAgain, { signal: done.signal });
  leaving.addEventListener("abort", function () {
    send();
    document.addEventListener("foms:erp-shell-fragment-swapped", sendAgain, { signal: done.signal });
  }, { once: true });
}
