/**
 * 다른 사람이 바꾼 도면 표시를 30초마다 받아 화면의 카드를 고친다.
 * 언제부터 받을지는 서버 시각만 쓴다. 기기 시계는 틀릴 수 있다.
 */

import { offer } from '../../shell/hub';
import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { hooks } from '../lib/links';
import { applyBlocks, applyFinish, applyMarks } from './sync-marks';
import { fetchSynced, orderIds } from './sync-request';
import { forgetWrites, hasWrites, noteWrite, withoutWritten } from './sync-wrote';

const SYNC_EVERY_MS = 30000;

let since = '';
let running = false;

const canSync = (): boolean => document.visibilityState === 'visible' && navigator.onLine && since !== '' && root.isConnected;

async function receive(ids: string[], force: boolean): Promise<void> {
  forgetWrites();
  const answer = await fetchSynced(ids, since);
  if (!answer) return;
  const synced = withoutWritten(answer, force);
  // 카드를 그릴 때 막혔는지를 읽으므로 막힌 것부터 고친다. [제작 완료]는 마지막 장이 끝난 것으로 바뀐 뒤에 넣는다.
  const blocked = applyBlocks(synced.blocks, force);
  const marked = applyMarks(synced.marks);
  const offered = applyFinish(synced.finish);
  if (blocked && marked && offered && !hasWrites()) since = synced.server_time;
  hooks()?.liveSeen?.(synced.blocks);
  document.dispatchEvent(new CustomEvent('foms:prod-parts-synced'));
}

/** 지금 받을 수 없으면 false 다. */
function syncTick(force?: boolean): boolean {
  if (running || !canSync()) return false;
  const ids = orderIds();
  if (!ids.length) return true;
  running = true;
  const done = (): void => { running = false; };
  receive(ids, force === true).then(done, done);
  return true;
}

export function startSync(): void {
  const holder = root.querySelector('[data-pp-since]');
  if (!holder) return;
  since = attr(holder, 'data-pp-since');
  offer('__FOMS_PROD_PARTS_BOUND', { ...hooks(), syncTick }, { forOldScripts: true });
  const timer = window.setInterval(syncTick, SYNC_EVERY_MS);
  document.addEventListener('foms:prod-parts-written', noteWrite);
  stopWhenRemoved(root, [
    () => window.clearInterval(timer),
    () => document.removeEventListener('foms:prod-parts-written', noteWrite),
  ]);
}
