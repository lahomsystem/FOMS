/** 화면을 떠나거나 돌아와도 저장하지 않은 입력을 잃지 않게 한다. */
import { ask, offer } from '../shell/hub';
import type { OpenOrder } from './model';
import { flushPending } from './save';
import { setState, state } from './state';

const HAND_OVER = "measureFormHandOver";

function saveIfHidden(): void {
  if (document.visibilityState === "hidden") flushPending();
}

/** 지키던 일을 그만두고, 열려 있던 주문을 다음 화면에 넘긴다. */
function handOver(): OpenOrder | null {
  document.removeEventListener("visibilitychange", saveIfHidden);
  window.removeEventListener("pagehide", flushPending);
  return state;
}

/**
 * 다른 앱으로 가거나 창을 닫을 때, 아직 저장하지 않은 것을 보낸다.
 *
 * 실측 화면을 떠난 뒤에도 계속 지킨다. 인터넷이 끊겨 저장하지 못한 입력이 남아 있을 수 있기 때문이다.
 * 실측 화면을 다시 열면 이 파일이 새로 돌므로, 앞 화면이 지키던 주문을 넘겨받는다. 주문을 불러오기 전에 불러야
 * `load` 가 남은 입력부터 보낸다. 주문 묶음을 함께 쓰므로 앞 화면이 저장하는 중이면 두 번 보내지 않는다.
 */
export function startSaving(): void {
  const left = ask<typeof handOver>(HAND_OVER)?.();
  if (left) setState(left);
  document.addEventListener("visibilitychange", saveIfHidden);
  window.addEventListener("pagehide", flushPending);
  offer(HAND_OVER, handOver);
}
