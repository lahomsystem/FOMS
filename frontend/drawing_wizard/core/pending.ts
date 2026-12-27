// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 저장된 도면 목록과 지우기. */
import { sheetIndexById } from './tabs';
import { hhmm } from './backup';
import { API_BASE } from './config';
import { els } from './els';
import { currentSheet } from './history';
import { canSave } from './load';
import { openLightbox } from './menus';
import { renderSaveStatus } from './save-status';
import { jsonFetch, serverErrorText, viewUrl } from './server';
import { wiz } from './state';
import { removeSheetAt } from './tab-delete';
import { toast } from './toast';

/* 현재 전달 대기함에 저장된 시트 id 집합(renderPending 이 재구성) — 캔버스 삭제버튼 가시성 판정용. */
let pendingSheetIds = new Set();
let pendingAtBySheet = {}; // 시트 id → 전달본을 넣은 시각('YYYY-MM-DD HH:MM', 서버 한국 시각) — 저장 상태 칩
let queuedSigBySheet = {}; // 시트 id → 전달본 기준 그림 지문(이 창에서 넣을 때 · 다시 연 창은 불러온 그대로) — 넣은 뒤 고쳤는지 판정
let loadedSigBySheet = null; // 불러온 직후 시트별 그림 지문 — 첫 전달 대기함 목록에서 이 창이 넣지 않은 전달본의 기준이 된다
export let pendingKnown = false; // 전달 대기함 목록을 서버에서 받았나 — 못 받았으면 칩이 '전달본 없음'이라 말하지 않는다
export let pendingNames = []; // 전달 대기함 그림들의 시트 이름(지운 시트 것도 남는다) — 새 시트가 같은 이름을 갖지 않게(uniqueSheetName)

/** 전달 대기 도면 목록을 서버에서 다시 읽어 패널을 렌더한다(try/catch + success 검증).
    못 읽으면(서버 오류·끊김) 알던 목록을 비우지 않는다 — 방금 넣은 전달본까지 칩·×에서 '없음'으로 보이면 안 된다. */
export function refreshPending() {
  if (!els.pending || !els.pendingGrid) { return; }
  jsonFetch(API_BASE + '/drawing-wizard/pending', { headers: { 'Accept': 'application/json' } }).then(function (r) {
    if (!(r.status === 200 && r.data && r.data.success && r.data.data && Array.isArray(r.data.data.pending))) {
      console.warn('[dws] pending', r.status);   // 알던 목록·칩은 그대로(다음 저장 때 다시 읽는다)
      return;
    }
    pendingKnown = true;   // 이제 칩이 '전달본 없음'을 말해도 된다
    renderPending(r.data.data.pending);
  }, function (err) {
    console.warn('[dws] pending', err);   // 알던 목록·칩은 그대로
  });
}

/** 저장된 도면 썸네일 그리드를 렌더한다(항목 없으면 패널 숨김). 각 항목 = asset-raw 썸네일(lazy)
    + 시트명 + 저장시각. 라벨/alt 는 textContent·alt 로만 삽입한다(XSS 안전, innerHTML 금지). */
function renderPending(list) {
  if (!els.pending || !els.pendingGrid) { return; }
  const items = Array.isArray(list) ? list : [];
  els.pending.hidden = !items.length;
  if (els.pendingTitle) { els.pendingTitle.textContent = '저장된 도면 ' + items.length; }
  els.pendingGrid.textContent = '';
  pendingSheetIds = new Set();
  pendingAtBySheet = {};
  pendingNames = [];
  items.forEach(function (it) {
    if (!it || !it.key) { return; }
    if (it.sheet_id) { pendingSheetIds.add(it.sheet_id); pendingAtBySheet[it.sheet_id] = String(it.at || ''); }
    const name = String(it.sheet_name || it.filename || '도면');
    pendingNames.push(name.trim());
    const cell = document.createElement('button');
    cell.type = 'button';
    cell.className = 'dws-pending-item';
    cell.title = name + (it.at ? (' · ' + it.at) : '');
    const img = document.createElement('img');
    img.className = 'dws-pending-thumb';
    img.loading = 'lazy';
    img.alt = name;
    img.src = viewUrl(it.key);
    const nameEl = document.createElement('span');
    nameEl.className = 'dws-pending-name';
    nameEl.textContent = name;
    const atEl = document.createElement('span');
    atEl.className = 'dws-pending-at';
    atEl.textContent = it.at || '';
    // 저장분 삭제 미니 × (셀은 <button>이므로 버튼 중첩 금지 → span + stopPropagation)
    const del = document.createElement('span');
    del.className = 'dws-pending-del';
    del.textContent = '×';
    del.title = '삭제';
    del.addEventListener('click', function (e) {
      e.stopPropagation();
      if (!confirmDeleteSavedDrawing(name)) { return; }
      deletePending(it.sheet_id, { withSheet: true });
    });
    cell.appendChild(img);
    cell.appendChild(nameEl);
    cell.appendChild(atEl);
    cell.appendChild(del);
    cell.addEventListener('click', function () { openLightbox(it.key, name); });
    els.pendingGrid.appendChild(cell);
  });
  // 목록에 [저장] 때 지문이 있으면 그것이 기준이다(다시 연 창도 정확히 — 설계서 2026-10-26 §2.2).
  if (window.FomsSaveStatus) { window.FomsSaveStatus.applyServerSigs(queuedSigBySheet, list); }
  if (loadedSigBySheet && window.FomsSaveStatus) {
    // 다시 연 창의 첫 목록: 이 창에서 넣지 않은 전달본은 불러온 그대로를 기준으로 삼는다(다시 열어 고치면 '전달본 예전 것').
    window.FomsSaveStatus.seedQueuedSigs(queuedSigBySheet, loadedSigBySheet, pendingSheetIds);
    loadedSigBySheet = null;   // 첫 목록에만 — 그 뒤 다른 창이 넣은 전달본은 기준을 모른다(새것으로 본다)
  }
  syncSheetSaveUi();   // 캔버스 × · 저장 상태 칩(지금 시트 전달본 있음/없음)
}

/** 전달 대기 도면 1건을 서버에서 삭제한다(DELETE). 성공 시 목록 재조회로 UI 동기화.
    opts.withSheet(왼쪽 '저장된 도면' 목록의 ×) 이면 그 시트도 같이 지운다 — 전달본만 지우면 시트가 남아
    다음 전달 때 옛 도면이 빠지지 않았다(2026-11-29 주문 6030). 시트가 하나뿐이면 시트는 남긴다. */
function deletePending(sheetId, opts) {
  if (!sheetId) { return; }
  jsonFetch(API_BASE + '/drawing-wizard/pending/' + encodeURIComponent(sheetId), { method: 'DELETE' }).then(function (r) {
    if (r.status === 200 && r.data && r.data.success) {
      delete queuedSigBySheet[sheetId];
      pendingSheetIds.delete(sheetId);   // 목록을 다시 읽기 전에도(못 읽어도) ×·칩이 바로 '없음'을 따르게
      delete pendingAtBySheet[sheetId];
      syncSheetSaveUi();
      const at = (opts && opts.withSheet) ? sheetIndexById(sheetId) : -1;
      if (at >= 0 && wiz.state.sheets.length > 1) { removeSheetAt(at); }   // 되돌리기 바가 '시트를 삭제했습니다'를 말한다
      else if (at >= 0) { toast('전달본을 지웠어요. 시트가 하나뿐이라 시트는 남겼어요.'); }
      else if (opts && opts.withSheet) { toast('도면을 지웠어요.'); }
      else { toast('전달본을 지웠어요. 시트 그림은 그대로예요.'); }
      refreshPending();          // renderPending 재실행 → pendingSheetIds/버튼 가시성 갱신
    } else {
      toast(serverErrorText(r, '삭제하지 못했습니다.'));
    }
  }, function () { toast('삭제 중 오류가 발생했습니다.'); });
}

/** 캔버스 우측상단 '이 시트의 전달본 지우기' 버튼 가시성 — 현재 시트에 전달본 있고 저장 권한일 때만 노출.
    시트 추가·전환·복제·삭제·되살리기는 모두 renderTabs → syncSheetSaveUi 로 여기를 다시 부른다. */
export function updateDeleteSavedBtn() {
  if (!els.delSavedBtn) { return; }
  const cs = currentSheet();
  const show = !!(canSave && cs && cs.id && pendingSheetIds && pendingSheetIds.has(cs.id));
  els.delSavedBtn.hidden = !show;
}

/** 지금 시트의 전달본 상태(저장 상태 칩 입력). fresh = 기준 지문(이 창에서 넣을 때 · 다시 연 창은 불러온 그대로)과
    지금 그림이 같다. 기준을 모르면(다른 창이 이 창을 연 뒤에 넣음) true. */
export function queuedStateOf(cs) {
  if (!cs || !cs.id || !pendingSheetIds.has(cs.id)) { return { queued: false, at: '', fresh: true }; }
  const sig = queuedSigBySheet[cs.id];
  const fresh = (sig == null || !window.FomsSaveStatus) ? true : (window.FomsSaveStatus.sheetSig(cs) === sig);
  return { queued: true, at: pendingAtBySheet[cs.id] || '', fresh: fresh };
}

/** 이 창에서 전달본을 넣었다 — 서버 목록을 다시 읽기 전에도 칩·×가 바로 맞게 적어 둔다(refreshPending 이 덮어쓴다). */
export function noteQueued(sheet, sig) {
  if (!sheet || !sheet.id) { return; }
  const d = new Date();
  pendingSheetIds.add(sheet.id);
  pendingAtBySheet[sheet.id] = d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2) + ' ' + hhmm(d);
  if (sig) { queuedSigBySheet[sheet.id] = sig; }
}

/** load() 가 서버 내용을 받은 직후(drew·쪽 번호 자동 채움 전) 시트마다 그림 지문을 잰다. 첫 전달 대기함 목록에서
    이 창이 넣지 않은 전달본의 기준이 된다(renderPending) — 다시 열어 고치면 칩이 '전달본 예전 것'으로 바뀐다.
    다시 불러오기(충돌 뒤)도 서버 내용으로 새로 시작하므로 이 창의 기준·목록 확인을 비운다. */
export function rememberLoadedSheets() {
  queuedSigBySheet = {};
  pendingKnown = false;
  loadedSigBySheet = window.FomsSaveStatus ? window.FomsSaveStatus.sheetSigs(wiz.state.sheets) : null;
}

/** 시트가 바뀌거나 전달 대기함이 바뀌면 캔버스 ×와 저장 상태 칩을 지금 시트 기준으로 다시 맞춘다. */
export function syncSheetSaveUi() {
  updateDeleteSavedBtn();
  renderSaveStatus();
}

/** 전달본 지우기 확인 — 시트 그림은 남고 전달 대기함의 그림만 빠진다는 것을 말한다. */
function confirmDeleteQueued(name) {
  return confirm("'" + String(name || '도면') + "' 전달본을 전달 대기함에서 지울까요?\n시트 그림은 그대로 남아요. 지운 전달본은 되돌릴 수 없어요.");
}

/** 왼쪽 '저장된 도면' 목록의 × 확인 — 전달본과 시트가 함께 지워진다는 것을 말한다. */
function confirmDeleteSavedDrawing(name) {
  return confirm("'" + String(name || '도면') + "' 도면을 지울까요?\n전달본과 시트가 함께 지워져요.");
}

/** 저장된 도면 섹션 접기/펼치기 토글. */
function togglePending() {
  if (!els.pending) { return; }
  const collapsed = els.pending.classList.toggle('dws-pending-collapsed');
  if (els.pendingToggle) {
    els.pendingToggle.textContent = collapsed ? '▸' : '▾';
    els.pendingToggle.title = collapsed ? '저장된 도면 펼치기' : '저장된 도면 접기';
    els.pendingToggle.setAttribute('aria-label', els.pendingToggle.title);
  }
}
