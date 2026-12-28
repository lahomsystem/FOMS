/** 수정 요청에 붙일 참고 파일을 올린다. */
import { type Answer, type Fields, send, sendFile } from './call';

const AT_ONCE = 3;
/** 막대에서 사진을 줄이는 동안이 차지하는 몫(%). */
const PREPARE_SHARE = 20;

interface Prepared {
  clientId: string;
  originalFile: File;
  file: File;
}

interface Session {
  client_id?: string;
  upload_url?: string;
  key?: string;
}

interface PrepareOptions {
  onPrepareProgress: (at: { done: number; total: number }) => void;
}

declare global {
  interface Window {
    fomsPrepareUploadFiles?: (files: File[], options: PrepareOptions) => Promise<Prepared[]>;
    fomsGetUploadQueuePolicy?: () => { uploadConcurrency: number };
  }
}

export type Progress = (percent: number) => void;

/** 이미 올린 파일과 서버가 준 값. 다시 누를 때 또 올리지 않으려고 창이 닫힐 때까지 갖고 있는다. */
export type Uploaded = Map<File, unknown>;

function prepare(files: File[], tell: Progress): Promise<Prepared[]> {
  const shrink = window.fomsPrepareUploadFiles;
  if (!shrink) return Promise.resolve(files.map((file, i) => ({ clientId: String(i), originalFile: file, file })));
  return shrink(files, { onPrepareProgress: ({ done, total }) => tell((done / total) * PREPARE_SHARE) });
}

async function sessionsFor(folder: string, entries: Prepared[]): Promise<Map<string, Session>> {
  const files = entries.map(({ clientId, file }) => ({ client_id: clientId, filename: file.name, size: file.size }));
  const { ok, fields } = await send('/api/upload/session/batch', { files, folder, category: 'drawing' });
  const sessions = ok && Array.isArray(fields.sessions) ? (fields.sessions as Session[]) : [];
  return new Map(sessions.map((session) => [session.client_id ?? '', session]));
}

async function put({ upload_url }: Session, file: File): Promise<boolean> {
  if (!upload_url) return false;
  try {
    const type = file.type || 'application/octet-stream';
    return (await fetch(upload_url, { method: 'PUT', headers: { 'Content-Type': type }, body: file })).ok;
  } catch {
    return false;
  }
}

/** 저장소에 바로 올리고, 안 되면 서버를 거쳐 올린다. */
async function uploadOne(orderId: number, folder: string, file: File, given: Session | undefined): Promise<Answer> {
  const session = given ?? ((await send('/api/upload/session', { filename: file.name, size: file.size, folder })).fields as Session);
  if (session.key && (await put(session, file))) {
    return send(`/api/orders/${orderId}/drawing-gateway/complete`, { key: session.key, filename: file.name });
  }
  return sendFile(`/api/orders/${orderId}/drawing-gateway-upload`, file);
}

async function inTurns<T>(items: T[], run: (item: T) => Promise<void>): Promise<void> {
  const waiting = [...items];
  const line = async (): Promise<void> => {
    for (let item = waiting.shift(); item !== undefined; item = waiting.shift()) await run(item);
  };
  const lines = window.fomsGetUploadQueuePolicy?.().uploadConcurrency ?? AT_ONCE;
  await Promise.all(Array.from({ length: lines }, line));
}

function fileOf({ ok, fields }: { ok: boolean; fields: Fields }): unknown {
  return ok ? fields.file : undefined;
}

/** 아직 안 올린 파일을 모두 올리고, 못 올린 파일의 이름을 돌려준다. */
export async function uploadAll(orderId: number, files: File[], uploaded: Uploaded, tell: Progress): Promise<string[]> {
  const left = files.filter((file) => !uploaded.has(file));
  if (!left.length) return [];
  tell(0);
  const folder = `orders/${orderId}/drawing_gateway/revisions`;
  const entries = await prepare(left, tell);
  const sessions = await sessionsFor(folder, entries);
  let done = 0;
  await inTurns(entries, async ({ clientId, originalFile, file }) => {
    const saved = fileOf(await uploadOne(orderId, folder, file, sessions.get(clientId)));
    if (saved) uploaded.set(originalFile, saved);
    done += 1;
    tell(Math.max(PREPARE_SHARE, (done / entries.length) * 100));
  });
  return left.filter((file) => !uploaded.has(file)).map((file) => file.name);
}
