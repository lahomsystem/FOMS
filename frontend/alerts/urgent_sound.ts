/**
 * 급한 알림의 사이렌과 생산 알람 소리를 낸다.
 *
 * 브라우저는 화면을 한 번 누른 뒤에야 소리를 내게 해 준다. 그래서 누를 때마다 소리 장치를 깨워 두고, 한 번 만든 장치를 계속 쓴다.
 */
import { FLOOR_GAIN, kindOf, LATE_RING, LIMIT, plan, SIREN_GAIN, sirenOf, sirenWave, SOUNDS, tuneOf, type Write } from './urgent_tones';

export interface UrgentSound {
  start(name?: unknown): void;
  stop(): void;
  test(): void;
  sync(): void;
  toggle(): void;
  state(): string;
  plan(elapsed: number): [number, number][];
  kind(name?: unknown): string;
  play(name?: unknown): void;
}

type WithAudio = Window & { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext };

const ASK_PRESS = '사이렌 소리를 켜려면 소리 켜기·시험을 눌러 주세요.';
const READY = '사이렌 준비됨 · 탭 음소거와 기기 음량을 확인해 주세요.';

let ctx: AudioContext | null = null;
let wave: PeriodicWave | null = null;
let voice: { osc: OscillatorNode; gain: GainNode } | null = null;
let status = '소리 켜기·시험을 눌러 사이렌과 기기 음량을 확인해 주세요.';
/** 알림이 떠 있어 울려야 하는 동안 참이다. */
let active = false;
/** 멈출 때마다 오른다. 장치가 깨어나기를 기다리는 사이에 알림이 바뀌었는지 이것으로 안다. */
let generation = 0;
let kind = '';
let since = 0;
let timers: number[] = [];
let muted = false;

const audioClass = (): typeof AudioContext | undefined => (window as WithAudio).AudioContext || (window as WithAudio).webkitAudioContext;
const running = (): boolean => !!ctx && ctx.state === 'running';

export function state(): string {
  if (muted) return 'off';
  return running() ? 'on' : 'locked';
}

/** 지금 상태를 안내 글과 소리 단추에 알린다. */
export function sync(): void {
  document.querySelectorAll('[data-foms-urgent-sound-status]').forEach((node) => { node.textContent = status; });
  document.dispatchEvent(new CustomEvent('foms:urgent-sound-state', { detail: state() }));
}

function report(message: string, error?: unknown): void {
  status = message;
  sync();
  if (error) console.warn('[urgent-sound]', message, error);
}

function release(): void {
  if (!voice) return;
  const { osc, gain } = voice;
  voice = null;
  osc.onended = null;
  osc.stop();
  osc.disconnect();
  gain.disconnect();
}

function clearTimers(): void {
  timers.forEach((timer) => window.clearTimeout(timer));
  timers = [];
}

export function stop(): void {
  active = false;
  generation += 1;
  clearTimers();
  release();
  if (running()) report(READY);
}

function sing(audio: AudioContext, write: Write, onEnd?: () => void): void {
  const osc = audio.createOscillator();
  const gain = audio.createGain();
  const now = audio.currentTime;
  osc.connect(gain);
  gain.connect(audio.destination);
  const seconds = write(osc, gain.gain, now);
  voice = { osc, gain };
  osc.onended = () => {
    if (voice?.osc !== osc) return;
    voice = null;
    osc.disconnect();
    gain.disconnect();
    onEnd?.();
  };
  osc.start(now);
  osc.stop(now + seconds);
}

function siren(seconds: number, { isTest = false, peak = SIREN_GAIN } = {}): void {
  release();
  if (!ctx || !running()) return;
  wave ||= sirenWave(ctx);
  sing(ctx, sirenOf(wave, seconds, isTest, peak), () => {
    report(isTest ? '시험 재생 완료 · 소리가 들리는지 확인해 주세요.' : '사이렌 재생 완료 · 긴급 알림은 확인할 때까지 남아 있어요.');
  });
  report('사이렌 재생 중 · 기기에서 소리가 들리는지 확인해 주세요.');
}

/** 생산 알람을 한 번 울린다. `seconds` 가 0 이면 한 마디만 낸다. */
function ring(name: string, seconds: number): void {
  const sound = SOUNDS[name];
  release();
  if (!sound || muted || !ctx || !running()) return;
  if ('siren' in sound) siren(Math.max(seconds, sound.min), { peak: FLOOR_GAIN });
  else sing(ctx, tuneOf(sound, seconds));
}

/** 생산 알람을 시간표대로 울린다. 소리가 늦게 켜졌으면(`isLate`) 쉬는 때여도 바로 한 번 울리고 시간표를 잇는다. */
function schedule(isLate: boolean): void {
  clearTimers();
  const name = kind;
  if (name === 'band') { ring('band', 0); return; }
  const elapsed = (Date.now() - since) / 1000;
  const left = plan(elapsed);
  if (isLate && elapsed < LIMIT && !(left[0] && left[0][0] <= 0)) left.unshift([0, LATE_RING]);
  for (const [wait, seconds] of left) {
    if (wait <= 0) ring(name, seconds);
    else timers.push(window.setTimeout(() => { if (active && kind === name) ring(name, seconds); }, wait * 1000));
  }
}

function sound(isLate: boolean): void {
  if (kind) schedule(isLate);
  else if (!muted) siren(8);
}

/** 소리 장치를 만든다. 장치가 스스로 깨어나거나 멈춰도 소리 단추가 따라가게 한다. */
function make(Ctx: typeof AudioContext): AudioContext {
  const audio = new Ctx();
  ctx = audio;
  wave = null;
  audio.onstatechange = () => { if (ctx === audio) sync(); };
  sync();
  return audio;
}

/** 생산 알람이면 누르기 전이라도 장치를 만들어 본다. 브라우저가 허락한 화면이면 바로 울리고, 아니면 다음에 누를 때 깨어난다. */
function wake(name: unknown): void {
  const Ctx = audioClass();
  if (ctx || !kindOf(name) || !Ctx) return;
  try { make(Ctx); } catch (e) { ctx = null; }
}

/** 소리 단추가 있는 화면은 열 때 장치를 미리 만들어, 허락된 화면이면 단추가 처음부터 켜져 보이게 한다. */
export function arm(): void {
  if (document.querySelector('[data-foms-urgent-sound-toggle]')) wake('band');
}

/** 화면을 껐다 켜면 장치가 멈춰 있곤 한다. 전에 누른 적이 있는 화면이면 누르지 않아도 깨어난다. */
async function wakeSleeping(): Promise<void> {
  const ticket = generation;
  const audio = ctx;
  if (audio?.state !== 'suspended') return;
  try {
    await audio.resume();
    if (ctx !== audio || ticket !== generation || !active || !running()) return;
    if (!muted && !voice && !timers.length) sound(true);
  } catch (e) {
    // 눌러야 깨어나는 화면이다. 안내 글은 이미 보였다.
  }
}

export function start(name?: unknown): void {
  stop();
  active = true;
  kind = kindOf(name);
  since = Date.now();
  wake(name);
  if (!running()) {
    report(ASK_PRESS);
    void wakeSleeping();
    return;
  }
  try { sound(false); }
  catch (e) { report('사이렌을 재생하지 못했어요. 소리 켜기·시험을 다시 눌러 주세요.', e); }
}

/** 깨어난 장치로 소리를 낸다. 생산 알람이 떠 있으면 시험 소리 대신 그 알람을 잇는다. */
function playReady(test: boolean | 'floor'): void {
  if (test === true) { siren(2, { isTest: true }); return; }
  if (active && kind) {
    if (!voice && !timers.length) schedule(true);
    return;
  }
  if (test === 'floor') { ring('new', 0); return; }
  if (voice) return;
  if (active) siren(8);
  else report(READY);
}

/** 소리 장치를 깨운다. 누른 그 순간에 깨우지 않으면 브라우저가 막으므로, `resume` 앞에서 기다리는 일을 하면 안 된다. */
async function prepare(test: boolean | 'floor'): Promise<void> {
  const Ctx = audioClass();
  if (!Ctx) { report('이 브라우저는 사이렌 소리를 지원하지 않아요.'); return; }
  const ticket = generation;
  try {
    const audio = !ctx || ctx.state === 'closed' ? make(Ctx) : ctx;
    await (audio.state === 'running' ? undefined : audio.resume());
    sync();
    if (ctx !== audio || ticket !== generation) return;
    if (!running()) report('소리가 차단됐어요. 브라우저 소리 권한을 확인해 주세요.');
    else if (!muted) playReady(test);
  } catch (e) {
    report('소리를 켜지 못했어요. 브라우저 소리 권한을 확인해 주세요.', e);
  }
}

export function test(): void {
  muted = false;
  void prepare(true);
}

/** 생산 화면의 소리 단추. 끈 것은 화면을 새로 읽으면 풀린다. */
export function toggle(): void {
  if (state() === 'on') {
    muted = true;
    release();
    report('소리를 껐어요 · 화면을 새로 읽으면 다시 켜져요.');
    return;
  }
  muted = false;
  void prepare('floor');
}

/** 한 번만 낸다. 울리는 중이면 끊지 않는다. */
export function play(name?: unknown): void {
  wake(name);
  if (!voice) ring(kindOf(name), 0);
}

/** 화면 어디를 누르든 장치를 깨워 둔다. */
export function onPress(event: MouseEvent | KeyboardEvent): void {
  const target = event.target as Element | null;
  if (event.type === 'click') {
    if (target?.closest?.('[data-foms-urgent-sound-test]')) { test(); return; }
    if (target?.closest?.('[data-foms-urgent-sound-toggle]')) { toggle(); return; }
  }
  if (event.type === 'keydown' && !['Enter', ' '].includes((event as KeyboardEvent).key)) return;
  if (!running()) void prepare(false);
}

/** 알림 창은 누름을 문서까지 올려 보내지 않는다. 생산 알람 창이면 window 에서 먼저 듣고 장치를 깨운다. */
export function onFloorWindowPress(event: MouseEvent): void {
  const target = event.target as Element | null;
  const isFloor = target?.closest?.('.foms-urgent-alert[data-ntype^="PRODUCTION_FLOOR_"]');
  if (isFloor && !muted && !running()) void prepare(false);
}

export function onPageHide(): void {
  stop();
  const audio = ctx;
  if (!audio) return;
  ctx = null;
  wave = null;
  audio.close().catch((e: unknown) => { console.warn('[urgent-sound] 오디오 종료 실패:', e); });
}

export const urgentSound: UrgentSound = { start, stop, test, sync, toggle, state, plan, kind: kindOf, play };
