/**
 * 서버가 빼고 보낸 휴대폰 화면이 필요해지면 지금 화면을 다시 받는다.
 *
 * 서버는 넓은 창에서 마우스를 쓰는 PC 에는 휴대폰 화면을 빼고 표식만 남긴다. 창을 좁히면 그 화면이 필요해진다.
 * 먼저 셸로 한 번 다시 받고, 그래도 표식이 남으면 화면을 한 번 새로 읽는다. 그래도 남으면 쿠키를 못 쓰는 브라우저로 보고 멈춘다.
 */
import { ask } from '../../shell/hub';
import { reloadOnce } from '../runtime/reload-once';
import { getCacheKey, isShellFragmentSwapUrl } from './addresses';
import { invalidateFragmentCache } from './cache';
import { navigateByShell } from './navigate';

/** 휴대폰 화면을 숨기는 CSS 와 같은 식이어야 한다. 다르면 다시 받아도 화면이 비어 보인다. */
const HIDDEN = '((min-width: 992px) and (orientation: landscape)), ((min-width: 992px) and (pointer: fine)), ((min-width: 992px) and (pointer: none))';
const OMITTED = '[data-foms-mobile-surface-omitted]';

const reloader = reloadOnce(
  'foms_mobile_surface_reload',
  '[erp-shell] sessionStorage 사용 불가 — 모바일 표면 새로고침 되돌림을 하지 않는다:',
  '[erp-shell] 새로고침 뒤에도 모바일 표면이 빠져 있다(쿠키 저장 실패?) — 되풀이하지 않는다:',
);

/** 셸로 이미 다시 받아 본 주소. */
let refetched: string | null = null;

function recover(hidden: MediaQueryList): void {
  if (hidden.matches || !document.querySelector(OMITTED)) {
    refetched = null;
    reloader.forget();
    return;
  }
  // 창 여러 개가 쿠키 하나를 함께 쓰므로, 다시 받기 직전에 이 창의 폭으로 맞춘다.
  ask<() => void>('__fomsViewportHintSync')?.();
  const here = window.location.href;
  const key = getCacheKey(here);
  if (refetched === key || !isShellFragmentSwapUrl(here) || !document.getElementById('main-content')) {
    reloader.reload(key);
    return;
  }
  refetched = key;
  invalidateFragmentCache(here);
  void navigateByShell(here, { bypassCache: true, replaceHistory: true });
}

export function bindOmittedSurface(): void {
  const hidden = window.matchMedia(HIDDEN);
  hidden.addEventListener('change', () => {
    // 넓을 때 받아 둔 화면에는 휴대폰 화면이 빠져 있다.
    if (!hidden.matches) invalidateFragmentCache();
    // 쿠키를 고치는 머리 스크립트도 같은 변화를 듣는다. 그 일이 끝난 뒤에 본다.
    window.setTimeout(() => recover(hidden), 0);
  });
  document.addEventListener('foms:erp-shell-fragment-swapped', () => recover(hidden));
  window.addEventListener('pageshow', ({ persisted }) => { if (persisted) recover(hidden); });
  // 문서를 통째로 받았어도, 넓은 창 때 남은 쿠키로 받았을 수 있다.
  recover(hidden);
}
