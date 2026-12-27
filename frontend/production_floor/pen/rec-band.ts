/** 쓰는 화면 머리 줄 밑에 붙는 얇은 펜 녹화 띠. */
import { button, el } from '../lib/dom';

export const STEPS = ['손날을 완전히 붙이고 가로줄 10줄', '손날을 떼고 짧고 빠르게 10번', '\'가구 도면\'을 손날 떼고 한 번, 붙이고 한 번'];

/** 녹화 한 번의 지금 모습. */
export const tape = {
  /** 서버가 녹화를 허락한 계정인지. */
  allowed: false,
  on: false,
  step: 1,
  ms: 0,
  sid: '',
  /** 앱에 남아 있는 조각의 수와 그 가운데 보낸 수. */
  chunks: 0,
  sent: 0,
  sending: false,
  failed: false,
  stopping: false,
  msg: '',
};

export interface BandPresses {
  start: () => void;
  next: () => void;
  stop: () => void;
  again: () => void;
}

function press(text: string, cls: string, act: () => void): HTMLButtonElement {
  const node = button(`pp-pb ${cls}`, text);
  node.addEventListener('click', act);
  return node;
}

type Band = ReturnType<typeof makeBand>;

function makeBand(presses: BandPresses) {
  return {
    box: el('div', 'pp-rec'),
    start: press('펜 녹화', 'pp-rec__btn', presses.start),
    badge: el('b', 'pp-rec__badge', '펜 녹화 중'),
    step: el('span', 'pp-rec__step'),
    next: press('다음', 'pp-rec__btn', presses.next),
    stop: press('멈춤', 'pp-pb--danger', presses.stop),
    sec: el('span', 'pp-rec__sec'),
    msg: el('span', 'pp-rec__msg'),
    again: press('다시 보내기', 'pp-rec__btn', presses.again),
  };
}

let band: Band | null = null;

/** 문서에 한 번만 붙인다. 쓰기를 켜고 끌 때마다 띠도 함께 보이고 숨는다. */
export function buildBand(presses: BandPresses): void {
  const bar = document.querySelector('[data-pp-pbar]');
  if (band || !bar?.parentNode) return;
  band = makeBand(presses);
  const { box, start, badge, step, next, stop, sec, msg, again } = band;
  box.setAttribute('data-pp-rec', '');
  box.append(start, badge, step, next, stop, sec, msg, again);
  bar.parentNode.insertBefore(box, bar.nextSibling);
  const tools = bar.querySelector('[data-pp-pedit]');
  if (tools) new MutationObserver(drawBand).observe(tools, { attributes: true, attributeFilter: ['hidden'] });
  drawBand();
}

function isEditing(): boolean {
  const tools = document.querySelector<HTMLElement>('[data-pp-pbar] [data-pp-pedit]');
  return Boolean(tools && !tools.hidden);
}

/** 쓰는 중이 아니어도 녹화가 남았거나 알릴 말이 있으면 띠를 보인다. */
function isBandShown(): boolean {
  const { allowed, on, sending, failed, stopping, msg } = tape;
  return allowed && (on || sending || failed || stopping || Boolean(msg) || isEditing());
}

export function drawBand(): void {
  if (!band) return;
  const { box, start, badge, step, next, stop, sec, msg, again } = band;
  box.hidden = !isBandShown();
  start.hidden = tape.on || tape.sending || tape.stopping;
  for (const node of [badge, step, next, stop, sec]) node.hidden = !tape.on;
  next.disabled = tape.step >= STEPS.length;
  step.textContent = `${tape.step}/${STEPS.length} ${STEPS[tape.step - 1]}`;
  sec.textContent = `${Math.floor(tape.ms / 1000)}초`;
  msg.textContent = tape.msg;
  msg.hidden = !tape.msg;
  again.hidden = !tape.failed || tape.sending;
}
