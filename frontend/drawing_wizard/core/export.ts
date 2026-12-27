// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 그림 파일로 내려받기. */
import { ensureDirPermission, exportAllToDirectory, pickDirThenExport, savedDirHandle } from './export-folder';
import { currentSheet } from './history';
import { customerName } from './load';
import { closeMenus } from './menus';
import { eachSheetToBlob, withExportMode } from './sheet-png';
import { wiz } from './state';
import { switchSheet } from './tabs';
import { toast } from './toast';

/** 단일 PNG 내보내기 파일명 — 일괄 내보내기와 같은 `고객명+도면 번호.png`. */
function exportFilename() {
  return exportSheetFilename(currentSheet(), wiz.current);
}

function exportPng() {
  closeMenus();
  if (!wiz.state.sheets.length) { toast('내보낼 도면이 없습니다.'); return; }
  withExportMode().then(function (cv) {
    cv.toBlob(function (blob) {
      if (!blob) { toast('PNG 생성에 실패했습니다.'); return; }
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = exportFilename();
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
      toast('PNG를 저장했습니다.');
    }, 'image/png');
  }).catch(function (err) {
    console.warn('[dws] export png', err);
    toast('내보내기 실패: ' + ((err && err.message) || '알 수 없는 오류'));
  });
}

/** 파일/폴더명 안전화: `/\:*?"<>|` 및 제어문자 제거·trim, 빈 값은 '무제'. */
function fsSafe(s) {
  return String(s == null ? '' : s).replace(/[\\/:*?"<>|\n\r\t]/g, '').trim() || '무제';
}

/** 오늘 날짜 MMDD(예: 7월 8일 → "0708"). 폴더명 접두에 사용. */
function todayMMDD() {
  const d = new Date();
  return ('0' + (d.getMonth() + 1)).slice(-2) + ('0' + d.getDate()).slice(-2);
}

/** 내보내기 파일명: 고객명+도면 번호(예 `이시영1.png`). 도면 번호=page_no 가 숫자일 때 그 값,
    아니면(제품 1개 주문의 '-'·빈 값) 순번+1 — 도면방 PUSH 와 같은 규칙.
    .png 확장자 필수 — 없으면 Windows 가 PNG 로 인식 못 함(탐색기는 알려진 확장자를 기본 숨김). */
export function exportSheetFilename(sheet, i) {
  const form = (sheet && sheet.form) || {};
  let pageNo = String(form.page_no == null ? '' : form.page_no).trim();
  if (!/^\d+$/.test(pageNo)) { pageNo = String(i + 1); }
  return fsSafe(customerName) + fsSafe(pageNo) + '.png';
}

/** 일괄 내보내기 폴더명: `MMDD 고객이름`(오늘 날짜 + 1칸 공백 + 고객이름). */
export function exportFolderName() {
  return todayMMDD() + ' ' + fsSafe(customerName);
}

/**
 * 일괄 내보내기(X-3): 모든 시트 PNG 를 로컬 폴더에 저장.
 * 기억된 폴더가 있으면 권한만 확인하고 바로 저장, 없으면 폴더 선택창을 연다.
 * File System Access API 미지원이면 개별 다운로드로 폴백.
 * 선택창·권한 요청은 사용자 제스처(버튼 클릭) 안에서 동기 진입해야 하므로 여기서 시작한다.
 */
function exportAll() {
  closeMenus();
  if (!wiz.state.sheets.length) { toast('내보낼 도면이 없습니다.'); return; }
  if (typeof window.showDirectoryPicker !== 'function') {
    exportAllFallbackDownloads();
    return;
  }
  if (!savedDirHandle) { pickDirThenExport(); return; }
  ensureDirPermission(savedDirHandle).then(function (ok) {
    if (ok) { exportAllToDirectory(savedDirHandle); return; }
    toast('폴더 권한이 없어 다시 골라야 합니다.');
    pickDirThenExport();
  });
}

/** 미지원 브라우저 폴백: 각 시트 PNG 를 같은 파일명 규칙으로 개별 다운로드(폴더 없음). */
function exportAllFallbackDownloads() {
  toast('이 브라우저는 폴더 저장을 지원하지 않습니다 — 개별 다운로드로 진행합니다.');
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
    toast('개별 다운로드 완료 · ' + res.ok + '/' + res.total + '개');
  });
}
