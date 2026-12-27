// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 그림을 올려 시트에 놓기. */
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

/* 이미지 에셋 1장 상한 — 백엔드 `_MAX_ASSET_BYTES`(10MB)와 본문 제한 가드 캡의 정합값. */
const MAX_ASSET_BYTES = 10 * 1024 * 1024;

/* ---- 이미지 업로드 / 생성 ----------------------------------------------- */
export function uploadAsset(file, opts) {
  const fd = new FormData();
  fd.append('file', file, file.name || ('paste-' + Date.now() + '.png'));
  if (opts && opts.noTrim) { fd.append('trim', '0'); }   // 자르기(image-crop.js): 사람이 고른 자리 그대로 — 서버 여백 자르기를 건너뛴다
  return jsonFetch(API_BASE + '/drawing-wizard/asset', { method: 'POST', body: fd });
}

/** 업로드된 에셋 key 를 이미지 객체로 배치한다(원본 natural 비율·undo·dirty).
    pos(논리 좌표 {x,y}) 가 주어지면 이미지 중심이 그 지점에 오도록, 없으면 캔버스 중앙에 배치.
    이미지 업로드(파일/붙여넣기/드롭)와 실측 사진 삽입(import-attachment)의 공용 삽입 파이프라인.
    cascade(0부터의 순번)가 있으면 그만큼 24px 씩 어긋나게 놓아 여러 장이 완전히 겹치지 않는다. */
export function placeImageFromKey(key, pos, cascade, maxLong, batch) {
  if (!canSave || !key || !currentSheet()) { finishPartBatch(batch, null); return; }
  const img = new Image();
  img.onload = function () {
    if (!currentSheet()) { finishPartBatch(batch, null); return; }   // 비동기 로드 사이 빈 상태 방어
    const nw = img.naturalWidth || 900, nh = img.naturalHeight || 600;
    let w, h;
    if (maxLong) {
      // 실측 사진: 긴 변을 maxLong(기본 480) 이하로 줄여 캔버스를 덮지 않게 한다.
      const sc = Math.min(1, maxLong / Math.max(nw, nh));
      w = Math.max(1, Math.round(nw * sc));
      h = Math.max(1, Math.round(nh * sc));
    } else {
      w = Math.min(900, nw);
      h = Math.round(w * nh / nw) || Math.round(w * 0.66);
    }
    recordBatchUndo(batch);   // 같이 올린 여러 장은 되돌리기 한 번에 함께(마지막 한 장만 사라지지 않게)
    let x, y;
    const off = Math.max(0, num(cascade, 0)) * 24;
    if (pos && isFinite(pos.x) && isFinite(pos.y)) {
      // 드롭 지점에 이미지 중심을 두고 스테이지 범위로 클램프(y 하한 70 = 헤더 영역 보호).
      x = Math.round(pos.x - w / 2) + off;
      y = Math.round(pos.y - h / 2) + off;
    } else {
      x = Math.round((STAGE_W - w) / 2) + off;
      y = Math.round(70 + (730 - h) / 2) + off;
    }
    x = clamp(x, 0, Math.max(0, STAGE_W - w));
    y = clamp(y, 70, Math.max(70, STAGE_H - h));
    const o = {
      id: rid('o-'), type: 'image',
      x: x, y: y,
      w: w, h: h, key: key, natural_w: nw, natural_h: nh, rotation: 0
    };
    currentSheet().objects.push(o);
    if (batch) { partUploadSeq[o.id] = [batch.no, Math.max(0, num(cascade, 0))]; }   // 사람이 고른 파일 순서(저장 안 함)
    partTextOf(o, img);   // 치수 글자 높이를 한 번 재 둔다 — 자동 배치가 글자를 읽을 수 있는 크기로 놓는다
    markDirty();
    rebuildAnno();
    selectById(o.id);
    emitCore('added', { id: o.id, batch: !!batch });
    classifyPlacedImage(o.id, img, batch);
  };
  img.onerror = function () { toast('이미지를 불러오지 못했습니다.'); finishPartBatch(batch, null); };
  img.src = viewUrl(key);
}

function addImageFromFile(file, pos, cascade, batch) {
  if (!canSave || !file) { finishPartBatch(batch, null); return; }
  if (!currentSheet()) { toast('제품을 선택해 도면을 먼저 시작하세요.'); finishPartBatch(batch, null); return; }
  // 서버 캡(10MB)을 넘는 파일은 업로드 전에 막는다 — 초과분은 본문 제한 가드가
  // 응답 본문 없이 연결을 끊어(413 + ERR_HTTP2_PROTOCOL_ERROR) 이유를 못 보여준다.
  if (file.size && file.size > MAX_ASSET_BYTES) {
    toast('이미지 용량이 너무 큽니다(최대 10MB): ' + (file.name || '이미지'));
    finishPartBatch(batch, null);
    return;
  }
  uploadAsset(file).then(function (r) {
    if (r.status !== 200 || !r.data || !r.data.success || !r.data.data) {
      toast(failureText('이미지 업로드 실패', r), { error: true, retry: function () { addImageFromFile(file, pos, cascade); } });
      finishPartBatch(batch, null);
      return;
    }
    placeImageFromKey(r.data.data.key, pos, cascade, undefined, batch);
  }).catch(function (err) {
    console.warn('[dws] asset upload', err);
    toast(failureText('이미지 업로드 실패', null), { error: true, retry: function () { addImageFromFile(file, pos, cascade); } });
    finishPartBatch(batch, null);
  });
}

/** 이미지 파일 여러 장을 한 번에 추가한다(파일 선택·붙여넣기·드롭 공용).
    base(논리 좌표)가 있으면 그 지점 기준, 없으면 캔버스 중앙 기준으로 24px 씩 cascade.
    이미지가 아닌 파일은 건너뛰고, 한 장도 못 넣었으면 안내 토스트. 반환=배치 시도한 장수.
    두 장 이상이면 종류 분류가 다 끝난 뒤, 빈 시트에서는 종류에 맞춰 자동 배치한다(§3.2). */
export function addImagesFromFiles(files, base) {
  const list = files || [];
  let images = [], skipped = 0;
  for (let i = 0; i < list.length; i++) {
    const f = list[i];
    if (!f || !f.type || f.type.indexOf('image/') !== 0) { skipped++; continue; }
    images.push(f);
  }
  const batch = images.length >= 2 ? newPartBatch(images.length) : null;
  if (batch) { partProgress(images.length, 0, true); }   // 진행 칩 분모를 처음부터 묶음 장수로(I3 — V3 0/1→3/19 로 뛰었다)
  images.forEach(function (file, idx) { addImageFromFile(file, base || null, idx, batch); });
  if (images.length === 0 && skipped > 0) { toast('이미지 파일만 캔버스에 추가할 수 있습니다.'); }
  return images.length;
}

/** 드롭 화면좌표(clientX/Y)를 스테이지 논리좌표로 역산한다.
    anno 컨테이너 rect + `zoom` 스케일 기준(positionMiniToolbar 의 정매핑
    screen = annoRect + logical*zoom 의 역). 매핑 불가(사이즈 0 등) 시 null → 중앙 폴백. */
function dropLogicalPos(e) {
  if (!els.anno) { return null; }
  const r = els.anno.getBoundingClientRect();
  if (!r.width || !r.height || !zoom) { return null; }
  const x = (e.clientX - r.left) / zoom;
  const y = (e.clientY - r.top) / zoom;
  if (!isFinite(x) || !isFinite(y)) { return null; }
  return { x: clamp(x, 0, STAGE_W), y: clamp(y, 0, STAGE_H) };
}

/** 캔버스 뷰포트에 이미지 파일 드래그앤드롭 배선(HTML5 DnD, 툴바 [이미지]·Ctrl+V 와 동일 파이프라인).
    드롭 지점 논리좌표로 배치하며, 여러 파일은 소폭 cascade 로 겹침을 피한다.
    dragover 는 반드시 preventDefault 해야 drop 이 발화한다. */
function bindCanvasDnd() {
  const zone = els.canvas;
  if (!zone) { return; }
  let depth = 0;   // dragenter/leave 균형 카운터(자식 경계 진입에도 하이라이트 유지)
  function isPhotoDrag(e) {
    const t = e.dataTransfer && e.dataTransfer.types;
    if (!t) { return false; }
    for (let i = 0; i < t.length; i++) { if (t[i] === PHOTO_DRAG_TYPE) { return true; } }
    return false;
  }
  function isFileDrag(e) {
    const t = e.dataTransfer && e.dataTransfer.types;
    if (!t) { return false; }
    for (let i = 0; i < t.length; i++) { if (t[i] === 'Files') { return true; } }
    return false;
  }
  // 실측 사진 썸네일 끌어놓기(내부 드래그) — 파일 드롭 경로와 구분해 따로 받는다.
  function isAcceptDrag(e) { return isFileDrag(e) || isPhotoDrag(e); }
  function show(on) { zone.classList.toggle('dws-dropzone-active', !!on); }
  zone.addEventListener('dragenter', function (e) {
    if (!isAcceptDrag(e)) { return; }
    e.preventDefault();
    depth++;
    show(true);
  });
  zone.addEventListener('dragover', function (e) {
    if (!isAcceptDrag(e)) { return; }
    e.preventDefault();   // 없으면 drop 이 발화하지 않음
    if (e.dataTransfer) { e.dataTransfer.dropEffect = 'copy'; }
    show(true);
  });
  zone.addEventListener('dragleave', function () {
    if (depth === 0) { return; }   // depth>0 = 파일 드래그 진행 중(dragenter 에서만 증가)
    depth--;
    if (depth === 0) { show(false); }
  });
  zone.addEventListener('drop', function (e) {
    if (isPhotoDrag(e)) {
      e.preventDefault();
      depth = 0;
      show(false);
      let pkey = '';
      try { pkey = e.dataTransfer.getData(PHOTO_DRAG_TYPE) || ''; } catch (_) { pkey = ''; }
      const entry = photoDragMap[pkey];
      if (entry) { onPhotoClick(entry.photo, entry.cell, dropLogicalPos(e)); }
      return;
    }
    if (!isFileDrag(e)) { return; }
    e.preventDefault();   // 브라우저의 파일 네비게이션 차단
    depth = 0;
    show(false);
    const files = (e.dataTransfer && e.dataTransfer.files) ? e.dataTransfer.files : [];
    addImagesFromFiles(files, dropLogicalPos(e));   // base null 이면 중앙 폴백
  });
}
