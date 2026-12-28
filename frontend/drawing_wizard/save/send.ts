/**
 * [저장] · [일괄 저장]을 누르면 뜨는 창. 저장하면서 영업에게 전달하고 도면방에도 올릴지 고른다.
 * 앞 일이 실패하면 뒤 일은 하지 않는다. 도면방은 전달본만 받으므로, 도면방 칸을 켜면 전달 칸도 켜진다.
 * 누가 보낼 수 있는지는 서버가 다시 본다. 여기서는 칸을 잠그고 숨기기만 한다. Ctrl+S 는 이 창을 거치지 않는다.
 */
import { ask } from '../../shell/hub';
import { CONFIG, ORDER_ID } from '../core/config';
import type { SheetsResult } from '../core/sheet-png';
import type { SaveSendConfig, Sheet } from '../core/types';
import type { ToastOptions } from '../frame/toast';
import { isBlankSheet, keep, skipNote } from '../sheet/blank';
import { planIds, type SendPlan } from './send-plan';
import { postJson, refusal, type TransferAnswer } from './transfer';

/** 마법사 창구(`core/core.ts`) 가운데 이 창이 쓰는 것. `pushRoom` 은 AS 화면이 갈아 끼우므로 부를 때마다 창구에서 찾는다. */
export interface SendCore {
  canSave(): boolean;
  hydrated(): boolean;
  state(): { sheets?: Sheet[] | null };
  sheet(): Sheet | null | undefined;
  save(): Promise<boolean>;
  saveAll(): Promise<SheetsResult | null>;
  queueSheets(ids: string[]): Promise<SheetsResult | null>;
  pushRoom(options: { skipConfirm: boolean }): unknown;
  refreshPending?(): unknown;
  toast(text: string, options?: ToastOptions): unknown;
}

type FixSend = NonNullable<Window['FomsFixSend']>;
/** 펜으로 적은 최종 도면이 빠지는 전달이면 묻고 보낸다. */
interface PenFinal { send(post: (body: object) => Promise<TransferAnswer>, body: object): Promise<TransferAnswer> }
type Ack = ReturnType<FixSend['noAck']>;

interface SheetPick { sheet_id: string; factory: number }
/** 바로 반영할 시트의 공장 고르기. 생산 · 시공 단계에서 공장을 고를 수 있는 사람의 화면에만 실린다. */
interface FactoryPicks {
  wizardPicks(sheetIds: string[]): SheetPick[] | undefined;
  wizardSent(picks: SheetPick[] | undefined): void;
}

const CFG: Partial<SaveSendConfig> = CONFIG.save_send || {};
const STORE_KEY = 'dws.savesend.v1.' + (CFG.user_id || 0);
const HOTFIX_MSG = '생산·시공 단계라 영업 확인 없이 바로 최종 도면이 되고 생산팀에 알림이 갑니다. 전달 취소로 되돌릴 수 없습니다.\n\n저장하고 전달할까요?';

const canTransfer = CFG.can_transfer === true;
const isPartner = CFG.is_partner === true; // 협력사는 채널톡을 쓰지 않아 도면방 칸이 없다

function findParts(pop: HTMLElement) {
  const at = <T extends HTMLElement = HTMLElement>(name: string): T => pop.querySelector<T>('[data-savesend' + name + ']')!;
  return {
    pop: pop,
    head: document.getElementById('dws-savesend-head')!,
    sendBox: at<HTMLInputElement>('="send"'),
    pushBox: at<HTMLInputElement>('="push"'),
    pushRow: at('-row="push"'),
    lockNote: at('-lock'),
    goBtn: at<HTMLButtonElement>('-go'),
    cancelBtn: at<HTMLButtonElement>('-cancel'),
    rememberBox: at<HTMLInputElement>('-remember'),
    /** 여기부터는 생산 · 시공 단계의 화면에만 있다. */
    fixBox: pop.querySelector<HTMLElement>('[data-savesend-fix]'),
    noteEl: pop.querySelector<HTMLTextAreaElement>('[data-savesend-note]'),
    noteErr: pop.querySelector<HTMLElement>('[data-savesend-note-error]'),
  };
}

/** `initSaveSend` 가 넣는다. 그 전에는 `open` 만 불릴 수 있다. */
let core: SendCore | null = null;
let ui!: ReturnType<typeof findParts>;
let kind: 'one' | 'all' = 'one';
let busy = false;
let sendNote = '';
let sendAck: Ack = sendAck0(); // 보내기 전에 물어본, 이미 작업한 도면과 시공 대기

function sendAck0(): Ack { return { idents: [], orderMade: false }; }

function fixSend(): FixSend | null { return ask<FixSend>('FomsFixSend'); }

function readChoice(): { send?: unknown; push?: unknown } | null {
  try {
    const v: unknown = JSON.parse(window.localStorage.getItem(STORE_KEY) || 'null');
    return v && typeof v === 'object' ? v : null;
  } catch {
    return null;
  }
}

function writeChoice(): void {
  try {
    if (ui.rememberBox.checked) {
      window.localStorage.setItem(STORE_KEY, JSON.stringify({ send: ui.sendBox.checked, push: ui.pushBox.checked }));
    } else {
      window.localStorage.removeItem(STORE_KEY);
    }
  } catch { /* 저장을 막은 브라우저에서는 고른 것을 기억하지 못할 뿐이다 */ }
}

function wantSend(): boolean { return canTransfer && ui.sendBox.checked; }

function wantPush(): boolean { return wantSend() && !isPartner && ui.pushBox.checked; }

/** 켠 칸 표시와 아래 단추 글을 맞춘다. */
function sync(c: SendCore): void {
  [ui.sendBox, ui.pushBox].forEach(function (b) {
    b.closest('.dws-savesend-opt')!.classList.toggle('is-on', b.checked && !b.disabled);
  });
  ui.goBtn.textContent = wantPush() ? '저장 + 전달 + 도면방' : (wantSend() ? '저장 + 전달' : '저장만');
  if (!ui.fixBox) { return; }
  ui.fixBox.hidden = !(CFG.hotfix_stage === true && wantSend());
  if (!ui.fixBox.hidden) { showChanged(c); }
}

/** 보내면 무엇이 바뀌는지 서버에 물어 보인다. */
function showChanged(c: SendCore): void {
  const fix = fixSend();
  if (!fix) { return; }
  void predicted(c).then(function (o) { return o ? fix.preview(ORDER_ID, o) : null; }).then(function (plan) {
    fix.setChanged(ui.pop.querySelector<HTMLElement>('[data-savesend-changed]'), plan);
  });
}

/** 저장하기 전에 미리 고른 보낼 시트. */
function predicted(c: SendCore): Promise<{ sheets: string[]; mode: string } | null> {
  const sheets = c.state().sheets || [], cur = c.sheet();
  if (kind === 'all') { return Promise.resolve({ sheets: keep(sheets).map(function (s) { return s.id; }), mode: '' }); }
  return !cur ? Promise.resolve(null) : planIds(sheets, cur.id).then(function (p) { return p && { sheets: p.send, mode: 'APPEND' }; });
}

function applyLocks(): void {
  ui.sendBox.disabled = !canTransfer;
  ui.pushBox.disabled = !canTransfer;
  ui.lockNote.hidden = canTransfer;
  ui.pushRow.hidden = isPartner;
  if (!canTransfer) { ui.sendBox.checked = false; ui.pushBox.checked = false; }
  if (isPartner) { ui.pushBox.checked = false; }
}

/** 창을 띄우거나, 같은 단추를 또 눌렀으면 닫는다. 아직 띄울 수 없으면 거짓이고, 그때는 부른 쪽이 바로 저장한다. */
export function open(which: string): boolean {
  if (!core || !core.canSave() || !core.hydrated() || busy) { return false; }
  if (!ui.pop.hidden && kind === which) { close(); return true; }
  kind = which === 'all' ? 'all' : 'one';
  const count = (core.state().sheets || []).length;
  ui.head.textContent = kind === 'all' ? ('모든 시트 저장 (' + count + '장)') : '지금 시트 저장';
  recall();
  applyLocks();
  sync(core);
  ui.pop.hidden = false;
  ui.goBtn.focus();
  return true;
}

/** 지난번에 고른 대로 칸을 켠다. */
function recall(): void {
  const saved = readChoice();
  ui.sendBox.checked = !!(saved && saved.send);
  ui.pushBox.checked = !!(saved && saved.push);
  ui.rememberBox.checked = true;
}

function close(): void { ui.pop.hidden = true; }

/** 생산 · 시공 단계는 공장 일까지, 그 앞 단계는 펜으로 적은 최종 도면만 되묻는다. */
function post(body: object): Promise<TransferAnswer> {
  const url = '/api/orders/' + ORDER_ID + '/transfer-drawing', fix = CFG.hotfix_stage === true ? fixSend() : null;
  if (fix) { return fix.post(url, { ...body }); }
  const plain = function (sending: object) { return postJson(url, sending); }, pen = ask<PenFinal>('FomsPenFinal');
  return pen ? pen.send(plain, body) : plain(body);
}

/** 방금 저장한 시트를 영업에게 전달한다. 전달했으면 참이다. */
function transfer(c: SendCore, sheetIds: string[]): Promise<boolean> {
  const picks = ask<FactoryPicks>('FomsHotfixFactory');
  // 한 장을 보낼 때 `mode` 를 비우면 서버가 도면을 모두 바꾸는 것으로 보아 다른 장이 빠진다.
  const body = {
    note: sendNote, files: [], pending_sheet_ids: sheetIds, mode: kind === 'one' ? 'APPEND' : '',
    ack_worked: sendAck.idents, ack_order_made: sendAck.orderMade, sheet_factories: picks ? picks.wizardPicks(sheetIds) : undefined,
  };
  return post(body).then(function (data) {
    if (c.refreshPending) { c.refreshPending(); }   // 전달한 시트는 대기함에서 빠진다
    if (data.success === true) {
      if (picks) { picks.wizardSent(body.sheet_factories); }
      if (ui.noteEl) { ui.noteEl.value = ''; }
      return true;
    }
    if (!data.cancelled) { c.toast('저장은 됐어요 · 전달 못 함: ' + refusal(data), { error: true }); }
    return false;
  }, function (err: unknown) {
    console.warn('[dws] save-send transfer', err);
    c.toast('저장은 됐어요 · 전달 중 연결이 끊겼어요. 작업실에서 전달 상태를 확인해 주세요.', { error: true });
    return false;
  });
}

/** 생산 · 시공 단계에서 보낼 때만 묻는다. */
function confirmSend(c: SendCore, hot: boolean): Promise<{ ok: boolean; ack: Ack }> {
  const fix = hot ? fixSend() : null;
  if (fix) { return fix.gate(ORDER_ID, predicted(c), HOTFIX_MSG); }
  return Promise.resolve({ ok: !hot || window.confirm(HOTFIX_MSG), ack: sendAck0() });
}

/** 아래 단추를 눌렀을 때. 꼭 적어야 하는 메모가 비었으면 창을 그대로 둔다. */
function run(c: SendCore): void {
  if (busy) { return; }
  const send = wantSend(), push = wantPush(), hot = send && CFG.hotfix_stage === true;
  sendNote = ui.noteEl ? String(ui.noteEl.value || '').trim() : '';
  if (hot && ui.noteEl && !sendNote) { ui.noteErr!.hidden = false; ui.noteEl.focus(); return; }
  writeChoice();
  close();
  void confirmSend(c, hot).then(function (asked) { if (asked.ok) { sendAck = asked.ack; go(c, send, push); } });
}

/** 모든 시트를 저장한다. 한 장이라도 대기함에 못 넣었으면 거짓이다. */
function saveEvery(c: SendCore, send: boolean): Promise<boolean> {
  return c.saveAll().then(function (res) {
    if (!res) { return false; }
    if (res.fail && res.fail.length) {
      if (send) { c.toast(res.fail.length + '장을 대기함에 못 넣어서 전달은 하지 않았어요', { error: true }); }
      return false;
    }
    return res.total > 0;
  });
}

/** 물어볼 것을 다 묻고 난 뒤의 저장과 보내기. */
function go(c: SendCore, send: boolean, push: boolean): void {
  const sheets = c.state().sheets || [], cur = c.sheet();
  if (send && kind === 'one' && cur && isBlankSheet(cur)) { c.toast(skipNote([cur])); }   // 일괄 저장은 저장하는 쪽이 알린다
  const ids = kind === 'all' ? keep(sheets).map(function (s) { return s.id; }) : (cur ? [cur.id] : []);
  const saving = kind === 'all' ? saveEvery(c, send) : c.save().then(function (ok) { return ok === true; });
  if (!send) { return; }
  busy = true;
  void saving.then(function (saved) { return saved ? deliver(c, sheets, ids, push) : undefined; }).catch(function (err: unknown) {
    console.warn('[dws] save-send', err);
  }).then(function () { busy = false; });
}

/** 고친 다른 시트를 다시 그려 대기함에 넣는다. 한 장이라도 못 넣었으면 거짓이다. */
async function redraw(c: SendCore, ids: string[]): Promise<boolean> {
  if (!ids.length) { return true; }
  const res = await c.queueSheets(ids), fail = (res && res.fail) || [];
  if (res && !fail.length && res.ok === ids.length) { return true; }
  c.toast('저장은 됐어요 · 고친 다른 시트를 대기함에 못 넣어서 전달은 하지 않았어요' + (fail.length ? ' (' + fail.join(', ') + ')' : ''), { error: true });
  return false;
}

/** 저장한 시트를 전달하고, 골랐으면 도면방에도 올린다. */
async function deliver(c: SendCore, sheets: Sheet[], ids: string[], push: boolean): Promise<void> {
  const [first] = ids;
  if (first === undefined) { return; }
  const plan: SendPlan | null = kind === 'one' ? await planIds(sheets, first) : { send: ids, redraw: [] };
  if (!plan) {
    c.toast('저장은 됐어요 · 전달 못 함: 전달 대기함을 읽지 못했어요. 다시 눌러 주세요.', { error: true });
    return;
  }
  if (!plan.send.length || !(await redraw(c, plan.redraw)) || !(await transfer(c, plan.send))) { return; }
  const what = '저장했어요 · 영업에게 ' + (plan.send.length > 1 ? plan.send.length + '장 ' : '') + '전달했어요' +
    (plan.redraw.length ? ' (고친 다른 시트 ' + plan.redraw.length + '장 포함)' : '');
  if (!push) { c.toast(what, { key: 'savesend' }); return; }
  c.toast(what + ' · 도면방에 올리는 중…', { key: 'savesend' });
  await c.pushRoom({ skipConfirm: true });   // 끝났다는 알림은 도면방 보내기가 띄운다
}

/** 창 안의 글쇠. Esc 로 닫고, 칸에서 Enter 를 누르면 바로 저장한다. */
function onKey(c: SendCore, e: KeyboardEvent): void {
  if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); }
  else if (e.key === 'Enter' && e.target instanceof HTMLInputElement && e.target.type === 'checkbox') { e.preventDefault(); run(c); }
}

/** 창 밖을 누르면 닫는다. 창을 연 클릭도 여기까지 올라오므로 그 단추는 건너뛴다. */
function onOutsideClick(e: MouseEvent): void {
  if (ui.pop.hidden || !(e.target instanceof Element)) { return; }
  if (e.target.closest('#dws-savesend, #dws-btn-save, #dws-btn-save-all, [data-v2-for="dws-btn-save-all"]')) { return; }
  close();
}

export function initSaveSend(given: SendCore): void {
  const pop = document.getElementById('dws-savesend');
  if (!pop) { return; }
  ui = findParts(pop);
  core = given;
  const { sendBox, pushBox, noteEl, noteErr } = ui;
  sendBox.addEventListener('change', function () {
    if (!sendBox.checked) { pushBox.checked = false; }
    sync(given);
  });
  if (noteEl) { noteEl.addEventListener('input', function () { noteErr!.hidden = true; }); }
  pushBox.addEventListener('change', function () {
    if (pushBox.checked) { sendBox.checked = true; }
    sync(given);
  });
  ui.goBtn.addEventListener('click', function () { run(given); });
  ui.cancelBtn.addEventListener('click', close);
  pop.addEventListener('keydown', function (e) { onKey(given, e); });
  document.addEventListener('click', onOutsideClick);
}
