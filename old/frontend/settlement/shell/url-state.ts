/**
 * 열린 탭을 주소의 `?tab=` 에 담는다. 새로 고치거나 다른 화면에 다녀와도 같은 탭이 뜬다.
 * 요약 탭은 처음 뜨는 탭이라 주소에 적지 않고, 주소의 다른 값은 건드리지 않는다.
 */

import { findAll } from '../lib/dom';
import { activeTab, DEFAULT_TAB } from './tabs';

function writeTab(root: HTMLElement, pathname: string): void {
  // 다른 화면으로 옮겨 간 뒤라면 그 화면의 주소를 고치게 되므로 멈춘다.
  if (!root.isConnected || window.location.pathname !== pathname) return;
  const { search, hash } = window.location;
  const params = new URLSearchParams(search);
  const tab = activeTab(root);
  if (tab === DEFAULT_TAB) params.delete('tab');
  else params.set('tab', tab);
  const query = params.toString();
  const next = `${pathname}${query ? `?${query}` : ''}${hash}`;
  if (next !== `${pathname}${search}${hash}`) window.history.replaceState(window.history.state, '', next);
}

function openTabFromUrl(root: HTMLElement): void {
  const wanted = new URLSearchParams(window.location.search).get('tab');
  if (!wanted || wanted === DEFAULT_TAB) return;
  const button = findAll<HTMLButtonElement>(root, '[data-settlement-tab]')
    .find((tab) => tab.getAttribute('data-settlement-tab') === wanted);
  if (button && !button.hidden && !button.disabled) button.click();
}

/**
 * 함께 실린 탭 스크립트가 모두 돈 뒤에 부른다.
 * 먼저 열면 탭 스크립트가 아직 붙기 전이라 저마다 하는 준비의 차례가 어긋난다.
 */
function afterSiblingScripts(own: HTMLOrSVGScriptElement | null, run: () => void): void {
  const scripts = findAll<HTMLScriptElement>(own?.parentElement ?? document, 'script[src]');
  const last = scripts[scripts.length - 1];
  if (!last || last === own) {
    run();
    return;
  }
  last.addEventListener('load', run, { once: true });
  last.addEventListener('error', run, { once: true });
}

/** 주소에 적힌 탭을 열고, 그 뒤로 탭이 바뀔 때마다 주소를 맞춘다. */
export function setUpUrlState(root: HTMLElement, own: HTMLOrSVGScriptElement | null): void {
  const { pathname } = window.location;
  afterSiblingScripts(own, () => {
    openTabFromUrl(root);
    new MutationObserver(() => writeTab(root, pathname))
      .observe(root, { attributes: true, attributeFilter: ['data-settlement-active-tab'] });
  });
}
