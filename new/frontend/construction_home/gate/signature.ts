/** 고객 서명을 그리고 저장한다. */

import { Refused } from '../../shell/api';
import { stopWhenRemoved } from '../../shell/screen';
import { send } from '../../shell/send';
import { errorText, failureText, orderUrl, registerEvidence } from './save';
import { applyEvidence, CANVAS, isDrawn, isSigned, markDrawn, refreshGate, SHEET, showError } from './state';

/** 지금 긋고 있는 서명 칸. */
let drawing: { canvas: HTMLCanvasElement; pen: CanvasRenderingContext2D } | null = null;

/** 화면에 보이는 크기와 그림의 실제 크기가 달라 자리를 맞춘다. */
function canvasPoint(canvas: HTMLCanvasElement, event: PointerEvent): { x: number; y: number } {
  const rect = canvas.getBoundingClientRect();
  const scaleX = rect.width ? canvas.width / rect.width : 1;
  const scaleY = rect.height ? canvas.height / rect.height : 1;
  return { x: (event.clientX - rect.left) * scaleX, y: (event.clientY - rect.top) * scaleY };
}

/** 손가락이 칸 밖으로 나가도 이어 그리게 한다. 붙들지 못하는 기기에서는 칸 안에서만 그린다. */
function holdPointer(canvas: HTMLCanvasElement, pointerId: number): void {
  try {
    canvas.setPointerCapture?.(pointerId);
  } catch {
    // 이미 뗀 손가락이면 붙들 수 없다.
  }
}

function startStroke(event: PointerEvent): void {
  const canvas = (event.target as Element).closest<HTMLCanvasElement>(CANVAS);
  if (!canvas) return;
  event.preventDefault();
  const pen = canvas.getContext('2d');
  if (!pen) return;
  drawing = { canvas, pen };
  pen.lineWidth = 2.5;
  pen.lineCap = 'round';
  pen.strokeStyle = '#111827';
  const { x, y } = canvasPoint(canvas, event);
  pen.beginPath();
  pen.moveTo(x, y);
  const first = !isDrawn(canvas);
  markDrawn(canvas, true);
  const sheet = canvas.closest<HTMLElement>(SHEET);
  if (first && sheet) refreshGate(sheet);
  holdPointer(canvas, event.pointerId);
}

function continueStroke(event: PointerEvent): void {
  if (!drawing) return;
  const { x, y } = canvasPoint(drawing.canvas, event);
  drawing.pen.lineTo(x, y);
  drawing.pen.stroke();
}

function endStroke(): void {
  drawing = null;
}

/** 긋기 시작은 창 안에서, 이어 긋기와 떼기는 문서에서 듣는다. 손가락은 창 밖에서도 떨어진다. */
export function bindSignature(root: HTMLElement): void {
  root.addEventListener('pointerdown', startStroke);
  document.addEventListener('pointermove', continueStroke);
  document.addEventListener('pointerup', endStroke);
  document.addEventListener('pointercancel', endStroke);
  stopWhenRemoved(root, [() => {
    document.removeEventListener('pointermove', continueStroke);
    document.removeEventListener('pointerup', endStroke);
    document.removeEventListener('pointercancel', endStroke);
  }]);
}

export function clearSignature(sheet: HTMLElement): void {
  const canvas = sheet.querySelector<HTMLCanvasElement>(CANVAS);
  if (!canvas) return;
  canvas.getContext('2d')?.clearRect(0, 0, canvas.width, canvas.height);
  markDrawn(canvas, false);
  refreshGate(sheet);
}

/** 바탕이 투명하면 어두운 화면에서 선이 보이지 않는다. 흰 종이에 옮겨 그림으로 만든다. */
function toPng(canvas: HTMLCanvasElement): Promise<Blob | null> {
  const paper = document.createElement('canvas');
  paper.width = canvas.width;
  paper.height = canvas.height;
  const pen = paper.getContext('2d');
  if (pen) {
    pen.fillStyle = '#ffffff';
    pen.fillRect(0, 0, paper.width, paper.height);
    pen.drawImage(canvas, 0, 0);
  }
  return new Promise((resolve) => { paper.toBlob(resolve, 'image/png'); });
}

async function uploadSignature(orderId: string, picture: Blob): Promise<unknown> {
  const form = new FormData();
  form.append('file', picture, `signature_${orderId}_${Date.now()}.png`);
  form.append('category', 'construction');
  const result = await send<{ attachment?: { id?: unknown } | null }>(orderUrl(orderId, 'attachments'), { method: 'POST', credentials: 'same-origin', body: form });
  if (!result.ok || !result.data.attachment) throw new Refused(failureText(result), result.status);
  return result.data.attachment.id;
}

async function sendSignature(sheet: HTMLElement, canvas: HTMLCanvasElement, orderId: string): Promise<void> {
  const picture = await toPng(canvas);
  if (!picture) {
    showError(sheet, '서명 이미지를 생성하지 못했습니다.');
    return;
  }
  try {
    const evidence = await registerEvidence(orderId, 'signature', await uploadSignature(orderId, picture));
    markDrawn(canvas, false);
    applyEvidence(sheet, evidence);
  } catch (error) {
    showError(sheet, errorText(error, '서명 저장에 실패했습니다. 다시 시도하세요.'));
  }
}

/** 저장한 뒤 또 누르면 같은 서명이 쌓이므로, 다시 그렸을 때만 저장한다. */
export async function saveSignature(sheet: HTMLElement): Promise<void> {
  const orderId = sheet.getAttribute('data-order-id');
  const canvas = sheet.querySelector<HTMLCanvasElement>(CANVAS);
  if (!orderId || !canvas) return;
  if (!isDrawn(canvas)) {
    showError(sheet, isSigned(sheet) ? '서명은 이미 저장했습니다.' : '서명을 먼저 입력하세요.');
    return;
  }
  showError(sheet, '');
  const button = sheet.querySelector<HTMLButtonElement>('[data-foms-cgate-sign-save]');
  if (button) button.disabled = true;
  await sendSignature(sheet, canvas, orderId);
  if (button) button.disabled = false;
}
