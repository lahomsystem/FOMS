// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 한 시트에 다 안 들어가는 그림을 새 시트로 나누기. */
import { markDirty } from './backup';
import { currentSheet, recordUndo, redoStack, sheetHistories, undoStack } from './history';
import { defaults } from './load';
import { newSheet } from './new-sheet';
import { partArrangePlan, partFreshPlan, partItem, partPlace } from './part-arrange';
import { refreshPartBadges } from './part-pick';
import { cloneForm } from './saved-shape';
import { applySelection, deselect, nodeById, rebuildAnno } from './selection';
import { wiz } from './state';
import { renderTabs, uniqueSheetName } from './tabs';
import { toast } from './toast';

/** 시트 나누기 계획 — 첫 시트는 지금 시트 칸, 다음 시트부터는 새 시트 칸(최대 room 장 더). */
export function partSplitPlan(s, plan, room) {
  if (!window.FomsPartSplit || !(room > 0)) { return null; }
  return window.FomsPartSplit.plan(plan.items, { area: plan.area, obstacles: plan.obstacles, reserve: plan.reserve },
    partFreshPlan(s), { maxSheets: room + 1 });
}

export let partSplitLinks = []; // 시트 나누기 되돌리기 묶음 — [{ snap: 원래 시트 되돌리기 사본, ids: 옮긴 그림, made: [{ id, sig }] }]
let partSplitGone = null; // 나누기를 막 되돌린 시트 { id, top: 그때 이력 맨 위 } — 그대로 Ctrl+Y 를 누르면 다시 나누는 길을 알린다

/** 시트 나누기 — 계획대로 새 시트를 지금 시트 바로 뒤에 만들어 그림을 옮기고 시트마다 다시 배치한다.
    새 시트는 머리칸 글(손님·제품 등)을 이어받고 확인 표시·쪽번호는 새로 시작한다. 되돌리기는 지금 시트 이력에 한 번만
    남기고 새 시트와 묶어 둔다 — 그 사본으로 돌아가면(partSplitUndone) 새 시트의 그림도 거둬 두 시트에 겹치지 않는다.
    알림은 어느 시트에서 되돌리는지(시트 이름)와 그대로 둔 그림·짝 자리 짐작까지 applyPartArrangement 처럼 알린다. */
export function splitPartSheets(s, batch) {
  const A = window.FomsPartArrange, L = window.FomsPartLayout, plan = partArrangePlan(s);
  const split = partSplitPlan(s, plan, 10 - wiz.state.sheets.length);
  if (!split || split.sheets.length < 2) { toast('지금은 나눌 수 없어요 — [자동 배치]로 다시 해 보세요'); return; }
  let fresh = partFreshPlan(s), byId = {}, order = {}, moved = [], made = [], guess = {};
  const form = cloneForm(s.form), base = cloneForm(defaults);
  form.checks = base.checks;
  form.page_no = base.page_no;
  form.order_list_on = '';   // 발주 리스트는 나눈 새 시트로 옮기지 않는다(같은 발주를 두 번 적지 않게)
  form.order_list = '';
  plan.items.forEach(function (it) { order[it.id] = it.order; });
  (s.objects || []).forEach(function (o) { byId[o.id] = o; });
  function place(sh, res) { partPlace(sh, res); Object.keys(res.guess || {}).forEach(function (id) { guess[id] = res.guess[id]; }); }
  recordUndo();
  const snap = undoStack[undoStack.length - 1];
  split.sheets.slice(1).forEach(function (ids, k) {
    const sheet = newSheet(uniqueSheetName(s.name), form), objs = ids.map(function (id) { return byId[id]; });
    sheet.objects = sheet.objects.concat(objs);
    place(sheet, L.arrange(objs.map(function (o) { return partItem(o, order); }), fresh.area, fresh.obstacles, { reserve: fresh.reserve }));
    wiz.state.sheets.splice(wiz.current + 1 + k, 0, sheet);
    made.push(sheet);
    moved = moved.concat(ids);
  });
  s.objects = s.objects.filter(function (o) { return moved.indexOf(o.id) < 0; });
  const keep = partArrangePlan(s);
  place(s, L.arrange(keep.items, keep.area, keep.obstacles, { reserve: keep.reserve }));
  if (batch) { batch.arranged = A.signature(s.objects); }
  partSplitLinks.push({ snap: snap, ids: moved, made: made.map(function (sh) { return { id: sh.id, sig: partSheetSig(sh) }; }) });
  markDirty();
  deselect();
  renderTabs();
  rebuildAnno();
  refreshPartBadges();
  const out = plan.outside.filter(function (id) { return !!nodeById[id]; });   // 그대로 둔 그림이 테두리 밖이면 골라 보여 준다
  if (out.length) { wiz.selectedIds = out; applySelection(); }
  const guessed = Object.keys(guess).filter(function (id) { const o = byId[id]; return !!(o && o.part && o.part.src !== 'user'); });
  toast('그림 ' + moved.length + '장을 새 시트 ' + made.length + '장(' + made.map(function (sh) { return sh.name; }).join(' · ') +
    ')으로 옮겨 배치했어요 · 되돌리기: "' + s.name + '" 시트에서 Ctrl+Z' + A.skippedNote(plan.skipped, out.length) +
    A.guessNote(guessed.map(function (id) { return guess[id]; })));
}

/** 나누기로 생긴 시트 id → 나누기를 되돌릴 원래 시트(그 시트 이력에 나누기 전 사본이 아직 있을 때만, 없으면 null). */
function partSplitSource(id) {
  for (let i = partSplitLinks.length - 1; i >= 0; i--) {
    var l = partSplitLinks[i];
    if (!l.made.some(function (m) { return m.id === id; })) { continue; }
    const src = wiz.state.sheets.filter(function (sh) { return sh.id === l.snap.id; })[0], h = src && sheetHistories[src.id];
    return h && h.undo.indexOf(l.snap) >= 0 ? src : null;
  }
  return null;
}

/** 이력이 빈 채 Ctrl+Z(redo=false)·Ctrl+Y(redo=true)를 눌렀을 때 — 나누기와 얽힌 시트면 까닭을 알린다(실화면 V3: 새 시트의
    Ctrl+Z, 나누기를 되돌린 뒤의 Ctrl+Y·재실행 단추가 알림 없이 아무 일도 안 했다). 다른 때는 예전처럼 조용히 넘어간다. */
export function partSplitHint(redo) {
  const cs = currentSheet(), src = cs && !redo ? partSplitSource(cs.id) : null;
  if (src) { toast('나누기로 생긴 시트예요 — 나누기를 되돌리려면 "' + src.name + '" 시트에서 Ctrl+Z'); return; }
  const g = partSplitGone;
  if (redo && cs && g && g.id === cs.id && g.top === undoStack[undoStack.length - 1]) {
    toast('나누기는 다시 하기(Ctrl+Y)로 되살리지 않아요 — 다시 나누려면 위의 [자동 배치]를 눌러 주세요');
  }
}

/** 새 시트를 손댔는지 가리는 지문 — 그림 자리·글자(내용·자리)·머리칸 글·전달 대기함 첨부. */
export function partSheetSig(sh) {
  const marks = (sh.objects || []).filter(function (o) { return o.type !== 'image'; })
    .map(function (o) { return [o.id, o.type, o.x, o.y, o.text || ''].join(','); }).join(';');
  return window.FomsPartArrange.signature(sh.objects) + '|' + marks + '|' + JSON.stringify(sh.form || {}) + '|' + (sh.attachment_id || '');
}

/** 지금 시트가 나누기 전 되돌리기 사본으로 돌아왔으면(undo 가 부른다) 새 시트로 옮긴 그림을 거둔다 —
    손대지 않은 새 시트는 지우고, 손댄 시트는 옮긴 그림만 빼고 그 시트 이력을 비운다(그 시트 되돌리기로 그림이 다시 생기지 않게).
    다시 하기(Ctrl+Y)는 비운다 — 이 시트만 다시 나눈 상태로 돌아가면 옮긴 그림이 어디에도 없게 된다. */
export function partSplitUndone() {
  let s = currentSheet(), hit = null, kept = [];
  partSplitLinks = partSplitLinks.filter(function (l) { if (l.snap === s) { hit = l; } return l.snap !== s; });
  if (!hit) { return; }
  redoStack.length = 0;
  hit.made.forEach(function (m) {
    for (let i = wiz.state.sheets.length - 1; i >= 0; i--) {
      const sh = wiz.state.sheets[i];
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
  partSplitGone = { id: s.id, top: undoStack[undoStack.length - 1] };   // 이대로 Ctrl+Y 를 누르면 partSplitHint 가 알린다
  toast('나누기를 되돌렸어요 — 옮긴 그림 ' + hit.ids.length + '장이 이 시트로 돌아왔어요' +
    (kept.length ? ' · 손댄 새 시트(' + kept.join(' · ') + ')는 남기고 옮긴 그림만 뺐어요' : '') + ' · 다시 나누려면 위의 [자동 배치]');
}
