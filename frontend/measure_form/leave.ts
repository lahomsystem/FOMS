/** 화면을 떠날 때 남은 입력을 저장한다. */
import { savePending } from './save';
import { state } from './state';

/**
 * 다른 앱으로 가거나, 창을 닫거나, 다른 화면으로 옮기면 아직 저장하지 않은 것을 바로 보낸다.
 * 떠나면서 보낸 저장이 실패했으면 다음 기회에 다시 보낸다. 저장이 끝나면 듣기를 거둔다.
 */
export function startSaving(leaving: AbortSignal): void {
  const done = new AbortController();
  const send = (): void => {
    savePending().then(function () {
      const isLeft = !!state && state.dirty && !state.conflict;
      if (leaving.aborted && !isLeft) done.abort();
    });
  };
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "hidden") send();
  }, { signal: done.signal });
  window.addEventListener("pagehide", send, { signal: done.signal });
  leaving.addEventListener("abort", function () {
    send();
    document.addEventListener("foms:erp-shell-fragment-swapped", send, { signal: done.signal });
  }, { once: true });
}
