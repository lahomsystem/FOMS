/** 한 시트에 다 안 들어가는 그림을 새 시트로 나누고 되돌리기. */
import { guessNote, signature, skippedNote } from '../part/arrange';
import { arrange, type Arranged } from '../part/layout';
import type { Guess } from '../part/layout-groups';
import { plan as planSplit, type SplitPlan } from '../part/split';
import { markDirty } from './backup';
import { currentSheet, recordUndo, redoStack, sheetHistories, undoStack } from './history';
import { defaults } from './load';
import { newSheet } from './new-sheet';
import { guessedLabels, partArrangePlan, partFreshPlan, partItem, partPlace, selectOutside, type ArrangePlan } from './part-arrange';
import type { PartBatch } from './part-label';
import { refreshPartBadges } from './part-pick';
import { cloneForm } from './saved-shape';
import { deselect, rebuildAnno } from './selection';
import { wiz } from './state';
import { renderTabs, uniqueSheetName } from './tabs';
import { toast } from './toast';
import type { ImageObject, Sheet, SheetForm, UndoStep } from './types';

/** 되돌리기 한 번으로 거둘 나누기. */
interface SplitLink {
  /** 나누기 바로 앞에 남긴, 원래 시트의 되돌리기 사본. */
  snap: UndoStep;
  /** 옮긴 그림. */
  ids: string[];
  /** 만든 시트와 그때의 지문. */
  made: { id: string; sig: string }[];
}

/** 시트를 어떻게 나눌지. `room` 은 더 만들 수 있는 시트 수이고, 없으면 null 이다. */
export function partSplitPlan(s: Sheet, plan: ArrangePlan, room: number): SplitPlan | null {
  if (!(room > 0)) { return null; }
  return planSplit(plan.items, { area: plan.area, obstacles: plan.obstacles, reserve: plan.reserve },
    partFreshPlan(s), { maxSheets: room + 1 });
}

export let partSplitLinks: SplitLink[] = [];
/** 나누기를 막 되돌린 시트와 그때의 이력 맨 위. 그대로 Ctrl+Y 를 누르면 다시 나누는 길을 알린다. */
let partSplitGone: { id: string; top: UndoStep | undefined } | null = null;

/** 나누어 만들 시트의 양식. 손님 · 제품 같은 머리칸 글은 이어받고, 확인 표시와 쪽번호는 새로 시작한다.
    같은 발주를 두 번 적지 않게 발주 리스트는 비운다. */
export function splitForm(s: Sheet): SheetForm {
  const form = cloneForm(s.form), base = cloneForm(defaults);
  form.checks = base.checks;
  form.page_no = base.page_no;
  form.order_list_on = '';
  form.order_list = '';
  return form;
}

/** 나누기를 되돌리기 사본과 묶어 둔다. 그 사본으로 돌아가면 `partSplitUndone` 이 새 시트도 거둔다. */
export function linkSplit(snap: UndoStep, moved: string[], made: Sheet[]): void {
  partSplitLinks.push({ snap: snap, ids: moved, made: made.map(function (sh) { return { id: sh.id, sig: partSheetSig(sh) }; }) });
}

/** 새 시트를 지금 시트 바로 뒤에 만들어 그림을 옮기고, 시트마다 다시 배치한다. 되돌리기는 지금 시트에 한 번만 남긴다. */
export function splitPartSheets(s: Sheet, batch: PartBatch | null | undefined): void {
  const plan = partArrangePlan(s), split = partSplitPlan(s, plan, 10 - wiz.state.sheets.length);
  if (!split || split.sheets.length < 2) { toast('지금은 나눌 수 없어요 — [자동 배치]로 다시 해 보세요', undefined); return; }
  const fresh = partFreshPlan(s), form = splitForm(s), guess: Guess = {}, moved = split.sheets.slice(1).flat();
  const byId: Record<string, ImageObject> = {}, order: Record<string, number> = {};
  plan.items.forEach(function (it) { order[it.id] = it.order!; });
  (s.objects || []).forEach(function (o) { byId[o.id] = o as ImageObject; });   // 나누는 것은 모두 그림이다
  function place(sh: Sheet, res: Arranged): void { partPlace(sh, res); Object.assign(guess, res.guess); }
  recordUndo();
  const snap = undoStack[undoStack.length - 1]!;
  const made = split.sheets.slice(1).map(function (ids, k) {
    const sheet = newSheet(uniqueSheetName(s.name), form), objs = ids.map(function (id) { return byId[id]!; });
    sheet.objects = sheet.objects.concat(objs);
    place(sheet, arrange(objs.map(function (o) { return partItem(o, order); }), fresh.area, fresh.obstacles, { reserve: fresh.reserve }));
    wiz.state.sheets.splice(wiz.current + 1 + k, 0, sheet);
    return sheet;
  });
  s.objects = s.objects.filter(function (o) { return moved.indexOf(o.id) < 0; });
  const keep = partArrangePlan(s);
  place(s, arrange(keep.items, keep.area, keep.obstacles, { reserve: keep.reserve }));
  if (batch) { batch.arranged = signature(s.objects); }
  linkSplit(snap, moved, made);
  markDirty();
  deselect();
  renderTabs();
  rebuildAnno();
  refreshPartBadges();
  const out = selectOutside(plan);
  toast('그림 ' + moved.length + '장을 새 시트 ' + made.length + '장(' + made.map(function (sh) { return sh.name; }).join(' · ') +
    ')으로 옮겨 배치했어요 · 되돌리기: "' + s.name + '" 시트에서 Ctrl+Z' + skippedNote(plan.skipped, out) +
    guessNote(guessedLabels(guess, function (id) { return byId[id]; })), undefined);
}

/** 나누기로 생긴 시트면 그 나누기를 되돌릴 원래 시트. 그 시트의 이력에 나누기 전 사본이 없으면 null 이다. */
function partSplitSource(id: string): Sheet | null {
  const l = partSplitLinks.filter(function (one) { return one.made.some(function (m) { return m.id === id; }); }).pop();
  if (!l) { return null; }
  const src = wiz.state.sheets.find(function (sh) { return sh.id === l.snap.id; }), h = src && sheetHistories[src.id];
  return src && h && h.undo.indexOf(l.snap) >= 0 ? src : null;
}

/** 되돌리거나 다시 할 것이 없을 때, 나누기와 얽힌 시트면 까닭을 알린다. `redo` 는 Ctrl+Y 를 눌렀는지다. */
export function partSplitHint(redo: boolean): void {
  const cs = currentSheet(), src = cs && !redo ? partSplitSource(cs.id) : null;
  if (src) { toast('나누기로 생긴 시트예요 — 나누기를 되돌리려면 "' + src.name + '" 시트에서 Ctrl+Z', undefined); return; }
  const g = partSplitGone;
  if (redo && cs && g && g.id === cs.id && g.top === undoStack[undoStack.length - 1]) {
    toast('나누기는 다시 하기(Ctrl+Y)로 되살리지 않아요 — 다시 나누려면 위의 [자동 배치]를 눌러 주세요', undefined);
  }
}

/** 새 시트를 손댔는지 가리는 지문. 그림 자리 · 글자의 내용과 자리 · 양식 글 · 대기함에 넣은 첨부를 본다. */
export function partSheetSig(sh: Sheet): string {
  const marks = (sh.objects || []).filter(function (o) { return o.type !== 'image'; })
    .map(function (o) { return [o.id, o.type, o.x, o.y, (o.type === 'text' && o.text) || ''].join(','); }).join(';');
  return signature(sh.objects) + '|' + marks + '|' + JSON.stringify(sh.form || {}) + '|' + (sh.attachment_id || '');
}

/** 지금 시트가 나누기 전 사본으로 돌아왔으면 새 시트로 옮긴 그림을 거둔다. 되돌리기(`undo`)가 부른다.
    손대지 않은 새 시트는 지우고, 손댄 시트는 옮긴 그림만 빼고 이력을 비운다. 그 시트를 되돌려 그림이 또 생기지 않게 하려는 것이다.
    다시 하기도 비운다. 이 시트만 다시 나눈 상태로 가면 옮긴 그림이 어디에도 없게 된다. */
export function partSplitUndone(): void {
  const s = currentSheet(), kept: string[] = [];
  const hit = partSplitLinks.filter(function (l) { return l.snap === s; }).pop();
  partSplitLinks = partSplitLinks.filter(function (l) { return l.snap !== s; });
  if (!hit || !s) { return; }
  redoStack.length = 0;
  hit.made.forEach(function (m) {
    for (let i = wiz.state.sheets.length - 1; i >= 0; i--) {
      const sh = wiz.state.sheets[i]!;
      if (sh.id !== m.id) { continue; }
      if (partSheetSig(sh) === m.sig) {
        wiz.state.sheets.splice(i, 1);
        delete sheetHistories[sh.id];
        if (i < wiz.current) { wiz.current -= 1; }
      } else {
        sh.objects = (sh.objects || []).filter(function (o) { return hit.ids.indexOf(o.id) < 0; });
        sheetHistories[sh.id] = { undo: [], redo: [] };
        kept.push(sh.name);
      }
    }
  });
  renderTabs();
  partSplitGone = { id: s.id, top: undoStack[undoStack.length - 1] };
  toast('나누기를 되돌렸어요 — 옮긴 그림 ' + hit.ids.length + '장이 이 시트로 돌아왔어요' +
    (kept.length ? ' · 손댄 새 시트(' + kept.join(' · ') + ')는 남기고 옮긴 그림만 뺐어요' : '') + ' · 다시 나누려면 위의 [자동 배치]', undefined);
}
