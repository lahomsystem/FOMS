// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 저장과 보내기 — save-send. */

const root = document.getElementById('dws-root');
const pop = document.getElementById('dws-savesend');

let CFG = {};
const AS_LOCKED = {}; // 완료 주문 AS 도면: 원래·지난 차수 시트는 잠겨 있어 보내지 않는다(wizard-as.js)

const ORDER_ID = parseInt(root.getAttribute('data-order-id'), 10) || 0;
const STORE_KEY = 'dws.savesend.v1.' + (CFG.user_id || 0);
const HOTFIX_MSG = '생산·시공 단계라 영업 확인 없이 바로 최종 도면이 되고 생산팀에 알림이 갑니다. 전달 취소로 되돌릴 수 없습니다.\n\n저장하고 전달할까요?';

const head = document.getElementById('dws-savesend-head');
const sendBox = pop.querySelector('[data-savesend="send"]');
const pushBox = pop.querySelector('[data-savesend="push"]');
const pushRow = pop.querySelector('[data-savesend-row="push"]');
const lockNote = pop.querySelector('[data-savesend-lock]');
const goBtn = pop.querySelector('[data-savesend-go]');
const cancelBtn = pop.querySelector('[data-savesend-cancel]');
const rememberBox = pop.querySelector('[data-savesend-remember]');
const fixBox = pop.querySelector('[data-savesend-fix]'); // 생산·시공 단계에만 그린다
const noteEl = pop.querySelector('[data-savesend-note]');
const noteErr = pop.querySelector('[data-savesend-note-error]');
let kind = 'one';
let busy = false;
let sendNote = '';
let sendAck = { idents: [], orderMade: false }; // 보내기 전 확인 창에서 물어본 도면 열쇠 · 시공 대기 표지

const canTransfer = CFG.can_transfer === true;
const isPartner = CFG.is_partner === true; // 협력사는 채널톡에 없다 — 도면방 PUSH 칸 없음(사용자 11-05)

function core() { return window.FomsWizardCore || null; }

const BS = window.FomsBlankSheet || { isBlankSheet: function (s) { return !(s && s.objects && s.objects.length); }, keep: function (l) { return l; }, skipNote: function () { return ''; } }; // blank-sheet.js 가 정본

function say(msg, opts) {
  const c = core();
  if (c && c.toast) { c.toast(msg, opts); }
}

function readChoice() {
  try {
    const v = JSON.parse(window.localStorage.getItem(STORE_KEY) || 'null');
    return v && typeof v === 'object' ? v : null;
  } catch (e) {
    return null;
  }
}

function writeChoice() {
  try {
    if (rememberBox.checked) {
      window.localStorage.setItem(STORE_KEY, JSON.stringify({ send: sendBox.checked, push: pushBox.checked }));
    } else {
      window.localStorage.removeItem(STORE_KEY);
    }
  } catch (e) { /* 사생활 보호 모드 — 기억만 못 한다 */ }
}

function wantSend() { return canTransfer && sendBox.checked; }

function wantPush() { return wantSend() && !isPartner && pushBox.checked; }

/** 칸 규칙(PUSH ⇒ 발송) · 켠 칸 표시 · 아래 단추 글. */
function sync(changed) {
  if (changed === pushBox && pushBox.checked) { sendBox.checked = true; }
  if (changed === sendBox && !sendBox.checked) { pushBox.checked = false; }
  [sendBox, pushBox].forEach(function (b) {
    b.closest('.dws-savesend-opt').classList.toggle('is-on', b.checked && !b.disabled);
  });
  goBtn.textContent = wantPush() ? '저장 + 전달 + 도면방' : (wantSend() ? '저장 + 전달' : '저장만');
  if (fixBox) { fixBox.hidden = !(CFG.hotfix_stage === true && wantSend()); }
  if (fixBox && !fixBox.hidden && window.FomsFixSend) {
    predicted().then(function (o) { return o ? window.FomsFixSend.preview(ORDER_ID, o) : null; }).then(function (plan) {
      window.FomsFixSend.setChanged(pop.querySelector('[data-savesend-changed]'), plan);
    });
  }
}

function sendAck0() { return { idents: [], orderMade: false }; }

/** 보낼 시트 미리 보기(저장 전) — 한 장 저장은 planIds 와 같은 계산(지금 시트는 늘 넣는다), 일괄은 모든 시트. */
function predicted() {
  const c = core(), sheets = (c && c.state().sheets) || [], cur = c && c.sheet();
  if (kind === 'all') { return Promise.resolve({ sheets: BS.keep(sheets).map(function (s) { return s.id; }), mode: '' }); }
  return !cur ? Promise.resolve(null) : planIds(sheets, cur.id).then(function (p) { return p && { sheets: p.send, mode: 'APPEND' }; });
}

function applyLocks() {
  sendBox.disabled = !canTransfer;
  pushBox.disabled = !canTransfer;
  lockNote.hidden = canTransfer;
  pushRow.hidden = isPartner;
  if (!canTransfer) { sendBox.checked = false; pushBox.checked = false; }
  if (isPartner) { pushBox.checked = false; }
}

/** wizard.js 단추 클릭이 부른다. 창을 열었으면 true(아니면 wizard.js 가 예전처럼 바로 저장한다). */
export function open(which) {
  const c = core();
  if (!c || !c.canSave() || !c.hydrated() || busy) { return false; }
  if (!pop.hidden && kind === which) { close(); return true; }
  kind = which === 'all' ? 'all' : 'one';
  const count = (c.state().sheets || []).length;
  head.textContent = kind === 'all' ? ('모든 시트 저장 (' + count + '장)') : '지금 시트 저장';
  const saved = readChoice();
  sendBox.checked = !!(saved && saved.send);
  pushBox.checked = !!(saved && saved.push);
  rememberBox.checked = true;
  applyLocks();
  sync(null);
  pop.hidden = false;
  goBtn.focus();
  return true;
}

export function close() { pop.hidden = true; }

function postJson(url, body) {
  return fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
    body: JSON.stringify(body)
  }).then(function (resp) {
    return resp.json().then(
      function (data) { return data || {}; },
      function () { return { success: false, message: '응답을 해석할 수 없습니다. (' + resp.status + ')' }; }
    );
  });
}

/** 한 장 저장 뒤 보낼 시트 — {send: 보낼 id(지금 시트 순서), redraw: 그 가운데 다시 그릴 id}. 대기함을 못 읽으면 null.
    화면의 시트가 그대로 나가게 한다: 대기함 · 전달본 그림이 지금 시트와 지문이 같으면 그 그림을 쓰고(대기함) 또는 두고(전달본),
    다르거나 지문이 없거나 둘 다 없으면 다시 그린다. 그림이 없는 빈 시트는 뺀다(blank-sheet.js). */
function planIds(sheets, curId) {
  return window.fetch('/api/orders/' + ORDER_ID + '/drawing-wizard/pending', {
    credentials: 'same-origin', headers: { 'Accept': 'application/json' }
  }).then(function (resp) { return resp.json(); }).then(function (data) {
    if (!data || data.success !== true) { return null; }
    const waiting = {}, sent = {}, SS = window.FomsSaveStatus, has = Object.prototype.hasOwnProperty;
    ((data.data && data.data.pending) || []).forEach(function (p) { waiting[p.sheet_id] = p.sig || ''; });
    ((data.data && data.data.current) || []).forEach(function (f) { sent[f.sheet_id] = f.sig || ''; });
    const plan = { send: [], redraw: [] };
    sheets.forEach(function (s) {
      if (BS.isBlankSheet(s)) { return; }                      // 그림이 하나도 없는 빈 시트는 보내지 않는다(blank-sheet.js)
      if (s.id === curId) { plan.send.push(s.id); return; }   // 방금 [저장]으로 넣었다
      if (AS_LOCKED[String(s.id)]) { return; }                 // 잠긴 원래 시트는 다시 그리지도 보내지도 않는다
      const now = SS ? SS.tagSig(SS.sheetSig(s)) : '';
      const inBox = has.call(waiting, s.id), inSent = has.call(sent, s.id);
      if (inBox && now && waiting[s.id] === now) { plan.send.push(s.id); return; }   // 대기함 그림 = 지금 시트
      if (!inBox && inSent && now && sent[s.id] === now) { return; }                // 전달본 = 지금 시트 — 그대로
      plan.send.push(s.id);
      plan.redraw.push(s.id);
    });
    return plan;
  }, function () { return null; });
}

/** 방금 저장한 시트(들)를 영업에게 전달한다. 성공이면 true. */
function transfer(sheetIds) {
  const HFP = window.FomsHotfixFactory, body = { note: sendNote, files: [], pending_sheet_ids: sheetIds, mode: kind === 'one' ? 'APPEND' : '',
    ack_worked: sendAck.idents, ack_order_made: sendAck.orderMade, sheet_factories: HFP ? HFP.wizardPicks(sheetIds) : undefined };   // 공장은 바로 반영 창에서만(hotfix-factory-pick.js)
  const url = '/api/orders/' + ORDER_ID + '/transfer-drawing';
  return (CFG.hotfix_stage === true && window.FomsFixSend ? window.FomsFixSend.post(url, body) : postJson(url, body)).then(function (data) {
    const c = core();
    if (c && c.refreshPending) { c.refreshPending(); }   // 전달한 시트는 대기함에서 빠진다
    if (data.success === true) { if (HFP) { HFP.wizardSent(body.sheet_factories); } if (noteEl) { noteEl.value = ''; } return true; }   // 전달 메모는 보낸 뒤 비운다
    if (data.cancelled) { return false; }
    let why = String(data.message || data.error || '전달 실패');
    if (why.indexOf('교체할 도면') >= 0) { why += ' — 작업실 [전달하기] 에서 골라 주세요'; }
    say('저장은 됐어요 · 전달 못 함: ' + why, { error: true });
    return false;
  }, function (err) {
    console.warn('[dws] save-send transfer', err);
    say('저장은 됐어요 · 전달 중 연결이 끊겼어요. 작업실에서 전달 상태를 확인해 주세요.', { error: true });
    return false;
  });
}

/** 저장 → (전달) → (도면방 PUSH). */
function run() {
  const c = core();
  if (!c || busy) { return; }
  const send = wantSend();
  const push = wantPush();
  const hot = send && CFG.hotfix_stage === true;
  sendNote = noteEl ? String(noteEl.value || '').trim() : '';
  if (hot && noteEl && !sendNote) { noteErr.hidden = false; noteEl.focus(); return; }   // 메모 꼭 적기 — 창은 그대로
  writeChoice();
  close();
  const F = hot ? window.FomsFixSend : null;
  (F ? F.gate(ORDER_ID, predicted(), HOTFIX_MSG) : Promise.resolve({ ok: !hot || window.confirm(HOTFIX_MSG), ack: sendAck0() }))
    .then(function (asked) { if (asked.ok) { sendAck = asked.ack; go(c, send, push); } });
}

/** 저장 → (전달) → (도면방 PUSH) — 확인을 마친 뒤. */
function go(c, send, push) {
  const sheets = c.state().sheets || [], cur = c.sheet();
  if (send && kind === 'one' && cur && BS.isBlankSheet(cur)) { say(BS.skipNote([cur])); }   // 일괄은 wizard.js saveAll 이 알린다
  let ids = kind === 'all'
    ? BS.keep(sheets).map(function (s) { return s.id; })
    : (cur ? [cur.id] : []);
  const saving = kind === 'all'
    ? c.saveAll().then(function (res) {
      if (!res) { return false; }
      if (res.fail && res.fail.length) {
        if (send) { say(res.fail.length + '장을 대기함에 못 넣어서 전달은 하지 않았어요', { error: true }); }
        return false;
      }
      return res.total > 0;
    })
    : c.save().then(function (ok) { return ok === true; });

  if (!send) { return; }
  busy = true;
  saving.then(function (saved) {
    if (!saved || !ids.length) { return false; }
    let redrawn = 0;
    return (kind === 'one' ? planIds(sheets, ids[0]) : Promise.resolve({ send: ids, redraw: [] })).then(function (plan) {
      if (!plan) {
        say('저장은 됐어요 · 전달 못 함: 전달 대기함을 읽지 못했어요. 다시 눌러 주세요.', { error: true });
        return false;
      }
      ids = plan.send; if (!ids.length) { return false; }   // 빈 시트만 남았으면 보낼 것이 없다
      if (!plan.redraw.length) { return transfer(ids); }
      return c.queueSheets(plan.redraw).then(function (res) {
        if (!res || (res.fail && res.fail.length) || res.ok !== plan.redraw.length) {
          say('저장은 됐어요 · 고친 다른 시트를 대기함에 못 넣어서 전달은 하지 않았어요' +
            (res && res.fail && res.fail.length ? ' (' + res.fail.join(', ') + ')' : ''), { error: true });
          return false;
        }
        redrawn = res.ok;
        return transfer(ids);
      });
    }).then(function (sent) {
      if (!sent) { return false; }
      const what = '저장했어요 · 영업에게 ' + (ids.length > 1 ? ids.length + '장 ' : '') + '전달했어요' +
        (redrawn ? ' (고친 다른 시트 ' + redrawn + '장 포함)' : '');
      if (!push) {
        say(what, { key: 'savesend' });
        return true;
      }
      say(what + ' · 도면방에 올리는 중…', { key: 'savesend' });
      return c.pushRoom({ skipConfirm: true });   // 끝 알림은 도면방 PUSH 가 띄운다
    });
  }).catch(function (err) {
    console.warn('[dws] save-send', err);
  }).then(function () { busy = false; });
}
