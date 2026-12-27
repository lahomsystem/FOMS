// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 자재표 계산 칸을 열고 닫기. */
import { markDirty } from './backup';
import { STAGE_W } from './config';
import { els } from './els';
import { currentSheet } from './history';
import { canSave, products } from './load';
import { fitZoom, setZoom, zoom } from './menus';
import { isFiniteNum } from './rules';
import { toggleProducts } from './side-lists';
import { toast } from './toast';

/** 자재표 계산 칸(bom-panel.js, 설계서 §3.6) 연결 — 스크립트가 없으면 앱바 단추를 숨긴다. */
function initBomPanel() {
  const btn = document.getElementById('dws-btn-calc');
  const host = document.getElementById('dws-calc');
  const ok = !!(window.FomsBomPanel && host && window.FomsBomPanel.init({
    host: host,
    button: btn,
    getSheet: currentSheet,
    getProduct: function (s) { return (s && isFiniteNum(s.product_index)) ? (products[s.product_index] || null) : null; },
    canSave: function () { return canSave; },
    onChange: markDirty,
    toast: toast,
    onOpenChange: onBomPanelOpenChange
  }));
  if (!ok && btn) { btn.hidden = true; }
}

/* 계산 칸 열기·닫기 갈고리(보고서 2026-10-25 큼-2 · 실화면 QA): 칸을 연 뒤 시트 오른쪽이 칸에 가리면
   화면 폭과 상관없이 폭을 맞추고, 맞춤만으로 80% 아래로 줄면 왼쪽 제품 목록도 접는다(판단은
   FomsBomPanel.roomPlan — 1920 은 목록을 두고 89%, 1366 은 접고 64%). 닫으면 접기 전 열림 상태와 배율로
   되돌리되, 그사이 사람이 목록을 펴거나 배율을 바꿨으면 그대로 둔다. ≤900px 은 칸이 그림 위에 겹쳐 열리므로
   손대지 않는다. 캔버스 폭은 칸이 보인 뒤(bom-panel.js setOpen 이 hidden 을 푼 다음 부른다) 잰다. */
let bomView = null;

function onBomPanelOpenChange(open) {
  const collapsed = !!(els.products && els.products.classList.contains('dws-products-collapsed'));
  if (open) {
    if (bomView || window.innerWidth <= 900 || !window.FomsBomPanel.roomPlan) { return; }
    const plan = window.FomsBomPanel.roomPlan({ zoom: zoom, avail: els.canvas.clientWidth - 48, stageW: STAGE_W, productsOpen: !collapsed });
    if (!plan) { return; }
    const view = bomView = { zoom: zoom, folded: plan.fold, fitted: null };
    if (!plan.fold) { fitZoom(); view.fitted = zoom; return; }
    toggleProducts();
    setTimeout(function () {   // 제품 목록 접힘 전환(140ms)이 끝난 뒤 캔버스 폭을 잰다
      if (bomView !== view) { return; }
      fitZoom();
      view.fitted = zoom;
    }, 180);
    return;
  }
  const prev = bomView;
  bomView = null;
  if (!prev) { return; }
  if (prev.folded && collapsed) { toggleProducts(); }
  if (prev.fitted === null || zoom === prev.fitted) { setZoom(prev.zoom); }
}
