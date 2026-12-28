/** 수정 요청에 붙일 참고 파일을 올린다. */
import { reasonText } from '../../shell/api';
import { ask } from '../../shell/hub';
import type { Detail } from './page';
import { postJson, prepare, type Prepared, ProgressBar, putFile, type Session, uploadInTurns } from './upload';

interface Answer {
  success?: boolean;
  message?: unknown;
  /** 서버에 올라간 파일. 받은 그대로 수정 요청에 실어 보낸다. */
  file?: unknown;
}

type Sessions = ReadonlyMap<string, Session>;
type Tell = (percent: number) => void;
type UploadWithProgress = (url: string, form: FormData, options: { onProgress: Tell }) => Promise<Answer>;

const folderOf = (orderId: number): string => `orders/${orderId}/drawing_gateway/revisions`;

/** 저장소에 바로 올릴 자리를 한꺼번에 얻는다. 얻지 못한 파일은 올릴 때 하나씩 다시 얻는다. */
async function askSessions(orderId: number, prepared: Prepared[]): Promise<Sessions> {
  try {
    const response = await postJson('/api/upload/session/batch', {
      files: prepared.map(({ clientId, file }) => ({ client_id: clientId, filename: file.name, size: file.size })),
      folder: folderOf(orderId),
      category: 'drawing',
      ack_drawing_final: 1,
      drawing_transfer_upload: 1,
    });
    const answer = await response.json() as { success?: boolean; sessions?: Session[] };
    const sessions = answer.success && Array.isArray(answer.sessions) ? answer.sessions : [];
    return new Map(sessions.map((session) => [session.client_id ?? '', session]));
  } catch {
    return new Map();
  }
}

async function askSession(orderId: number, file: File): Promise<Session | null> {
  try {
    const response = await postJson('/api/upload/session', { filename: file.name, size: file.size, folder: folderOf(orderId) });
    return await response.json() as Session | null;
  } catch {
    return null;
  }
}

function fileOf(answer: Answer, file: File, what: string): unknown {
  if (answer.success && answer.file) return answer.file;
  throw new Error(`${file.name} ${what} 실패: ${reasonText(answer.message) || '알 수 없는 오류'}`);
}

async function uploadThroughServer(orderId: number, file: File, tell: Tell): Promise<unknown> {
  const url = `/api/orders/${orderId}/drawing-gateway-upload`;
  const form = new FormData();
  form.append('file', file);
  const upload = ask<UploadWithProgress>('uploadWithProgress');
  const answer = upload
    ? await upload(url, form, { onProgress: tell })
    : await (await fetch(url, { method: 'POST', body: form })).json() as Answer;
  return fileOf(answer, file, '업로드');
}

/** 저장소에 바로 올리고 주문에 적는다. 바로 올릴 수 없으면 null 이다. */
async function uploadDirectly(orderId: number, file: File, given: Session | undefined): Promise<unknown> {
  const session = given?.upload_url ? given : await askSession(orderId, file);
  if (!session?.upload_url || !await putFile(session.upload_url, file)) return null;
  const response = await postJson(`/api/orders/${orderId}/drawing-gateway/complete`, { key: session.key, filename: file.name });
  return fileOf(await response.json() as Answer, file, '완료');
}

/** 모두 올린다. 올리지 못한 파일은 빼고 나머지만 돌려준다. */
export async function uploadReferences({ orderId, canUploadDirectly }: Detail, files: ArrayLike<File>): Promise<unknown[]> {
  const progress = new ProgressBar('dw-revision-progress');
  const { length: total } = files;
  if (total) progress.open();
  const prepared = await prepare(Array.from(files), (percent) => progress.set(percent));
  const sessions: Sessions = canUploadDirectly && total ? await askSessions(orderId, prepared) : new Map();
  const uploadOne = async ({ clientId, file }: Prepared, index: number): Promise<unknown> => {
    const uploaded = canUploadDirectly ? await uploadDirectly(orderId, file, sessions.get(clientId)) : null;
    return uploaded ?? uploadThroughServer(orderId, file, (percent) => progress.set(((index + percent / 100) / total) * 100));
  };
  const results = await uploadInTurns(prepared, async (each, index) => {
    const uploaded = await uploadOne(each, index).catch((error: unknown) => {
      console.warn('uploadRevisionGatewayFiles:', error);
      return null;
    });
    progress.set(Math.min(100, ((index + 1) / total) * 100));
    return uploaded;
  });
  progress.close();
  return results.filter(Boolean);
}
