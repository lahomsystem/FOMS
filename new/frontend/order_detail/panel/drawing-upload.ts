/** 수정 요청에 붙인 사진을 올린다. 저장소로 바로 올려 보고, 안 되면 서버를 거쳐 올린다. */
import { ask } from '../../shell/hub';
import type { OrderId } from './types';

/** 서버가 올린 파일에 대해 돌려주는 것. 읽지 않고 요청에 그대로 붙인다. */
export type SentFile = Record<string, unknown>;

interface Prepared {
  clientId: string;
  file: File;
  originalFile?: File;
}

interface Session {
  client_id?: string;
  key?: string;
  upload_url?: string;
}

type Sessions = Record<string, Session>;
type Queue = (files: Prepared[], limit: number, send: (entry: Prepared) => Promise<SentFile>) => Promise<SentFile[]>;

const postJson = (url: string, body: unknown): Promise<Response> =>
  fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

const folderOf = (orderId: OrderId): string => `orders/${orderId}/drawing_gateway/revisions`;

async function sentFile(res: Response, file: File, step: string): Promise<SentFile> {
  const data = (await res.json()) as { success?: boolean; file?: SentFile | null; message?: string };
  if (!data.success || !data.file) throw new Error(`${file.name} ${step} 실패: ${data.message || '알 수 없는 오류'}`);
  return data.file;
}

async function sendThroughServer(orderId: OrderId, file: File): Promise<SentFile> {
  const formData = new FormData();
  formData.append('file', file);
  return sentFile(await fetch(`/api/orders/${orderId}/drawing-gateway-upload`, { method: 'POST', body: formData }), file, '업로드');
}

/** 올릴 자리를 한꺼번에 받는다. */
async function openSessions(orderId: OrderId, prepared: Prepared[]): Promise<Sessions> {
  try {
    const files = prepared.map(({ clientId, file }) => ({ client_id: clientId, filename: file.name, size: file.size }));
    const res = await postJson('/api/upload/session/batch', { files, folder: folderOf(orderId), category: 'drawing' });
    const data = (await res.json()) as { success?: boolean; sessions?: Session[] | null };
    if (!data.success || !data.sessions) return {};
    return Object.fromEntries(data.sessions.map((one) => [one.client_id || '', one]));
  } catch {
    // 한꺼번에 못 받으면 파일마다 따로 받는다.
    return {};
  }
}

async function openSession(orderId: OrderId, file: File): Promise<Session | null> {
  const res = await postJson('/api/upload/session', { filename: file.name, size: file.size, folder: folderOf(orderId) });
  return (await res.json()) as Session | null;
}

async function putFile(url: string, file: File): Promise<boolean> {
  try {
    const headers = { 'Content-Type': file.type || 'application/octet-stream' };
    return (await fetch(url, { method: 'PUT', headers, body: file })).ok;
  } catch {
    // 저장소에 닿지 못하면 서버를 거쳐 올린다.
    return false;
  }
}

async function sendOne(orderId: OrderId, file: File, opened: Session | undefined): Promise<SentFile> {
  if (!window.USE_DIRECT_UPLOAD) return sendThroughServer(orderId, file);
  const session = opened?.upload_url ? opened : await openSession(orderId, file);
  if (!session?.upload_url || !(await putFile(session.upload_url, file))) return sendThroughServer(orderId, file);
  return sentFile(await postJson(`/api/orders/${orderId}/drawing-gateway/complete`, { key: session.key, filename: file.name }), file, '완료');
}

export async function uploadRevisionGatewayFiles(orderId: OrderId, files: File[]): Promise<SentFile[]> {
  const prepare = ask<(files: File[]) => Promise<Prepared[]>>('fomsPrepareUploadFiles');
  const prepared = prepare ? await prepare(files) : files.map((file, index) => ({ clientId: String(index), originalFile: file, file }));
  const sessions = window.USE_DIRECT_UPLOAD ? await openSessions(orderId, prepared) : {};
  const policy = ask<() => { uploadConcurrency: number }>('fomsGetUploadQueuePolicy');
  const limit = policy ? policy().uploadConcurrency : 3;
  const run = ask<Queue>('fomsRunLimitedQueue');
  return run ? run(prepared, limit, (entry) => sendOne(orderId, entry.file, sessions[entry.clientId])) : [];
}
