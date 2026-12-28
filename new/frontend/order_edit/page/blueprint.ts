/** 도면을 불러와 보여 주고, 고르거나 끌어다 놓은 그림을 올리고, 지운다. 단추는 도면 탭(blueprint-tab.ts)이 잇는다. */
import { ask, offer } from '../../shell/hub';
import { ORDER_ID } from '../shared/order-id';
import { sendBlueprint, type BlueprintReply } from './blueprint-send';

type OrderId = number | string;
type Shrink = (file: File, options: { quality: number }) => Promise<File>;

const MAX_SIZE = 50 * 1024 * 1024;

function show(id: string, on: boolean): void {
  const box = document.getElementById(id);
  if (box) box.style.display = on ? 'block' : 'none';
}

async function loadBlueprint(orderId: OrderId): Promise<void> {
  try {
    const response = await fetch(`/api/orders/${orderId}/blueprint`);
    const data = await response.json() as BlueprintReply;
    const url = data.success ? data.url : '';
    const picture = document.querySelector<HTMLImageElement>('#blueprint-preview-img');
    if (url && picture) picture.src = url;
    show('blueprint-preview', !!url);
    show('blueprint-upload-area', !url);
  } catch (error) {
    console.error('도면 조회 오류:', error);
  }
}

function showProgress(percent: number, on = true): void {
  document.getElementById('blueprint-upload-progress')?.classList.toggle('d-none', !on);
  const bar = document.getElementById('blueprint-upload-progress-bar');
  if (!bar) return;
  bar.style.width = `${percent}%`;
  bar.textContent = `${percent}%`;
}

function finish(): void {
  showProgress(0, false);
  show('blueprint-loading', false);
}

async function shrunk(file: File): Promise<File> {
  try {
    return await ask<Shrink>('compressImageFile')?.(file, { quality: 0.8 }) ?? file;
  } catch {
    return file; // 줄이지 못한 그림도 올려야 한다
  }
}

async function uploadBlueprint(orderId: OrderId, original: File): Promise<void> {
  const file = await shrunk(original);
  if (file.size > MAX_SIZE) {
    alert('파일 크기가 너무 큽니다. 최대 50MB까지 업로드 가능합니다.');
    return;
  }
  show('blueprint-loading', true);
  show('blueprint-upload-area', false);
  show('blueprint-preview', false);
  try {
    const data = await sendBlueprint(orderId, file, showProgress);
    finish();
    if (data.success) {
      alert('도면이 업로드되었습니다.');
      void loadBlueprint(orderId);
      return;
    }
    alert(`도면 업로드 실패: ${data.message || '알 수 없는 오류'}`);
  } catch (error) {
    finish();
    console.error('도면 업로드 오류:', error);
    alert('도면 업로드 중 오류가 발생했습니다.');
  }
  show('blueprint-upload-area', true);
}

function handleBlueprintSelect(event: Event): void {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (file) void uploadBlueprint(ORDER_ID, file);
}

function handleBlueprintDrop(event: DragEvent): void {
  event.preventDefault();
  event.stopPropagation();
  (event.currentTarget as HTMLElement).style.backgroundColor = '#f8f9fa';
  const file = event.dataTransfer?.files[0];
  if (!file) return;
  if (file.type.startsWith('image/')) void uploadBlueprint(ORDER_ID, file);
  else alert('이미지 파일만 업로드 가능합니다.');
}

async function deleteBlueprint(orderId: OrderId): Promise<void> {
  if (!confirm('도면을 삭제하시겠습니까?')) return;
  try {
    const response = await fetch(`/api/orders/${orderId}/blueprint`, { method: 'DELETE' });
    const data = await response.json() as BlueprintReply;
    if (!data.success) {
      alert(`도면 삭제 실패: ${data.message}`);
      return;
    }
    alert('도면이 삭제되었습니다.');
    void loadBlueprint(orderId);
  } catch (error) {
    console.error('도면 삭제 오류:', error);
    alert('도면 삭제 중 오류가 발생했습니다.');
  }
}

/** 다른 화면에 끼워 넣은 주문서에서는 움직이지 않는다. */
export function startBlueprint(): void {
  if (!document.getElementById('edit-order-page')) return;
  offer('handleBlueprintSelect', handleBlueprintSelect);
  offer('handleBlueprintDrop', handleBlueprintDrop);
  offer('deleteBlueprint', deleteBlueprint);
  const tab = document.getElementById('blueprint-tab');
  if (!tab) return;
  document.addEventListener('DOMContentLoaded', () => void loadBlueprint(ORDER_ID)); // perf-ok: 문서마다 한 번만 울린다
  tab.addEventListener('shown.bs.tab', () => void loadBlueprint(ORDER_ID));
}
