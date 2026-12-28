/** 서버에서 불러와 화면에 펼치기. */
import { setCanon } from '../save/status';
import { splitDupIds } from '../sheet/ids';
import { dataOf, type Answer, type Reply } from './answer';
import { offerBackupRestore } from './backup';
import { API_BASE, CONFIG } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { renderForm, wireFormEditing } from './form';
import { resetAllHistories } from './history';
import { renderLogoPopupOrderers } from './logo';
import { fitZoom } from './menus';
import { refreshPending, rememberLoadedSheets } from './pending';
import type { RawForm, RawState } from './raw-types';
import { isFiniteNum, newObjId } from './rules';
import { applyPermissions, resumeAutosave, updateSaveState } from './save-status';
import { normalizeState, serializeSheet } from './saved-shape';
import { rebuildAnno } from './selection';
import { jsonFetch, serverErrorText } from './server';
import { renderProducts } from './side-lists';
import { wiz } from './state';
import { hideSheetUndoBar } from './tab-delete';
import { renderTabs, warnV2Laid } from './tabs';
import { toast } from './toast';
import { setAnnoMode } from './tool-mode';
import type { LoadedWizard, LogoOption, MeasurePhoto, Product, Sheet } from './types';

/** 남이 먼저 저장해 거절당했을 때의 답(409). */
export interface ConflictAnswer extends Answer {
  /** `vanished` 는 서버에 저장돼 있던 도면이 통째로 사라진 것이다. */
  conflict_reason?: 'stale' | 'vanished';
  server_updated_by_name?: string | null;
  server_updated_at?: string | null;
}

export let hydrated = false; // 도면을 불러와 화면에 다 그렸을 때만 참이다

export let loadFailed = false; // 불러오기가 실패했다. 저장을 막은 까닭을 '불러오는 중'과 갈라 말하는 데 쓴다

export let canSave = !!CONFIG.can_save;

export let defaults: RawForm = {};
export let logoOptions: LogoOption[] = []; // 출고 설정의 '발주사 로고'에 등록한 발주사들

export let products: Product[] = []; // 왼쪽 목록에 보이는 주문 제품
export let measurePhotos: MeasurePhoto[] = []; // 옆에 놓고 보는 실측 사진
export let customerName = '';

export function load(): void {
  setCanon(serializeSheet);   // 전달본 지문은 저장되는 모양으로 잰다
  hydrated = false;   // 다 그리기 전에는 어떤 저장도 나가지 않는다. 못 불러온 상태를 서버에 쓰지 않으려는 것이다
  jsonFetch(API_BASE + '/drawing-wizard', { headers: { 'Accept': 'application/json' } })
    .then(showLoaded, function (err: unknown) { loadFailed = true; console.warn('[dws] load', err); toast('불러오기 오류 — 새로고침해 주세요.'); });
}

function showLoaded(r: Reply<Answer<LoadedWizard>>): void {
  const d = dataOf(r);
  if (!d) {
    // 저장은 계속 막힌다. 새로고침해야 한다는 것을 알 수 있게 '불러오는 중'과 다르게 말한다.
    loadFailed = true;
    toast(serverErrorText(r, '불러오기에 실패했습니다. 새로고침해 주세요.'));
    return;
  }
  takeOrder(d);
  const splitIds = takeSheets(d.state);
  startClean();
  fillDrew(d.drew_assignee_en);
  fillPageNumbers();
  if (splitIds) {
    // 같은 그림이 두 시트에 있어 뒤쪽 것에 새 id 를 주었다. 지울지는 사람이 정하므로 저장 단추만 켠다.
    wiz.dirty = true;
    toast('같은 그림이 두 시트에 있어 뒤쪽 시트의 그림 ' + splitIds + '장을 따로 떼었어요 — 필요 없으면 지워 주세요');
  }
  drawLoaded();
  hydrated = true;   // 끝까지 그린 뒤에만 저장을 허락한다
  emitCore('loaded');
  warnV2Laid();
}

/** 주문에서 온 것(권한 · 처음 값 · 로고 · 제품 · 사진 · 고객 이름)을 받는다. */
function takeOrder(d: LoadedWizard): void {
  canSave = !!d.can_save;
  defaults = d.defaults || {};
  logoOptions = Array.isArray(d.logo_options) ? d.logo_options : [];
  renderLogoPopupOrderers();
  products = d.products || [];
  measurePhotos = d.measure_photos || [];
  customerName = d.customer_name || customerName;
  els.customer.textContent = '(' + customerName + ')';
}

/** 저장돼 있던 시트를 받는다. 두 시트에 겹쳐 있어 새 id 를 준 그림의 수를 돌려준다. */
function takeSheets(saved: RawState | null): number {
  if (saved && saved.sheets && saved.sheets.length) {
    wiz.state = normalizeState(saved);
    wiz.baseUpdatedAt = saved.updated_at || null;
    return splitDupIds(wiz.state.sheets, newObjId);
  }
  // 저장한 도면이 없으면 빈 채로 둔다. 시트는 제품이나 [+ 시트]를 눌러야 생긴다.
  // 시트를 다 지우고 저장한 주문은 저장한 때가 남아 있다. 그 때를 버리면 다음 저장이 '남이 먼저 저장했다'며 막힌다.
  wiz.state = { v: 1, sheets: [] };
  wiz.baseUpdatedAt = (saved && saved.updated_at) || null;
  return 0;
}

/** 주소가 가리킨 시트(`?sheet=` 시트 id). 작업실의 [마법사에서 고치기]가 붙인다. */
let wantedSheet = new URLSearchParams(window.location.search).get('sheet') ?? '';

/** 처음 열 때 한 번만 주소를 보고, 없는 시트면 첫 시트를 연다. */
function sheetFromAddress(): number {
  const at = wantedSheet ? wiz.state.sheets.findIndex(({ id }) => id === wantedSheet) : -1;
  wantedSheet = '';
  return Math.max(0, at);
}

/** 방금 받은 도면 위에서 처음부터 시작한다. */
function startClean(): void {
  wiz.current = sheetFromAddress();
  resetAllHistories();
  hideSheetUndoBar();
  rememberLoadedSheets();   // 아래에서 칸을 채우기 전에 지문을 잰다. 다시 열어 고친 전달본 시트를 이것으로 가린다
  wiz.dirty = false;
  wiz.userDirty = false; wiz.autosaveSuspended = false; loadFailed = false;
  resumeAutosave();   // 실패해서 멈췄던 자동 저장도 다시 불러오면 풀린다
}

/*
 * 아래 두 함수는 화면이 스스로 채운 것이다. 사람이 고친 것이 아니므로 저장 단추만 켜고 자동 저장은 하지 않는다.
 */

/** 도면 담당자의 영문 이름이 있으면 DREW 칸을 모두 그 이름으로 맞춘다. */
function fillDrew(name: string | null): void {
  if (!name) { return; }
  let changed = false;
  wiz.state.sheets.forEach(function (s) {
    if (s.form && s.form.drew !== name) { s.form.drew = name; changed = true; }
  });
  if (changed) { wiz.dirty = true; }
}

/** 제품 시트의 빈 쪽 번호를 제품 차례로 채운다. 제품이 하나뿐이면 번호 대신 '-' 를 쓴다. */
function fillPageNumbers(): void {
  let numbered = false;
  wiz.state.sheets.forEach(function (s) {
    const want = pageNumberFor(s);
    if (want !== null) { s.form.page_no = want; numbered = true; }
  });
  if (numbered) { wiz.dirty = true; }
}

/** 새로 넣을 쪽 번호. 사람이 적은 번호이거나 제품과 이어지지 않은 시트면 null 이다. */
function pageNumberFor(s: Sheet): string | null {
  if (!s.form || !isFiniteNum(s.product_index)) { return null; }
  const cur = String(s.form.page_no == null ? '' : s.form.page_no).trim();
  // '1' 은 제품이 하나뿐인 주문에도 번호를 채우던 때의 값이다.
  if (products.length <= 1) { return cur === '' || cur === '1' ? '-' : null; }
  return cur === '' || cur === '-' ? String(s.product_index + 1) : null;
}

function drawLoaded(): void {
  wiz.selectedIds = [];
  wiz.selected = null;
  setAnnoMode('select');
  applyPermissions();
  wireFormEditing();
  renderProducts();
  renderTabs();
  renderForm();
  rebuildAnno();
  updateSaveState();
  fitZoom();
  refreshPending();   // 저장된 도면 목록을 처음 채운다
  offerBackupRestore();   // 이 브라우저에 남긴 것이 서버와 다르면 되살릴지 묻는 띠를 보인다
}

export function handleConflict(cdata: ConflictAnswer | null | undefined): void {
  const name = (cdata && cdata.server_updated_by_name) || '다른 사용자';
  const vanished = !!(cdata && cdata.conflict_reason === 'vanished');
  const ok = confirm(
    vanished
      ? ('서버에 저장돼 있던 도면 상태가 사라졌습니다.\n\n' +
         '[확인] 다시 불러옵니다.\n' +
         '[취소] 내 화면을 유지합니다(저장하려면 저장 버튼을 눌러야 합니다).')
      : ('다른 사용자(' + name + ')가 먼저 저장했습니다.\n\n' +
         '[확인] 서버 버전을 다시 불러옵니다.\n' +
         '[취소] 내 버전을 유지합니다(다시 저장하면 서버 내용을 덮어씁니다).')
  );
  if (ok) {
    load();
  } else {
    // 덮어쓰는 것은 사람이 저장 단추를 눌렀을 때만 한다. 자동 저장이 조용히 덮지 못하게 멈춘다.
    wiz.autosaveSuspended = true;
    if (vanished) {
      // 사라진 것을 사람이 알고 고른 것이니 다음 저장은 처음 하는 저장이다. 예전 때를 그대로 보내면 서버가
      // 매번 막아 저장할 길이 없다. 그 사이 남이 새로 저장했으면 서버가 다시 알려 준다.
      wiz.baseUpdatedAt = null;
    } else {
      wiz.baseUpdatedAt = (cdata && cdata.server_updated_at) || wiz.baseUpdatedAt;
    }
    toast('내 버전을 유지합니다. 저장하려면 저장 버튼을 눌러 주세요.');
  }
}
