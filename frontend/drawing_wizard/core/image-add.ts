/** 그림을 올려 시트에 놓기. */
import { dataOf, type Answer, type Reply } from './answer';
import { markDirty } from './backup';
import { API_BASE, PHOTO_DRAG_TYPE, STAGE_H, STAGE_W } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { currentSheet } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import {
  classifyPlacedImage,
  finishPartBatch,
  newPartBatch,
  partProgress,
  partUploadSeq,
  recordBatchUndo,
} from './part-label';
import { partTextOf } from './part-memory';
import { clamp, num, rid } from './rules';
import { rebuildAnno, selectById } from './selection';
import { jsonFetch, viewUrl } from './server';
import { onPhotoClick, photoDragMap } from './side-lists';
import { failureText, toast } from './toast';
import type { ImageObject, MeasurePhoto, Point, Size } from './types';

/** 그림 한 장의 크기 한도. 서버도 이보다 크면 받지 않는다. */
const MAX_ASSET_BYTES = 10 * 1024 * 1024;

/** 서버에 올라간 그림. 여백을 잘라 냈으면(`trimmed`) 잘라 낸 뒤의 크기가 함께 온다. */
export interface UploadedAsset { key: string; width?: number; height?: number; trimmed?: boolean }

/** 여러 장을 한꺼번에 올린 묶음. 한 장이면 null 이다. */
type Batch = ReturnType<typeof newPartBatch> | null;

/** 그림을 올린다. `noTrim` 이면 사람이 고른 자리 그대로 두도록 서버가 여백을 자르지 않는다. */
export function uploadAsset(file: File, opts?: { noTrim?: boolean }): Promise<Reply<Answer<UploadedAsset>>> {
  const fd = new FormData();
  fd.append('file', file, file.name || ('paste-' + Date.now() + '.png'));
  if (opts && opts.noTrim) { fd.append('trim', '0'); }
  return jsonFetch(API_BASE + '/drawing-wizard/asset', { method: 'POST', body: fd });
}

/* ---- 시트에 놓기 ---- */

/** 놓을 크기. `maxLong` 이 있으면 긴 쪽을, 없으면 폭을 900 까지로 줄인다. */
function placedSize(natural: Size, maxLong: number | undefined): Size {
  if (maxLong) {
    const sc = Math.min(1, maxLong / Math.max(natural.w, natural.h));
    return { w: Math.max(1, Math.round(natural.w * sc)), h: Math.max(1, Math.round(natural.h * sc)) };
  }
  const w = Math.min(900, natural.w);
  return { w: w, h: Math.round(w * natural.h / natural.w) || Math.round(w * 0.66) };
}

/** 놓을 자리. `pos` 가 그림 한가운데가 되고, 없으면 도면 가운데다. 도면 밖과 머리글(y 70 위)로는 나가지 않는다. */
function placedAt(size: Size, pos: Point | null | undefined, order: number): Point {
  const isGiven = pos && isFinite(pos.x) && isFinite(pos.y);
  const x = isGiven ? Math.round(pos.x - size.w / 2) : Math.round((STAGE_W - size.w) / 2);
  const y = isGiven ? Math.round(pos.y - size.h / 2) : Math.round(70 + (730 - size.h) / 2);
  const off = order * 24;   // 여러 장이 꼭 겹치지 않게 조금씩 비켜 놓는다
  return { x: clamp(x + off, 0, Math.max(0, STAGE_W - size.w)), y: clamp(y + off, 70, Math.max(70, STAGE_H - size.h)) };
}

/**
 * 올려 둔 그림을 시트에 놓는다. 파일 · 붙여넣기 · 끌어 놓기 · 실측 사진이 모두 여기로 온다.
 * `cascade` 는 같이 올린 것 가운데 몇째인지(0부터), `maxLong` 은 긴 쪽의 한도다.
 */
export function placeImageFromKey(key: string, pos?: Point | null, cascade?: number, maxLong?: number, batch: Batch = null): void {
  if (!canSave || !key || !currentSheet()) { finishPartBatch(batch, null); return; }
  const img = new Image();
  img.onload = function () { putImage(img, key, placedSize(naturalSize(img), maxLong), pos, Math.max(0, num(cascade, 0)), batch); };
  img.onerror = function () { toast('이미지를 불러오지 못했습니다.', undefined); finishPartBatch(batch, null); };
  img.src = viewUrl(key);
}

function naturalSize(img: HTMLImageElement): Size { return { w: img.naturalWidth || 900, h: img.naturalHeight || 600 }; }

function putImage(img: HTMLImageElement, key: string, size: Size, pos: Point | null | undefined, order: number, batch: Batch): void {
  const sheet = currentSheet();
  if (!sheet) { finishPartBatch(batch, null); return; }   // 그림을 받는 사이 시트가 모두 지워졌다
  const natural = naturalSize(img);
  recordBatchUndo(batch);
  const at = placedAt(size, pos, order);
  const o: ImageObject = {
    id: rid('o-'), type: 'image', x: at.x, y: at.y, w: size.w, h: size.h, key: key, natural_w: natural.w, natural_h: natural.h, rotation: 0
  };
  sheet.objects.push(o);
  if (batch) { (partUploadSeq as Record<string, [number, number]>)[o.id] = [batch.no, order]; }   // 사람이 고른 차례. 저장하지 않는다
  partTextOf(o, img);   // 치수 글자의 크기를 재 둔다. 자동 배치가 글자를 읽을 수 있게 놓는 데 쓴다
  markDirty();
  rebuildAnno();
  selectById(o.id);
  emitCore('added', { id: o.id, batch: !!batch });
  classifyPlacedImage(o.id, img, batch);
}

/* ---- 파일 올리기 ---- */

/** 올려도 되는 파일인지. 너무 크면 서버가 까닭도 없이 연결을 끊어 버려, 올리기 전에 막고 알린다. */
function canUpload(file: File): boolean {
  if (!currentSheet()) { toast('제품을 선택해 도면을 먼저 시작하세요.', undefined); return false; }
  if (file.size && file.size > MAX_ASSET_BYTES) {
    toast('이미지 용량이 너무 큽니다(최대 10MB): ' + (file.name || '이미지'), undefined);
    return false;
  }
  return true;
}

function addImageFromFile(file: File, pos: Point | null, order: number, batch: Batch): void {
  if (!canSave || !canUpload(file)) { finishPartBatch(batch, null); return; }
  function failed(r: Reply | null): void {
    toast(failureText('이미지 업로드 실패', r), { error: true, retry: function () { addImageFromFile(file, pos, order, null); } });
    finishPartBatch(batch, null);
  }
  uploadAsset(file).then(function (r) {
    const asset = dataOf(r);
    if (!asset) { failed(r); return; }
    placeImageFromKey(asset.key, pos, order, undefined, batch);
  }).catch(function (err: unknown) {
    console.warn('[dws] asset upload', err);
    failed(null);
  });
}

/** 그림 파일을 모두 올리고, 올리려 한 장수를 돌려준다. 그림이 아닌 파일은 건너뛴다. `base` 는 놓을 자리다.
    두 장 이상이면 종류를 다 가린 뒤 빈 시트에 한꺼번에 자동으로 배치한다. */
export function addImagesFromFiles(files: ArrayLike<File> | null | undefined, base?: Point | null): number {
  const given = Array.from(files || []);
  const images = given.filter(function (f) { return !!f && !!f.type && f.type.indexOf('image/') === 0; });
  const batch = images.length >= 2 ? newPartBatch(images.length) : null;
  if (batch) { partProgress(images.length, 0, true); }   // 진행 표시가 처음부터 모두 몇 장인지 알게 한다
  images.forEach(function (file, idx) { addImageFromFile(file, base || null, idx, batch); });
  if (images.length === 0 && given.length > 0) { toast('이미지 파일만 캔버스에 추가할 수 있습니다.', undefined); }
  return images.length;
}

/* ---- 끌어다 놓기 ---- */

/** 놓은 데를 도면 좌표로 바꾼다. 도면이 화면에 없어 셈할 수 없으면 null 이고, 그때는 가운데에 놓는다. */
function dropLogicalPos(e: DragEvent): Point | null {
  if (!els.anno) { return null; }
  const r = els.anno.getBoundingClientRect();
  if (!r.width || !r.height || !zoom) { return null; }
  const x = (e.clientX - r.left) / zoom;
  const y = (e.clientY - r.top) / zoom;
  if (!isFinite(x) || !isFinite(y)) { return null; }
  return { x: clamp(x, 0, STAGE_W), y: clamp(y, 0, STAGE_H) };
}

function carries(e: DragEvent, type: string): boolean { return !!e.dataTransfer && Array.from(e.dataTransfer.types || []).includes(type); }

/** 파일이나 왼쪽 목록의 실측 사진만 받는다. */
function isAcceptDrag(e: DragEvent): boolean { return carries(e, 'Files') || carries(e, PHOTO_DRAG_TYPE); }

/** 끌고 온 실측 사진을 놓는다. */
function dropPhoto(e: DragEvent): void {
  let key = '';
  try { key = e.dataTransfer!.getData(PHOTO_DRAG_TYPE) || ''; } catch (_) { key = ''; }
  const entry = (photoDragMap as Record<string, { photo: MeasurePhoto; cell: HTMLElement } | undefined>)[key];
  if (entry) { onPhotoClick(entry.photo, entry.cell, dropLogicalPos(e)); }
}

/** 파일이나 실측 사진을 도면에 끌어다 놓게 한다. */
export function bindCanvasDnd(): void {
  const zone = els.canvas;
  if (!zone) { return; }
  let depth = 0;   // 안쪽 요소를 드나들 때마다 알림이 와서, 들어온 만큼 나가야 정말 나간 것이다
  function show(on: boolean): void { zone.classList.toggle('dws-dropzone-active', on); }
  zone.addEventListener('dragenter', function (e) {
    if (!isAcceptDrag(e)) { return; }
    e.preventDefault();
    depth++;
    show(true);
  });
  zone.addEventListener('dragover', function (e) {
    if (!isAcceptDrag(e)) { return; }
    e.preventDefault();   // 막지 않으면 놓아도 drop 이 오지 않는다
    if (e.dataTransfer) { e.dataTransfer.dropEffect = 'copy'; }
    show(true);
  });
  zone.addEventListener('dragleave', function () {
    if (depth === 0) { return; }
    depth--;
    if (depth === 0) { show(false); }
  });
  zone.addEventListener('drop', function (e) {
    if (!isAcceptDrag(e)) { return; }
    e.preventDefault();   // 브라우저가 놓은 파일을 열어 화면을 떠나지 않게 한다
    depth = 0;
    show(false);
    if (carries(e, PHOTO_DRAG_TYPE)) { dropPhoto(e); return; }
    addImagesFromFiles(e.dataTransfer!.files, dropLogicalPos(e));
  });
}
