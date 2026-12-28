/**
 * 새 버전이 나가면 열어 둔 화면을 한가할 때 한 번 새로 읽는다.
 *
 * 셸은 화면 조각만 갈아 끼우므로, 며칠씩 열어 둔 태블릿에는 옛 CSS 와 스크립트가 계속 남는다.
 * 이 문서를 그린 버전(`data-foms-release`)과 서버가 알려 주는 지금 버전을 견준다. 지금 버전은 셸이 받은 응답의 머리글로 듣고,
 * 한동안 듣지 못했거나 화면이 다시 보일 때는 직접 묻는다.
 */
import { offer } from '../../shell/hub';
import { unsafeReason, watchWork } from './safe-to-reload';
import { sessionNote } from './session-note';

type Page = Window & { __FOMS_RELEASE_WATCH_BOUND?: boolean };

const ADDRESS = '/api/foms/release';
const MINUTE = 60 * 1000;
const ASK_EVERY_MS = 5 * MINUTE;
const RETRY_MS = 15 * 1000;
/** 들은 지 이보다 오래됐으면 새로 읽기 직전에 한 번 더 묻는다. 서버가 멈춘 사이에 읽으면 오류 화면이 뜬다. */
const FRESH_MS = MINUTE;
/** 배포 중에는 옛 서버가 답할 수 있어, 새로 읽어도 그대로면 조금 뒤 한 번만 더 해 본다. */
const SECOND_TRY_AFTER_MS = 5 * MINUTE;
const MAX_TRIES = 2;
/** 방금 떠난 버전은 이만큼 따라가지 않는다. 배포 중에는 옛 서버와 새 서버가 번갈아 답해 화면이 오가며 읽힌다. */
const LEFT_MEMORY_MS = 10 * MINUTE;

const note = sessionNote('foms_release_reload', '[foms-release-watch] sessionStorage 사용 불가 — 새 배포 새로고침을 하지 않는다:');

interface LastReload {
  to: string;
  at: number;
  tries: number;
  from: string;
}

/** 표식 `바라던|시각|횟수|떠난` 을 푼다. 저장소를 쓸 수 없으면 undefined 다. */
function lastReload(): LastReload | null | undefined {
  const text = note.read();
  if (text === undefined) return undefined;
  const parts = (text ?? '').split('|');
  if (parts.length !== 4) return null;
  const [to, at, tries, from] = parts as [string, string, string, string];
  return { to, at: Number(at) || 0, tries: Number(tries) || 0, from };
}

const isVisible = (): boolean => document.visibilityState === 'visible';

class ReleaseWatch {
  private readonly ask = window.fetch;
  private pending = '';
  private heardAt = Date.now();
  private asking = false;
  private timer = 0;

  constructor(private readonly page: string) {}

  /** 서버가 알려 준 지금 버전. 셸도 응답을 받을 때마다 부른다. */
  readonly observe = (release: unknown): void => {
    const value = String(release || '').trim();
    if (!value) return;
    this.heardAt = Date.now();
    const last = lastReload();
    const justLeft = last?.from === value && Date.now() - last.at < LEFT_MEMORY_MS;
    this.pending = value === this.page || justLeft ? '' : value;
    this.schedule(0);
  };

  /** 그 답을 그린 구역 스위치가 이 문서와 같은지. 버전만 달라졌거나 값이 없으면 같다고 본다. */
  readonly sameSwitches = (release: unknown): boolean => !release || switchesOf(String(release)) === switchesOf(this.page);

  readonly check = (): void => {
    if (this.asking || navigator.onLine === false) return;
    this.asking = true;
    this.askServer().then((release) => {
      this.asking = false;
      this.observe(release);
    }).catch((error: unknown) => {
      this.asking = false;
      console.info('[foms-release-watch] 릴리스 확인 실패 — 지금 화면을 그대로 둔다:', error instanceof Error && error.message ? error.message : error);
      if (this.pending) this.schedule(MINUTE);
    });
  };

  /** 보이는 동안 한참 듣지 못했으면 묻는다. */
  readonly checkIfStale = (): void => {
    if (isVisible() && Date.now() - this.heardAt >= ASK_EVERY_MS) this.check();
  };

  /** 이 문서를 브라우저가 캐시에서 꺼냈으면 처음부터 옛 버전일 수 있다. */
  checkOldDocument(): void {
    this.heardAt = 0;
    this.check();
  }

  private async askServer(): Promise<unknown> {
    const response = await this.ask.call(window, ADDRESS, { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const body = await response.json() as { success?: boolean; data?: { release?: unknown } } | null;
    if (!body?.success || !body.data) throw new Error('응답 모양이 다르다');
    return body.data.release;
  }

  private schedule(wait: number): void {
    window.clearTimeout(this.timer);
    this.timer = this.pending ? window.setTimeout(this.tryReload, wait) : 0;
  }

  private readonly tryReload = (): void => {
    if (!this.pending || !isVisible()) return; // 다시 보일 때 처음부터 본다
    const last = lastReload();
    const tries = last?.to === this.pending ? last.tries : 0;
    if (last === undefined || tries >= MAX_TRIES) return;
    const tooSoon = tries > 0 && Date.now() - (last?.at ?? 0) < SECOND_TRY_AFTER_MS;
    if (tooSoon || unsafeReason()) this.schedule(RETRY_MS);
    else if (Date.now() - this.heardAt > FRESH_MS) this.check();
    else this.reload(tries + 1);
  };

  private reload(tries: number): void {
    if (!note.write([this.pending, Date.now(), tries, this.page].join('|'))) return;
    console.info(`[foms-release-watch] 새 배포 ${this.pending} — 지금 화면(${this.page})을 새로 읽는다`);
    window.location.reload();
  }
}

/** 닫은 탭을 되살리거나 뒤로 가면 브라우저가 디스크에 둔 옛 문서를 꺼낼 수 있다. */
function servedFromCache(): boolean {
  const [visit] = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[];
  return !!visit && (visit.type === 'back_forward' || (visit.transferSize === 0 && visit.decodedBodySize > 0));
}

/** 버전 뒤에 붙은 구역 스위치 표식. 새 코드로 가는 구역이 없으면 붙지 않는다. */
const switchesOf = (release: string): string => /\.areas-[0-9a-f]+$/.exec(release)?.[0] ?? '';

function start(page: string): void {
  const watch = new ReleaseWatch(page);
  watchWork();
  document.addEventListener('visibilitychange', () => { if (isVisible()) watch.check(); });
  window.addEventListener('pageshow', ({ persisted }) => { if (persisted) watch.check(); });
  window.addEventListener('online', watch.check);
  window.setInterval(watch.checkIfStale, MINUTE);
  offer('FOMS_RELEASE_WATCH', { page, observe: watch.observe, check: watch.check, why: unsafeReason, sameSwitches: watch.sameSwitches }, { forOldScripts: true });
  if (servedFromCache()) watch.checkOldDocument();
}

const page = window as Page;
if (!page.__FOMS_RELEASE_WATCH_BOUND) {
  page.__FOMS_RELEASE_WATCH_BOUND = true;
  // 서버가 제 버전을 모르면 값이 비어 있다. 그때는 견줄 것이 없어 아무것도 하지 않는다.
  const release = document.querySelector('script[data-foms-release]')?.getAttribute('data-foms-release');
  if (release) start(release);
}
