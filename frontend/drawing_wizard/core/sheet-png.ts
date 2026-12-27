// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 시트를 그림 파일로 굽고 전달 대기함에 넣기. */
import { API_BASE, HTML2CANVAS_SRC, ORDER_ID, STAGE_H, STAGE_W, root } from './config';
import { els } from './els';
import { currentSheet } from './history';
import { customerName } from './load';
import { setZoom, zoom } from './menus';
import { noteQueued } from './pending';
import { save } from './save';
import { deselect } from './selection';
import { jsonFetch } from './server';
import { konvaLayer, konvaStage } from './stage';
import { wiz } from './state';
import { switchSheet } from './tabs';
import { commitActiveEdit } from './text-edit';
import { toast } from './toast';

let _html2canvasPromise = null;

/** html2canvas lazy-load (image-export.js 패턴 복제, perf guard G2). */
function ensureHtml2canvas() {
  if (typeof window.html2canvas === 'function') { return Promise.resolve(); }
  if (_html2canvasPromise) { return _html2canvasPromise; }
  _html2canvasPromise = new Promise(function (resolve, reject) {
    const s = document.createElement('script');
    s.src = HTML2CANVAS_SRC;
    s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
    s.crossOrigin = 'anonymous';
    s.async = true;
    s.onload = function () {
      if (typeof window.html2canvas === 'function') { resolve(); }
      else { _html2canvasPromise = null; reject(new Error('html2canvas loaded but global missing')); }
    };
    s.onerror = function () { _html2canvasPromise = null; reject(new Error('html2canvas load failed')); };
    document.head.appendChild(s);
  });
  return _html2canvasPromise;
}

/** 합성 canvas → PNG blob(Promise). 실패 시 reject. */
function canvasToPngBlob(cv) {
  return new Promise(function (resolve, reject) {
    cv.toBlob(function (blob) {
      if (blob) { resolve(blob); } else { reject(new Error('PNG 생성 실패')); }
    }, 'image/png');
  });
}

/** PNG blob 을 '전달 대기함'(sheet-png)에 POST. 성공 시 true, 실패 시 throw(집계·재시도 판단은 호출측). */
export function postSheetPngBlob(blob, sheet, sig) {
  const fd = new FormData();
  fd.append('file', blob, sheetPngFilename(sheet));
  fd.append('sheet_id', String((sheet && sheet.id) || ''));
  fd.append('sheet_name', String((sheet && sheet.name) || ''));
  if (sig && window.FomsSaveStatus) { fd.append('sig', window.FomsSaveStatus.tagSig(sig)); }   // 넣을 때 그림 지문(다시 연 창의 기준)
  return jsonFetch(API_BASE + '/drawing-wizard/sheet-png', { method: 'POST', body: fd }).then(function (r) {
    if (r.status === 200 && r.data && r.data.success && r.data.data) { return true; }
    console.warn('[dws] sheet-png', r.status, r.data);
    throw new Error('sheet-png 저장 실패');
  });
}

/**
 * 현재 DOM 이 반영하는 시트를 PNG 로 합성해 '전달 대기함'(structured_data.drawing_wizard.pending)에
 * 보관한다(주문 '도면' 탭 저장 아님 — 담당자 전달은 도면 작업실의 일괄 전송이 담당).
 * 같은 시트(sheet_id) 재저장 시 서버가 구 PNG를 교체한다. 추가 PUT은 하지 않는다(단일·일괄 저장 공용).
 * @param {Object} sheet 저장 시점의 시트(비동기 동안 참조 고정)
 * @param {string} [sig] 넣을 때의 그림 지문(전달 대기함 항목에 함께 남긴다)
 * @returns {Promise<true>} 실패 시 reject
 */
function pushSheetPng(sheet, sig) {
  return withExportMode().then(canvasToPngBlob).then(function (blob) {
    return postSheetPngBlob(blob, sheet, sig);
  });
}

/** [저장] 뒤 지금 시트 그림을 전달 대기함에 넣고, 어느 시트를 넣었는지 이름으로 알린다(save-status.js 글).
    저장 요청 사이에 다른 시트로 옮겼으면 화면 그림이 그 시트가 아니라 찍지 않는다 — 다른 시트 그림이
    이 시트 전달본으로 들어가는 것을 막는다. 넣을 때의 그림 지문을 적어 두어 칩이 '넣은 뒤 고침'을 안다. */
export function saveSheetPng(sheet) {
  const SS = window.FomsSaveStatus;
  const name = (sheet && sheet.name) || '도면';
  const cs = currentSheet();
  if (!sheet || !cs || cs.id !== sheet.id) {
    els.saveBtn.disabled = false;
    toast((SS ? SS.queueFailToast(name) : '전달 대기함에 넣지 못했어요') +
      ' — 저장하는 사이 다른 시트로 옮겼어요. 그 시트에서 [저장]을 다시 눌러 주세요.', { error: true });
    return Promise.resolve(false);
  }
  const sig = SS ? SS.sheetSig(cs) : '';   // 화면에 그려진 시트(되돌리기로 객체가 바뀌어도 그림은 cs 다)
  return pushSheetPng(sheet, sig).then(function () {
    els.saveBtn.disabled = false;
    noteQueued(sheet, sig);
    toast(SS ? SS.queuedToast(name) : '전달 대기함에 넣었어요');
    return true;
  }, function (err) {
    els.saveBtn.disabled = false;
    console.warn('[dws] sheet-png export', err);
    toast(SS ? SS.queueFailToast(name) : '전달 대기함에 넣지 못했어요', { error: true, retry: function () { save(); } });
    return false;
  });
}

const IMG_SETTLE_MS = 4000;

/** 현재 시트의 Konva 이미지 노드가 모두 로드될 때까지(또는 timeout) 대기한다.
    시트 전환 직후 이미지가 아직 로드 중이면 합성 PNG 가 빈 프레임이 되므로 배치 렌더 정합용. */
function waitForSheetImages(timeoutMs) {
  return new Promise(function (resolve) {
    if (!konvaLayer) { resolve(); return; }
    const imgNodes = [];
    konvaLayer.find('.anno').forEach(function (n) {
      if (n.getAttr('annoType') === 'image') { imgNodes.push(n); }
    });
    if (!imgNodes.length) { resolve(); return; }
    const deadline = Date.now() + (timeoutMs || IMG_SETTLE_MS);
    (function poll() {
      const pending = imgNodes.some(function (n) { return !n.image(); });
      if (!pending || Date.now() >= deadline) { resolve(); return; }
      setTimeout(poll, 60);
    })();
  });
}

/**
 * 모든 시트를 순차로 PNG blob 으로 렌더하며 handler(blob, sheet, i)를 호출한다.
 * 각 시트: switchSheet → 이미지 로드 대기 → withExportMode → PNG blob → handler(Promise 가능).
 * 개별 시트 실패는 스킵·집계(전체 중단 없음). 원 시트 복귀는 호출측 책임.
 * @param {function} handler (blob, sheet, index) → Promise|void
 * @param {string} label 진행 토스트 접두어("일괄 저장" 등)
 * @returns {Promise<{ok:number, fail:string[], total:number}>}
 */
export function eachSheetToBlob(handler, label, onlyIds) {
  const picked = wiz.state.sheets.map(function (s, i) { return i; }).filter(function (i) {
    return !onlyIds || onlyIds.indexOf(wiz.state.sheets[i].id) >= 0;   // onlyIds = 저장 창이 고른 시트만(설계서 2026-11-06 §2.2)
  });
  const total = picked.length;
  let okCount = 0;
  const failNames = [];
  let chain = Promise.resolve();
  picked.forEach(function (i, n) {
    chain = chain.then(function () {
      toast(label + ' ' + (n + 1) + '/' + total + ' 처리 중…', { key: 'sheet-batch' });   // 진행 알림은 하나를 고쳐 쓴다(시트마다 쌓이지 않게)
      switchSheet(i);
      return waitForSheetImages(IMG_SETTLE_MS)
        .then(withExportMode)
        .then(canvasToPngBlob)
        .then(function (blob) { return handler(blob, wiz.state.sheets[i], i); })
        .then(function () { okCount += 1; }, function (err) {
          console.warn('[dws] eachSheetToBlob', i, err);
          failNames.push((wiz.state.sheets[i] && wiz.state.sheets[i].name) || ('시트 ' + (i + 1)));
        });
    });
  });
  return chain.then(function () {
    if (window.FomsWizardToast) { window.FomsWizardToast.drop('sheet-batch'); }   // 마무리 알림이 뜨기 전에 진행 알림을 닫는다
    return { ok: okCount, fail: failNames, total: total };
  });
}

/* ========================================================================
 * [7] export / transfer
 * ====================================================================== */
function sheetPngFilename(sheet) {
  const safe = function (s) { return String(s || '').replace(/[\\/:*?"<>|\n\r]/g, '_').trim() || '무제'; };
  return '도면_' + safe(customerName) + '_' + ORDER_ID + '_' + safe((sheet || {}).name) + '.png';
}

/**
 * 내보내기 합성(§3.5): 폼(html2canvas scale=2) + Konva(toCanvas pixelRatio=2)를
 * 오프스크린 2956x2080 캔버스에 순서대로 draw → 합성 canvas 반환.
 */
export function withExportMode() {
  if (commitActiveEdit) { commitActiveEdit(); }
  if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
  const prevZoom = zoom;
  deselect();
  root.classList.add('dws-exporting');
  setZoom(1);
  els.anno.style.visibility = 'hidden';
  function restore() {
    els.anno.style.visibility = '';
    root.classList.remove('dws-exporting');
    setZoom(prevZoom);
  }
  return ensureHtml2canvas().then(function () {
    return window.html2canvas(els.stage, { scale: 2, backgroundColor: '#ffffff', useCORS: true, logging: false });
  }).then(function (formCanvas) {
    const out = document.createElement('canvas');
    out.width = STAGE_W * 2;
    out.height = STAGE_H * 2;
    const ctx = out.getContext('2d');
    ctx.drawImage(formCanvas, 0, 0, out.width, out.height);
    const annoCanvas = konvaStage.toCanvas({ pixelRatio: 2 });
    ctx.drawImage(annoCanvas, 0, 0, out.width, out.height);
    restore();
    return out;
  }).catch(function (err) {
    restore();
    throw err;
  });
}
