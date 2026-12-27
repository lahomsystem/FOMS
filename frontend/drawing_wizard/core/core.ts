// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 다른 조각이 마법사를 쓰는 창구. */
import { markDirty } from './backup';
import { ORDER_ID, PRESETS, STAGE_H, STAGE_W, UI } from './config';
import { coreHandlers, emitCore } from './core-events';
import { els } from './els';
import { fitCellText, renderForm } from './form';
import { currentSheet, findObj, recordUndo, undo, undoStack } from './history';
import { addImagesFromFiles, uploadAsset } from './image-add';
import { applyImageCrop } from './image-trim';
import { canSave, customerName, defaults, hydrated, measurePhotos, products } from './load';
import { fitZoom, setZoom, zoom } from './menus';
import { insertPresetText, newSheet } from './new-sheet';
import { partBasePlan, partItem } from './part-arrange';
import { partUploadSeq } from './part-label';
import { hatchOf, sheetProductText } from './part-memory';
import { partThreshold, refreshPartBadges, setPartLabel } from './part-pick';
import { partSheetSig, partSplitLinks } from './part-split';
import { refreshPending } from './pending';
import { pushDrawingRoom } from './room-push';
import { isFiniteNum, loadPreferredTextSize, rid } from './rules';
import { queueSheets, save, saveAll } from './save';
import { PART_LABELS, cloneForm, normalizeObj } from './saved-shape';
import { applySelection, deselect, isMultiSelect, nodeById, rebuildAnno } from './selection';
import { viewUrl } from './server';
import { importMeasurePhoto, photoVisibleFor } from './side-lists';
import { konvaLayer, konvaStage } from './stage';
import { wiz } from './state';
import { addSheet, duplicateSheet, renderTabs, switchSheet, uniqueSheetName } from './tabs';
import { editCtx, editingTextarea } from './text-edit';
import { toast } from './toast';
import { setAnnoMode } from './tool-mode';

/** V2 배율 기준 — 같은 그림을 V1 자동 배치(빈 새 시트 칸)로 놓았을 때 크기 { id: {w, h} }. */
function v1Baseline(imgs) {
  const L = window.FomsPartLayout, A = window.FomsPartArrange, s = currentSheet(), out = {};
  if (!L || !A || !s || !imgs || !imgs.length) { return out; }
  const order = A.order(imgs, partUploadSeq), fresh = partBasePlan(s);
  const res = L.arrange(imgs.map(function (o) { return partItem(o, order); }), fresh.area, fresh.obstacles, { reserve: fresh.reserve });
  res.placed.forEach(function (p) { out[p.id] = { w: p.w, h: p.h }; });
  return out;
}

/** V2 나누기 — groups(그림 id 묶음)마다 지금 시트 뒤에 새 시트를 만들어 옮긴다. place(sheet) = 새 시트를 칸에 놓는 V2 함수.
    되돌리기는 V1 나누기와 같은 길(partSplitLinks): 이 시트에서 Ctrl+Z 한 번이면 새 시트와 옮긴 그림이 돌아온다. */
function v2SplitSheet(groups, place) {
  const s = currentSheet();
  const list = (groups || []).filter(function (ids) { return ids && ids.length; });
  if (!canSave || !s || !list.length || wiz.state.sheets.length + list.length > 10) { return []; }
  let form = cloneForm(s.form), base = cloneForm(defaults), byId = {}, moved = [], made = [];
  form.checks = base.checks;
  form.page_no = base.page_no;
  form.order_list_on = '';   // 발주 리스트는 나눈 새 시트로 옮기지 않는다(같은 발주를 두 번 적지 않게)
  form.order_list = '';
  (s.objects || []).forEach(function (o) { byId[o.id] = o; });
  recordUndo();
  const snap = undoStack[undoStack.length - 1];
  list.forEach(function (ids, k) {
    const sheet = newSheet(uniqueSheetName(s.name), form);
    sheet.objects = sheet.objects.concat(ids.map(function (id) { return byId[id]; }).filter(Boolean));
    if (typeof place === 'function') { place(sheet); }
    wiz.state.sheets.splice(wiz.current + 1 + k, 0, sheet);
    made.push(sheet);
    moved = moved.concat(ids);
  });
  s.objects = s.objects.filter(function (o) { return moved.indexOf(o.id) < 0; });
  partSplitLinks.push({ snap: snap, ids: moved, made: made.map(function (sh) { return { id: sh.id, sig: partSheetSig(sh) }; }) });
  markDirty();
  deselect();
  renderTabs();
  rebuildAnno();
  return made;
}

/** V2 [자재표 칸 넣기] — 자리표(PRESETS: [SR] [EP] [DOOR] [옷봉] [마이다])를 한꺼번에 넣는다(insertPresetText 그대로, quiet).
    되돌리기 한 번 · 글 편집기를 열지 않는다 — 자리는 부른 쪽(V2 배치)이 자재 칸에 잡는다. 돌려주는 값 = 넣은 객체 id 목록. */
function v2AddPresets(kinds) {
  const list = (kinds && kinds.length ? kinds : Object.keys(PRESETS)).filter(function (k) { return !!PRESETS[k]; });
  if (!canSave || !currentSheet() || !list.length) { return []; }
  recordUndo();
  return list.map(function (k) { const o = insertPresetText(PRESETS[k] + '\n', false, true); return o ? o.id : ''; }).filter(Boolean);
}

export function exposeCore() {
  window.FomsWizardCore = {
    ui: UI, stageW: STAGE_W, stageH: STAGE_H, orderId: ORDER_ID, partLabels: PART_LABELS.slice(),
    on: function (name, fn) { (coreHandlers[name] = coreHandlers[name] || []).push(fn); },
    state: function () { return wiz.state; },
    sheet: currentSheet,
    index: function () { return wiz.current; },
    canSave: function () { return !!canSave; },
    hydrated: function () { return !!hydrated; },
    isDirty: function () { return !!wiz.dirty; },
    products: function () { return products; },
    photos: function () { return measurePhotos; },
    photoVisible: function (p) {
      const cs = currentSheet();
      return photoVisibleFor(p, (cs && isFiniteNum(cs.product_index)) ? cs.product_index : -1);
    },
    customer: function () { return customerName; },
    productText: function () { return sheetProductText(currentSheet()); },
    recordUndo: recordUndo,
    markDirty: markDirty,
    undo: undo,
    redraw: function () { rebuildAnno(); refreshPartBadges(); },
    renderForm: renderForm,
    fitCell: fitCellText,
    select: function (ids) {
      wiz.selectedIds = (ids || []).filter(function (id) { return !!nodeById[id]; });
      if (wiz.selectedIds.length) { applySelection(); } else { deselect(); }
    },
    setPartLabel: setPartLabel,
    addFiles: addImagesFromFiles,
    selectedId: function () { return isMultiSelect() ? '' : (wiz.selected || ''); },
    find: findObj,
    stage: function () { return konvaStage; },
    layer: function () { return konvaLayer; },
    upload: uploadAsset,
    applyCrop: applyImageCrop,
    pickFiles: function () { if (canSave && els.fileInput) { els.fileInput.click(); } },
    importPhoto: importMeasurePhoto,
    image: function (id) { const n = nodeById[id]; return (n && typeof n.image === 'function') ? n.image() : null; },
    viewUrl: viewUrl,
    hatch: function (o) { return (window.FomsPartPair && o && o.key) ? hatchOf(o) : null; },
    threshold: partThreshold,
    baseline: v1Baseline,
    items: function (imgs) {   // 자동 배치 입력 [{id, nw, nh, tx, label, order}] — 치수 글자 높이 tx 는 한 번 재 둔 값
      const order = window.FomsPartArrange ? window.FomsPartArrange.order(imgs, partUploadSeq) : {};
      return imgs.map(function (o) { return partItem(o, order); });
    },
    split: v2SplitSheet,
    addPresets: v2AddPresets,
    duplicateSheet: duplicateSheet,   // 완료 주문 AS 시트 만들기(wizard-as.js) — 탭 ⧉ 와 같은 복제
    addSheet: addSheet,
    switchSheet: switchSheet,
    renderTabs: renderTabs,
    tabbar: function () { return els.tabbar; },
    rid: rid,
    normalize: normalizeObj,
    textSize: loadPreferredTextSize,
    toast: toast,
    zoom: function () { return zoom; },
    setZoom: setZoom,
    fitZoom: fitZoom,
    save: save,
    saveAll: saveAll,
    queueSheets: queueSheets,
    pushRoom: pushDrawingRoom,
    refreshPending: refreshPending,
    setTool: setAnnoMode,
    editing: function () { return !!(editingTextarea || editCtx); },
    dragging: function () { return !!wiz.dragActive; }   // 끌기 · 크기 바꾸기 중 — V2 다시 배치가 끝날 때까지 기다린다
  };
  emitCore('ready', window.FomsWizardCore);
}
