/**
 * 서버가 빼고 보낸 화면이 필요해지면 지금 화면을 다시 받는다.
 *
 * 서버는 휴대폰처럼 좁은 창에는 넓은 창에서만 보이는 화면을 빼고 표식만 남긴다. 접는 휴대폰을 펼치거나 태블릿을 가로로 돌리면 그 화면이
 * 필요해진다. 기기를 모르는 첫 요청에는 생산 쓰기 단추를 빼고 다른 표식을 남기므로, 터치 기기면 그것도 다시 받는다.
 * 먼저 셸로 한 번 다시 받고, 그래도 표식이 남으면 화면을 한 번 새로 읽는다. 그래도 남으면 쿠키를 못 쓰는 브라우저로 보고 멈춘다.
 */
import { shell } from '../../shell/bridges/shell';
import { ask } from '../../shell/hub';
import { sessionNote } from './session-note';

type Page = Window & { __FOMS_WIDE_SURFACE_RECOVER_BOUND?: boolean };

/** 서버가 좁은 창을 가를 때 읽는 쿠키도 이 식으로 정해진다. 둘이 다르면 다시 받아도 표식이 남는다. */
const WIDE = '(min-width: 992px)';
const WIDE_OMITTED = '[data-foms-wide-surface-omitted]';
const WRITE_OMITTED = '[data-foms-write-omitted]';
const RELOAD_AGAIN_AFTER_MS = 60 * 1000;

const wide = window.matchMedia(WIDE);
const coarse = window.matchMedia('(pointer: coarse)');
const anyCoarse = window.matchMedia('(any-pointer: coarse)');
const note = sessionNote('foms_wide_surface_reload', '[foms-wide-surface-recover] sessionStorage 사용 불가 — 새로고침 되돌림을 하지 않는다:');

/** 셸로 이미 다시 받아 본 주소. */
let refetched: string | null = null;
/** 셸이 다시 받는 중이다. 그사이 또 불려도 새로 읽기로 넘어가지 않게 한다. */
let awaitingSwap = false;

/** 쿠키를 심는 머리 스크립트와 같은 판정을 쓴다. 키보드 덮개를 붙인 태블릿도 터치 기기로 본다. */
function isTouchDevice(): boolean {
  const hint = ask<() => string>('__fomsPointerHint');
  return hint ? hint() === 'coarse' : coarse.matches;
}

function needsOmitted(): boolean {
  return (wide.matches && !!document.querySelector(WIDE_OMITTED)) || (isTouchDevice() && !!document.querySelector(WRITE_OMITTED));
}

function reloadedRecently(text: string | null, key: string): boolean {
  if (!text) return false;
  const cut = text.lastIndexOf('|');
  return text.slice(0, cut) === key && Date.now() - Number(text.slice(cut + 1)) < RELOAD_AGAIN_AFTER_MS;
}

/** 셸로 다시 받기 시작했으면 true. 셸이 없는 화면이거나 이미 해 본 주소면 false. */
function refetchByShell(here: string, key: string): boolean {
  const api = shell();
  if (!api || refetched === key || !api.isShellFragmentSwapUrl(here) || !document.getElementById('main-content')) return false;
  refetched = key;
  awaitingSwap = true;
  api.invalidateFragmentCache(here);
  void api.navigateByShell(here, { bypassCache: true, replaceHistory: true });
  return true;
}

function reloadOnce(key: string): void {
  const last = note.read();
  if (last === undefined) return;
  if (reloadedRecently(last, key)) {
    console.warn('[foms-wide-surface-recover] 새로고침 뒤에도 넓은 창 표면이 빠져 있다(쿠키 저장 실패?) — 되풀이하지 않는다:', key);
    return;
  }
  if (note.write(`${key}|${Date.now()}`)) window.location.reload();
}

function recover(): void {
  if (awaitingSwap) return;
  if (!needsOmitted()) {
    refetched = null;
    if (note.read()) note.clear();
    return;
  }
  // 창 여러 개가 쿠키 하나를 함께 쓰므로, 다시 받기 직전에 이 창의 폭으로 맞춘다.
  ask<() => void>('__fomsViewportHintSync')?.();
  const here = window.location.href;
  const key = shell()?.getCacheKey(here) ?? here;
  if (!refetchByShell(here, key)) reloadOnce(key);
}

/** 쿠키를 고치는 머리 스크립트가 같은 이벤트를 먼저 듣는다. 그 일이 끝난 뒤에 본다. */
function recoverAfterCookie(): void {
  awaitingSwap = false;
  window.setTimeout(recover, 0);
}

function onWideChange(): void {
  // 좁을 때 받아 둔 화면에는 넓은 창 화면이 빠져 있다.
  if (wide.matches) shell()?.invalidateFragmentCache();
  recoverAfterCookie();
}

function start(): void {
  wide.addEventListener('change', onWideChange);
  coarse.addEventListener('change', recoverAfterCookie);
  anyCoarse.addEventListener('change', recoverAfterCookie);
  document.addEventListener('foms:erp-shell-fragment-swapped', () => { // perf-ok: 아래 표시로 문서마다 한 번만 건다
    awaitingSwap = false;
    recover();
  });
  window.addEventListener('pageshow', ({ persisted }) => { if (persisted) recover(); }); // perf-ok: 문서마다 한 번만 건다
  if (document.readyState === 'complete') {
    recover();
    return;
  }
  // 셸 스크립트는 이 파일보다 뒤에 실리므로 다 실린 뒤에 본다.
  document.addEventListener('DOMContentLoaded', recover, { once: true });
  window.addEventListener('load', recover, { once: true });
}

const page = window as Page;
if (!page.__FOMS_WIDE_SURFACE_RECOVER_BOUND) {
  page.__FOMS_WIDE_SURFACE_RECOVER_BOUND = true;
  start();
}
