/** 새 지도 템플릿의 본문. 옛 화면과 견줄 수 있게 숨김 표시를 한 가지로 맞추고, 다른 구역의 갈림 줄은 옛 쪽을 고른다. */

import { readFileSync } from 'node:fs';

const read = (name: string): string => readFileSync(`templates/${name}`, 'utf8')
  .replace(/{#[\s\S]*?#}/g, '')
  .replace(/{% if area_is_new\([^)]*\) %}[\s\S]*?{% else %}([\s\S]*?){% endif %}/g, '$1')
  .replace(/{% include "([^"]+)" %}/g, (_whole, inner: string) => (inner.startsWith('site_map/') ? read(inner) : ''));

const PAGE = read('site_map/page.html');
export const NEW_BODY = PAGE.slice(PAGE.indexOf('<body class="site-map-page">') + 28, PAGE.lastIndexOf('<script', PAGE.indexOf('</body>')))
  .replace(/<script[^>]*><\/script>/g, '').replace('{{ kakao_js_key }}', 'test-key');

/** 옛 화면은 style 로, 새 화면은 클래스로 처음 숨긴다. 실제로 보이는지만 남긴 사본을 준다. */
export function sameHiding(root: HTMLElement): HTMLElement {
  const copy = root.cloneNode(true) as HTMLElement;
  for (const element of copy.querySelectorAll<HTMLElement>('[class], [style]')) {
    const shown = element.style.display || (element.classList.contains('map-hidden') ? 'none' : '');
    const names = [...element.classList].filter((name) => name !== 'map-hidden' && name !== 'map-notice').join(' ');
    element.style.display = '';
    if (element.style.margin === '8px 12px 0px' || element.style.margin === '8px 12px 0') element.style.margin = '';
    const look = element.getAttribute('style')?.trim();
    for (const name of ['class', 'style']) element.removeAttribute(name);
    if (names) element.setAttribute('class', names);
    if (look) element.setAttribute('style', look);
    if (shown) element.setAttribute('data-shown', shown);
  }
  // 예시로 적은 담당자 이름은 지어낸 이름으로 바꿨다.
  copy.querySelector('#manager-filter')?.removeAttribute('placeholder');
  return copy;
}
