/** 고른 것과 글을 복사하고 붙여넣기. */
import { html, type Html } from '../../shell/html';
import { moveObjectBy } from './align';
import { markDirty } from './backup';
import { emitCore } from './core-events';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave } from './load';
import { colorOrDefault, loadPreferredTextSize, rid } from './rules';
import { applySelection, rebuildAnno, selectById, selectedObjects } from './selection';
import { wiz } from './state';
import { editCtx } from './text-edit';
import { extractRuns } from './text-runs';
import { toast } from './toast';
import type { SheetObject, TextObject, TextRun } from './types';

/* ---- 시트의 것 복사 · 붙여넣기 ----
   복사한 것은 이 화면이 들고 있고, 클립보드에는 표식과 글만 남긴다.
   붙여넣을 때 표식이 맞으면 들고 있던 것을 넣고, 아니면 밖에서 복사해 온 그림이나 글로 본다. */
const DWS_CLIP_MIME = 'application/x-foms-dws';
/** 복사해 둔 것. `pastes` 는 붙여넣은 횟수이고, 붙여넣을 때마다 조금씩 더 옆에 놓는 데 쓴다. */
let dwsClip: { tag: string; objs: SheetObject[]; pastes: number } | null = null;

function objPlainText(o: SheetObject): string {
  if (o.type !== 'text') { return ''; }
  if (o.runs && o.runs.length) { return o.runs.map(function (r) { return r.t || ''; }).join(''); }
  return String(o.text || '');
}

/** 고른 것을 복사한다. 고른 것이 없으면 거짓이다. */
export function copySelectedToClip(cd: DataTransfer): boolean {
  const objs = selectedObjects();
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

/** 클립보드에 든 것이 이 화면에서 복사한 것인지. */
export function isOwnClip(cd: DataTransfer): boolean {
  if (!dwsClip) { return false; }
  let tag = '';
  try { tag = cd.getData(DWS_CLIP_MIME) || ''; } catch (err) { tag = ''; }
  if (tag) { return tag === dwsClip.tag; }
  // 표식을 읽지 못하는 브라우저에서는 글이 복사할 때와 같은지로 가린다.
  const txt = cd.getData('text/plain') || '';
  const mine = dwsClip.objs.map(objPlainText).filter(function (s) { return s; }).join('\n') || dwsClip.tag;
  return txt === mine;
}

/** 베낀 그림에서 자동 배치가 놓은 자리(part.arr)를 지운다. 남겨 두면 옆으로 어긋난 만큼 사람이 옮긴 것으로 보여,
    다시 배치할 때 그 자리에 박힌다. */
export function freshCopy(o: SheetObject): SheetObject {
  if (o.type === 'image' && o.part && o.part.arr) { delete o.part.arr; }
  return o;
}

/** 베낀 그림이 생겼다고 알린다. 자동 배치 중이면 받은 쪽이 칸에 놓는다. */
export function emitCopiesAdded(ids: string[]): void {
  ids.forEach(function (id) { const o = findObj(id); if (o && o.type === 'image') { emitCore('added', { id: id }); } });
}

/** 복사해 둔 것을 지금 시트에 넣고 고른다. */
export function pasteClipObjects(): void {
  const cs = currentSheet();
  if (!canSave || !dwsClip || !cs) { return; }
  recordUndo();
  dwsClip.pastes += 1;
  const off = 20 * dwsClip.pastes;
  const ids: string[] = [];
  dwsClip.objs.forEach(function (src) {
    const o = freshCopy(JSON.parse(JSON.stringify(src)));
    o.id = rid('o-');
    delete o.locked;   // 베낀 것은 잠그지 않는다
    moveObjectBy(o, off, off);
    cs.objects.push(o);
    ids.push(o.id);
  });
  markDirty();
  rebuildAnno();
  wiz.selectedIds = ids;
  applySelection();
  emitCopiesAdded(ids);
}

/** 밖에서 복사해 온 글을 새 글로 올린다. */
export function pastePlainTextAsObject(text: string): void {
  text = String(text || '').replace(/\r\n?/g, '\n').replace(/\s+$/, '');
  if (!canSave || !text) { return; }
  const cs = currentSheet();
  if (!cs) { toast('제품을 선택해 도면을 먼저 시작하세요.', undefined); return; }
  recordUndo();
  const n = cs.objects.length;
  const o: TextObject = {
    id: rid('o-'), type: 'text', x: 340 + (n % 3) * 30, y: 95 + (n % 6) * 46, w: 1,
    text: text, size: loadPreferredTextSize(), color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
  };
  cs.objects.push(o);
  markDirty();
  rebuildAnno();
  selectById(o.id);
}

/* ---- 고치는 중인 글에 넣기 ---- */
/** 커서 자리에 모양 없는 글을 넣는다. */
export function insertPlainText(text: string): void {
  text = String(text || '');
  if (document.queryCommandSupported && document.queryCommandSupported('insertText')) {
    document.execCommand('insertText', false, text);
    return;
  }
  const sel = window.getSelection();
  if (!sel || !sel.rangeCount) { return; }
  const range = sel.getRangeAt(0);
  range.deleteContents();
  const node = document.createTextNode(text);
  range.insertNode(node);
  range.setStartAfter(node);
  range.collapse(true);
  sel.removeAllRanges();
  sel.addRange(range);
}

/** 글을 고치다 복사한 글과 그 모양. 클립보드에는 글만 남아서 따로 들고 있다.
    붙여넣을 때 클립보드의 글이 이것과 같으면 모양까지 넣는다. */
export let styledClip: { text: string; runs: TextRun[] } | null = null;

/** 지금 고른 글을 모양까지 들고 있는다. */
export function rememberStyledSelection(): void {
  styledClip = null;
  const sel = window.getSelection();
  if (!sel || !sel.rangeCount) { return; }
  const holder = document.createElement('div');
  holder.style.cssText = (editCtx as { area: HTMLElement } | null)!.area.style.cssText;
  // 색을 입힌 글의 안쪽만 고르면 색이 딸려 오지 않아, 고른 자리의 색과 굵기를 바깥에 입혀 둔다.
  const anc = sel.getRangeAt(0).commonAncestorContainer;
  const cs = window.getComputedStyle((anc.nodeType === 1 ? anc : anc.parentNode) as Element);
  holder.style.color = cs.color; holder.style.fontWeight = cs.fontWeight;
  holder.style.position = 'fixed'; holder.style.left = '-9999px'; holder.style.top = '0';
  holder.appendChild(sel.getRangeAt(0).cloneContents());
  document.body.appendChild(holder);
  const runs = extractRuns(holder);
  document.body.removeChild(holder);
  styledClip = { text: String(sel), runs: runs };
}

/** 조각 하나를 커서 자리에 넣을 모양으로 바꾼다. */
function runHtml(r: TextRun): Html {
  if (r.t === '\n') { return html`<br>`; }
  const lines = r.t.split('\n').map(function (line, i) { return i ? html`<br>${line}` : html`${line}`; });
  return html`<span style="color:${colorOrDefault(r.c)};font-weight:${r.b ? '700' : '400'}">${lines}</span>`;
}

/** 커서 자리에 모양까지 넣는다. */
export function insertStyledRuns(runs: TextRun[]): void {
  try { document.execCommand('insertHTML', false, html`${runs.map(runHtml)}`.text); } catch (_) { insertPlainText(runs.map(function (r) { return r.t; }).join('')); }
}
