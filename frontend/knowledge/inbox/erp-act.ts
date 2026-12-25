/**
 * 승인 대기 AI 업무 제안의 결정 — 승인 · 거절 · 보류와 단추 누름.
 *
 * [승인] → (카드에서 누르면 자세히를 먼저 읽어 기준 판 · 넣을 값 · 사유 · 손님 알림톡 줄을 본다 — 하나라도 있으면 옆 창)
 * POST /approve. 409 ACTION_BASE_CHANGED 면 새 카드로 옆 창을 다시 그리고 "제안 뒤 주문이 바뀌었어요 — 다시 봐 주세요".
 * 실행 실패(200 · success 거짓)는 그 말 + 카드 [다시]. [거절] → 까닭 칩 한 번 · [나중에] → POST /snooze.
 */

import { getJson, postJson, setStatus, type Reply } from '../shell/dom';
import { notice } from './erp-aside';
import { BASE_CHANGED } from './erp-card';
import { edits, missingParams, reason, refresh, showForm } from './erp-form';
import type { ErpScreen } from './erp-screen';
import type { ErpDetail, ErpOutcome } from './erp-types';

const NOTICE_FIRST = '승인하면 고객에게 알림톡이 나갑니다. 내용을 확인한 뒤 승인해 주세요.';

/** 누른 단추가 속한 제안 — 옆 창 안이면 옆 창, 아니면 카드. */
interface Owner {
  id: string | null | undefined;
  aside: Element | null;
  line: Element | null;
}

/** 결과 — 성공 · 실행 실패 · 기준 판 바뀜(새 카드) · 막힘 · 이미 처리됨. 목록은 다시 읽는다. */
async function settle(screen: ErpScreen, res: Reply<ErpOutcome, ErpOutcome>, where: Element | null): Promise<void> {
  const data: ErpOutcome = res.data || {};
  if (res.ok) {
    screen.closeAside();
    screen.say(data.message || '승인했습니다. 바로 처리됐습니다.');
  } else if (res.status === 409 && data.code === 'ACTION_BASE_CHANGED' && data.card) {
    screen.showDetail(data.card, BASE_CHANGED, 'error');
  } else if (where) {
    setStatus(where, (data && data.reason) || res.error, 'error');
  } else {
    screen.say(res.error, 'error');
  }
  await screen.load();
}

async function approve(screen: ErpScreen, detail: ErpDetail, node: Element | null,
                       withEdits: boolean): Promise<Reply<ErpOutcome, ErpOutcome>> {
  const body: Record<string, unknown> = { base_version: detail.base_version, view_ms: screen.viewMs() };
  if (node) {
    const form = node.querySelector<HTMLElement>('[data-erp-form]');
    if (withEdits || (form && !form.hidden)) body.edits = edits(node, detail);
    const r = reason(node);
    if (r.asked) { body.reason_code = r.code; body.reason_note = r.note || null; }
  }
  return postJson<ErpOutcome, ErpOutcome>(screen.api + '/proposals/' + detail.id + '/approve', body);
}

/** 카드의 [승인](PC · 폰) — 자세히를 읽어 기준 판을 얻고, 넣을 값 · 사유가 필요하면 옆 창(칸을 펼쳐), 카드에 안 보이는
 *  손님 알림톡이 같이 나가면 옆 창(그 줄을 본 뒤 승인)을 연다. 알림톡을 쓸 수 없는 상태면 줄이 없어 지금처럼 바로 승인. */
async function approveCard(screen: ErpScreen, id: string, line: Element | null): Promise<void> {
  const res = await getJson<ErpDetail>(screen.api + '/proposals/' + encodeURIComponent(id));
  if (!res.ok) { setStatus(line, res.error, 'error'); return; }
  const detail = res.data;
  const needs = missingParams(detail, null).length > 0 || !!(detail.change_reason && detail.change_reason.required);
  if (needs || notice(detail)) {
    const node = screen.showDetail(detail, needs ? '필요한 값을 입력한 뒤 승인해 주세요.' : NOTICE_FIRST);
    if (needs) showForm(node);
    return;
  }
  setStatus(line, '승인하는 중입니다…');
  await settle(screen, await approve(screen, detail, null, false), line);
}

async function post(screen: ErpScreen, id: string, verb: 'reject' | 'snooze', body: object, line: Element | null): Promise<void> {
  const res = await postJson(screen.api + '/proposals/' + encodeURIComponent(id) + '/' + verb, body);
  if (!res.ok) { setStatus(line, res.error, 'error'); if (res.status === 409 || res.status === 404) await screen.load(); return; }
  if (screen.state.detail && String(screen.state.detail.id) === String(id)) screen.closeAside();
  screen.say(verb === 'reject' ? '거절했습니다. 같은 제안은 다시 올라오지 않습니다.' : '보류한 항목으로 옮겼습니다. 내일 아침에 다시 올라옵니다.');
  await screen.load();
}

function owner(screen: ErpScreen, button: Element): Owner {
  const inAside = button.closest('[data-erp-aside]');
  const host = inAside || button.closest('[data-erp-card]');
  const id = inAside ? inAside.getAttribute('data-erp-aside') : (host && host.getAttribute('data-erp-card'));
  return { id: id, aside: inAside, line: host ? host.querySelector('[data-erp-card-status]') : screen.parts.status };
}

/** 서버에 결정을 보내지 않는 단추 — 처리했으면 true. */
async function onLocalAct(screen: ErpScreen, act: string | null, button: Element, who: Owner): Promise<boolean> {
  if (act === 'more') { screen.state.expanded = true; screen.renderPc(); return true; }
  if (act === 'close') { screen.closeAside(); return true; }
  if (act === 'open') { await screen.openDetail(who.id!); return true; }
  if (act === 'reject-open') {
    const box = button.closest('[data-erp-card]')!.querySelector<HTMLElement>('[data-erp-reject-box]');
    if (box) box.hidden = !box.hidden;
    return true;
  }
  if (act === 'edit' && who.aside) { showForm(who.aside); refresh(who.aside, screen.state.detail!); return true; }
  return false;
}

async function decideAct(screen: ErpScreen, act: string | null, button: Element, who: Owner & { id: string }): Promise<void> {
  if (act === 'reject') {
    await post(screen, who.id, 'reject', { code: button.getAttribute('data-erp-code'), view_ms: screen.viewMs() }, who.line);
  } else if (act === 'snooze') {
    await post(screen, who.id, 'snooze', {}, who.line);
  } else if ((act === 'approve' || act === 'approve-edit') && who.aside && screen.state.detail) {
    setStatus(who.line, '승인하는 중입니다…');
    await settle(screen, await approve(screen, screen.state.detail, who.aside, act === 'approve-edit'), who.line);
  } else if (act === 'approve') {
    await approveCard(screen, who.id, who.line);
  }
}

export async function onAct(screen: ErpScreen, button: Element): Promise<void> {
  const act = button.getAttribute('data-erp-act');
  const who = owner(screen, button);
  if (await onLocalAct(screen, act, button, who)) return;
  if (screen.state.busy || !who.id) return;
  screen.state.busy = true;
  try {
    await decideAct(screen, act, button, { ...who, id: who.id });
  } finally {
    screen.state.busy = false;
  }
}
