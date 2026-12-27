/** 보낸 뒤 결과가 나올 때까지 지켜본다. */
import { type DispatchState, paintRow } from './rows';

/** 처리 주소의 앞부분. */
export const BASE = '/admin/naver-ingest/';
const STATE_ENDPOINT = BASE + 'bulk-dispatch/state';
const POLL_MS = 3000;
const POLL_MAX = 20;

/** 무엇을 기다리고, 끝나면 무엇을 할지. */
export interface Plan {
  /** 누른 단추. 이 단추가 든 띠에 글을 띄운다. */
  anchor: HTMLElement;
  isDone(state: DispatchState): boolean;
  progress(state: DispatchState): string;
  /** `exhausted` 는 끝나기 전에 물을 횟수를 다 쓴 것이다. */
  finish(state: DispatchState, exhausted: boolean): void;
}

/** 띠 안에 알린다. 적을 자리가 없으면 알림 창을 띄워, 결과를 아무 데도 말하지 않는 일이 없게 한다. */
export function say(el: HTMLElement, text: string): void {
  const box = (el.closest('details') || document).querySelector<HTMLElement>('[data-naver-bulk-dispatch-status]');
  if (!box) {
    window.alert(text);
    return;
  }
  box.hidden = false;
  box.textContent = text;
}

/** 어디까지 보냈는지 묻는다. 못 받으면 null 이고 다음 차례에 다시 묻는다. */
async function readState(): Promise<DispatchState | null> {
  try {
    const response = await fetch(STATE_ENDPOINT, { credentials: 'same-origin' });
    const body = await response.json();
    return (body && body.success && body.data) || null;
  } catch {
    return null;
  }
}

/**
 * 끝날 때까지 3초마다 묻는다. `lastMark` 는 앞에서 본 수이고, `samePasses` 는 그 수가 그대로였던 횟수다.
 * 스무 번을 물어도 안 끝나면 멈추고 아직 끝나지 않았다고 알린다.
 */
export async function watch(plan: Plan, tries = 0, lastMark = '', samePasses = 0): Promise<void> {
  const state = await readState();
  const exhausted = tries + 1 >= POLL_MAX;
  if (!state) {
    // 못 읽었을 뿐 발송은 서버가 이어서 한다.
    if (exhausted) say(plan.anchor, '결과를 읽지 못했습니다 — 잠시 뒤 새로고침해 확인하세요.');
    else window.setTimeout(() => { void watch(plan, tries + 1, lastMark, samePasses); }, POLL_MS);
    return;
  }
  (state.day_rows || []).forEach(paintRow);
  const mark = state.sent + '/' + state.failed;
  const stalled = mark === lastMark ? samePasses + 1 : 0;
  // 실패는 기다린다고 풀리지 않는다. 실패한 집이 있고 수가 네 번 그대로면 멈춘다.
  const stuck = state.failed > 0 && stalled >= 4;
  const done = plan.isDone(state);
  if (!done && !exhausted && !stuck) {
    say(plan.anchor, plan.progress(state));
    window.setTimeout(() => { void watch(plan, tries + 1, mark, stalled); }, POLL_MS);
    return;
  }
  plan.finish(state, exhausted && !done);
}
