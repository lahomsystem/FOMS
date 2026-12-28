/** 받은 화면 조각을 본문에 끼우고, 지금 어느 화면이 그려져 있는지 기억한다. */
import { Html, setHtml } from '../../shell/html';
import { getCacheKey } from './addresses';
import { disposeBootstrapInstances } from './bootstrap-cleanup';
import { teardownOpenOverlays } from './overlays';
import { activateScripts, ensureExecutedScriptRegistry } from './scripts';

/** 이 본문을 서버에서 받거나 아직 최신이라고 확인한 때(ms). 생산 첫 화면이 '방금 받음'을 보여 줄 때 읽는다. */
const FRAGMENT_CHECKED_ATTR = 'data-foms-shell-checked-at';

interface FragmentMeta {
  etag?: string | null;
  /** 없으면 지금으로 적는다. */
  checkedAt?: number;
}

let renderedKey = getCacheKey(window.location.href);
/** 갈아 끼운 조각. 문서를 통째로 연 화면이면 null 이다. */
let renderedFragment: { key: string; etag: string | null } | null = null;

const mainContent = (): HTMLElement | null => document.getElementById('main-content');

/** 지금 본문에 그려진 화면의 열쇠. */
export function lastRenderedKey(): string {
  return renderedKey;
}

/** 다시 물어본 화면이 지금 그려진 것과 같으면, 확인한 때를 새로 적고 화면에 알린다. */
export function noteRenderedStillCurrent(key: string, etag?: string | null): void {
  const main = mainContent();
  if (!main || !etag || renderedFragment?.key !== key || renderedFragment.etag !== etag) return;
  main.setAttribute(FRAGMENT_CHECKED_ATTR, String(Date.now()));
  document.dispatchEvent(new CustomEvent('foms:shell-fragment-checked', { detail: { key } }));
}

/** 본문은 그대로 두고 주소만 바꾼 화면이 부른다. */
export function syncRenderedUrl(): void {
  renderedKey = getCacheKey(window.location.href);
}

/** 화면 안에서 연 창을 닫는 '뒤로'인지 본다. 다른 화면에 다녀온 뒤라면 다시 그려야 한다. */
export function shouldKeepOnPop(state: unknown): boolean {
  const { fomsShellKeep } = (state ?? {}) as { fomsShellKeep?: unknown };
  return Boolean(fomsShellKeep) && getCacheKey(window.location.href) === renderedKey;
}

/** htmx 는 문서를 열 때 한 번만 훑으므로 새로 들어온 본문은 따로 알려 준다. */
function processHtmxIn(container: Element): void {
  const { htmx } = window as unknown as { htmx?: { process?: (element: Element) => void } };
  if (typeof htmx?.process !== 'function') return;
  try {
    htmx.process(container);
  } catch (error) {
    console.warn('[erp-shell] htmx.process 실패:', error);
  }
}

function announceSwap(url: string): void {
  for (const name of ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped']) {
    document.dispatchEvent(new CustomEvent(name, { detail: { url } }));
  }
}

/** 본문이 없는 화면이면 false 를 돌려준다. */
export function applyFragmentToMain(html: string, swapUrl: string, meta: FragmentMeta = {}): boolean {
  const main = mainContent();
  if (!main) return false;
  teardownOpenOverlays(main);
  disposeBootstrapInstances(main);
  // 본문이 바뀌면 옛 script 가 문서에서 빠지므로 그 전에 적어 둔다.
  ensureExecutedScriptRegistry();
  setHtml(main, new Html(html));
  if (swapUrl) {
    renderedKey = getCacheKey(swapUrl);
    renderedFragment = { key: renderedKey, etag: meta.etag || null };
  }
  // 화면 스크립트가 돌자마자 읽으므로 먼저 적는다.
  main.setAttribute(FRAGMENT_CHECKED_ATTR, String(meta.checkedAt || Date.now()));
  activateScripts(main);
  processHtmxIn(main);
  if (swapUrl) announceSwap(swapUrl);
  return true;
}
