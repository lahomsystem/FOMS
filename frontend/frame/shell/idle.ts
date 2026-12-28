/** 급하지 않은 일을 뒤로 미루는 도구. */

/** 그림 하나가 멈춰 load 가 오지 않아도 이만큼 뒤에는 시작한다. */
const PREWARM_LOAD_FALLBACK_MS = 10 * 1000;
const LATEST_IDLE_MS = 2000;

/** 크롬 계열에만 있는 연결 상태. */
interface Connection {
  saveData?: boolean;
  effectiveType?: string;
}

/** 다음 화면이 그려진 바로 뒤에 한 번 한다. */
export function afterNextPaint(act: () => void): void {
  window.requestAnimationFrame(() => { window.setTimeout(act, 0); });
}

/** 데이터 절약을 켰거나 2G 로 이어진 기기인지. 이런 기기에서는 꼭 필요한 것만 미리 받는다. */
export function saveDataRequested(): boolean {
  const { connection } = navigator as Navigator & { connection?: Connection | null };
  return !!connection && (!!connection.saveData || /(^|-)2g$/.test(connection.effectiveType ?? ''));
}

/** 문서를 다 읽은 뒤에 한 번 한다. 이미 다 읽었으면 바로 한다. */
export function afterLoad(act: () => void): void {
  if (document.readyState === 'complete') {
    act();
    return;
  }
  let done = false;
  const once = (): void => {
    if (done) return;
    done = true;
    act();
  };
  window.addEventListener('load', once);
  window.setTimeout(once, PREWARM_LOAD_FALLBACK_MS);
}

/** `delayMs` 뒤 브라우저가 한가할 때 한다. 한가한 때를 알려 주지 않는 사파리에서는 바로 한다. */
export function whenIdle(act: (deadline?: IdleDeadline) => void, delayMs: number): void {
  window.setTimeout(() => {
    if (typeof window.requestIdleCallback === 'function') window.requestIdleCallback(act, { timeout: LATEST_IDLE_MS });
    else act();
  }, delayMs);
}
