/** 링크와 검색 폼, 뒤로 가기를 셸로 옮겨 가게 묶는다. */
import { getCacheKey, isShellFragmentSwapUrl, shellUrl } from './addresses';
import { navigateByShell, stayOnShownPage } from './navigate';
import { prefetchShellFragment, prewarmDrawerOnOpen } from './prefetch';
import { shouldKeepOnPop } from './swap';
import { noteUserNav } from './traffic';
import { mayLeave, onBeforeUnload } from './unsaved';

/** 스쳐 지나간 링크까지 받지 않도록 이만큼 머문 뒤에 받는다. */
const HOVER_DEBOUNCE_MS = 180;
const NO_SHELL = 'data-foms-erp-no-shell';

let hoverTimer = 0;

const pathOf = ({ pathname, search, hash }: URL): string => pathname + search + hash;

const canSwap = (url: URL): boolean => url.origin === window.location.origin && isShellFragmentSwapUrl(url.href);

/** 셸로 열 수 있는 링크면 그 주소. 같은 화면 안에서 움직이는 `#` 링크는 아니다. */
function shellLinkUrl(link: HTMLAnchorElement): URL | null {
  const href = link.getAttribute('href');
  if (!href || href.startsWith('#')) return null;
  try {
    const url = new URL(link.href);
    return canSwap(url) ? url : null;
  } catch {
    return null; // 주소로 읽을 수 없으면 브라우저에 맡긴다.
  }
}

/** 이벤트가 난 링크. 셸로 열지 말라고 적힌 것은 뺀다. */
function eventLink(event: Event): HTMLAnchorElement | null {
  const link = (event.target as Partial<Element> | null)?.closest?.('a[href]') as HTMLAnchorElement | null | undefined;
  return link && !link.hasAttribute(NO_SHELL) ? link : null;
}

function onAnchorHoverFocus(event: Event): void {
  const link = eventLink(event);
  if (!link) return;
  window.clearTimeout(hoverTimer);
  hoverTimer = window.setTimeout(() => {
    const url = shellLinkUrl(link);
    if (url) prefetchShellFragment(pathOf(url));
  }, HOVER_DEBOUNCE_MS);
}

/** 누르는 순간 받기 시작한다. 뒤따르는 클릭은 이미 받는 중인 것을 그대로 쓴다. */
function onAnchorPressPrefetch(event: Event): void {
  const link = eventLink(event);
  const url = link && shellLinkUrl(link);
  if (!url) return;
  noteUserNav(getCacheKey(shellUrl(url.href).href));
  prefetchShellFragment(pathOf(url));
}

/** 새 탭으로 열려는 클릭과 파일을 내려받는 링크는 브라우저에 맡긴다. */
function onAnchorClick(event: MouseEvent): void {
  const link = eventLink(event);
  if (!link || link.target === '_blank' || event.metaKey || event.ctrlKey || event.shiftKey) return;
  if (link.getAttribute('download') || !shellLinkUrl(link)) return;
  navigateByShell(link.href, { inputTs: event.timeStamp });
  event.preventDefault();
}

/** 누른 단추에 이름과 값이 있으면 함께 보낸다. 누른 단추를 알려 주지 않는 브라우저에서는 폼의 값만 보낸다. */
function formValues(form: HTMLFormElement, event: SubmitEvent): FormData {
  return event.submitter ? new FormData(form, event.submitter) : new FormData(form);
}

/** 검색 폼은 셸로 옮겨 간다. 저장하는 폼은 건드리지 않는다. */
function onFormSubmit(event: SubmitEvent): void {
  const form = event.target as HTMLFormElement;
  if (form.nodeName !== 'FORM' || form.hasAttribute(NO_SHELL)) return;
  if ((form.getAttribute('method') || 'get').toLowerCase() !== 'get') return;
  const action = form.getAttribute('action')?.trim() ? form.getAttribute('action')! : window.location.href;
  const url = new URL(action, window.location.href);
  if (!canSwap(url)) return;
  event.preventDefault();
  url.search = '';
  formValues(form, event).forEach((value, name) => url.searchParams.append(name, String(value)));
  navigateByShell(pathOf(url));
}

/** 화면 안에서 연 창을 닫는 뒤로 가기는 같은 화면이므로 다시 받지 않는다. */
function onPopState(event: PopStateEvent): void {
  if (shouldKeepOnPop(event.state)) return;
  const url = window.location.href;
  if (!isShellFragmentSwapUrl(url)) return;
  if (mayLeave()) navigateByShell(url, { fromPopState: true });
  else stayOnShownPage();
}

export function bindAnchors(): void {
  document.addEventListener('click', onAnchorClick, true);
  // mouseenter 는 문서까지 올라오지 않아 mouseover 로 듣는다.
  document.addEventListener('mouseover', onAnchorHoverFocus, true);
  document.addEventListener('focusin', onAnchorHoverFocus, true);
  document.addEventListener('pointerdown', onAnchorPressPrefetch, true);
  document.addEventListener('show.bs.offcanvas', prewarmDrawerOnOpen);
  document.addEventListener('submit', onFormSubmit, true);
  window.addEventListener('popstate', onPopState);
  window.addEventListener('beforeunload', onBeforeUnload);
}
