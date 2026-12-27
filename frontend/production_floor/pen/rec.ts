/** 펜이 끊기는 까닭을 찾으려고 앱에 펜 점을 녹화시키고 서버로 보낸다. 서버가 허락한 계정에만 띠가 보인다. */
import { type AppMessage, post } from './native-app';
import { STEPS, buildBand, drawBand, tape } from './rec-band';
import { SENT, SID, noParts, request, sendTape, takePart } from './rec-send';

const LONGEST_S = 120;
/** 멈추라고 한 뒤 이만큼 앱의 답이 없으면 기다리지 않는다. */
const STOP_WAIT_MS = 15000;
const TIDYING = '정리하는 중';

/** 앱이 스스로 멈춘 까닭. */
const WHY: Record<string, string> = { time: '시간이 다 돼서 멈췄어요', full: '기록이 가득 차서 멈췄어요' };

let asked = false;
let stopTimer = 0;

function start(): void {
  if (tape.on || tape.sending || tape.stopping) return;
  Object.assign(tape, { on: true, step: 1, ms: 0, sid: '', chunks: 0, sent: 0, msg: '', failed: false });
  post({ t: 'rec', op: 'start', max_s: LONGEST_S });
  post({ t: 'rec', op: 'step', n: 1 });
  drawBand();
}

function next(): void {
  if (!tape.on || tape.step >= STEPS.length) return;
  tape.step += 1;
  post({ t: 'rec', op: 'step', n: tape.step });
  drawBand();
}

function giveUpStop(): void {
  if (!tape.stopping) return;
  tape.stopping = false;
  tape.msg = '';
  drawBand();
}

function stop(): void {
  if (!tape.on) return;
  tape.stopping = true;
  tape.msg = TIDYING;
  window.clearTimeout(stopTimer);
  stopTimer = window.setTimeout(giveUpStop, STOP_WAIT_MS);
  post({ t: 'rec', op: 'stop' });
  drawBand();
}

function onStopped({ chunks, why }: AppMessage, wasOn: boolean): void {
  if (tape.stopping) {
    tape.stopping = false;
    window.clearTimeout(stopTimer);
    if (tape.msg === TIDYING) tape.msg = '';
  }
  tape.chunks = Number(chunks) || 0;
  if (wasOn) tape.msg = WHY[String(why)] ?? tape.msg;
}

function takeState(message: AppMessage): void {
  const wasOn = tape.on;
  tape.on = Boolean(message.on);
  tape.ms = Number(message.ms) || 0;
  if (typeof message.sid === 'string' && SID.test(message.sid)) tape.sid = message.sid;
  if (tape.on) {
    tape.chunks = 0;
    tape.msg = '';
  } else {
    onStopped(message, wasOn);
  }
  drawBand();
  // 다 보낸 뒤에 늦게 온 글로 같은 녹화를 또 보내지 않는다.
  if (!tape.on && tape.chunks > 0 && !tape.failed && tape.msg !== SENT) void sendTape(false);
}

/** 앱이 녹화할 줄 알 때 한 번 묻는다. 서버에 닿지 못했으면 앱이 다시 답할 때 또 묻는다. */
async function askAllowed(): Promise<void> {
  if (asked) return;
  asked = true;
  const { ok, status, data } = await request('/api/production/pen-rec/state', { method: 'GET' });
  if (!ok && !status) {
    asked = false;
    return;
  }
  tape.allowed = data.success === true && data.data?.allowed === true;
  if (tape.allowed) buildBand({ start, next, stop, again: () => { void sendTape(true); } });
}

const HEARD: Record<string, (message: AppMessage) => void> = { state: takeState, chunk: takePart, err: noParts };

/** 앱이 보낸 글 가운데 녹화에 관한 것을 받는다. */
export function takeRecording(message: AppMessage): void {
  if (message.t === 'ready') {
    if (message.rec === 1) void askAllowed();
    return;
  }
  if (tape.allowed) HEARD[String(message.op)]?.(message);
}
