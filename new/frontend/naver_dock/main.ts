/**
 * 주문 고치기 화면의 네이버 원본 창과 쿠폰 표시를 켠다.
 *
 * 주문 화면은 셸이 갈아 끼우기도 하고 목록 옆에 끼워 넣기도 한다. 끼워 넣을 때는 스크립트를 다시 돌리지 않으므로,
 * 문서에 한 번만 붙어 있다가 창이 나타날 때마다 그린다.
 */

import { ask, offer, oldScriptRan } from '../shell/hub';
import { showCoupon } from './coupon';
import { dockOf, readBootstrap, shown } from './dock';
import { listen } from './events';
import { applyLayout, watchLayout } from './layout';
import { render } from './panel/panel';

const LISTENING = 'naver_dock.listening';
const PANE = '#erpNaverDockPane';
const COUPON = '#erp-coupon-line, #naver-origin-data';

/** 옛 코드로 주문을 본 탭이면 단추 하나에 두 스크립트가 움직이므로 한 번 새로 읽는다. */
function showDock(): void {
  if (!document.querySelector(PANE)) return;
  if (oldScriptRan('__fomsNaverDockMounted')) {
    window.location.reload();
    return;
  }
  shown.dock = dockOf(readBootstrap());
  if (!shown.dock) return;
  render();
  applyLayout();
  watchLayout();
}

function holds(node: Node, selector: string): boolean {
  return node instanceof Element && (node.matches(selector) || !!node.querySelector(selector));
}

function onAdded(changes: MutationRecord[]): void {
  const added = changes.flatMap((change) => Array.from(change.addedNodes));
  if (added.some((node) => holds(node, PANE))) showDock();
  if (added.some((node) => holds(node, COUPON))) showCoupon();
}

function start(): void {
  offer(LISTENING, true);
  listen();
  showDock();
  showCoupon();
  new MutationObserver(onAdded).observe(document.documentElement, { childList: true, subtree: true });
}

if (!ask(LISTENING)) start();
