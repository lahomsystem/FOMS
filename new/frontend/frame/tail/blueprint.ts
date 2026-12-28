/** 도면 보기 창. 주문 화면들이 `openBlueprintViewer(주문 번호)` 로 연다. */

import { offer } from '../../shell/hub';
import { moveByDrag, resetBlueprintZoom, zoomByWheel } from './drag-zoom';

type OrderId = number | string;

let currentBlueprintUrl: string | null = null;
let currentBlueprintOrderId: OrderId | null = null;

function downloadBlueprint(): void {
  if (!currentBlueprintUrl) {
    alert('다운로드할 도면이 없습니다.');
    return;
  }
  const link = document.createElement('a');
  link.href = currentBlueprintUrl;
  link.download = `blueprint_${currentBlueprintOrderId || 'image'}.jpg`;
  link.target = '_blank';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}

function showDownloadButton(shown: boolean): void {
  const button = document.getElementById('blueprint-download-btn');
  if (button) button.style.display = shown ? 'inline-block' : 'none';
}

function showBlueprint(orderId: OrderId, url: string): void {
  const modal = new window.bootstrap!.Modal!(document.getElementById('blueprintViewerModal')!);
  const img = document.getElementById('blueprint-viewer-img') as HTMLImageElement;
  currentBlueprintUrl = url;
  currentBlueprintOrderId = orderId;
  showDownloadButton(true);
  resetBlueprintZoom();
  img.onload = resetBlueprintZoom;
  img.src = url;
  modal.show();
}

/** 창을 띄우다 난 오류도 직원에게는 도면을 못 불러온 것으로 알린다. */
async function openBlueprintViewer(orderId: OrderId): Promise<void> {
  try {
    const response = await fetch(`/api/orders/${orderId}/blueprint`);
    const data = await response.json() as { success?: boolean; url?: string };
    if (data.success && data.url) showBlueprint(orderId, data.url);
    else alert('도면이 없습니다.');
  } catch (error) {
    console.error('도면 조회 오류:', error);
    alert('도면을 불러올 수 없습니다.');
  }
}

function forgetBlueprint(): void {
  resetBlueprintZoom();
  currentBlueprintUrl = null;
  currentBlueprintOrderId = null;
  showDownloadButton(false);
}

function connectWindow(): void {
  document.getElementById('blueprint-download-btn')?.addEventListener('click', downloadBlueprint);
  const modal = document.getElementById('blueprintViewerModal');
  const body = document.getElementById('blueprint-viewer-body');
  const img = document.getElementById('blueprint-viewer-img');
  if (!modal || !body || !img) return;
  zoomByWheel(modal, body);
  moveByDrag(modal, img);
  modal.addEventListener('hidden.bs.modal', forgetBlueprint);
}

offer('openBlueprintViewer', openBlueprintViewer, { forOldScripts: true });
offer('downloadBlueprint', downloadBlueprint, { forOldScripts: true });
document.addEventListener('DOMContentLoaded', connectWindow);
