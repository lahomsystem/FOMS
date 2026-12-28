/** [저장] 창에서 도면을 함께 보낼 때 어느 시트를 보내고 어느 시트를 다시 그릴지 고른다. */
import { ORDER_ID } from '../core/config';
import type { Sheet } from '../core/types';
import { isLocked } from '../frame/as';
import { isBlankSheet } from '../sheet/blank';
import { sheetSig, tagSig } from './status';

/** 보낼 시트 id(화면에 놓인 차례)와, 그 가운데 그림을 다시 그릴 id. */
export interface SendPlan { send: string[]; redraw: string[] }

/** 서버가 가진 시트 그림 한 장. */
interface KeptPng { sheet_id: string; sig?: string | null }
interface BoxAnswer { success?: boolean; data?: { pending?: KeptPng[] | null; current?: KeptPng[] | null } | null }

type Sigs = Record<string, string>;

function sigsOf(list: KeptPng[] | null | undefined): Sigs {
  const sigs: Sigs = {};
  (list || []).forEach(function (one) { sigs[one.sheet_id] = one.sig || ''; });
  return sigs;
}

function has(sigs: Sigs, id: string): boolean { return Object.prototype.hasOwnProperty.call(sigs, id); }

/** 서버가 가진 그림이 지금 시트와 같은지. 지문이 없는 그림은 달라진 것으로 본다. */
function isSame(sigs: Sigs, id: string, now: string): boolean { return has(sigs, id) && !!now && sigs[id] === now; }

function choose(sheets: readonly Sheet[], curId: string, waiting: Sigs, sent: Sigs): SendPlan {
  const plan: SendPlan = { send: [], redraw: [] };
  sheets.forEach(function (s) {
    if (isBlankSheet(s)) { return; }
    if (s.id === curId) { plan.send.push(s.id); return; }   // 방금 [저장]으로 넣었다
    if (isLocked(s)) { return; }   // 잠긴 원래 시트는 다시 그리지도 보내지도 않는다
    const now = tagSig(sheetSig(s));
    if (isSame(waiting, s.id, now)) { plan.send.push(s.id); return; }
    if (!has(waiting, s.id) && isSame(sent, s.id, now)) { return; }   // 이미 전달한 그림 그대로다
    plan.send.push(s.id);
    plan.redraw.push(s.id);
  });
  return plan;
}

/**
 * 한 장을 저장한 뒤 보낼 시트. 전달 대기함을 읽지 못하면 null 이다.
 * 도면방에는 전달본이 통째로 올라가므로, 고치고 안 보낸 다른 시트도 함께 보내야 옛 그림이 나가지 않는다.
 */
export function planIds(sheets: readonly Sheet[], curId: string): Promise<SendPlan | null> {
  return window.fetch('/api/orders/' + ORDER_ID + '/drawing-wizard/pending', {
    credentials: 'same-origin', headers: { 'Accept': 'application/json' }
  }).then(function (resp) { return resp.json() as Promise<BoxAnswer | null>; }).then(function (answer) {
    if (!answer || answer.success !== true) { return null; }
    const box = answer.data || {};
    return choose(sheets, curId, sigsOf(box.pending), sigsOf(box.current));
  }, function () { return null; });
}
