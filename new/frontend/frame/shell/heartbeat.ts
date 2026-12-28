/** 받아 둔 화면이 식지 않게 때맞춰, 그리고 직원이 다른 창에서 돌아왔을 때 다시 받는다. */
import { FRESH_TTL_PATHS, PRIMARY_NAV_PATHS, pathOnly } from './addresses';
import { afterLoad, whenIdle } from './idle';
import { prefetchShellFragment, scheduleIdlePrimaryPrefetch } from './prefetch';
import { backgroundWaitMs } from './traffic';
import { freshRefreshPaths } from './who';

/** 문서를 연 뒤 첫 화면들을 미리 받기까지 쉬는 시간. 직원의 첫 누름과 다투지 않게 한다. */
const IDLE_DELAY_MS = 1600;
const HEARTBEAT_PRIMARY_MS = 240 * 1000;
const HEARTBEAT_FRESH_MS = 50 * 1000;
/** 한 화면을 받고 다음 화면을 받기까지 쉬는 시간. */
const HEARTBEAT_PRIMARY_STAGGER_MS = 600;
const HEARTBEAT_FRESH_STAGGER_MS = 300;
/** 이만큼 손대지 않은 탭은 받지 않고 쉰다. */
const HEARTBEAT_IDLE_CUTOFF_MS = 10 * 60 * 1000;
/** 창을 자꾸 오가도 이 안에는 다시 받지 않는다. */
const FOCUS_REFRESH_MIN_GAP_MS = 15 * 1000;
const ACTIVITY_EVENTS = ['pointerdown', 'keydown', 'wheel', 'touchstart'];

let lastFocusRefreshTs = 0;
let lastActivityTs = 0;

const isVisible = (): boolean => document.visibilityState === 'visible';
const refresh = (path: string): unknown => prefetchShellFragment(window.location.origin + path, { force: true });

/** 숨어 있던 사이 남이 고쳤을 수 있는 화면을 다시 받는다. 받아 둔 것은 지우지 않으므로, 바로 눌러도 옛것이 곧장 뜬다. */
export function refreshFreshTtlSurfaces(): void {
  const now = Date.now();
  if (now - lastFocusRefreshTs < FOCUS_REFRESH_MIN_GAP_MS) return;
  lastFocusRefreshTs = now;
  freshRefreshPaths(false).forEach(refresh);
}

/** 여러 화면을 하나씩 쉬어 가며 다시 받는 일. */
class Sweep {
  private startedAt = 0;
  private running = false;

  constructor(private readonly everyMs: number, private readonly staggerMs: number, private readonly targets: () => string[]) {}

  run(): void {
    if (this.running) return;
    this.startedAt = Date.now();
    const paths = this.targets();
    if (!paths.length) return;
    this.running = true;
    this.step(paths, 0);
  }

  runIfCold(now: number): void {
    if (now - this.startedAt >= this.everyMs) this.run();
  }

  repeat(): void {
    window.setInterval(() => {
      if (isVisible() && Date.now() - lastActivityTs < HEARTBEAT_IDLE_CUTOFF_MS) this.run();
    }, this.everyMs);
  }

  private step(paths: string[], at: number): void {
    const path = paths[at];
    if (path === undefined) {
      this.running = false;
      return;
    }
    // 직원이 화면을 옮기는 중이면 비켜섰다가 같은 화면부터 잇는다.
    const wait = backgroundWaitMs();
    if (wait > 0) {
      window.setTimeout(() => this.step(paths, at), wait);
      return;
    }
    try {
      refresh(path);
    } catch {
      this.running = false; // 켜 둔 채로 끝나면 다시는 돌지 않는다.
      return;
    }
    window.setTimeout(() => this.step(paths, at + 1), this.staggerMs);
  }
}

/** 지금 보는 화면과, 더 자주 받는 화면은 뺀다. */
function primaryTargets(): string[] {
  const here = pathOnly(window.location.href);
  return PRIMARY_NAV_PATHS.filter((path) => path !== here && !FRESH_TTL_PATHS.includes(path));
}

const primarySweep = new Sweep(HEARTBEAT_PRIMARY_MS, HEARTBEAT_PRIMARY_STAGGER_MS, primaryTargets);
const freshSweep = new Sweep(HEARTBEAT_FRESH_MS, HEARTBEAT_FRESH_STAGGER_MS, () => freshRefreshPaths(true));

/** 오래 두었다가 다시 만지면 다음 때를 기다리지 않고 바로 받는다. */
function onShellActivity(): void {
  const now = Date.now();
  const wasIdle = now - lastActivityTs >= HEARTBEAT_IDLE_CUTOFF_MS;
  lastActivityTs = now;
  if (!wasIdle || !isVisible()) return;
  freshSweep.runIfCold(now);
  primarySweep.runIfCold(now);
}

export function bindHeartbeat(): void {
  document.addEventListener('visibilitychange', () => { if (isVisible()) refreshFreshTtlSurfaces(); });
  // 뒤로 가기로 되살아난 문서는 받아 둔 화면도 그때 것이다.
  window.addEventListener('pageshow', ({ persisted }) => { if (persisted) refreshFreshTtlSurfaces(); });
  lastActivityTs = Date.now();
  ACTIVITY_EVENTS.forEach((type) => document.addEventListener(type, onShellActivity, { passive: true, capture: true }));
  primarySweep.repeat();
  freshSweep.repeat();
  afterLoad(() => whenIdle(scheduleIdlePrimaryPrefetch, IDLE_DELAY_MS));
}
