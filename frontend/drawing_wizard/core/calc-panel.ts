/** 자재표 계산 칸을 열고 닫기. */
import { init, roomPlan } from '../bom/panel';
import { markDirty } from './backup';
import { STAGE_W } from './config';
import { els } from './els';
import { currentSheet } from './history';
import { canSave, products } from './load';
import { fitZoom, setZoom, zoom } from './menus';
import { isFiniteNum } from './rules';
import { toggleProducts } from './side-lists';
import { toast } from './toast';
import type { Product, Sheet } from './types';

/** 계산 칸을 열기 앞의 화면. 닫을 때 되돌린다. */
interface ViewBefore {
  zoom: number;
  /** 칸을 열면서 제품 목록을 접었다. */
  folded: boolean;
  /** 폭에 맞춘 뒤의 배율. 아직 맞추기 전이면 null 이다. */
  fitted: number | null;
}

/** 계산 칸을 도면에 잇는다. 칸을 만들지 못하면 위쪽 단추를 숨긴다. */
export function initBomPanel(): void {
  const btn = document.getElementById('dws-btn-calc'), host = document.getElementById('dws-calc');
  const ok = !!(host && init({
    host: host,
    button: btn,
    getSheet: currentSheet,
    getProduct: productOf,
    canSave: function () { return canSave; },
    onChange: markDirty,
    toast: toast,
    onOpenChange: function (open: boolean) { if (open) { makeRoom(); } else { giveBack(); } }
  }));
  if (!ok && btn) { btn.hidden = true; }
}

function productOf(s: Sheet | null | undefined): Product | null {
  return (s && isFiniteNum(s.product_index)) ? (products[s.product_index] || null) : null;
}

let bomView: ViewBefore | null = null;

function isListFolded(): boolean { return !!(els.products && els.products.classList.contains('dws-products-collapsed')); }

/** 칸이 시트 오른쪽을 가리면 폭을 맞춘다. 맞춤만으로 글자가 너무 작아지면 왼쪽 제품 목록도 접는다(`roomPlan` 이 정한다).
    폭 900px 까지는 칸이 그림 위에 겹쳐 열려서 손대지 않는다. */
function makeRoom(): void {
  const collapsed = isListFolded();
  if (bomView || window.innerWidth <= 900) { return; }
  const plan: { zoom: number; fold: boolean } | null =
    roomPlan({ zoom: zoom, avail: els.canvas.clientWidth - 48, stageW: STAGE_W, productsOpen: !collapsed });
  if (!plan) { return; }
  const view: ViewBefore = { zoom: zoom, folded: plan.fold, fitted: null };
  bomView = view;
  if (!plan.fold) { fitZoom(); view.fitted = zoom; return; }
  toggleProducts();
  setTimeout(function () {   // 목록이 다 접힌 뒤(140ms)에 캔버스 폭을 잰다
    if (bomView !== view) { return; }
    fitZoom();
    view.fitted = zoom;
  }, 180);
}

/** 칸을 닫으면 목록과 배율을 열기 앞으로 되돌린다. 그사이 사람이 목록을 펴거나 배율을 바꿨으면 그대로 둔다. */
function giveBack(): void {
  const collapsed = isListFolded(), prev = bomView;
  bomView = null;
  if (!prev) { return; }
  if (prev.folded && collapsed) { toggleProducts(); }
  if (prev.fitted === null || zoom === prev.fitted) { setZoom(prev.zoom); }
}
