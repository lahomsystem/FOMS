// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 고른 것을 복사하고 붙여넣기. */
import { moveObjectBy } from './align';
import { markDirty } from './backup';
import { emitCore } from './core-events';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave } from './load';
import { colorOrDefault, loadPreferredTextSize, rid } from './rules';
import { applySelection, rebuildAnno, selectById } from './selection';
import { wiz } from './state';
import { editCtx } from './text-edit';
import { extractRuns } from './text-runs';
import { toast } from './toast';

/* ---- 객체 복사 / 붙여넣기 ------------------------------------------------
   Ctrl+C/X 는 선택 객체를 깊은 복제해 내부 클립보드(dwsClip)에 담고, 시스템 클립보드에는
   전용 MIME 표식(+텍스트 객체면 글자)을 쓴다. Ctrl+V 때 표식이 같으면 내부 객체를 새 id 로
   붙여넣고(시트가 달라도 가능), 아니면 외부 이미지 업로드 / 외부 글자 → 새 텍스트 객체. */
const DWS_CLIP_MIME = 'application/x-foms-dws';
let dwsClip = null; // { tag, objs:[...], pastes:n }

function objPlainText(o) {
  if (!o || o.type !== 'text') { return ''; }
  if (o.runs && o.runs.length) { return o.runs.map(function (r) { return r.t || ''; }).join(''); }
  return String(o.text || '');
}

export function copySelectedToClip(cd) {
  const objs = wiz.selectedIds.map(findObj).filter(Boolean);
  if (!objs.length) { return false; }
  const tag = rid('clip-');
  dwsClip = { tag: tag, objs: JSON.parse(JSON.stringify(objs)), pastes: 0 };
  try {
    cd.setData(DWS_CLIP_MIME, tag);
    const txt = objs.map(objPlainText).filter(function (s) { return s; }).join('\n');
    cd.setData('text/plain', txt || tag);
  } catch (err) { console.warn('[dws] clipboard write', err); }
  return true;
}

export function isOwnClip(cd) {
  if (!dwsClip) { return false; }
  let tag = '';
  try { tag = cd.getData(DWS_CLIP_MIME) || ''; } catch (err) { tag = ''; }
  if (tag) { return tag === dwsClip.tag; }
  /* 커스텀 MIME 을 못 읽는 브라우저 폴백: 텍스트가 복사 당시와 같으면 내부 붙여넣기. */
  const txt = cd.getData('text/plain') || '';
  const mine = dwsClip.objs.map(objPlainText).filter(function (s) { return s; }).join('\n') || dwsClip.tag;
  return txt === mine;
}

/** 그림 사본은 새로 올린 그림처럼 — 자동 배치 자리(part.arr)를 지운다. 남기면 어긋나게 놓은 사본이 처음부터 '손으로 옮긴
    고정' 그림이 되어 V2 다시 배치가 그 자리에 남겼다(스테이징 주문 4385, 2026-10-27). */
export function freshCopy(o) {
  if (o.type === 'image' && o.part && o.part.arr) { delete o.part.arr; }
  return o;
}

/** 붙여넣기 · 복제로 생긴 그림 사본 — V2 자동 배치 모드면 칸에 놓는다(v2-shell added 사건). */
export function emitCopiesAdded(ids) {
  ids.forEach(function (id) { const o = findObj(id); if (o && o.type === 'image') { emitCore('added', { id: id }); } });
}

export function pasteClipObjects() {
  if (!canSave || !dwsClip || !currentSheet()) { return; }
  recordUndo();
  dwsClip.pastes += 1;
  const off = 20 * dwsClip.pastes;
  const ids = [];
  dwsClip.objs.forEach(function (src) {
    const o = freshCopy(JSON.parse(JSON.stringify(src)));
    o.id = rid('o-');
    delete o.locked;   // 붙여넣은 사본은 잠금 없이 시작
    moveObjectBy(o, off, off);
    currentSheet().objects.push(o);
    ids.push(o.id);
  });
  markDirty();
  rebuildAnno();
  wiz.selectedIds = ids;
  applySelection();
  emitCopiesAdded(ids);
}

export function pastePlainTextAsObject(text) {
  text = String(text || '').replace(/\r\n?/g, '\n').replace(/\s+$/, '');
  if (!canSave || !text) { return; }
  if (!currentSheet()) { toast('제품을 선택해 도면을 먼저 시작하세요.'); return; }
  recordUndo();
  const n = currentSheet().objects.length;
  const o = {
    id: rid('o-'), type: 'text', x: 340 + (n % 3) * 30, y: 95 + (n % 6) * 46, w: 1,
    text: text, size: loadPreferredTextSize(), color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
  };
  currentSheet().objects.push(o);
  markDirty();
  rebuildAnno();
  selectById(o.id);
}

/* ========================================================================
 * [8] init (전역 배선)
 * ====================================================================== */
export function insertPlainText(text) {
  text = String(text || '');
  if (document.queryCommandSupported && document.queryCommandSupported('insertText')) {
    document.execCommand('insertText', false, text);
    return;
  }
  const sel = window.getSelection();
  if (!sel.rangeCount) { return; }
  const range = sel.getRangeAt(0);
  range.deleteContents();
  const node = document.createTextNode(text);
  range.insertNode(node);
  range.setStartAfter(node);
  range.collapse(true);
  sel.removeAllRanges();
  sel.addRange(range);
}

/* 글자 편집 중 복사한 조각의 색·굵기 — 브라우저 클립보드엔 글자만 남으므로 따로 기억한다.
   붙여넣을 때 클립보드 글자가 같으면 이 런으로 넣는다(다르면 바깥에서 복사한 글 = 플레인). */
export let styledClip = null;

export function rememberStyledSelection() {
  styledClip = null;
  const sel = window.getSelection();
  if (!sel || !sel.rangeCount) { return; }
  const holder = document.createElement('div');
  holder.style.cssText = editCtx.area.style.cssText;
  // 색 조각 안쪽만 고르면 복사본에 감싼 span 이 안 딸려 온다 → 고른 자리의 실제 색·굵기를 바깥 틀에 입힌다.
  const anc = sel.getRangeAt(0).commonAncestorContainer;
  const cs = window.getComputedStyle(anc.nodeType === 1 ? anc : anc.parentNode);
  holder.style.color = cs.color; holder.style.fontWeight = cs.fontWeight;
  holder.style.position = 'fixed'; holder.style.left = '-9999px'; holder.style.top = '0';
  holder.appendChild(sel.getRangeAt(0).cloneContents());
  document.body.appendChild(holder);
  const runs = extractRuns(holder);
  document.body.removeChild(holder);
  styledClip = { text: String(sel), runs: runs };
}

export function insertStyledRuns(runs) {
  const esc = function (s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'); };
  const html = runs.map(function (r) {
    if (r.t === '\n') { return '<br>'; }
    return '<span style="color:' + colorOrDefault(r.c) + ';font-weight:' + (r.b ? '700' : '400') + '">' +
      esc(r.t).replace(/\n/g, '<br>') + '</span>';
  }).join('');
  try { document.execCommand('insertHTML', false, html); } catch (_) { insertPlainText(runs.map(function (r) { return r.t; }).join('')); }
}
