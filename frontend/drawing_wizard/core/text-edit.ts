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
import type { AnnoNode, TextAlign, TextObject, TextRun } from './types';

/** 고치고 있는 글. 크기와 정렬은 마칠 때 시트에 적는다. */
export interface EditContext {
  id: string;
  /** 글 위에 겹쳐 놓은, 바로 적을 수 있는 칸. */
  area: HTMLElement;
  isNew: boolean;
  size: number;
  align: TextAlign;
  /** 라벨만 있는 자재 자리표를 연 것인지. */
  placeholder: boolean;
}

export let editingTextarea: HTMLElement | null = null; // 고치는 칸. 고치는 중이 아니면 null
export let editCtx: EditContext | null = null;
export let commitActiveEdit: (() => void) | null = null; // 고치던 글을 바로 마친다. 저장하거나 판을 누를 때 부른다

export let textJustOpenedUntil = 0; // 이때까지는 판을 눌러도 방금 연 칸을 닫지 않는다

/** 고른 글을 바꾼다. 색이나 굵기를 바꾸면 글 전체가 한 모양이 된다. */
export function updateSelectedText(patch: Partial<Pick<TextObject, 'size' | 'color' | 'bold' | 'align'>>): void {
  const o = findObj(wiz.selected);
  if (!o || o.type !== 'text') { return; }
  recordUndo();
  Object.assign(o, patch);
  if (('color' in patch) || ('bold' in patch)) { delete o.runs; }
  markDirty();
  rebuildAnno();
  selectById(o.id);
}

/** 그 자리에 빈 글을 놓고 바로 적게 한다. */
export function createTextAt(x: number, y: number): void {
  const sheet = currentSheet();
  if (!canSave || !sheet) { return; }
  recordUndo();
  const o: TextObject = {
    id: rid('o-'), type: 'text', x: Math.round(x), y: Math.round(y), w: 1,
    text: '', size: loadPreferredTextSize(), color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
  };
  sheet.objects.push(o);
  markDirty();
  rebuildAnno();
  selectById(o.id);
  startEditText(nodeById[o.id], true);
}

/* ---- 고치는 칸 ---- */

/** 글을 줄마다 넣고 사이에 <br> 을 둔다. 빈 줄에는 <br> 만 있다. */
function appendLines(area: HTMLElement, text: string, nodeOf: (line: string) => Node): void {
  text.split('\n').forEach(function (line, i) {
    if (i > 0) { area.appendChild(document.createElement('br')); }
    if (line !== '') { area.appendChild(nodeOf(line)); }
  });
}

/** 고치기 전의 글을 칸에 넣는다. 적은 글이 태그로 읽히지 않게 글자로만 넣는다. */
function fillOverlay(area: HTMLElement, o: TextObject): void {
  if (!o.runs || !o.runs.length) {
    appendLines(area, String(o.text || ''), function (line) { return document.createTextNode(line); });
    return;
  }
  o.runs.forEach(function (r) {
    appendLines(area, String(r.t), function (line) {
      const span = document.createElement('span');
      span.style.color = colorOrDefault(r.c);
      span.style.fontWeight = r.b ? '700' : '400';
      span.textContent = line;
      return span;
    });
  });
}

/** 글 노드 위에 꼭 맞게 겹칠 칸을 만든다. */
function makeOverlay(node: AnnoNode, o: TextObject, size: number, align: TextAlign): HTMLElement {
  const annoRect = els.anno.getBoundingClientRect();
  const pos = node.absolutePosition();
  const width = Math.max(40, num(o.w, 40) * zoom) + 'px';
  const area = document.createElement('div');
  area.className = 'dws-text-overlay';
  area.setAttribute('contenteditable', 'true');
  area.setAttribute('spellcheck', 'false');
  area.style.left = (annoRect.left + pos.x * zoom) + 'px';
  area.style.top = (annoRect.top + pos.y * zoom) + 'px';
  if (o.autoWidth === false) {   // 정한 폭에서 줄을 바꾼다
    area.style.width = width;
    area.style.whiteSpace = 'pre-wrap';
  } else {   // 글에 맞춰 폭이 늘어난다
    area.style.minWidth = width;
    area.style.whiteSpace = 'pre';
  }
  area.style.fontSize = (size * zoom) + 'px';
  area.style.fontFamily = ANNO_FONT;
  area.style.fontWeight = o.bold ? '700' : '400';
  area.style.color = colorOrDefault(o.color);
  area.style.textAlign = align;
  fillOverlay(area, o);
  return area;
}

/* ---- 커서와 고른 자리 ---- */

function selectRange(range: Range): void {
  const sel = window.getSelection()!;
  sel.removeAllRanges();
  sel.addRange(range);
}

/** 커서를 라벨 아랫줄에 둔다. 맨 끝의 <br> 앞은 아직 라벨과 같은 줄이라, 하나 더 붙이고 그 사이에 둔다.
    글을 읽을 때 마지막 <br> 은 세지 않으므로 글은 달라지지 않는다. */
function caretToEnd(area: HTMLElement): void {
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
  selectRange(range);
}

export function selectAllIn(area: HTMLElement): void {
  const range = document.createRange();
  range.selectNodeContents(area);
  selectRange(range);
}

/** 칸 안에서 글을 일부라도 골랐는지. 커서만 있으면 거짓이다. */
export function selectionInside(area: HTMLElement): boolean {
  const sel = window.getSelection();
  if (!sel || sel.rangeCount === 0 || sel.isCollapsed) { return false; }
  return area.contains(sel.anchorNode) && area.contains(sel.focusNode);
}

/* ---- 고치기 시작과 끝 ---- */

function textOf(runs: TextRun[]): string { return runs.map(function (r) { return r.t; }).join(''); }

function editContext(node: AnnoNode, o: TextObject, isNew: boolean): EditContext {
  const size = sizeOrDefault(o.size);
  const align = (o.align === 'center') ? 'center' : 'left';
  return { id: o.id, area: makeOverlay(node, o, size, align), isNew: isNew, size: size, align: align, placeholder: !isNew && isPresetPlaceholder(o) };
}

/** 글 위에 칸을 겹쳐 고치기 시작한다. `caretEnd` 면 커서를 끝에 두고, 아니면 글을 모두 고른다. */
export function startEditText(node: AnnoNode | null | undefined, isNew?: boolean, caretEnd?: boolean): void {
  if (!canSave || !node) { return; }
  if (commitActiveEdit) { commitActiveEdit(); }
  const o = findObj(node.getAttr('objId'));
  if (!o || o.type !== 'text') { return; }
  if (!isNew) { recordUndo(); }

  transformer!.nodes([]);
  hideMiniToolbar();
  node.hide();
  konvaLayer!.batchDraw();

  const ctx = editContext(node, o, !!isNew);
  const area = ctx.area;
  document.body.appendChild(area);
  editingTextarea = area;
  editCtx = ctx;
  textJustOpenedUntil = Date.now() + 450;

  try { document.execCommand('styleWithCSS', false, 'true'); } catch (_) { /* 모르는 브라우저에서는 그냥 둔다 */ }
  showEditToolbar();
  area.focus();
  if (caretEnd) { caretToEnd(area); } else { selectAllIn(area); }
  const commit = function () { commitEdit(ctx, node); };
  commitActiveEdit = commit;
  listenToOverlay(ctx, commit);
}

function listenToOverlay(ctx: EditContext, commit: () => void): void {
  const area = ctx.area;
  const originalText = textOf(extractRuns(area));
  area.addEventListener('blur', function (e) {
    if (e.relatedTarget && els.mt && els.mt.contains(e.relatedTarget as Node)) { return; }   // 도구 줄을 쓰는 동안은 계속 고친다
    commit();
  });
  area.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { e.preventDefault(); commit(); return; }
    if (e.key === 'Delete' && ctx.placeholder && textOf(extractRuns(area)) === originalText) {   // 손대지 않은 자리표는 통째로 지운다
      e.preventDefault(); area.textContent = ''; commit(); return;
    }
    // Enter 는 고치기를 마치고 Shift+Enter 는 줄을 바꾼다. 한글을 조합하던 Enter(229)는 글자를 마치는 것이라 건드리지 않는다.
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      e.preventDefault(); area.blur();
    }
  });
  area.addEventListener('input', function () { positionEditToolbar(); });
}

/** 고치기를 마치고 시트에 적는다. 빈 글이면 지운다. */
function commitEdit(ctx: EditContext, node: AnnoNode): void {
  if (editCtx !== ctx) { return; }   // 칸을 치울 때 초점이 빠지며 한 번 더 불린다
  editingTextarea = null;
  editCtx = null;
  commitActiveEdit = null;
  hideEditToolbar();
  const raw = extractRuns(ctx.area);
  ctx.area.remove();
  const o = findObj(ctx.id);
  if (!o || o.type !== 'text') { node.destroy(); konvaLayer!.batchDraw(); return; }
  if (textOf(raw).trim() === '') { removeEmptied(ctx.id); return; }
  writeEdited(o, ctx, raw);
  markDirty();
  rebuildAnno();
  if (wiz.selected === ctx.id) { selectById(ctx.id); }
  else { konvaLayer!.batchDraw(); }
}

function removeEmptied(id: string): void {
  const wasSelected = (wiz.selected === id);
  removeObject(id);
  if (wasSelected) { deselect(); }
  markDirty();
}

/** 적은 글과 모양을 시트의 것에 옮긴다. 모양이 하나뿐이면 조각을 두지 않는다. */
function writeEdited(o: TextObject, ctx: EditContext, raw: TextRun[]): void {
  o.size = ctx.size;
  o.align = ctx.align;
  const runs = sanitizeRuns(raw);
  if (runs) { o.runs = runs; } else { delete o.runs; }
  o.text = textOf(runs || raw);
  const style = runs ? runs[0] : firstStyleRun(raw);
  if (style) { o.color = style.c; o.bold = style.b; }
}
