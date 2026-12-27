// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 서버에서 불러와 화면에 펼치기. */
import { offerBackupRestore } from './backup';
import { API_BASE, CONFIG } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { renderForm, wireFormEditing } from './form';
import { resetAllHistories } from './history';
import { renderLogoPopupOrderers } from './logo';
import { fitZoom } from './menus';
import { refreshPending, rememberLoadedSheets } from './pending';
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

export let hydrated = false; // load() 가 200 으로 렌더까지 마쳤을 때만 true(하이드레이션 완료)

export let loadFailed = false; // load() 가 실패해 하이드레이션이 안 끝났다(저장 차단 사유 구분용)

export let canSave = !!CONFIG.can_save;

export let defaults = {};
export let logoOptions = []; // 출고 설정 '발주사 로고' 에 등록한 발주사들 [{key:'orderer:<id>', name, src}]

export let products = []; // 주문 제품 리스트 [{index,name,spec,price}] (좌측 패널 소스)
export let measurePhotos = []; // 실측 사진 [{key,filename,item_index,thumb_url}] (사이드 참조 소스)
export let customerName = '';

export function load() {
  if (window.FomsSaveStatus) { window.FomsSaveStatus.setCanon(serializeSheet); }   // 전달본 지문은 저장되는 모양으로 잰다
  hydrated = false;   // 응답·렌더가 끝나기 전에는 어떤 저장도 나가지 않는다(못 불러온 상태를 서버에 쓰지 않음)
  jsonFetch(API_BASE + '/drawing-wizard', { headers: { 'Accept': 'application/json' } }).then(function (r) {
    if (r.status !== 200 || !r.data || !r.data.success || !r.data.data) {
      // 하이드레이션이 안 끝났다 → 저장은 계속 막힌다. '불러오는 중'과 '실패'를 갈라
      // 안내해야 사용자가 새로고침해야 한다는 걸 안다(예전엔 영원히 '불러오는 중'이었다).
      loadFailed = true;
      toast(serverErrorText(r, '불러오기에 실패했습니다. 새로고침해 주세요.'));
      return;
    }
    const d = r.data.data;
    let splitIds = 0;
    canSave = !!d.can_save;
    defaults = d.defaults || {};
    logoOptions = Array.isArray(d.logo_options) ? d.logo_options : [];
    renderLogoPopupOrderers();
    products = d.products || [];
    measurePhotos = d.measure_photos || [];
    customerName = d.customer_name || customerName;
    els.customer.textContent = '(' + customerName + ')';
    if (d.state && d.state.sheets && d.state.sheets.length) {
      wiz.state = normalizeState(d.state);
      wiz.baseUpdatedAt = d.state.updated_at || null;
      splitIds = window.FomsSheetIds ? window.FomsSheetIds.splitDupIds(wiz.state.sheets, newObjId) : 0;   // 시트 사이 겹친 그림 id 떼기
    } else {
      // 저장된 도면 없음 → 빈 상태(기본 시트 자동 생성 안 함). 제품 클릭/+시트로만 시트 생성.
      // 시트를 다 지우고 저장한 주문은 서버 상태(updated_at)가 남아 있다 — 그 시각을 버리면 다음 저장이
      // '다른 사용자가 먼저 저장' 409 로 막혔다(스테이징 실화면 2026-10-26). 있으면 그대로 기준으로 쓴다.
      wiz.state = { v: 1, sheets: [] };
      wiz.baseUpdatedAt = (d.state && d.state.updated_at) || null;
    }
    wiz.current = 0;
    resetAllHistories();
    hideSheetUndoBar();
    rememberLoadedSheets();   // 저장 상태 칩: 불러온 그대로의 그림 지문(아래 drew·쪽 번호 자동 채움 전) — 다시 열어 고친 전달본 시트를 가린다
    wiz.dirty = false;
    wiz.userDirty = false; wiz.autosaveSuspended = false; loadFailed = false;   // 새 서버 상태 위에서 다시 시작
    resumeAutosave();   // 실패로 멈췄던 자동 저장도 재로드 성공으로 풀린다
    // 저장 시트라도 지정 도면담당자의 영문명이 있으면 DREW를 그 값으로 동기화(담당자 기준 SSOT).
    if (d.drew_assignee_en) {
      let changed = false;
      wiz.state.sheets.forEach(function (s) {
        if (s.form && s.form.drew !== d.drew_assignee_en) { s.form.drew = d.drew_assignee_en; changed = true; }
      });
      // 사용자가 하지 않은 변경을 사용자 대신 서버에 써 넣지 않는다(저장 버튼은 켜되 자동저장은 하지 않는다).
      if (changed) { wiz.dirty = true; }   // 값이 실제로 바뀌면 저장 유도(dirty 표시)
    }
    // 제품별 시트의 페이지 번호가 비어있으면(과거 저장분) 제품 번호(1-base)로 자동 채움.
    // 제품 1개 주문은 번호 대신 '-'(과거 자동 채움 '1' 도 '-' 로). 사용자가 넣은 다른 값은 유지.
    (function () {
      let numbered = false;
      const single = products.length <= 1;
      wiz.state.sheets.forEach(function (s) {
        if (!s.form || !isFiniteNum(s.product_index)) { return; }
        const cur = String(s.form.page_no == null ? '' : s.form.page_no).trim();
        if (single) {
          if (cur === '' || cur === '1') { s.form.page_no = '-'; numbered = true; }
        } else if (cur === '' || cur === '-') { s.form.page_no = String(s.product_index + 1); numbered = true; }
      });
      // 사용자가 하지 않은 변경을 사용자 대신 서버에 써 넣지 않는다(저장 버튼은 켜되 자동저장은 하지 않는다).
      if (numbered) { wiz.dirty = true; }
    })();
    if (splitIds) {
      // 같은 그림이 두 시트에 있었다 — 뒤쪽 것을 새 id 로 뗐다. 지울지는 사람이 정한다(자동 저장은 하지 않고 저장만 켠다).
      wiz.dirty = true;
      toast('같은 그림이 두 시트에 있어 뒤쪽 시트의 그림 ' + splitIds + '장을 따로 떼었어요 — 필요 없으면 지워 주세요');
    }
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
    refreshPending();   // 저장된 도면(전달 대기) 미리보기 패널 초기 로드
    offerBackupRestore();   // 서버와 다른 로컬 비상 백업이 있으면 복원 배너(열람 전용이면 생략)
    hydrated = true;   // 렌더까지 끝난 뒤에만 저장 허용(성공 핸들러의 맨 마지막 문장)
    emitCore('loaded');
    warnV2Laid();
  }, function (err) { loadFailed = true; console.warn('[dws] load', err); toast('불러오기 오류 — 새로고침해 주세요.'); });
}

export function handleConflict(cdata) {
  const name = (cdata && cdata.server_updated_by_name) || '다른 사용자';
  // 서버 배선 계약: 409 body 의 conflict_reason 은 'stale' 또는 'vanished'.
  // 'vanished' = 내가 편집하던 서버 상태가 통째로 사라졌다 — 채택할 서버 타임스탬프가 없다.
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
    // 내 버전 유지 → 덮어쓰기는 사람이 저장 버튼을 눌러야만 가능(자동 저장이 조용히 서버를 덮지 못하게).
    wiz.autosaveSuspended = true;
    if (vanished) {
      // 서버 상태가 사라졌음을 사용자가 확인창으로 승인했다 → 다음 수동 저장은 '정당한 최초 저장'이다.
      // null 로 내리지 않으면 서버 가드(wizard.py 의 `elif base_updated_at:`)에 매번 걸려 수동
      // 저장까지 영원히 409 가 되고, 확인창의 '저장 버튼을 눌러 주세요' 가 거짓 약속이 된다.
      // 그 사이 다른 사람이 상태를 새로 만들었으면 base=null vs saved dict 로 409 stale 이 다시 잡는다.
      wiz.baseUpdatedAt = null;
    } else {
      wiz.baseUpdatedAt = (cdata && cdata.server_updated_at) || wiz.baseUpdatedAt;
    }
    toast('내 버전을 유지합니다. 저장하려면 저장 버튼을 눌러 주세요.');
  }
}
