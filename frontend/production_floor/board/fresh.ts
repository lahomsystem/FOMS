/** 카드가 바뀌면 셸이 받아 둔 다른 탭의 화면을 버리고, 위 탭 숫자와 같은 색 장 수를 다시 센다. */

import { shell } from '../../shell/bridges/shell';
import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { root } from '../lib/home';
import { hooks } from '../lib/links';
import { recolor, rememberPlaces } from './fresh-color';
import { receiveCounts, tabLinks, tabOf } from './fresh-counts';

const UPDATED = 'foms:part-card-updated';
const WRITTEN = 'foms:prod-parts-written';

/** 제작 완료와 공장 제작 완료. 주문 단계가 바뀐다. */
const ORDER_ACTIONS = ['complete', 'factory'];
/** 저장한 답에 이것이 있으면 주문의 단계나 공정이 바뀐 것이다. */
const ORDER_CHANGES = ['run_started', 'run_cancelled', 'order_step', 'order_steps'];

interface Written {
  action?: string;
  data?: Record<string, unknown> | null;
}

/** 버리지 않으면 다른 탭을 눌렀을 때 저장하기 전 화면이 나온다. */
function forgetScreens(): void {
  const page = shell();
  if (typeof page?.invalidateFragmentCache !== 'function') return;
  page.invalidateFragmentCache(window.location.href);
  for (const link of tabLinks()) page.invalidateFragmentCache(link.href);
}

const isFilled = (value: unknown): boolean => (Array.isArray(value) ? value.length > 0 : Boolean(value));

const changesOrder = ({ action, data }: Written): boolean => (
  ORDER_ACTIONS.includes(action ?? '') || ORDER_CHANGES.some((name) => isFilled(data?.[name])));

function onUpdated(): void {
  if (!root.isConnected) return;
  forgetScreens();
  recolor();
}

function onWritten(event: Event): void {
  if (!root.isConnected) return;
  forgetScreens();
  // '남은 공정' 탭이 없는 화면은 바뀔 숫자가 없다.
  if (tabLinks().some((link) => tabOf(link) === 'steps') && changesOrder((event as CustomEvent<Written | null>).detail ?? {})) void receiveCounts();
}

export function startFresh(): void {
  rememberPlaces();
  // 앞서 내놓은 묶음을 바꾸지 않고 더한다. 옛 스크립트는 처음 받은 것을 계속 들고 있다.
  offer('__FOMS_PROD_PARTS_BOUND', Object.assign(hooks() ?? {}, { freshApi: { recolor } }), { forOldScripts: true });
  document.addEventListener(UPDATED, onUpdated);
  document.addEventListener(WRITTEN, onWritten);
  stopWhenRemoved(root, [
    () => document.removeEventListener(UPDATED, onUpdated),
    () => document.removeEventListener(WRITTEN, onWritten),
  ]);
}
