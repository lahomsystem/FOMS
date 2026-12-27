// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 고른 그림을 표시하고 다시 그리기. */
import { hideAlignToolbar, showAlignToolbar } from './align';
import { emitCore } from './core-events';
import { passthroughToForm } from './form';
import { currentSheet, findObj } from './history';
import { canSave } from './load';
import { hideLogoPopup } from './logo';
import { hideMiniToolbar, imageRatioLock, showMiniToolbar } from './mini-toolbar';
import { buildNode } from './nodes';
import { isLockedNode } from './object-actions';
import { markPartSelectAll, refreshPartBadges } from './part-pick';
import { num } from './rules';
import { konvaLayer, pointerLogical, transformer } from './stage';
import { wiz } from './state';
import { annoMode } from './tool-mode';

export let nodeById = {}; // objId → Konva 노드

/** state.objects → Konva 노드 전체 재구성. */
export function rebuildAnno() {
  if (!konvaLayer) { return; }
  if (window.FomsBomPanel) { window.FomsBomPanel.sync(); }   // 자재표 계산 칸: 시트가 바뀌면 다시 맞춰 보기
  if (window.FomsPartBadges) { window.FomsPartBadges.refresh(); }   // 그림 이름 딱지: 다음 그림 틀에 새 노드로 다시 맞춘다
  transformer.nodes([]);
  konvaLayer.find('.anno').forEach(function (n) { n.destroy(); });
  nodeById = {};
  const cs = currentSheet();
  if (!cs) { konvaLayer.batchDraw(); return; }   // 빈 상태: 주석 없음
  (cs.objects || []).forEach(function (o) {
    const node = buildNode(o);
    if (node) { konvaLayer.add(node); nodeById[o.id] = node; }
  });
  konvaLayer.find('.anno').forEach(function (n) { n.draggable(canSave && annoMode === 'select' && !isLockedNode(n)); });
  transformer.moveToTop();
  konvaLayer.batchDraw();
  // 다중 선택 복원: 아직 존재하는 노드만 유지, 하나라도 남으면 applySelection, 전부 사라졌으면 해제.
  const restored = wiz.selectedIds.filter(function (id) { return !!nodeById[id]; });
  if (restored.length) { wiz.selectedIds = restored; applySelection(); }
  else if (wiz.selectedIds.length) { deselect(); }
  emitCore('render');
}

/* ---- 선택 / 미니툴바 ----------------------------------------------------
   selectedIds(배열)가 SSOT. selected(단일 id)는 primary=마지막 선택으로 파생(단일 경로 호환).
   applySelection() 이 transformer 노드/앵커/그룹드래그 + 미니툴바/정렬툴바 노출을 일괄 동기. */
export function isMultiSelect() { return wiz.selectedIds.length > 1; }

export function selectedNodes() {
  const out = [];
  for (let i = 0; i < wiz.selectedIds.length; i++) {
    const n = nodeById[wiz.selectedIds[i]];
    if (n) { out.push(n); }
  }
  return out;
}

export function selectSingle(id) {
  if (!nodeById[id]) { deselect(); return; }
  wiz.selectedIds = [id];
  applySelection();
}

export function toggleInSelection(id) {
  if (!nodeById[id]) { return; }
  const i = wiz.selectedIds.indexOf(id);
  if (i === -1) { wiz.selectedIds = wiz.selectedIds.concat([id]); }
  else { wiz.selectedIds = wiz.selectedIds.slice(0, i).concat(wiz.selectedIds.slice(i + 1)); }
  applySelection();
}

/* 단일 선택 공개 진입점(기존 호출부 호환): 항상 단일 선택으로 설정. */
export function selectById(id) { selectSingle(id); }

/** selectedIds → transformer/툴바 동기(단일=미니툴바, 다중=정렬툴바+그룹드래그). */
export function applySelection() {
  const nodes = selectedNodes();
  if (nodes.length !== wiz.selectedIds.length) {
    // 사라진 노드 정리(rebuild 등)
    wiz.selectedIds = nodes.map(function (n) { return n.getAttr('objId'); });
  }
  wiz.selected = wiz.selectedIds.length ? wiz.selectedIds[wiz.selectedIds.length - 1] : null;
  refreshPartBadges();   // 하나만 고른 그림의 딱지는 숨긴다(미니 막대가 같은 글 — part-badges.js soloId)
  if (!transformer) { return; }
  if (!nodes.length) {
    transformer.shouldOverdrawWholeArea(false);
    transformer.nodes([]);
    hideMiniToolbar();
    hideAlignToolbar();
    hideLogoPopup();
    if (konvaLayer) { konvaLayer.batchDraw(); }
    return;
  }
  if (nodes.length === 1) {
    const node = nodes[0];
    const t = node.getAttr('annoType');
    const o = findObj(node.getAttr('objId'));
    const isRich = (t === 'text' && o && o.runs && o.runs.length);
    transformer.shouldOverdrawWholeArea(false);
    transformer.keepRatio(t === 'image' ? imageRatioLock : false);
    // 런 텍스트는 이동·회전만(리사이즈 앵커 비활성) — 단색 텍스트/도형은 코너 앵커 유지.
    const lockedOne = isLockedNode(node);
    transformer.enabledAnchors((isRich || lockedOne) ? [] : ['top-left', 'top-right', 'bottom-left', 'bottom-right']);
    transformer.rotateEnabled(!lockedOne);   // 잠금 = 변형 불가(선택은 잠금 해제용으로 허용)
    transformer.nodes([node]);
    transformer.moveToTop();
    hideAlignToolbar();
    showMiniToolbar(node);
  } else {
    // 다중: 그룹 bbox 영역 드래그=함께 이동, 코너 앵커=그룹 리사이즈/회전.
    // (런 텍스트 포함 시 리사이즈는 richWidth 로 되돌아감 — 이동/정렬은 정상. 문서화된 한계.)
    const anyLocked = nodes.some(isLockedNode);   // 잠금 포함 다중 선택 = 그룹 이동·변형 금지
    transformer.shouldOverdrawWholeArea(!anyLocked);
    transformer.keepRatio(false);
    transformer.enabledAnchors(anyLocked ? [] : ['top-left', 'top-right', 'bottom-left', 'bottom-right']);
    transformer.rotateEnabled(!anyLocked);
    transformer.nodes(nodes);
    transformer.moveToTop();
    hideMiniToolbar();
    showAlignToolbar();
  }
  konvaLayer.batchDraw();
}

export function deselect() {
  wiz.selectedIds = [];
  wiz.selected = null;
  refreshPartBadges();   // 숨겼던 딱지를 다시 보인다(part-badges.js soloId)
  if (transformer) { transformer.shouldOverdrawWholeArea(false); transformer.nodes([]); }
  hideMiniToolbar();
  hideAlignToolbar();
  hideLogoPopup();
  if (konvaLayer) { konvaLayer.batchDraw(); }
}

export function reselect(ids) {
  rebuildAnno();
  wiz.selectedIds = ids.filter(function (id) { return !!nodeById[id]; });
  applySelection();
}

/* ---- 포토샵식 단축키 A 보조 함수 ---------------------------------------- */
/** Ctrl+A: 현재 시트의 주석 객체 전부를 다중 선택. */
export function selectAllOnSheet() {
  const cs = currentSheet();
  if (!cs) { return; }
  const ids = (cs.objects || []).map(function (o) { return o.id; }).filter(function (id) { return !!nodeById[id]; });
  if (!ids.length) { deselect(); return; }
  wiz.selectedIds = ids;
  applySelection();
  markPartSelectAll();   // 이 전체 선택 그대로면 숫자키로 종류를 한꺼번에 바꾸지 않는다(partDigitBlocked)
}

/** 빈 캔버스 드래그=러버밴드 박스로 교차 객체 다중 선택. 순수 클릭(이동<4px)=기존 해제+폼 투과.
   Shift/Ctrl/Cmd 드래그는 기존 선택에 합집합으로 추가. */
export function startMarqueeSelect(e) {
  const devt = e.evt;
  const startLogical = pointerLogical(devt);
  const startX = num(devt.clientX), startY = num(devt.clientY);
  const additive = !!(devt.shiftKey || devt.ctrlKey || devt.metaKey);
  let moved = false;
  let rect = null;
  function ensureRect() {
    if (rect) { return; }
    rect = new Konva.Rect({
      x: startLogical.x, y: startLogical.y, width: 0, height: 0,
      fill: 'rgba(28,98,214,0.08)', stroke: '#1c62d6', strokeWidth: 1,
      dash: [4, 3], name: 'anno-marquee', listening: false
    });
    konvaLayer.add(rect);
    transformer.moveToTop();
  }
  function move(nativeEvt) {
    if (!moved) {
      if (Math.abs(num(nativeEvt.clientX) - startX) < 4 && Math.abs(num(nativeEvt.clientY) - startY) < 4) { return; }
      moved = true;
      if (devt.preventDefault) { devt.preventDefault(); }   // 네이티브 텍스트 선택 억제
      ensureRect();
    }
    if (nativeEvt.preventDefault) { nativeEvt.preventDefault(); }
    const p = pointerLogical(nativeEvt);
    const x = Math.min(startLogical.x, p.x), y = Math.min(startLogical.y, p.y);
    const w = Math.abs(p.x - startLogical.x), h = Math.abs(p.y - startLogical.y);
    rect.setAttrs({ x: x, y: y, width: w, height: h });
    konvaLayer.batchDraw();
  }
  function up(nativeEvt) {
    window.removeEventListener('mousemove', move, true);
    window.removeEventListener('mouseup', up, true);
    if (!moved) {
      // 순수 클릭: 기존 동작(선택 해제 + 폼 투과)
      deselect();
      passthroughToForm(nativeEvt);
      return;
    }
    const box = { x: rect.x(), y: rect.y(), w: rect.width(), h: rect.height() };
    rect.destroy();
    rect = null;
    konvaLayer.batchDraw();
    const hits = marqueeHits(box);
    if (additive) {
      const merged = wiz.selectedIds.slice();
      hits.forEach(function (id) { if (merged.indexOf(id) === -1) { merged.push(id); } });
      wiz.selectedIds = merged;
    } else {
      wiz.selectedIds = hits;
    }
    applySelection();
  }
  window.addEventListener('mousemove', move, true);
  window.addEventListener('mouseup', up, true);
}

/** 러버밴드 박스(논리 좌표)와 AABB 교차하는 객체 id 목록. */
function marqueeHits(box) {
  const out = [];
  const objs = (currentSheet() && currentSheet().objects) || [];
  objs.forEach(function (o) {
    const n = nodeById[o.id];
    if (!n || o.locked) { return; }   // 잠금 객체는 러버밴드로 선택되지 않는다
    const r = n.getClientRect();
    if (r.x < box.x + box.w && r.x + r.width > box.x && r.y < box.y + box.h && r.y + r.height > box.y) {
      out.push(o.id);
    }
  });
  return out;
}
