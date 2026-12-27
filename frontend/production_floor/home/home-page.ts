/** 첫 화면의 안내 글과 주소. */

import { shell } from '../../shell/bridges/shell';
import { T } from '../lib/words';
import { root } from '../lib/home';
import { OFFLINE, type Written } from '../lib/write';

export function setStatus(text: string, bad = false): void {
  const box = root.querySelector('[data-foms-home-status]');
  if (!box) return;
  box.textContent = text;
  box.classList.toggle('is-bad', bad);
}

export function sayFailed({ kind, status, message }: Written<unknown>, otherwise: string): void {
  setStatus(kind === 'network' || status === 0 ? T(OFFLINE) : message || otherwise, true);
}

export const replaceAddress = (href: string): void => window.history.replaceState(window.history.state, '', href);

/** 바꾼 주소를 셸과 [다시 받기]에도 알린다. */
export function followAddress(href: string): void {
  shell()?.syncRenderedUrl?.();
  root.querySelector('[data-foms-home-reload]')?.setAttribute('href', href);
}
