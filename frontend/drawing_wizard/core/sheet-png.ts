/** 시트를 그림 파일로 굽고 전달 대기함에 넣기. */
import { drop } from '../frame/toast';
import { queueFailToast, queuedToast, sheetSig, tagSig } from '../save/status';
import { succeeded, type Reply } from './answer';
import { API_BASE, HTML2CANVAS_SRC, ORDER_ID, STAGE_H, STAGE_W, root } from './config';
import { emitCore } from './core-events';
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
import type { Sheet } from './types';

/** 다른 화면과 라이브러리가 전역에 둔 이름. 이 파일에서 쓰는 만큼만 적는다. */
const page = window as unknown as {
  /** 화면을 그림으로 찍는 라이브러리. 처음 찍을 때 싣는다. */
  html2canvas?: (el: HTMLElement, options: { scale: number; backgroundColor: string; useCORS: boolean; logging: boolean }) => Promise<HTMLCanvasElement>;
};

/** 여러 시트를 구운 결과. `fail` 은 굽지 못한 시트의 이름이다. */
export interface SheetsResult { ok: number; fail: string[]; total: number }

let _html2canvasPromise: Promise<void> | null = null;

/** 그림 찍는 라이브러리를 처음 쓸 때 한 번만 싣는다. 싣지 못했으면 다음에 다시 해 본다. */
function ensureHtml2canvas(): Promise<void> {
  if (typeof page.html2canvas === 'function') { return Promise.resolve(); }
  if (_html2canvasPromise) { return _html2canvasPromise; }
  _html2canvasPromise = new Promise<void>(function (resolve, reject) {
    const s = document.createElement('script');
    s.src = HTML2CANVAS_SRC;
    s.integrity = 'sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H';
    s.crossOrigin = 'anonymous';
    s.async = true;
    s.onload = function () {
      if (typeof page.html2canvas === 'function') { resolve(); }
      else { _html2canvasPromise = null; reject(new Error('html2canvas loaded but global missing')); }
    };
    s.onerror = function () { _html2canvasPromise = null; reject(new Error('html2canvas load failed')); };
    document.head.appendChild(s);
  });
  return _html2canvasPromise;
}

function canvasToPngBlob(cv: HTMLCanvasElement): Promise<Blob> {
  return new Promise(function (resolve, reject) {
    cv.toBlob(function (blob) {
      if (blob) { resolve(blob); } else { reject(new Error('PNG 생성 실패')); }
    }, 'image/png');
  });
}

/** 구운 그림을 전달 대기함에 넣는다. 같은 시트의 예전 그림은 서버가 바꿔 넣는다. 넣지 못하면 예외를 낸다. */
export function postSheetPngBlob(blob: Blob, sheet: Sheet, sig: string): Promise<true> {
  const fd = new FormData();
  fd.append('file', blob, sheetPngFilename(sheet));
  fd.append('sheet_id', String((sheet && sheet.id) || ''));
  fd.append('sheet_name', String((sheet && sheet.name) || ''));
  if (sig) { fd.append('sig', tagSig(sig)); }   // 다시 연 창이 '넣은 뒤 고쳤나'를 이 지문으로 안다
  return jsonFetch(API_BASE + '/drawing-wizard/sheet-png', { method: 'POST', body: fd }).then(function (r: Reply): true {
    if (succeeded(r) && r.data.data) { return true; }
    console.warn('[dws] sheet-png', r.status, r.data);
    throw new Error('sheet-png 저장 실패');
  });
}

/** 화면에 떠 있는 시트를 구워 전달 대기함에 넣는다. 영업에게 전달하는 일은 따로 한다. */
function pushSheetPng(sheet: Sheet, sig: string): Promise<true> {
  return withExportMode().then(canvasToPngBlob).then(function (blob) {
    return postSheetPngBlob(blob, sheet, sig);
  });
}

/** [저장]한 시트의 그림을 전달 대기함에 넣고 이름으로 알린다. 저장하는 사이 다른 시트로 옮겼으면 찍지 않는다.
    화면에 떠 있는 것을 찍기 때문에, 다른 시트의 그림이 이 시트의 전달본으로 들어가게 된다. */
export function saveSheetPng(sheet: Sheet | null | undefined): Promise<boolean> {
  const name = (sheet && sheet.name) || '도면';
  const cs = currentSheet();
  if (!sheet || !cs || cs.id !== sheet.id) {
    els.saveBtn.disabled = false;
    toast(queueFailToast(name) +
      ' — 저장하는 사이 다른 시트로 옮겼어요. 그 시트에서 [저장]을 다시 눌러 주세요.', { error: true });
    return Promise.resolve(false);
  }
  const sig = sheetSig(cs);   // 되돌리기로 시트가 새 것으로 바뀌었어도 화면에 그려진 것은 `cs` 다
  return pushSheetPng(sheet, sig).then(function () {
    els.saveBtn.disabled = false;
    noteQueued(sheet, sig);
    toast(queuedToast(name));
    return true;
  }, function (err: unknown) {
    els.saveBtn.disabled = false;
    console.warn('[dws] sheet-png export', err);
    toast(queueFailToast(name), { error: true, retry: function () { save(); } });
    return false;
  });
}

const IMG_SETTLE_MS = 4000; // 시트의 그림이 다 뜨기를 기다리는 시간

/** 시트의 그림이 모두 뜰 때까지 기다린다. 시트를 옮기자마자 찍으면 아직 안 뜬 그림이 빈 칸으로 나온다. */
function waitForSheetImages(timeoutMs: number): Promise<void> {
  return new Promise(function (resolve) {
    if (!konvaLayer) { resolve(); return; }
    const imgNodes: Konva.Image[] = [];
    konvaLayer.find<Konva.Image>('.anno').forEach(function (n) {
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
 * 시트를 하나씩 띄워 그림으로 굽고 `handler` 에 넘긴다. 한 시트가 실패해도 나머지는 계속한다.
 * `label` 은 진행 알림의 앞 글이고, `onlyIds` 를 주면 그 시트만 굽는다. 보던 시트로 돌아가는 일은 부른 쪽이 한다.
 */
export function eachSheetToBlob(
  handler: (blob: Blob, sheet: Sheet, index: number) => unknown, label: string, onlyIds?: string[],
): Promise<SheetsResult> {
  const picked = wiz.state.sheets.map(function (_s, i) { return i; }).filter(function (i) {
    return !onlyIds || onlyIds.indexOf(wiz.state.sheets[i]!.id) >= 0;
  });
  const total = picked.length;
  let okCount = 0;
  const failNames: string[] = [];
  let chain: Promise<void> = Promise.resolve();
  picked.forEach(function (i, n) {
    chain = chain.then(function () {
      toast(label + ' ' + (n + 1) + '/' + total + ' 처리 중…', { key: 'sheet-batch' });   // `key` 가 같으면 떠 있는 알림을 고쳐 쓴다
      switchSheet(i);
      return waitForSheetImages(IMG_SETTLE_MS)
        .then(withExportMode)
        .then(canvasToPngBlob)
        .then(function (blob) { return handler(blob, wiz.state.sheets[i]!, i); })
        .then(function () { okCount += 1; }, function (err: unknown) {
          console.warn('[dws] eachSheetToBlob', i, err);
          failNames.push((wiz.state.sheets[i] && wiz.state.sheets[i].name) || ('시트 ' + (i + 1)));
        });
    });
  });
  return chain.then(function () {
    drop('sheet-batch');   // 마무리 알림이 뜨기 전에 진행 알림을 닫는다
    return { ok: okCount, fail: failNames, total: total };
  });
}

function sheetPngFilename(sheet: Sheet): string {
  const safe = function (s: string) { return String(s || '').replace(/[\\/:*?"<>|\n\r]/g, '_').trim() || '무제'; };
  return '도면_' + safe(customerName) + '_' + ORDER_ID + '_' + safe((sheet || {}).name) + '.png';
}

/** 적고 있던 글을 마치고 칸에서 나온다. */
export function finishTyping(): void {
  if (commitActiveEdit) { commitActiveEdit(); }
  const field = document.activeElement as HTMLElement | null;
  if (field && field.blur) { field.blur(); }
}

/** 지금 시트를 두 배 크기의 그림 한 장으로 만든다. 양식을 먼저 찍고 그 위에 그림판을 얹는다. */
export function withExportMode(): Promise<HTMLCanvasElement> {
  finishTyping();
  const prevZoom = zoom;
  deselect();
  emitCore('export'); // 조금 뒤로 미룬 그리기를 지금 끝내게 한다
  root!.classList.add('dws-exporting');
  setZoom(1);
  els.anno.style.visibility = 'hidden';
  function restore() {
    els.anno.style.visibility = '';
    root!.classList.remove('dws-exporting');
    setZoom(prevZoom);
  }
  return ensureHtml2canvas().then(function () {
    return page.html2canvas!(els.stage, { scale: 2, backgroundColor: '#ffffff', useCORS: true, logging: false });
  }).then(function (formCanvas) {
    const out = document.createElement('canvas');
    out.width = STAGE_W * 2;
    out.height = STAGE_H * 2;
    const ctx = out.getContext('2d')!;
    ctx.drawImage(formCanvas, 0, 0, out.width, out.height);
    const annoCanvas = konvaStage!.toCanvas({ pixelRatio: 2 });
    ctx.drawImage(annoCanvas, 0, 0, out.width, out.height);
    restore();
    return out;
  }).catch(function (err: unknown) {
    restore();
    throw err;
  });
}
