/** 직원이 화면을 옮기는 일이 미리 받기보다 먼저 가게 한다. */

/** 직원이 화면을 옮긴 뒤 미리 받기를 쉬는 시간. 새 화면의 스크립트와 그림이 먼저 받아지게 한다. */
const USER_NAV_QUIET_MS = 1500;
const BACKGROUND_RETRY_MS = 300;

/** 아직 끝나지 않은 화면 옮기기. */
export interface PendingNav {
  key: string;
  generation: number;
  promise: Promise<void>;
}

/** 옮기기 · 받기 · 미리 받기가 함께 읽고 쓰는 값. 시각은 모두 `nowTs()` 로 재고, 아직 없으면 -1 이다. */
export const traffic = {
  pendingNav: null as PendingNav | null,
  lastSwapDoneAt: -1,
  /** 직원이 링크를 누르거나 화면을 옮기기 시작한 때. */
  lastUserNavTs: -1,
  /** 받는 중인 미리 받기. 직원이 옮겨 가며 이어받은 것은 여기서 빠져 끊기지 않는다. */
  backgroundControllers: Object.create(null) as Record<string, AbortController>,
};

/** 클릭 이벤트의 `timeStamp` 와 견줄 수 있는 시각. */
export const nowTs = (): number => performance.now();

/** 미리 받기를 시작하기 전에 기다릴 시간(ms). 0 이면 지금 받아도 된다. */
export function backgroundWaitMs(): number {
  if (traffic.pendingNav) return BACKGROUND_RETRY_MS;
  const last = Math.max(traffic.lastSwapDoneAt, traffic.lastUserNavTs);
  if (last < 0) return 0;
  const since = nowTs() - last;
  return since < USER_NAV_QUIET_MS ? Math.max(BACKGROUND_RETRY_MS, USER_NAV_QUIET_MS - since) : 0;
}

/** 받는 중인 미리 받기를 끊는다. 직원이 가려는 화면(`keepKey`)은 끊지 않고 그대로 이어받는다. */
export function abortBackgroundFetches(keepKey?: string): void {
  for (const [key, controller] of Object.entries(traffic.backgroundControllers)) {
    delete traffic.backgroundControllers[key];
    if (key === keepKey) continue;
    try {
      controller.abort();
    } catch (error) {
      console.warn('[erp-shell] 미리 받기 끊기 실패:', key, error);
    }
  }
}

export function noteUserNav(keepKey?: string): void {
  traffic.lastUserNavTs = nowTs();
  abortBackgroundFetches(keepKey);
}
