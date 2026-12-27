/** 왼쪽 제품 목록과 실측 사진. */
import { el } from '../el';
import { dataOf, type Answer, type Reply } from './answer';
import { markDirty } from './backup';
import { API_BASE, PHOTO_DRAG_TYPE, root } from './config';
import { els } from './els';
import { renderForm } from './form';
import { bindSheetHistory, currentSheet } from './history';
import { placeImageFromKey } from './image-add';
import { canSave, defaults, measurePhotos, products } from './load';
import { newSheet } from './new-sheet';
import type { RawForm } from './raw-types';
import { isFiniteNum } from './rules';
import { deselect, rebuildAnno } from './selection';
import { jsonFetch } from './server';
import { wiz } from './state';
import { renderTabs, switchSheet, uniqueSheetName } from './tabs';
import { failureText, toast } from './toast';
import { setAnnoMode } from './tool-mode';
import type { MeasurePhoto, Point, Product } from './types';

const PHOTO_MAX_LONG = 480; // 실측 사진을 넣을 때 긴 쪽의 크기(px)
const VIEW_ONLY = '열람 전용 — 도면 담당자·도면팀 또는 관리자만 편집할 수 있습니다.';

/** 끌어 놓을 수 있는 실측 사진. 놓았을 때 사진 key 로 찾는다. */
export const photoDragMap: Record<string, { photo: MeasurePhoto; cell: HTMLElement }> = {};

/* ---- 제품 목록 ---- */

/** 주문 제품을 왼쪽 목록에 그린다. */
export function renderProducts(): void {
  const list = els.productList;
  if (!list) { return; }
  list.textContent = '';
  if (!products.length) { list.appendChild(el('div', 'dws-product-empty', '제품 없음')); return; }
  products.forEach(function (p) { list.appendChild(productRow(p)); });
  syncProductActive();
}

/** 제품 한 줄. 도면을 그리지 않는 품목은 흐리게 보인다. */
function productRow(p: Product): HTMLButtonElement {
  const row = el('button'), body = el('span', 'dws-product-body');
  row.type = 'button';
  row.className = 'dws-product';
  row.setAttribute('data-product-index', String(p.index));
  if (p.no_drawing) { row.classList.add('dws-product-nodraw'); }
  body.appendChild(el('span', 'dws-product-name', p.name || ('제품 ' + (p.index + 1))));
  if (p.no_drawing) { body.appendChild(el('span', 'dws-product-nodraw-tag', '도면 없음')); }
  if (p.spec) { body.appendChild(el('span', 'dws-product-spec', p.spec)); }
  if (isFiniteNum(p.price)) { body.appendChild(el('span', 'dws-product-price', p.price.toLocaleString('ko-KR') + '원')); }
  row.append(el('span', 'dws-product-num', p.index + 1), body);
  row.addEventListener('click', function () { onProductClick(p.index); });
  return row;
}

/** 지금 시트의 제품 번호. 제품 시트가 아니면 -1 이다. */
function activeProduct(): number {
  const cs = currentSheet();
  return (cs && isFiniteNum(cs.product_index)) ? cs.product_index : -1;
}

/** 지금 시트의 제품을 목록에서 도드라지게 하고, 실측 사진도 그 제품에 맞춰 다시 그린다. */
export function syncProductActive(): void {
  if (els.productList) {
    const active = activeProduct();
    els.productList.querySelectorAll('.dws-product').forEach(function (row) {
      row.classList.toggle('dws-product-active', parseInt(row.getAttribute('data-product-index')!, 10) === active);
    });
  }
  renderPhotos();
}

/** 고른 제품의 시트로 간다. 없으면 그 제품의 기본값을 받아 새로 만든다. */
function onProductClick(idx: number): void {
  closeDrawer();
  if (!canSave) { toast(VIEW_ONLY, undefined); return; }
  const cs = currentSheet();
  if (cs && cs.product_index === idx) { return; }
  const at = wiz.state.sheets.findIndex(function (s) { return s.product_index === idx; });
  if (at >= 0) { switchSheet(at); return; }
  if (wiz.state.sheets.length >= 10) { toast('시트는 최대 10장까지 만들 수 있습니다.', undefined); return; }
  const prod = products[idx], name = String((prod && prod.name) || ('제품 ' + (idx + 1))).slice(0, 50);
  jsonFetch(API_BASE + '/drawing-wizard?item=' + idx, { headers: { 'Accept': 'application/json' } }).then(
    function (r: Reply<Answer<{ defaults?: RawForm }>>) { addProductSheet(idx, name, dataOf(r)?.defaults || defaults); },
    function (err: unknown) { console.warn('[dws] product defaults', err); toast('제품 기본값을 불러오지 못했습니다.', undefined); });
}

/** 제품 시트를 맨 뒤에 만들고 그리로 간다. 이름은 이때 정해야 기본값을 받는 동안 생긴 시트와도 겹치지 않는다. */
function addProductSheet(idx: number, name: string, form: RawForm): void {
  const sheet = newSheet(uniqueSheetName(name), form);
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
}

/** 접고 펴는 단추의 모양과 이름을 맞춘다. */
function markToggle(btn: HTMLElement | null, sign: string, title: string): void {
  if (!btn) { return; }
  btn.textContent = sign;
  btn.title = title;
  btn.setAttribute('aria-label', title);
}

/** 왼쪽 제품 목록을 접거나 편다. */
export function toggleProducts(): void {
  if (!els.products) { return; }
  const collapsed = els.products.classList.toggle('dws-products-collapsed');
  markToggle(els.productToggle, collapsed ? '▸' : '◂', collapsed ? '제품 목록 펼치기' : '제품 목록 접기');
}

/* ---- 좁은 화면의 서랍 ----
   폭 900px 까지는 왼쪽 목록이 서랍처럼 열린다. 넓은 화면에는 dws-drawer-open 의 모양이 없어 달려 있어도 달라지지 않는다. */

function openDrawer(): void {
  if (!root) { return; }
  if (els.products) { els.products.classList.remove('dws-products-collapsed'); }   // 접어 둔 목록이 서랍에서 비어 보이지 않게
  root.classList.add('dws-drawer-open');
  if (els.panelBtn) { els.panelBtn.setAttribute('aria-expanded', 'true'); }
}

export function closeDrawer(): void {
  if (!root) { return; }
  root.classList.remove('dws-drawer-open');
  if (els.panelBtn) { els.panelBtn.setAttribute('aria-expanded', 'false'); }
}

export function toggleDrawer(): void {
  if (root?.classList.contains('dws-drawer-open')) { closeDrawer(); } else { openDrawer(); }
}

/* ---- 실측 사진 ---- */

/** 제품 시트에는 그 제품 사진과 공통 사진만 보인다. 제품 시트가 아니면(`activeIdx` 가 음수) 다 보인다. */
export function photoVisibleFor(photo: MeasurePhoto, activeIdx: number): boolean {
  if (activeIdx < 0) { return true; }
  const ii = photo.item_index;
  return ii === activeIdx || ii == null || (isFiniteNum(ii) && ii < 0);
}

/** 지금 시트에 맞는 실측 사진을 그린다. 그 제품 사진이 공통 사진보다 앞에 온다. */
function renderPhotos(): void {
  const grid = els.photoGrid;
  if (!els.photos || !grid) { return; }
  const active = activeProduct();
  const visible = measurePhotos.filter(function (p) { return photoVisibleFor(p, active); });
  function rank(p: MeasurePhoto): number { return p.item_index === active ? 0 : 1; }
  els.photos.hidden = !visible.length;
  if (els.photosTitle) { els.photosTitle.textContent = '실측 사진 ' + visible.length; }
  grid.textContent = '';
  if (active >= 0) { visible.sort(function (a, b) { return rank(a) - rank(b); }); }
  visible.forEach(function (photo) { grid.appendChild(photoCell(photo, active >= 0 && photo.item_index === active)); });
}

function photoCell(photo: MeasurePhoto, isMatch: boolean): HTMLButtonElement {
  const cell = el('button'), img = el('img', 'dws-photo-img');
  cell.type = 'button';
  cell.className = 'dws-photo';
  cell.title = photo.filename || '실측 사진';
  if (isMatch) { cell.classList.add('dws-photo-match'); }
  img.loading = 'lazy';
  img.alt = photo.filename || '실측 사진';
  img.src = photo.thumb_url || '';
  cell.appendChild(img);
  cell.addEventListener('click', function () { onPhotoClick(photo, cell); });
  if (photo.key && !isTouchOnly()) { makeDraggable(photo, cell); }
  return cell;
}

/** 사진을 도면으로 끌어 놓을 수 있게 한다. */
function makeDraggable(photo: MeasurePhoto, cell: HTMLElement): void {
  cell.draggable = true;
  photoDragMap[photo.key] = { photo: photo, cell: cell };
  cell.addEventListener('dragstart', function (e) {
    if (!e.dataTransfer) { return; }
    try {
      e.dataTransfer.setData(PHOTO_DRAG_TYPE, photo.key);
      e.dataTransfer.effectAllowed = 'copy';
    } catch (_) { /* 끌기를 막은 브라우저에서는 눌러서 넣는다 */ }
  });
}

/** 손가락으로만 쓰는 기기인가. 끌어 놓지 못해 눌러서 넣는다. */
function isTouchOnly(): boolean {
  try { return window.matchMedia('(hover: none) and (pointer: coarse)').matches; }
  catch (_) { return false; }
}

/** 누르거나 끌어 놓은 실측 사진을 도면에 넣는다. `pos` 는 놓은 자리다. 넣는 동안 그 사진은 다시 눌리지 않는다. */
export function onPhotoClick(photo: MeasurePhoto, cell: HTMLElement, pos?: Point | null): void {
  if (!canSave) { toast(VIEW_ONLY, undefined); return; }
  if (!currentSheet()) { toast('제품을 선택해 도면을 먼저 시작하세요.', undefined); return; }
  if (!photo || !photo.key || cell.classList.contains('dws-photo-loading')) { return; }
  cell.classList.add('dws-photo-loading');
  importMeasurePhoto(photo, pos, function () { onPhotoClick(photo, cell); }).then(function () {
    cell.classList.remove('dws-photo-loading');
  });
}

/** 실측 사진 한 장을 도면 그림으로 복사해 지금 시트에 넣는다. 넣으면 참이다. `retry` 는 실패 알림의 [다시 시도]가 부른다. */
export function importMeasurePhoto(photo: MeasurePhoto, pos?: Point | null, retry?: () => void): Promise<boolean> {
  function failed(r: Reply<Answer<{ key?: string }>> | null): boolean {
    toast(failureText('실측 사진 삽입 실패', r), { error: true, retry: retry });
    return false;
  }
  return jsonFetch(API_BASE + '/drawing-wizard/import-attachment', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
    body: JSON.stringify({ key: photo.key })
  }).then(function (r: Reply<Answer<{ key?: string }>>) {
    const key = dataOf(r)?.key;
    if (!key) { return failed(r); }
    placeImageFromKey(key, pos || null, 0, PHOTO_MAX_LONG);
    return true;
  }, function (err: unknown) {
    console.warn('[dws] import-attachment', err);
    return failed(null);
  });
}

/** 실측 사진 묶음을 접거나 편다. */
export function togglePhotos(): void {
  if (!els.photos) { return; }
  const collapsed = els.photos.classList.toggle('dws-photos-collapsed');
  markToggle(els.photosToggle, collapsed ? '▸' : '▾', collapsed ? '실측 사진 펼치기' : '실측 사진 접기');
}
