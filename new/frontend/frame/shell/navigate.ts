/** 문서를 새로 열지 않고 본문만 바꿔 다른 화면으로 옮겨 간다. */
import { getCacheKey, isShellFragmentSwapUrl, shellUrl } from './addresses';
import { cacheGet, cacheRow } from './cache';
import { drawnWithOtherSwitches, fetchFragment } from './fetch';
import { setShellFragmentLoading } from './loading';
import { preloadFragmentStylesheets } from './stylesheets';
import { applyFragmentToMain, lastRenderedKey } from './swap';
import { noteUserNav, nowTs, traffic } from './traffic';

/** 화면이 바뀐 뒤 이 시간 안에 같은 탭을 또 누르면 다시 받지 않는다. 기다리다 한 번 더 누른 것으로 본다. */
const REPEAT_TAP_WINDOW_MS = 1000;

export interface NavigateOptions {
  /** 뒤로 가기나 앞으로 가기로 왔는지. 기록을 쌓지 않고 보던 자리로 돌아간다. */
  fromPopState?: boolean;
  /** 받아 둔 조각이 있어도 서버에서 받는다. */
  bypassCache?: boolean;
  /** 기록을 새로 쌓지 않고 지금 기록을 바꾼다. */
  replaceHistory?: boolean;
  /** 누른 때. 클릭 이벤트의 `timeStamp` 다. */
  inputTs?: number;
}

/** 옮겨 가기 한 번. */
interface Trip {
  url: URL;
  key: string;
  generation: number;
  options: NavigateOptions;
}

/** 화면마다 떠날 때의 스크롤 자리. */
const scrollMemory = new Map<string, number>();
let navGeneration = 0;
let navAbortController: AbortController | null = null;

/** 더 나중에 누른 화면이 있으면 false. 늦게 온 답이 새 화면을 덮지 않게, 문서를 고치기 전마다 묻는다. */
const isCurrent = (trip: Trip): boolean => trip.generation === navGeneration;

function openDocument({ pathname, search, hash }: URL): void {
  window.location.href = pathname + search + hash;
}

/** 조각을 끼우면 안 되는 화면을 통째로 연다. 뒤로 가기는 주소가 이미 그곳이라, 주소를 다시 넣지 않고 새로 읽는다. */
function openWholePage(url: URL): void {
  if (url.href === window.location.href) window.location.reload();
  else openDocument(url);
}

/** 못 받은 모듈이 있는지. 브라우저는 그 파일을 이 문서에서 다시 받지 않는다. 표시는 `templates/frame/head.html` 이 남긴다. */
const lostModule = (): boolean => !!(window as unknown as { FOMS_LOST_MODULE?: boolean }).FOMS_LOST_MODULE;

/** 같은 곳으로 가는 중에 또 눌렀으면 가던 것을 함께 기다린다. 뒤로 가기와 다시 받기는 새로 시작한다. */
function sameTrip(key: string, options: NavigateOptions): Promise<void> | null {
  const { pendingNav } = traffic;
  if (!pendingNav || pendingNav.key !== key || pendingNav.generation !== navGeneration) return null;
  return options.fromPopState || options.bypassCache || options.replaceHistory ? null : pendingNav.promise;
}

/** 방금 그린 화면을 또 눌렀는지. 다른 화면으로 가는 중이면 돌아오려는 것이므로 막지 않는다. */
function isRepeatTap(key: string, inputTs: number): boolean {
  const { lastSwapDoneAt, pendingNav } = traffic;
  if (key !== lastRenderedKey() || lastSwapDoneAt < 0 || inputTs - lastSwapDoneAt >= REPEAT_TAP_WINDOW_MS) return false;
  return !pendingNav || pendingNav.key === key;
}

function commitShellHistory({ options }: Trip, { pathname, search, hash }: URL): void {
  if (options.fromPopState) return;
  const target = pathname + search + hash;
  if (options.replaceHistory) window.history.replaceState(window.history.state, '', target);
  else window.history.pushState({ fomsErpShell: true }, '', target);
}

/** 보던 자리는 새 본문이 있어야 갈 수 있어 그리기 바로 전에 옮긴다. */
function restoreScroll(trip: Trip): void {
  if (!trip.options.fromPopState) return;
  const top = scrollMemory.get(trip.key) ?? 0;
  window.requestAnimationFrame(() => {
    if (isCurrent(trip)) window.scrollTo(0, top);
  });
}

/** 본문을 바꾸지 못했으면 false. 화면 스크립트가 주소를 읽으므로 주소를 먼저 바꾼다. */
function swap(trip: Trip, html: string, finalUrl: URL, meta: { etag: string | null; checkedAt?: number }): boolean {
  commitShellHistory(trip, finalUrl);
  // 바꾼 뒤에 올리면 브라우저가 새 본문의 자리를 바로 셈하느라 느려져, 바꾸기 전에 올린다.
  if (!trip.options.fromPopState) window.scrollTo(0, 0);
  if (!applyFragmentToMain(html, finalUrl.href, meta)) return false;
  traffic.lastSwapDoneAt = nowTs();
  restoreScroll(trip);
  return true;
}

async function swapFromCache(trip: Trip, html: string): Promise<void> {
  // CSS 를 받는 사이 조각이 새것으로 바뀔 수 있어, 이 조각의 것을 먼저 읽어 둔다.
  const { etag, ts } = cacheRow(trip.key)!;
  await preloadFragmentStylesheets(html);
  if (!isCurrent(trip)) return;
  // 앞서 누른 화면이 켜 둔 로딩 표시가 남아 있을 수 있어 끈다.
  if (swap(trip, html, trip.url, { etag, checkedAt: ts })) setShellFragmentLoading(false);
  else openDocument(trip.url);
}

/** 옮겼거나 더 나중에 누른 화면이 있으면 true. */
async function receiveAndSwap(trip: Trip, navSignal: AbortSignal): Promise<boolean> {
  const { html, finalUrl, etag, release } = await fetchFragment(trip.url, { navSignal });
  if (!isCurrent(trip)) return true;
  if (drawnWithOtherSwitches(release)) {
    openWholePage(finalUrl);
    return true;
  }
  await preloadFragmentStylesheets(html);
  return !isCurrent(trip) || swap(trip, html, finalUrl, { etag });
}

async function swapFromNetwork(trip: Trip, navSignal: AbortSignal): Promise<void> {
  setShellFragmentLoading(true);
  // 받지 못한 까닭이 무엇이든 문서를 새로 열면 서버가 알맞은 화면을 보여 준다.
  const done = await receiveAndSwap(trip, navSignal).catch(() => false);
  if (!isCurrent(trip)) return;
  setShellFragmentLoading(false);
  if (!done) openDocument(trip.url);
}

function openPage(trip: Trip, navSignal: AbortSignal): Promise<void> {
  const cached = trip.options.bypassCache ? null : cacheGet(trip.key);
  if (lostModule() || (cached && drawnWithOtherSwitches(cacheRow(trip.key)!.release))) {
    openWholePage(trip.url);
    return Promise.resolve();
  }
  return cached ? swapFromCache(trip, cached) : swapFromNetwork(trip, navSignal);
}

/** 앞서 가던 것을 끊고 새로 시작한다. */
function depart(url: URL, key: string, options: NavigateOptions): Promise<void> {
  noteUserNav(key);
  navGeneration += 1;
  navAbortController?.abort();
  navAbortController = new AbortController();
  if (!options.fromPopState) scrollMemory.set(getCacheKey(window.location.href), window.scrollY);
  return openPage({ url, key, generation: navGeneration, options }, navAbortController.signal);
}

function trackPending(key: string, promise: Promise<void>): void {
  const mine = { key, generation: navGeneration, promise };
  traffic.pendingNav = mine;
  const done = (): void => {
    if (traffic.pendingNav === mine) traffic.pendingNav = null;
  };
  promise.then(done, done);
}

/** 본문만 바꿀 수 없는 주소면 문서를 새로 연다. */
export function navigateByShell(url: string, options: NavigateOptions = {}): Promise<void> {
  const target = shellUrl(url);
  if (!isShellFragmentSwapUrl(target.href)) {
    window.location.href = url;
    return Promise.resolve();
  }
  const key = getCacheKey(target.href);
  const running = sameTrip(key, options);
  if (running) return running;
  if (options.inputTs !== undefined && isRepeatTap(key, options.inputTs)) {
    // 화면이 바뀌기 전에 눌러 둔 것이면 스크롤도 건드리지 않는다.
    if (options.inputTs > traffic.lastSwapDoneAt) window.scrollTo(0, 0);
    return Promise.resolve();
  }
  const promise = depart(target, key, options);
  trackPending(key, promise);
  return promise;
}
