/** 주문 창처럼 화면 한쪽에 여는 칸에 서버가 만든 조각을 받아 넣는다. 화면 전체를 바꾸는 셸과는 따로 돈다. */
import { NOTHING, html, setHtml } from '../../shell/html';
import { offer } from '../../shell/hub';
import { copyScript } from './scripts';

interface LoadOptions {
  loadingText?: string;
  /** 서버가 받는 `X-Requested-With` 머리글. */
  requestedWith?: string;
  /** 다 넣고 알리는 이벤트에 적을 이름. */
  source?: string;
}

/** 칸마다 가장 나중 요청의 번호. 늦게 온 앞 답을 버리는 데 쓴다. */
const latest = new WeakMap<Element, number>();
/** 한 번 돌린 파일. 칸을 비우면 script 태그는 사라지므로 따로 적어 둔다. */
const loadedSources = new Set<string>();

class HttpError extends Error {
  constructor(readonly status: number) {
    super(`fragment HTTP ${status}`);
  }
}

function alreadyLoaded(source: string, container: Element): boolean {
  if (loadedSources.has(source)) return true;
  return Array.from(document.scripts).some((script) => script.src === source && !container.contains(script));
}

/** 줄 안에 적힌 것은 주문마다 자료가 달라 매번 돌리고, 파일은 문서마다 한 번만 돌린다. */
function runScripts(container: Element): void {
  container.querySelectorAll('script').forEach((old) => {
    if (!old.src) {
      old.replaceWith(copyScript(old));
      return;
    }
    if (alreadyLoaded(old.src, container)) {
      old.remove();
      return;
    }
    loadedSources.add(old.src);
    old.replaceWith(copyScript(old));
  });
}

function showLoading(container: Element, text: string): void {
  setHtml(container, html`<div class="foms-fragment-state" role="status">
    <span class="foms-fragment-spinner foms-tablet-sheet__spinner" aria-hidden="true"></span>
    <span>${text}</span></div>`);
}

/** 고칠 권한이 없는 직원. 다시 시도해도 답이 같으므로, 주문이면 볼 수 있는 상세 화면을 알려 준다. */
function showForbidden(container: Element, url: string): void {
  const orderId = /\/tablet-sheet\/(\d+)/.exec(url)?.[1];
  const link = orderId
    ? html`<a class="foms-fragment-retry foms-tablet-sheet__retry" href="/erp/orders/${orderId}/mobile">상세</a>`
    : NOTHING;
  setHtml(container, html`<div class="foms-fragment-state foms-fragment-state--forbidden" role="status">
    <p>${orderId ? '이 주문은 보기만 할 수 있어요.' : '이 내용은 볼 수 없어요.'}</p>${link}</div>`);
}

function showFailure(container: Element, retry: () => void): void {
  setHtml(container, html`<div class="foms-fragment-state foms-fragment-state--error" role="alert">
    <p>내용을 불러오지 못했습니다.</p>
    <button type="button" class="foms-fragment-retry foms-tablet-sheet__retry">다시 시도</button></div>`);
  container.querySelector('.foms-fragment-retry')!.addEventListener('click', retry);
}

async function fetchText(url: string, requestedWith = ''): Promise<string> {
  const headers = { 'X-Requested-With': requestedWith || 'foms-fragment-loader' };
  const response = await fetch(url, { credentials: 'same-origin', headers });
  if (!response.ok) throw new HttpError(response.status);
  return response.text();
}

function put(container: Element, text: string, url: string, source?: string): void {
  container.innerHTML = text;
  runScripts(container);
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped', { detail: { source, url } }));
  container.scrollTop = 0;
}

async function load(container: Element | null, url: string, options: LoadOptions | null = {}): Promise<void> {
  if (!container || !url) return;
  const { loadingText, requestedWith, source } = options ?? {};
  const turn = (latest.get(container) ?? 0) + 1;
  latest.set(container, turn);
  showLoading(container, loadingText || '불러오는 중…');
  try {
    const text = await fetchText(url, requestedWith);
    if (latest.get(container) === turn) put(container, text, url, source);
  } catch (error) {
    if (latest.get(container) !== turn) return;
    console.error('[foms-fragment-loader] load failed:', error);
    if (error instanceof HttpError && error.status === 403) showForbidden(container, url);
    else showFailure(container, () => { void load(container, url, options); });
  }
}

offer('FomsFragmentLoader', { load }, { forOldScripts: true });
