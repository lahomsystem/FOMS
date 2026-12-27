/**
 * 영어로 보는 계정의 생산 화면에서 스크립트가 그린 글을 영어로 바꾼다. 서버가 그린 글은 서버가 이미 바꿨다.
 * 표는 영어 계정의 화면에만 있다. 표가 없으면 받은 글을 그대로 돌려준다.
 */

import { offer } from '../../shell/hub';
import { type Words, words } from '../lib/links';
import { shortenRest, translateText } from './lang-find';
import { hasKorean, isEnglish, translate, wordsBody } from './lang-table';

/** 화면이나 마우스 풍선에 나오는 글이 든 칸. */
const ATTRIBUTES = ['aria-label', 'title', 'placeholder', 'data-tip', 'data-pp-why'];

let watched: HTMLElement | null = null;
let observer: MutationObserver | null = null;

/** 사람이 적은 글에 바꾸지 말라는 표시를 단다. */
function keepAsWritten<E extends Element>(node: E): E {
  if (node && isEnglish()) node.setAttribute('translate', 'no');
  return node;
}

const nameLine = (names: string): string => (isEnglish() ? shortenRest(names) : names);

const isKept = (node: Node): boolean => (node instanceof Element ? node : node.parentElement)?.closest('[translate="no"]') != null;

function translateAttributes(node: Element): void {
  for (const name of ATTRIBUTES) {
    const before = node.getAttribute(name);
    if (!before || !hasKorean(before)) continue;
    const after = translateText(before);
    if (after !== before) node.setAttribute(name, after);
  }
}

/** 사람이 적은 글을 빼고 `node` 안의 글을 모두 바꾼다. */
function translateTree(node: Node): void {
  if (!node || !isEnglish()) return;
  if (node instanceof Text) {
    const after = translateText(node.data);
    // 같은 글을 다시 넣어도 바뀐 것으로 알려져 끝없이 돈다.
    if (after !== node.data) node.data = after;
    return;
  }
  if (!(node instanceof Element) || node.getAttribute('translate') === 'no') return;
  translateAttributes(node);
  for (let child = node.firstChild; child; child = child.nextSibling) translateTree(child);
}

function translateChanges(changes: MutationRecord[]): void {
  for (const { type, target, addedNodes } of changes) {
    if (isKept(target)) continue;
    if (type === 'childList') addedNodes.forEach(translateTree);
    else translateTree(target);
  }
}

/** 지금 화면을 지켜본다. 영어 화면이 아니면 앞 화면을 놓기만 한다. */
function watchScreen(): void {
  const body = wordsBody();
  if (body === watched) return;
  watched = body;
  observer?.disconnect();
  observer = null;
  if (!body) return;
  // 메뉴와 찾기 같은 공용 칸에는 사람 이름도 있어 생산 몸통만 본다.
  const area = body.querySelector('section.foms-prod-home') ?? body;
  translateTree(area);
  observer = new MutationObserver(translateChanges);
  observer.observe(area, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ATTRIBUTES });
}

/**
 * 탭에서 한 번만 돈다. 화면이 바뀌었다는 알림은 새 묶음이 실리기 전에 오므로, 듣기를 떼지 않고 남겨 새 화면을 그 자리에서 이어 본다.
 * 글을 지켜보는 일은 화면을 떠날 때 그친다.
 */
export function startLang(): void {
  if (words()?.tree) return;
  offer<Words>('FomsProdLang', { t: translate, text: translateText, on: isEnglish, raw: keepAsWritten, name: nameLine, tree: translateTree }, { forOldScripts: true });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchScreen); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  else watchScreen();
  document.addEventListener('foms:erp-shell-fragment-swapped', watchScreen); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
}
