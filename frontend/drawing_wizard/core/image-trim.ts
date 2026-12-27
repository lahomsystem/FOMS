/** 그림 자르기와 흰 여백 없애기. */
import type { Answer, Reply } from './answer';
import { markDirty } from './backup';
import { emitCore } from './core-events';
import { els } from './els';
import { findObj, recordUndo } from './history';
import { uploadAsset, type UploadedAsset } from './image-add';
import { canSave } from './load';
import { laidAtSlot } from './part-arrange';
import { clampDim, num } from './rules';
import { rebuildAnno, selectById } from './selection';
import { viewUrl } from './server';
import { wiz } from './state';
import { toast } from './toast';
import type { Box, ImageObject } from './types';

function setImage(o: ImageObject, asset: UploadedAsset): void {
  o.key = asset.key;
  o.natural_w = asset.width || o.natural_w;
  o.natural_h = asset.height || o.natural_h;
}

/** 자동 배치가 놓은 자리에 있던 그림이면 새 자리를 그 자리로 적는다. 적지 않으면 사람이 옮긴 것으로 본다. */
function keepSlot(o: ImageObject, laid: boolean): void {
  if (laid) { o.part!.arr = [o.x, o.y, o.w, o.h]; }
}

/** 자를 수 있는 그림. 잠갔거나 그림이 아니면 null 이다. */
function croppable(id: string): ImageObject | null {
  const o = findObj(id);
  return canSave && o && o.type === 'image' && !o.locked ? o : null;
}

/** 잘라 올린 그림으로 바꾸고, 남긴 부분이 화면에서 움직이지 않게 놓는다. `box` 는 돌리기 전의 그림 안쪽 좌표다.
    뒤집은 모습은 잘라 낸 그림에 이미 들어 있어 뒤집기를 지운다. */
export function applyImageCrop(id: string, data: UploadedAsset | null | undefined, box: Box | null | undefined): boolean {
  const cur = croppable(id);
  if (!cur || !data || !data.key || !box) { return false; }
  recordUndo();
  const laid = laidAtSlot(cur);
  const rad = num(cur.rotation) * Math.PI / 180, c = Math.cos(rad), sn = Math.sin(rad);
  cur.x = Math.round(num(cur.x) + box.x * c - box.y * sn);
  cur.y = Math.round(num(cur.y) + box.x * sn + box.y * c);
  cur.w = clampDim(box.w);
  cur.h = clampDim(box.h);
  setImage(cur, data);
  delete cur.flipX; delete cur.flipY;
  keepSlot(cur, laid);
  markDirty();
  rebuildAnno();
  selectById(cur.id);
  emitCore('trimmed', { id: cur.id });   // 그림을 칸에 놓는 화면은 새 비율로 다시 놓는다
  return true;
}

/** 고른 그림의 흰 여백을 자른다. 서버가 그림을 받을 때마다 여백을 자르므로 같은 그림을 다시 올리기만 한다. */
export function trimSelectedImage(): void {
  const o = findObj(wiz.selected);
  if (!canSave || !o || o.type !== 'image' || !o.key) { return; }
  if (els.mtTrim) { els.mtTrim.disabled = true; }
  function done(): void { if (els.mtTrim) { els.mtTrim.disabled = false; } }
  fetch(viewUrl(o.key), { credentials: 'same-origin' }).then(function (resp) {
    if (!resp.ok) { throw new Error('asset fetch ' + resp.status); }
    return resp.blob();
  }).then(function (blob) {
    const name = String(o.key).split('/').pop() || ('trim-' + Date.now() + '.png');
    return uploadAsset(new File([blob], name, { type: blob.type || 'image/png' }));
  }).then(function (r) {
    done();
    applyTrim(o.id, r);
  }).catch(function (err: unknown) {
    done();
    console.warn('[dws] trim image', err);
    toast('여백 자르기 오류', undefined);
  });
}

/** 여백을 자른 그림으로 바꾼다. 놓인 자리와 폭은 그대로 두고 높이만 새 비율에 맞춘다. */
function applyTrim(id: string, r: Reply<Answer<UploadedAsset>>): void {
  const data = r.data.data;
  if (r.status !== 200 || !r.data.success || !data) { toast(r.data.message || '여백 자르기에 실패했습니다.', undefined); return; }
  if (!data.trimmed) { toast('잘라낼 여백이 없습니다.', undefined); return; }
  const cur = findObj(id);
  if (!cur || cur.type !== 'image') { return; }
  recordUndo();
  const laid = laidAtSlot(cur);
  setImage(cur, data);
  if (cur.natural_w > 0 && cur.natural_h > 0) {
    cur.h = clampDim(Math.round(cur.w * cur.natural_h / cur.natural_w));
  }
  keepSlot(cur, laid);
  markDirty();
  rebuildAnno();
  selectById(cur.id);
  toast('여백을 잘랐습니다.', undefined);
  emitCore('trimmed', { id: cur.id });
}
