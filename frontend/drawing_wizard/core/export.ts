/** 그림 파일로 내려받기. */
import { ensureDirPermission, exportAllToDirectory, pickDirThenExport, savedDirHandle } from './export-folder';
import { currentSheet } from './history';
import { customerName } from './load';
import { closeMenus } from './menus';
import { eachSheetToBlob, withExportMode } from './sheet-png';
import { wiz } from './state';
import { switchSheet } from './tabs';
import { toast } from './toast';
import type { Sheet } from './types';

function exportFilename(): string {
  return exportSheetFilename(currentSheet(), wiz.current);
}

/** 지금 시트를 PNG 로 내려받는다. */
export function exportPng(): void {
  closeMenus();
  if (!wiz.state.sheets.length) { toast('내보낼 도면이 없습니다.', undefined); return; }
  withExportMode().then(function (cv) {
    cv.toBlob(function (blob) {
      if (!blob) { toast('PNG 생성에 실패했습니다.', undefined); return; }
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = exportFilename();
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
      toast('PNG를 저장했습니다.', undefined);
    }, 'image/png');
  }).catch(function (err: Error | null) {
    console.warn('[dws] export png', err);
    toast('내보내기 실패: ' + ((err && err.message) || '알 수 없는 오류'), undefined);
  });
}

/** 파일 이름에 못 쓰는 글자를 뺀다. 남는 것이 없으면 '무제'다. */
function fsSafe(s: string | null | undefined): string {
  return String(s == null ? '' : s).replace(/[\\/:*?"<>|\n\r\t]/g, '').trim() || '무제';
}

/** 오늘 날짜를 네 자리로. 7월 8일이면 '0708' 이다. */
function todayMMDD(): string {
  const d = new Date();
  return ('0' + (d.getMonth() + 1)).slice(-2) + ('0' + d.getDate()).slice(-2);
}

/** 내려받는 파일 이름. '홍길동1.png' 처럼 고객 이름에 도면 번호를 붙인다. 번호는 쪽 번호가 숫자면 그것을,
    아니면 몇째 시트인지를 쓴다. 도면방으로 보낼 때와 같은 규칙이다. */
export function exportSheetFilename(sheet: Sheet | null | undefined, i: number): string {
  const form: Partial<Sheet['form']> = (sheet && sheet.form) || {};
  let pageNo = String(form.page_no == null ? '' : form.page_no).trim();
  if (!/^\d+$/.test(pageNo)) { pageNo = String(i + 1); }
  return fsSafe(customerName) + fsSafe(pageNo) + '.png';
}

/** 폴더 이름. '0708 홍길동' 처럼 오늘 날짜에 고객 이름을 붙인다. */
export function exportFolderName(): string {
  return todayMMDD() + ' ' + fsSafe(customerName);
}

/**
 * 모든 시트를 이 컴퓨터의 폴더에 저장한다. 기억해 둔 폴더가 있으면 바로 넣고, 없으면 고르는 창을 연다.
 * 폴더에 쓸 수 없는 브라우저면 하나씩 내려받는다.
 * 고르는 창과 권한 묻기는 단추를 누른 그 순간에만 열리므로, 다른 답을 기다린 뒤에 부르면 안 된다.
 */
export function exportAll(): void {
  closeMenus();
  if (!wiz.state.sheets.length) { toast('내보낼 도면이 없습니다.', undefined); return; }
  if (typeof window.showDirectoryPicker !== 'function') {
    exportAllFallbackDownloads();
    return;
  }
  if (!savedDirHandle) { pickDirThenExport(); return; }
  ensureDirPermission(savedDirHandle).then(function (ok) {
    if (ok) { exportAllToDirectory(savedDirHandle!); return; }
    toast('폴더 권한이 없어 다시 골라야 합니다.', undefined);
    pickDirThenExport();
  });
}

/** 폴더에 쓸 수 없는 브라우저에서 시트를 하나씩 내려받는다. */
function exportAllFallbackDownloads(): void {
  toast('이 브라우저는 폴더 저장을 지원하지 않습니다 — 개별 다운로드로 진행합니다.', undefined);
  const origIdx = wiz.current;
  eachSheetToBlob(function (blob, sheet, i) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = exportSheetFilename(sheet, i);
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  }, '개별 다운로드').then(function (res) {
    switchSheet(origIdx);
    toast('개별 다운로드 완료 · ' + res.ok + '/' + res.total + '개', undefined);
  });
}
