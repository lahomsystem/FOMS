/** 화면 조각을 서버에서 받는다. 같은 화면은 한 번만 받고, 받아 둔 것이 있으면 바뀌었는지만 묻는다. */
import { ask } from '../../shell/hub';
import { SHELL_FRAGMENT_PARAM, canonicalFromFetchResponse, getCacheKey } from './addresses';
import { cachePut, cacheRow, dropCacheRow } from './cache';
import { afterNextPaint } from './idle';
import { readSeed } from './seeds';
import { warmFragmentStylesheets } from './stylesheets';
import { noteRenderedStillCurrent } from './swap';
import { traffic } from './traffic';

export interface Fragment {
  html: string;
  /** 서버가 마지막에 내준 주소. 다른 화면으로 돌려보냈으면 부탁한 주소와 다르다. */
  finalUrl: URL;
  etag: string | null;
  /** 그 조각을 그린 버전과 구역 스위치. */
  release: string;
}

interface Caller {
  /** 직원이 화면을 옮길 때만 준다. 다른 화면을 또 누르면 이것으로 끊는다. */
  navSignal?: AbortSignal;
  /** 직원이 화면을 옮기면 끊어도 되는 미리 받기인지. */
  background?: boolean;
}

/** 저장소에 남긴 조각에는 `release` 가 없다. */
type Known = Pick<Fragment, 'html' | 'etag'> & Partial<Pick<Fragment, 'release'>>;

const inflight = new Map<string, Promise<Fragment>>();

/** 지금 받는 중이면 그 약속을 돌려준다. */
export function inflightFetch(key: string): Promise<Fragment> | undefined {
  return inflight.get(key);
}

/** 답이 없는 요청은 잊는다. 그래야 다시 누를 때 새로 받는다. */
export function forgetFetch(key: string): void {
  inflight.delete(key);
}

/** 서버가 새로 배포됐는지 살피는 쪽에 답의 배포 번호를 알려 준다. */
export function noteServerRelease(response: Response): void {
  const watch = ask<{ observe?: (release: string | null) => void }>('FOMS_RELEASE_WATCH');
  if (typeof watch?.observe === 'function') watch.observe(response.headers.get('X-Foms-Release'));
}

/**
 * 이 문서와 다른 구역 스위치로 그린 조각인지. 그런 조각을 끼우면 문서에 남은 스크립트가 다른 쪽 화면의 단추를 가로채,
 * 눌러도 움직이지 않는다.
 */
export function drawnWithOtherSwitches(release: string): boolean {
  const watch = ask<{ sameSwitches?: (release: string) => boolean }>('FOMS_RELEASE_WATCH');
  return typeof watch?.sameSwitches === 'function' && !watch.sameSwitches(release);
}

function requestFragment(canonical: URL, known: Known | null, signal?: AbortSignal): Promise<Response> {
  const url = new URL(canonical.href);
  url.searchParams.set(SHELL_FRAGMENT_PARAM, 'fragment');
  const headers: Record<string, string> = { 'X-FOMS-ERP-SHELL': '1', 'X-Requested-With': 'XMLHttpRequest' };
  if (known?.etag) headers['If-None-Match'] = known.etag;
  return fetch(url.href, { credentials: 'same-origin', headers, signal });
}

/** `known` 은 부탁할 때 들고 있던 조각이다. 받는 사이에 버려져도 304 답에 그대로 쓸 수 있다. */
async function readFragment(response: Response, canonical: URL, known: Known | null): Promise<Fragment> {
  noteServerRelease(response);
  const release = response.headers.get('X-Foms-Release') || '';
  if (response.status === 304) {
    if (!known) throw new Error('304 without cached fragment');
    return { html: known.html, finalUrl: canonical, etag: known.etag, release: release || known.release || '' };
  }
  if (!response.ok) throw new Error('fragment fetch failed');
  if (response.headers.get('X-FOMS-ERP-FRAGMENT') !== '1') throw new Error('not fragment');
  const finalUrl = canonicalFromFetchResponse(response.headers.get('X-FOMS-Canonical-URL') || response.url);
  if (!finalUrl) throw new Error('unsafe redirected fragment url');
  const etag = response.headers.get('etag');
  return { html: await response.text(), finalUrl, etag, release };
}

function keepFragment(key: string, { html, finalUrl, etag, release }: Fragment): void {
  const finalKey = getCacheKey(finalUrl.href);
  cachePut(finalKey, html, etag, release);
  if (finalKey !== key) dropCacheRow(key);
  noteRenderedStillCurrent(finalKey, etag);
}

/** 미리 받기는 직원이 화면을 옮길 때 끊을 수 있게 적어 둔다. */
function noteBackground(key: string): AbortController {
  const controller = new AbortController();
  traffic.backgroundControllers[key] = controller;
  return controller;
}

async function receive(canonical: URL, key: string, navSignal?: AbortSignal, background?: AbortController): Promise<Fragment> {
  // 오래된 조각도 그대로인지 묻는 데는 쓸 수 있다. 문서를 새로 연 뒤라 비어 있으면 저장소에 남긴 것을 쓴다.
  const known = cacheRow(key) ?? readSeed(key);
  const response = await requestFragment(canonical, known, navSignal ?? background?.signal);
  const fragment = await readFragment(response, canonical, known);
  keepFragment(key, fragment);
  // 누른 화면의 CSS 는 옮기는 쪽이 바로 넣는다. 미리 받은 것만 그린 뒤에 받아 둔다.
  if (!navSignal) afterNextPaint(() => warmFragmentStylesheets(fragment.html));
  return fragment;
}

export function fetchFragment(canonical: URL, { navSignal, background }: Caller = {}): Promise<Fragment> {
  const key = getCacheKey(canonical.href);
  const running = inflight.get(key);
  if (running) return running;
  const controller = background ? noteBackground(key) : undefined;
  const fragment = receive(canonical, key, navSignal, controller).finally(() => {
    // 잊은 뒤 새로 받는 중이면 그것을 지우지 않는다.
    if (inflight.get(key) === fragment) inflight.delete(key);
    if (controller && traffic.backgroundControllers[key] === controller) delete traffic.backgroundControllers[key];
  });
  inflight.set(key, fragment);
  return fragment;
}
