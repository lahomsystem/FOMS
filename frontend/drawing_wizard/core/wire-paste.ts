// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 붙여넣기 · 복사 · 잘라내기. */
import {
  copySelectedToClip,
  insertPlainText,
  insertStyledRuns,
  isOwnClip,
  pasteClipObjects,
  pastePlainTextAsObject,
  rememberStyledSelection,
  styledClip,
} from './clipboard';
import { syncEditable } from './form';
import { recordUndo } from './history';
import { addImagesFromFiles } from './image-add';
import { canSave } from './load';
import { deleteSelected } from './object-actions';
import { wiz } from './state';
import { editCtx, selectionInside } from './text-edit';

// 문서 레벨 붙여넣기: 폼 셀 편집 중이면 plain text, 텍스트 편집 중이면 기본, 아니면 클립보드 이미지 업로드
function onPaste(e) {
  if (!canSave) { return; }
  const ae = document.activeElement;
  if (ae && (ae.tagName === 'TEXTAREA' || ae.tagName === 'INPUT')) { return; }
  const cd = e.clipboardData || window.clipboardData;
  if (!cd) { return; }
  if (ae && ae.isContentEditable) {
    e.preventDefault();
    const ptext = cd.getData('text/plain');
    if (editCtx && ae === editCtx.area && styledClip && styledClip.text === ptext) {
      insertStyledRuns(styledClip.runs);   // 편집 중 복사한 글자 = 고른 색·굵기 그대로
    } else {
      insertPlainText(ptext);
    }
    if (ae.getAttribute && ae.getAttribute('data-dws-form-key')) {
      if (!ae._dwsPushed) { recordUndo(); ae._dwsPushed = true; }
      syncEditable(ae);
    }
    return;
  }
  const items = cd.items || [];
  const blobs = [];
  for (let i = 0; i < items.length; i++) {
    if (items[i].kind === 'file' && items[i].type && items[i].type.indexOf('image') === 0) {
      const blob = items[i].getAsFile();
      if (blob) { blobs.push(blob); }
    }
  }
  /* 일부 브라우저는 items 대신 files 만 채운다(복사 원본에 따라) — 폴백. */
  if (!blobs.length && cd.files && cd.files.length) {
    for (let j = 0; j < cd.files.length; j++) {
      const cf = cd.files[j];
      if (cf && cf.type && cf.type.indexOf('image') === 0) { blobs.push(cf); }
    }
  }
  if (isOwnClip(cd)) { e.preventDefault(); pasteClipObjects(); return; }
  if (blobs.length) { e.preventDefault(); addImagesFromFiles(blobs); return; }
  const ptxt = cd.getData('text/plain');
  if (ptxt && ptxt.trim()) { e.preventDefault(); pastePlainTextAsObject(ptxt); }
}

// 캔버스 객체 복사/잘라내기 — 글자 편집 중이거나 화면 글자를 드래그 선택했으면 브라우저 기본.
function onCopyCut(e, isCut) {
  if (editCtx && selectionInside(editCtx.area)) { rememberStyledSelection(); return; }
  if (!wiz.selectedIds.length) { return; }
  const ae = document.activeElement;
  if (ae && (ae.isContentEditable || ae.tagName === 'TEXTAREA' || ae.tagName === 'INPUT')) { return; }
  const sel = window.getSelection && window.getSelection();
  if (sel && !sel.isCollapsed && String(sel).trim()) { return; }
  const cd = e.clipboardData;
  if (!cd) { return; }
  if (!copySelectedToClip(cd)) { return; }
  e.preventDefault();
  if (isCut) { deleteSelected(); }
}
