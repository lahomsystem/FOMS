/**
 * 시작이나 완료를 취소하면 제작 시작까지 취소되는지 창을 열 때 미리 알린다.
 * 판단은 서버만 한다. 저장할 때 창에 무엇을 보였는지 함께 보내고, 실제와 다르면 서버가 아무것도 바꾸지 않고 멈춘다.
 */

import { root } from '../lib/home';
import { type Choice, type Modal, type ModalPlan, type Pending, modal } from '../lib/links';

const START_ONLY = '이 주문에서 시작한 도면이 이것뿐이라 제작 시작도 같이 취소돼요.';
const WORK_ONLY = '이 주문에서 작업한 도면이 이것뿐이라 제작 시작도 같이 취소돼요.';
const CANCELS = ['release', 'remove', 'undo'];
const PREVIEW_URL = '/api/production/part-marks/cancel-preview';
/** 이만큼 기다려도 답이 없으면 알림 없이 창을 쓰게 한다. */
const WAIT_MS = 3000;
const CHANGED = '안내가 바뀌었어요. 읽어 보고 다시 눌러 주세요.';
/** 창에 보인 것과 실제가 다르다는 거절. */
const STALE = 'CANCEL_NOTICE_STALE';

type Body = Record<string, unknown>;

/** 창을 열 때 물어본 취소 단추와, 그중 제작 시작도 취소된다고 창에 보인 것. `pending.cancel` 에 둔다. */
export interface Asked {
  choices: readonly Choice[];
  bodyFor: (action: string, target?: number | null) => Body;
  /** 단추를 고르지 않고 바로 취소하는 창. */
  single: boolean;
  shown: Set<string>;
  /** 지금 창에 보이는 알림. */
  line: string;
  /** 서버의 답을 기다리는 중. */
  waiting: boolean;
  /** 기다리는 동안 [실행]을 눌렀으면 답이 온 뒤 이어서 할 일. */
  go?: (() => void) | undefined;
}

interface Preview {
  success?: boolean;
  data?: { run_cancelled?: boolean };
}

const askedIn = (pending: Pending): Asked | undefined => pending.cancel as Asked | undefined;

const keyOf = (action: unknown, target: unknown): string => `${action}:${target ?? ''}`;

/** 이 취소로 제작 시작도 취소되는지 묻는다. 답을 못 받으면 아니라고 본다. */
async function cancelsStart(body: Body): Promise<boolean> {
  const query = Object.entries(body).map(([name, value]) => `${name}=${encodeURIComponent(String(value ?? ''))}`).join('&');
  try {
    const response = await fetch(`${PREVIEW_URL}?${query}`, {
      method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' },
    });
    const reply = response.ok ? await response.json() as Preview | null : null;
    return reply?.success === true && reply.data?.run_cancelled === true;
  } catch {
    return false;
  }
}

function lineOf({ single }: Asked, hits: readonly Choice[]): string {
  const [first] = hits;
  if (!first) return '';
  if (single) return first[0] === 'undo' ? WORK_ONLY : START_ONLY;
  return `${hits.map(([, text]) => `[${text}]`).join(' · ')}를 누르면 제작 시작도 같이 취소돼요.`;
}

/** 기다리는 동안 누른 것을 잇는다. 창의 알림이 바뀌었으면 읽고 다시 누르게 한다. */
function resume(win: Modal, pending: Pending, asked: Asked, same: boolean): void {
  const { go } = asked;
  if (!go) return;
  asked.go = undefined;
  pending.busy = false;
  win.busy(false, pending.run);
  if (same) go();
  else win.error(CHANGED);
}

/** 답이 올 때까지 실행을 막는다. `again` 은 거절된 뒤 다시 묻는 것이라 답이 '아니오'여도 창의 줄을 고친다. */
function askServer(win: Modal, pending: Pending, asked: Asked, again: boolean): void {
  const turn = win.turn();
  let open = true;
  const settle = (hits: readonly Choice[]): void => {
    if (!open || turn !== win.turn()) return;
    open = false;
    asked.waiting = false;
    pending.locked = false;
    win.runBtn().removeAttribute('aria-disabled');
    asked.shown = new Set(hits.map(([action, , , uid]) => keyOf(action, uid)));
    const line = lineOf(asked, hits);
    const same = line === asked.line;
    asked.line = line;
    if (hits.length || again) win.setText('[data-pp-modal-body]', line);
    resume(win, pending, asked, same);
  };
  asked.waiting = true;
  pending.locked = true;
  win.runBtn().setAttribute('aria-disabled', 'true');
  window.setTimeout(() => settle([]), WAIT_MS);
  void Promise.all(asked.choices.map(([action, , , uid]) => cancelsStart(asked.bodyFor(action, uid as number | null | undefined))))
    .then((answers) => settle(asked.choices.filter((_, index) => answers[index])));
}

function cancelLine(win: Modal, pending: Pending, plan: ModalPlan, bodyFor: Asked['bodyFor']): void {
  const all: readonly Choice[] = plan.choices ?? [[pending.action, '', '', plan.target]];
  const choices = all.filter(([action]) => CANCELS.includes(action));
  if (!choices.length) return;
  const asked: Asked = { choices, bodyFor, single: !plan.choices, shown: new Set(), line: '', waiting: false };
  pending.cancel = asked;
  askServer(win, pending, asked, false);
}

function seenCancel(pending: Pending, body: Body): void {
  const asked = askedIn(pending);
  if (asked && CANCELS.includes(String(body.action))) body.seen_cancel = asked.shown.has(keyOf(body.action, body.target_user_id));
}

/** 창에 보인 것이 틀렸다는 거절이면 창을 그대로 두고 다시 묻는다. 저절로 다시 저장하지는 않는다. */
function staleCancel(win: Modal, pending: Pending, code: string | undefined, text: string): boolean {
  const asked = askedIn(pending);
  if (code !== STALE || !asked) return false;
  win.error(text);
  askServer(win, pending, asked, true);
  return true;
}

/** 확인 창에 세 함수를 덧붙인다. 확인 창보다 뒤, 카드보다 앞에 시작한다. */
export function startCancel(): void {
  const win = modal();
  if (!win || !root.querySelector('[data-pp-modal]')) return;
  win.cancelLine = (pending, plan, bodyFor) => cancelLine(win, pending, plan, bodyFor);
  win.seenCancel = seenCancel;
  win.staleCancel = (pending, code, text) => staleCancel(win, pending, code, text);
}
