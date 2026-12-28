/** 다른 조각이 마법사를 쓰는 창구. */
import { offer } from '../../shell/hub';
import { order } from '../part/arrange';
import { arrange } from '../part/layout';
import type { LayoutPicture } from '../part/layout-groups';
import type { BaseSizes, CoreEvent } from '../v2/types';
import { markDirty } from './backup';
import { ORDER_ID, PRESETS, STAGE_H, STAGE_W, UI } from './config';
import { coreHandlers, emitCore } from './core-events';
import { els } from './els';
import { fitCellText, renderForm } from './form';
import { currentSheet, findObj, recordUndo, undo, undoStack } from './history';
import { addImagesFromFiles, uploadAsset } from './image-add';
import { applyImageCrop } from './image-trim';
import { canSave, customerName, hydrated, measurePhotos, products } from './load';
import { fitZoom, setZoom, zoom } from './menus';
import { insertPresetText, newSheet } from './new-sheet';
import { partBasePlan, partItem } from './part-arrange';
import { partUploadSeq } from './part-label';
import { hatchOf, sheetProductText } from './part-memory';
import { partThreshold, refreshPartBadges, setPartLabel } from './part-pick';
import { linkSplit, splitForm } from './part-split';
import { refreshPending } from './pending';
import { pushDrawingRoom } from './room-push';
import { isFiniteNum, loadPreferredTextSize, rid } from './rules';
import { queueSheets, save, saveAll } from './save';
import { PART_LABELS, normalizeObj } from './saved-shape';
import { applySelection, deselect, isMultiSelect, nodeById, rebuildAnno } from './selection';
import { viewUrl } from './server';
import { importMeasurePhoto, photoVisibleFor } from './side-lists';
import { konvaLayer, konvaStage } from './stage';
import { wiz } from './state';
import { addSheet, duplicateSheet, renderTabs, switchSheet, uniqueSheetName } from './tabs';
import { editCtx, editingTextarea } from './text-edit';
import { toast } from './toast';
import { setAnnoMode } from './tool-mode';
import type { ImageObject, MeasurePhoto, Sheet, SheetObject } from './types';

/** v2 가 그림의 % 를 잴 때 1 로 삼는 크기. 같은 그림을 예전 화면의 자동 배치로 빈 시트에 놓았을 때의 크기다. */
function v1Baseline(imgs: ImageObject[]): BaseSizes {
  const s = currentSheet(), out: BaseSizes = {};
  if (!s || !imgs || !imgs.length) { return out; }
  const fresh = partBasePlan(s);
  arrange(itemsOf(imgs), fresh.area, fresh.obstacles, { reserve: fresh.reserve })
    .placed.forEach(function (p) { out[p.id] = { w: p.w, h: p.h }; });
  return out;
}

/** 자동 배치에 넣을 꼴로 바꾼다. 치수 글자의 높이는 그림을 놓을 때 재 둔 값이다. */
function itemsOf(imgs: ImageObject[]): LayoutPicture[] {
  const places = order(imgs, partUploadSeq);
  return imgs.map(function (o) { return partItem(o, places); });
}

/** 그림 묶음마다 지금 시트 뒤에 새 시트를 만들어 옮긴다. `place` 는 새 시트의 그림을 칸에 놓는 v2 의 함수다.
    이 시트에서 Ctrl+Z 한 번이면 새 시트가 걷히고 옮긴 그림이 돌아온다. */
function v2SplitSheet(groups: string[][] | null | undefined, place?: (sheet: Sheet) => void): Sheet[] {
  const s = currentSheet();
  const list = (groups || []).filter(function (ids) { return ids && ids.length; });
  if (!canSave || !s || !list.length || wiz.state.sheets.length + list.length > 10) { return []; }
  const form = splitForm(s), byId: Record<string, SheetObject | undefined> = {}, moved = list.flat();
  (s.objects || []).forEach(function (o) { byId[o.id] = o; });
  recordUndo();
  const snap = undoStack[undoStack.length - 1]!;
  const made = list.map(function (ids, k) {
    const sheet = newSheet(uniqueSheetName(s.name), form);
    sheet.objects = sheet.objects.concat(ids.map(function (id) { return byId[id]; }).filter(function (o) { return !!o; }));
    if (typeof place === 'function') { place(sheet); }
    wiz.state.sheets.splice(wiz.current + 1 + k, 0, sheet);
    return sheet;
  });
  s.objects = s.objects.filter(function (o) { return moved.indexOf(o.id) < 0; });
  linkSplit(snap, moved, made);
  markDirty();
  deselect();
  renderTabs();
  rebuildAnno();
  return made;
}

/** 자재 자리표를 한꺼번에 넣고 id 를 준다. 되돌리기는 한 번이고, 자리는 부른 쪽이 잡는다. */
function v2AddPresets(kinds?: string[] | null): string[] {
  const texts = (kinds && kinds.length ? kinds : Object.keys(PRESETS)).map(function (k) { return PRESETS[k]; }).filter(function (text) { return !!text; });
  if (!canSave || !currentSheet() || !texts.length) { return []; }
  recordUndo();
  return texts.map(function (text) { return insertPresetText(text + '\n', false, true)?.id ?? ''; }).filter(Boolean);
}

function selectIds(ids: string[] | null | undefined): void {
  wiz.selectedIds = (ids || []).filter(function (id) { return !!nodeById[id]; });
  if (wiz.selectedIds.length) { applySelection(); } else { deselect(); }
}

function isPhotoVisible(p: MeasurePhoto): boolean {
  const cs = currentSheet();
  return photoVisibleFor(p, (cs && isFiniteNum(cs.product_index)) ? cs.product_index : -1);
}

/** 불러온 그림. 아직 뜨지 않았거나 그림이 아니면 null 이다. */
function imageOf(id: string): CanvasImageSource | null {
  const n = nodeById[id] as Partial<Konva.Image> | undefined;
  return n && typeof n.image === 'function' ? n.image() ?? null : null;
}

/** 주문과 화면에서 읽는 값. */
function orderParts() {
  return {
    ui: UI as 'v1' | 'v2', stageW: STAGE_W, stageH: STAGE_H, orderId: ORDER_ID, partLabels: PART_LABELS.slice(),
    canSave: function () { return !!canSave; },
    hydrated: function () { return !!hydrated; },
    isDirty: function () { return !!wiz.dirty; },
    products: function () { return products; },
    photos: function () { return measurePhotos; },
    photoVisible: isPhotoVisible,
    customer: function () { return customerName; },
    productText: function () { return sheetProductText(currentSheet()); },
    viewUrl: viewUrl,
    rid: rid,
    normalize: normalizeObj,
    textSize: loadPreferredTextSize,
    toast: toast,
  };
}

/** 시트와 저장. */
function sheetParts() {
  return {
    on: function (name: string, fn: (data?: CoreEvent) => void) { (coreHandlers[name] = coreHandlers[name] || []).push(fn); },
    state: function () { return wiz.state; },
    sheet: function () { return currentSheet() ?? null; },
    index: function () { return wiz.current; },
    recordUndo: recordUndo,
    markDirty: markDirty,
    undo: undo,
    duplicateSheet: duplicateSheet,
    addSheet: addSheet,
    switchSheet: switchSheet,
    renderTabs: renderTabs,
    tabbar: function () { return els.tabbar; },
    save: save,
    saveAll: saveAll,
    queueSheets: queueSheets,
    pushRoom: pushDrawingRoom as (opts?: { skipConfirm?: boolean } | null) => Promise<unknown>,   // AS 화면이 제 것으로 갈아 끼운다
    refreshPending: refreshPending,
  };
}

/** 그림 판과 자동 배치. */
function drawParts() {
  return {
    redraw: function () { rebuildAnno(); refreshPartBadges(); },
    renderForm: renderForm,
    fitCell: fitCellText,
    select: selectIds,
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
    image: imageOf,
    hatch: function (o: ImageObject) { return o && o.key ? hatchOf(o) : null; },
    threshold: partThreshold,
    baseline: v1Baseline,
    items: itemsOf,
    split: v2SplitSheet,
    addPresets: v2AddPresets,
    zoom: function () { return zoom; },
    setZoom: setZoom,
    fitZoom: fitZoom,
    setTool: setAnnoMode,
    editing: function () { return !!(editingTextarea || editCtx); },
    dragging: function () { return !!wiz.dragActive; },   // v2 는 끌기가 끝날 때까지 다시 배치하지 않는다
  };
}

function makeCore() { return { ...orderParts(), ...sheetParts(), ...drawParts() }; }

export type WizardCore = ReturnType<typeof makeCore>;

/** 창구. 열기 전에는 null 이다. */
export let core: WizardCore | null = null;

/** 창구를 열고 알린다. 공장 고르기처럼 따로 묶인 화면과 옛 스크립트도 이 이름으로 찾는다. */
export function exposeCore(): void {
  core = makeCore();
  offer('FomsWizardCore', core, { forOldScripts: true });
  emitCore('ready');
}
