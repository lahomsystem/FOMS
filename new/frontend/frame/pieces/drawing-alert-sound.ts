/** 도면 알림의 소리. 브라우저는 사람이 화면을 만지기 전에는 소리를 막는다. */

import { MEASURE_KIND } from './drawing-alert-data';

type WithWebkit = Window & { webkitAudioContext?: typeof AudioContext };

// 아이폰은 pointerdown 으로는 소리가 풀리지 않는다.
const PRIME_EVENTS = ['pointerup', 'touchend', 'click', 'keydown'];

let audioCtx: AudioContext | null = null;

function unbindPrime(): void {
  PRIME_EVENTS.forEach((name) => { document.removeEventListener(name, primeAudio, true); });
}

/** 만질 때 하나 만들어 두고, 소리가 풀릴 때까지 만질 때마다 다시 해 본다. */
function primeAudio(): void {
  try {
    const Ctx = window.AudioContext || (window as WithWebkit).webkitAudioContext;
    if (!Ctx) {
      unbindPrime();
      return;
    }
    if (!audioCtx) audioCtx = new Ctx();
    const ctx = audioCtx;
    if (ctx.state === 'running') {
      unbindPrime();
      return;
    }
    if (typeof ctx.resume === 'function') {
      ctx.resume().then(() => { if (ctx.state === 'running') unbindPrime(); })
        .catch(() => undefined);
    }
  } catch {
    // 소리는 덤이다. 다음에 만질 때 다시 해 본다.
    return;
  }
}

export function watchPrime(): void {
  PRIME_EVENTS.forEach((name) => { document.addEventListener(name, primeAudio, true); });
}

function tone(ctx: AudioContext): void {
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.type = 'sine';
  osc.frequency.setValueAtTime(660, ctx.currentTime);
  gain.gain.setValueAtTime(0.07, ctx.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.28);
  osc.start();
  osc.stop(ctx.currentTime + 0.3);
}

export function beep(kind: string | undefined): void {
  // 당일 실측은 보고 있는 탭만 울린다. 탭이 여러 개여도 한 번만 울리게 하려는 것이다.
  if (kind === MEASURE_KIND && document.visibilityState !== 'visible') return;
  try {
    if (!audioCtx) primeAudio();
    const ctx = audioCtx;
    if (!ctx) return;
    if (ctx.state === 'suspended') ctx.resume().then(() => { tone(ctx); }).catch(() => undefined);
    else if (ctx.state === 'running') tone(ctx);
  } catch {
    // 소리를 못 내도 창은 떠야 한다.
    return;
  }
}
