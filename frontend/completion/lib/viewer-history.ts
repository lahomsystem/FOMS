/**
 * 뒤로 가기로 사진 창을 닫게 하는 브라우저 기록.
 * 셸은 fomsShellKeep 표시가 있는 기록으로 돌아올 때 화면을 다시 읽지 않는다. 표시 없이 열면 뒤로 가기가 탭을 바꾸고 창만 남는다.
 */
let isPushed = false;
/** 단추로 닫으면서 우리가 부른 뒤로 가기를 기다리는 중. */
let isWaitingOwnBack = false;

function plainState(): Record<string, unknown> {
  const current: unknown = window.history.state;
  if (!current || typeof current !== 'object') return {};
  const { cmpViewer, fomsShellKeep, ...rest } = current as Record<string, unknown>;
  return rest;
}

export function pushViewerStep(): void {
  if (isPushed) return;
  try {
    window.history.replaceState({ ...plainState(), fomsShellKeep: 1 }, '');
    window.history.pushState({ ...plainState(), cmpViewer: 1, fomsShellKeep: 1 }, '');
    isPushed = true;
  } catch (error) {
    // 기록을 못 남기는 브라우저에서는 닫기 단추로만 닫는다.
    console.warn('completion viewer history error', error);
  }
}

/** 창을 단추로 닫았으면 쌓아 둔 기록도 하나 되돌린다. */
export function leaveViewerStep(closedByBack: boolean): void {
  if (!closedByBack && isPushed && window.history.state?.cmpViewer) {
    isWaitingOwnBack = true;
    window.history.back();
  }
  isPushed = false;
}

/** 큰 사진만 닫은 뒤로 가기: 써 버린 기록을 다시 쌓는다. */
export function repushViewerStep(): void {
  isPushed = false;
  pushViewerStep();
}

/** 우리가 부른 뒤로 가기였는가. 한 번 물으면 지워진다. */
export function takeOwnBack(): boolean {
  const wasOwn = isWaitingOwnBack;
  isWaitingOwnBack = false;
  return wasOwn;
}

export function clearKeepMark(): void {
  try {
    window.history.replaceState(plainState(), '');
  } catch (error) {
    console.warn('completion viewer history error', error);
  }
}
