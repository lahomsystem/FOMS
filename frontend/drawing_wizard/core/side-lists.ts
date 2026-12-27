// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 왼쪽 제품 목록과 실측 사진. */
import { markDirty } from './backup';
import { API_BASE, PHOTO_DRAG_TYPE, root } from './config';
import { els } from './els';
import { renderForm } from './form';
import { bindSheetHistory, currentSheet } from './history';
import { placeImageFromKey } from './image-add';
import { canSave, defaults, measurePhotos, products } from './load';
import { newSheet } from './new-sheet';
import { isFiniteNum } from './rules';
import { deselect, rebuildAnno } from './selection';
import { jsonFetch } from './server';
import { wiz } from './state';
import { renderTabs, switchSheet, uniqueSheetName } from './tabs';
import { failureText, toast } from './toast';
import { setAnnoMode } from './tool-mode';

const PHOTO_MAX_LONG = 480; // 실측 사진 삽입 기본 크기(긴 변 px)
export const photoDragMap = {}; // 사진 key → {photo, cell}(드롭 시 조회)

/** 주문 제품 리스트를 좌측 패널에 렌더한다(번호·이름·규격·금액). textContent 만(XSS 안전). */
export function renderProducts() {
  if (!els.productList) { return; }
  els.productList.textContent = '';
  if (!products.length) {
    const empty = document.createElement('div');
    empty.className = 'dws-product-empty';
    empty.textContent = '제품 없음';
    els.productList.appendChild(empty);
    return;
  }
  products.forEach(function (p) {
    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'dws-product';
    row.setAttribute('data-product-index', String(p.index));
    if (p.no_drawing) { row.classList.add('dws-product-nodraw'); }   // "도면 없음" 품목 — 흐리게(시트는 일부러 만들지 않는다)
    const num = document.createElement('span');
    num.className = 'dws-product-num';
    num.textContent = String(p.index + 1);
    row.appendChild(num);
    const body = document.createElement('span');
    body.className = 'dws-product-body';
    const name = document.createElement('span');
    name.className = 'dws-product-name';
    name.textContent = p.name || ('제품 ' + (p.index + 1));
    body.appendChild(name);
    if (p.no_drawing) {
      const tag = document.createElement('span');
      tag.className = 'dws-product-nodraw-tag';
      tag.textContent = '도면 없음';
      body.appendChild(tag);
    }
    if (p.spec) {
      const spec = document.createElement('span');
      spec.className = 'dws-product-spec';
      spec.textContent = p.spec;
      body.appendChild(spec);
    }
    if (isFiniteNum(p.price)) {
      const price = document.createElement('span');
      price.className = 'dws-product-price';
      price.textContent = p.price.toLocaleString('ko-KR') + '원';
      body.appendChild(price);
    }
    row.appendChild(body);
    row.addEventListener('click', function () { onProductClick(p.index); });
    els.productList.appendChild(row);
  });
  syncProductActive();
}

/** 현재 시트의 product_index 에 해당하는 제품 행만 활성 하이라이트한다.
    활성 제품이 바뀌면 실측 사진 정렬(현재 제품 우선)도 함께 갱신한다. */
export function syncProductActive() {
  if (els.productList) {
    const cs = currentSheet();
    const activeIdx = (cs && isFiniteNum(cs.product_index)) ? cs.product_index : -1;
    Array.prototype.forEach.call(els.productList.querySelectorAll('.dws-product'), function (el) {
      const i = parseInt(el.getAttribute('data-product-index'), 10);
      el.classList.toggle('dws-product-active', i === activeIdx);
    });
  }
  renderPhotos();
}

/** 제품 클릭 → 그 제품 전용 도면 시트로 전환(없으면 defaults 로드 후 생성). */
function onProductClick(idx) {
  closeDrawer();                              // 좁은 화면: 제품 선택 시 드로어 닫힘(데스크톱 무영향)
  if (!canSave) { toast('열람 전용 — 도면 담당자·도면팀 또는 관리자만 편집할 수 있습니다.'); return; }
  const cs = currentSheet();
  if (cs && cs.product_index === idx) { return; }   // 이미 그 제품 시트면 no-op
  for (let i = 0; i < wiz.state.sheets.length; i++) {
    if (wiz.state.sheets[i].product_index === idx) { switchSheet(i); return; }
  }
  if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.'); return; }
  const prod = products[idx] || {};
  const name = String(prod.name || ('제품 ' + (idx + 1))).slice(0, 50);
  jsonFetch(API_BASE + '/drawing-wizard?item=' + idx, { headers: { 'Accept': 'application/json' } }).then(function (r) {
    const d = (r.status === 200 && r.data && r.data.success && r.data.data && r.data.data.defaults)
      ? r.data.data.defaults : defaults;
    const sheet = newSheet(uniqueSheetName(name), d);   // 이름이 같은 제품·시트가 이미 있으면 '… 2'(받는 동안 생긴 시트도 본다)
    sheet.product_index = idx;
    wiz.state.sheets.push(sheet);
    wiz.current = wiz.state.sheets.length - 1;
    bindSheetHistory();
    deselect();
    setAnnoMode('select');
    markDirty();
    renderTabs();
    renderForm();
    rebuildAnno();
    syncProductActive();
  }, function (err) { console.warn('[dws] product defaults', err); toast('제품 기본값을 불러오지 못했습니다.'); });
}

/** 좌측 제품 패널 접기/펼치기 토글. */
export function toggleProducts() {
  if (!els.products) { return; }
  const collapsed = els.products.classList.toggle('dws-products-collapsed');
  if (els.productToggle) {
    els.productToggle.textContent = collapsed ? '▸' : '◂';
    els.productToggle.title = collapsed ? '제품 목록 펼치기' : '제품 목록 접기';
    els.productToggle.setAttribute('aria-label', els.productToggle.title);
  }
}

/* 좁은 화면(≤900px) 오프캔버스 드로어. 데스크톱은 관련 CSS 가 미디어쿼리 내부에만
   있어 dws-drawer-open 클래스가 inert(레이아웃 무영향)하다. 상태는 #dws-root 클래스로 단일화. */
function openDrawer() {
  if (!root) { return; }
  // 드로어로 열 땐 데스크톱 접힘 상태를 해제(폭은 CSS 로 강제되지만 내부 목록 표시 보장).
  if (els.products) { els.products.classList.remove('dws-products-collapsed'); }
  root.classList.add('dws-drawer-open');
  if (els.panelBtn) { els.panelBtn.setAttribute('aria-expanded', 'true'); }
}

function closeDrawer() {
  if (!root) { return; }
  root.classList.remove('dws-drawer-open');
  if (els.panelBtn) { els.panelBtn.setAttribute('aria-expanded', 'false'); }
}

function toggleDrawer() {
  if (root.classList.contains('dws-drawer-open')) { closeDrawer(); } else { openDrawer(); }
}

/** 실측 사진이 현재 제품 시트(activeIdx)에 표시 대상인지 판정.
    제품 시트면 그 제품(item_index===activeIdx) + 공통(null/음수)만 true. */
export function photoVisibleFor(photo, activeIdx) {
  if (activeIdx < 0) { return true; }   // 제품 시트 아님 → 전체 표시
  const ii = photo.item_index;
  return ii === activeIdx || ii == null || (isFiniteNum(ii) && ii < 0);
}

/** 실측 사진 썸네일 그리드를 렌더한다. 현재 시트가 제품 시트면 그 제품에 연결된 사진 +
    공통 사진만 표시하고(다른 제품 사진 숨김), 매칭 사진을 상단 우선 정렬한다. 제품 시트가
    아니면 전체 표시. 제목 카운트는 필터 후 개수. 라벨/alt/title 은 textContent·alt 로만(XSS 안전). */
function renderPhotos() {
  if (!els.photos || !els.photoGrid) { return; }
  const cs = currentSheet();
  const activeIdx = (cs && isFiniteNum(cs.product_index)) ? cs.product_index : -1;
  const visible = measurePhotos.filter(function (p) { return photoVisibleFor(p, activeIdx); });
  els.photos.hidden = !visible.length;
  if (els.photosTitle) { els.photosTitle.textContent = '실측 사진 ' + visible.length; }
  els.photoGrid.textContent = '';
  if (!visible.length) { return; }
  const ordered = visible.slice();
  if (activeIdx >= 0) {
    // 안정 정렬(Array.sort ES2019+): 현재 제품 사진을 앞으로, 그 외는 원래 순서 보존.
    ordered.sort(function (a, b) {
      return ((a.item_index === activeIdx) ? 0 : 1) - ((b.item_index === activeIdx) ? 0 : 1);
    });
  }
  ordered.forEach(function (photo) {
    const cell = document.createElement('button');
    cell.type = 'button';
    cell.className = 'dws-photo';
    cell.title = photo.filename || '실측 사진';
    if (activeIdx >= 0 && photo.item_index === activeIdx) { cell.classList.add('dws-photo-match'); }
    const img = document.createElement('img');
    img.className = 'dws-photo-img';
    img.loading = 'lazy';
    img.alt = photo.filename || '실측 사진';
    img.src = photo.thumb_url || '';
    cell.appendChild(img);
    cell.addEventListener('click', function () { onPhotoClick(photo, cell); });
    // 데스크톱: 썸네일을 캔버스로 끌어놓으면 놓은 지점에 삽입(터치 기기는 클릭만).
    if (photo.key && !isTouchOnly()) {
      cell.draggable = true;
      photoDragMap[photo.key] = { photo: photo, cell: cell };
      cell.addEventListener('dragstart', function (e) {
        if (!e.dataTransfer) { return; }
        try {
          e.dataTransfer.setData(PHOTO_DRAG_TYPE, photo.key);
          e.dataTransfer.effectAllowed = 'copy';
        } catch (_) { /* 드래그 데이터 설정 실패 = 클릭 삽입만 */ }
      });
    }
    els.photoGrid.appendChild(cell);
  });
}

/** 터치 전용 기기 판정(끌어놓기 비활성 — 클릭 삽입만). */
function isTouchOnly() {
  try { return window.matchMedia('(hover: none) and (pointer: coarse)').matches; }
  catch (_) { return false; }
}

/** 실측 사진 썸네일 클릭(또는 캔버스로 끌어놓기, pos=놓은 지점) → import-attachment 로 에셋 복사 후 캔버스에 삽입(로딩 표시). */
export function onPhotoClick(photo, cell, pos) {
  if (!canSave) { toast('열람 전용 — 도면 담당자·도면팀 또는 관리자만 편집할 수 있습니다.'); return; }
  if (!currentSheet()) { toast('제품을 선택해 도면을 먼저 시작하세요.'); return; }
  if (!photo || !photo.key || cell.classList.contains('dws-photo-loading')) { return; }
  cell.classList.add('dws-photo-loading');
  importMeasurePhoto(photo, pos, function () { onPhotoClick(photo, cell); }).then(function () {
    cell.classList.remove('dws-photo-loading');
  });
}

/** 실측 사진 한 장을 마법사 에셋으로 복사해 지금 시트에 넣는다(import-attachment) — 넣으면 true.
    retry = 실패 알림의 [다시 시도]. V2 실측 사진 자동(v2-shell.js)도 이 길을 쓴다. */
export function importMeasurePhoto(photo, pos, retry) {
  return jsonFetch(API_BASE + '/drawing-wizard/import-attachment', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
    body: JSON.stringify({ key: photo.key })
  }).then(function (r) {
    if (r.status !== 200 || !r.data || !r.data.success || !r.data.data || !r.data.data.key) {
      toast(failureText('실측 사진 삽입 실패', r), { error: true, retry: retry });
      return false;
    }
    placeImageFromKey(r.data.data.key, pos || null, 0, PHOTO_MAX_LONG);
    return true;
  }, function (err) {
    console.warn('[dws] import-attachment', err);
    toast(failureText('실측 사진 삽입 실패', null), { error: true, retry: retry });
    return false;
  });
}

/** 실측 사진 섹션 접기/펼치기 토글. */
function togglePhotos() {
  if (!els.photos) { return; }
  const collapsed = els.photos.classList.toggle('dws-photos-collapsed');
  if (els.photosToggle) {
    els.photosToggle.textContent = collapsed ? '▸' : '▾';
    els.photosToggle.title = collapsed ? '실측 사진 펼치기' : '실측 사진 접기';
    els.photosToggle.setAttribute('aria-label', els.photosToggle.title);
  }
}
