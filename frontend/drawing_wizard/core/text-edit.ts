// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 그림 판의 글을 제자리에서 고치기. */
import { markDirty } from './backup';
import { ANNO_FONT } from './config';
import { hideEditToolbar, positionEditToolbar, showEditToolbar } from './edit-toolbar';
import { els } from './els';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave } from './load';
import { zoom } from './menus';
import { hideMiniToolbar } from './mini-toolbar';
import { isPresetPlaceholder } from './new-sheet';
import { removeObject } from './object-actions';
import { colorOrDefault, loadPreferredTextSize, num, rid, sizeOrDefault } from './rules';
import { deselect, nodeById, rebuildAnno, selectById } from './selection';
import { konvaLayer, transformer } from './stage';
import { wiz } from './state';
import { extractRuns, firstStyleRun, sanitizeRuns } from './text-runs';

export let editingTextarea = null; // 활성 텍스트 오버레이(있으면 편집 중; contenteditable div)
export let editCtx = null; // 리치 편집 컨텍스트 {id, area, isNew, size, align}
export let commitActiveEdit = null; // 활성 편집 즉시 커밋 훅(stage down/save/export 공용)

export let textJustOpenedUntil = 0; // 새 텍스트 오버레이 보호창 — 직후 stage down의 handler-blur 방지

export function updateSelectedText(patch) {
  const o = findObj(wiz.selected);
  if (!o || o.type !== 'text') { return; }
  recordUndo();
  Object.keys(patch).forEach(function (k) { o[k] = patch[k]; });
  // 선택-모드에서 단색 색/굵기 적용 = 박스 전체 통일 → 런 평탄화(부분 색은 편집모드에서).
  if (('color' in patch) || ('bold' in patch)) { delete o.runs; }
  markDirty();
  rebuildAnno();
  selectById(o.id);
}

/* ---- 텍스트 생성 / 인라인 편집 ------------------------------------------ */
export function createTextAt(x, y) {
  if (!canSave || !currentSheet()) { return; }
  recordUndo();
  const o = {
    id: rid('o-'), type: 'text', x: Math.round(x), y: Math.round(y), w: 1,
    text: '', size: loadPreferredTextSize(), color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
  };
  currentSheet().objects.push(o);
  markDirty();
  rebuildAnno();
  selectById(o.id);
  startEditText(nodeById[o.id], true);
}

/** 오버레이 초기 콘텐츠 주입: runs → span 시퀀스, 없으면 플레인. textContent 만(XSS 안전). */
function fillOverlay(area, o) {
  area.textContent = '';
  if (o.runs && o.runs.length) {
    o.runs.forEach(function (r) {
      const parts = String(r.t).split('\n');
      for (let i = 0; i < parts.length; i++) {
        if (i > 0) { area.appendChild(document.createElement('br')); }
        if (parts[i] !== '') {
          const span = document.createElement('span');
          span.style.color = colorOrDefault(r.c);
          span.style.fontWeight = r.b ? '700' : '400';
          span.textContent = parts[i];   // 사용자 문자열은 textContent 로만 삽입
          area.appendChild(span);
        }
      }
    });
  } else {
    const lines = String(o.text || '').split('\n');
    for (let j = 0; j < lines.length; j++) {
      if (j > 0) { area.appendChild(document.createElement('br')); }
      if (lines[j] !== '') { area.appendChild(document.createTextNode(lines[j])); }
    }
  }
}

/* ---- 리치 편집: 선택/스타일 적용 --------------------------------------- */
/** 커서를 라벨 아랫줄(새 빈 줄)에 둔다. 끝의 filler <br> 앞에 커서를 두면 라벨과 같은 줄이 되므로
    <br> 를 하나 더 붙이고 그 사이에 둔다(extractRuns 는 마지막 filler <br> 를 무시 → 원문 불변). */
function caretToEnd(area) {
  const range = document.createRange();
  const last = area.lastChild;
  if (last && last.nodeName === 'BR') {
    const br = document.createElement('br');
    area.appendChild(br);
    range.setStartBefore(br);
    range.collapse(true);
  } else {
    range.selectNodeContents(area);
    range.collapse(false);
  }
  const sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
}

export function selectAllIn(area) {
  const range = document.createRange();
  range.selectNodeContents(area);
  const sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
}

/** 오버레이 내부에 비collapsed 선택이 있으면 true(부분 적용 대상). */
export function selectionInside(area) {
  const sel = window.getSelection();
  if (!sel || sel.rangeCount === 0 || sel.isCollapsed) { return false; }
  return area.contains(sel.anchorNode) && area.contains(sel.focusNode);
}

/** contenteditable 오버레이 인라인 편집 → blur/Esc 커밋. 커밋 시 DOM→런 추출. */
export function startEditText(node, isNew, caretEnd) {
  if (!canSave || !node) { return; }
  if (commitActiveEdit) { commitActiveEdit(); }
  const o = findObj(node.getAttr('objId'));
  if (!o) { return; }
  if (!isNew) { recordUndo(); }

  transformer.nodes([]);
  hideMiniToolbar();
  node.hide();
  konvaLayer.batchDraw();

  const annoRect = els.anno.getBoundingClientRect();
  const pos = node.absolutePosition();
  const size = sizeOrDefault(o.size);
  const align = (o.align === 'center') ? 'center' : 'left';
  const area = document.createElement('div');
  area.className = 'dws-text-overlay';
  area.setAttribute('contenteditable', 'true');
  area.setAttribute('spellcheck', 'false');
  area.style.left = (annoRect.left + pos.x * zoom) + 'px';
  area.style.top = (annoRect.top + pos.y * zoom) + 'px';
  if (o.autoWidth === false) {
    // fixed: 지정 폭에서 줄바꿈(렌더 word-wrap 과 정합).
    area.style.width = Math.max(40, num(o.w, 40) * zoom) + 'px';
    area.style.whiteSpace = 'pre-wrap';
  } else {
    // auto: 내용에 맞춰 hug(자동 줄바꿈 없음, 명시 개행만). CSS 기본 white-space:pre.
    area.style.minWidth = Math.max(40, num(o.w, 40) * zoom) + 'px';
    area.style.whiteSpace = 'pre';
  }
  area.style.fontSize = (size * zoom) + 'px';
  area.style.fontFamily = ANNO_FONT;
  area.style.fontWeight = o.bold ? '700' : '400';
  area.style.color = colorOrDefault(o.color);
  area.style.textAlign = align;
  fillOverlay(area, o);
  document.body.appendChild(area);
  editingTextarea = area;
  const placeholder = !isNew && isPresetPlaceholder(o);
  editCtx = { id: o.id, area: area, isNew: !!isNew, size: size, align: align, placeholder: placeholder };
  textJustOpenedUntil = Date.now() + 450;   // 보호창: 직후 stage down의 handler-blur 방지(2중 방어)

  try { document.execCommand('styleWithCSS', false, true); } catch (_) { /* noop */ }
  showEditToolbar();
  area.focus();
  if (caretEnd) { caretToEnd(area); } else { selectAllIn(area); }
  const originalText = extractRuns(area).map(function (r) { return r.t; }).join('');

  let done = false;
  function commit() {
    if (done) { return; }
    done = true;
    const ctxSize = editCtx ? editCtx.size : size;
    const ctxAlign = editCtx ? editCtx.align : align;
    editingTextarea = null;
    editCtx = null;
    commitActiveEdit = null;
    hideEditToolbar();
    const raw = extractRuns(area);
    if (area.parentNode) { area.parentNode.removeChild(area); }
    const cur = findObj(o.id);
    if (!cur) { node.destroy(); konvaLayer.batchDraw(); return; }
    const text = raw.map(function (r) { return r.t; }).join('');
    if (text.trim() === '') {
      const wasSelected = (wiz.selected === o.id);
      removeObject(o.id);
      if (wasSelected) { deselect(); }
      markDirty();
      return;
    }
    cur.size = ctxSize;
    cur.align = ctxAlign;
    const runs = sanitizeRuns(raw);
    if (runs) {
      cur.runs = runs;
      cur.text = runs.map(function (r) { return r.t; }).join('');
      cur.color = runs[0].c; cur.bold = !!runs[0].b;
    } else {
      delete cur.runs;
      cur.text = text;
      const fv = firstStyleRun(raw);
      if (fv) { cur.color = fv.c; cur.bold = fv.b; }
    }
    markDirty();
    rebuildAnno();
    if (wiz.selected === o.id) { selectById(o.id); }
    else { konvaLayer.batchDraw(); }
  }
  commitActiveEdit = commit;

  area.addEventListener('blur', function (e) {
    // 미니바(크기 select 등)로 포커스 이동 = 편집 유지(커밋 아님). 그 외 바깥 = 커밋.
    if (e.relatedTarget && els.mt && els.mt.contains(e.relatedTarget)) { return; }
    commit();
  });
  area.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { e.preventDefault(); commit(); return; }
    // 손대지 않은 프리셋 자리표에서 Delete = 그 프리셋 통째 삭제(빈 텍스트 커밋 = 객체 제거).
    if (e.key === 'Delete' && placeholder && extractRuns(area).map(function (r) { return r.t; }).join('') === originalText) {
      e.preventDefault(); area.textContent = ''; commit(); return;
    }
    /* Enter = 편집 끝(포토샵 — 빈 곳 클릭과 같음), Shift+Enter = 줄바꿈.
       한글 조합 중 Enter(isComposing/229)는 조합 확정이라 건드리지 않는다. */
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      e.preventDefault(); area.blur();
    }
  });
  area.addEventListener('input', function () { positionEditToolbar(); });
}
