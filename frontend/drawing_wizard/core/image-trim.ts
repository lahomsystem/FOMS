// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 그림 자르기와 흰 여백 없애기. */
import { markDirty } from './backup';
import { emitCore } from './core-events';
import { els } from './els';
import { findObj, recordUndo } from './history';
import { uploadAsset } from './image-add';
import { canSave } from './load';
import { laidAtSlot } from './part-arrange';
import { clampDim, num } from './rules';
import { rebuildAnno, selectById } from './selection';
import { viewUrl } from './server';
import { wiz } from './state';
import { toast } from './toast';

/** 자르기(image-crop.js) 적용 — 잘라 올린 새 에셋(data: key·width·height)으로 바꾸고, 남긴 부분이 화면에서 제자리에 있게 놓는다.
    box = 그림 안쪽 좌표 {x, y, w, h}(돌리기 전 틀 기준). 뒤집기는 잘라 낸 그림에 이미 들어 있어 지운다. 되돌리기 한 번. */
export function applyImageCrop(id, data, box) {
  const cur = findObj(id);
  if (!canSave || !cur || cur.type !== 'image' || cur.locked || !data || !data.key || !box) { return false; }
  recordUndo();
  const laid = laidAtSlot(cur);
  const rad = num(cur.rotation) * Math.PI / 180, c = Math.cos(rad), sn = Math.sin(rad);
  cur.x = Math.round(num(cur.x) + box.x * c - box.y * sn);
  cur.y = Math.round(num(cur.y) + box.x * sn + box.y * c);
  cur.w = clampDim(box.w);
  cur.h = clampDim(box.h);
  cur.key = data.key;
  cur.natural_w = data.width || cur.natural_w;
  cur.natural_h = data.height || cur.natural_h;
  delete cur.flipX; delete cur.flipY;
  if (laid) { cur.part.arr = [cur.x, cur.y, cur.w, cur.h]; }
  markDirty();
  rebuildAnno();
  selectById(cur.id);
  emitCore('trimmed', { id: cur.id });   // V2 자동 배치 모드면 새 비율로 다시 놓는다(v2-shell.js)
  return true;
}

/** 선택한 이미지의 여백을 잘라 새 에셋으로 교체한다.

    서버는 업로드 시점에 여백을 잘라 저장하므로, 기존에 올려둔(여백 포함) 에셋도
    원본 바이트를 그대로 다시 올리면 같은 트림을 거친다 — 신규 라우트 없이 업로드
    파이프라인 하나만 쓴다. 놓인 자리(x,y)와 가로 폭은 유지하고 세로만 새 비율로 맞춘다. */
function trimSelectedImage() {
  const o = findObj(wiz.selected);
  if (!canSave || !o || o.type !== 'image' || !o.key) { return; }
  if (els.mtTrim) { els.mtTrim.disabled = true; }
  function done() { if (els.mtTrim) { els.mtTrim.disabled = false; } }
  fetch(viewUrl(o.key), { credentials: 'same-origin' }).then(function (resp) {
    if (!resp.ok) { throw new Error('asset fetch ' + resp.status); }
    return resp.blob();
  }).then(function (blob) {
    const name = String(o.key).split('/').pop() || ('trim-' + Date.now() + '.png');
    return uploadAsset(new File([blob], name, { type: blob.type || 'image/png' }));
  }).then(function (r) {
    done();
    const data = (r && r.data && r.data.data) || null;
    if (r.status !== 200 || !r.data || !r.data.success || !data) {
      toast((r.data && r.data.message) || '여백 자르기에 실패했습니다.');
      return;
    }
    if (!data.trimmed) { toast('잘라낼 여백이 없습니다.'); return; }
    const cur = findObj(o.id);
    if (!cur || cur.type !== 'image') { return; }
    recordUndo();
    const laid = laidAtSlot(cur);
    cur.key = data.key;
    cur.natural_w = data.width || cur.natural_w;
    cur.natural_h = data.height || cur.natural_h;
    if (cur.natural_w > 0 && cur.natural_h > 0) {
      cur.h = clampDim(Math.round(cur.w * cur.natural_h / cur.natural_w));
    }
    if (laid) { cur.part.arr = [cur.x, cur.y, cur.w, cur.h]; }
    markDirty();
    rebuildAnno();
    selectById(cur.id);
    toast('여백을 잘랐습니다.');
    emitCore('trimmed', { id: cur.id });   // V2 자동 배치 모드면 새 비율로 다시 놓는다(v2-shell.js)
  }).catch(function (err) {
    done();
    console.warn('[dws] trim image', err);
    toast('여백 자르기 오류');
  });
}
