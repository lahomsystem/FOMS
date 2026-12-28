/** 도면 그림을 서버로 보낸다. 저장소로 바로 올리다 안 되면 서버를 거쳐 올린다. */
import { ask } from '../../shell/hub';

export interface BlueprintReply { success: boolean; url?: string; message?: string }
type OnProgress = (percent: number) => void;
type SendWithProgress = (url: string, form: FormData, options: { onProgress: OnProgress }) => Promise<BlueprintReply>;
interface UploadSession { success: boolean; upload_url?: string; key?: string }

const asJson = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

async function sendThroughServer(url: string, file: File, onProgress: OnProgress): Promise<BlueprintReply> {
  const form = new FormData();
  form.append('file', file);
  const send = ask<SendWithProgress>('uploadWithProgress');
  if (send) return send(url, form, { onProgress });
  const response = await fetch(url, { method: 'POST', body: form });
  return await response.json() as BlueprintReply;
}

async function putToStorage(url: string, file: File): Promise<boolean> {
  try {
    const response = await fetch(url, { method: 'PUT', headers: { 'Content-Type': file.type || 'application/octet-stream' }, body: file });
    return response.ok;
  } catch {
    return false; // 저장소에 닿지 못하면 서버를 거쳐 올린다
  }
}

export async function sendBlueprint(orderId: number | string, file: File, onProgress: OnProgress): Promise<BlueprintReply> {
  const url = `/api/orders/${orderId}/blueprint`;
  if (!window.USE_DIRECT_UPLOAD) return sendThroughServer(url, file, onProgress);
  const response = await fetch('/api/upload/session', asJson({ filename: file.name, size: file.size, folder: `orders/${orderId}/blueprint` }));
  const session = await response.json() as UploadSession;
  const ready = response.ok && session.success && session.upload_url;
  if (!ready || !await putToStorage(ready, file)) return sendThroughServer(url, file, onProgress);
  const complete = await fetch(`${url}/complete`, asJson({ key: session.key, filename: file.name }));
  return await complete.json() as BlueprintReply;
}
