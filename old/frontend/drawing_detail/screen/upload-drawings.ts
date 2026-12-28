/** 전달 창에서 고른 도면을 주문에 올린다. */
import { reasonText } from '../../shell/api';
import type { Detail } from './page';
import { postJson, prepare, type Prepared, ProgressBar, putFile, type Session, uploadInTurns } from './upload';

const TIMEOUT = 300000;
const UNKNOWN = '알 수 없는 오류';
/** 전달 창에서 올린 도면은 곧바로 전달된다. 서버가 최종 도면이 있는지 다시 묻거나 지방 주문을 저절로 보내지 않게 알린다. */
const TRANSFER_MARKS = { ack_drawing_final: 1, drawing_transfer_upload: 1 };

interface Attachment {
  storage_key?: string;
  filename?: string;
  view_url?: string;
  download_url?: string;
}

interface Answer {
  success?: boolean;
  message?: unknown;
  error?: unknown;
  attachment?: Attachment | null;
}

/** 올라간 도면. */
export interface Uploaded {
  key?: string;
  filename: string;
  view_url: string;
  download_url: string;
}

/** 파일 하나가 얼마나 올라갔는지 알린다. */
type Tell = (percent: number) => void;

function uploadedOf(attachment: Attachment, file: File): Uploaded {
  const { storage_key: key, filename, view_url: viewUrl, download_url: downloadUrl } = attachment;
  return {
    key,
    filename: filename || file.name,
    view_url: viewUrl || `/api/files/view/${key}`,
    download_url: downloadUrl || `/api/files/download/${key}`,
  };
}

function formOf(file: File, note: string): FormData {
  const form = new FormData();
  form.append('file', file);
  form.append('category', 'drawing');
  form.append('ack_drawing_final', '1');
  form.append('drawing_transfer_upload', '1');
  form.append('note', note);
  return form;
}

/** 서버를 거쳐 올린 답을 읽는다. 받아들였는데 도면 자리가 없으면 null 이다. */
function readUpload({ status, responseText }: XMLHttpRequest, file: File): Uploaded | null {
  if (status < 200 || status >= 300) throw new Error(`${file.name} 업로드 실패: HTTP ${status}`);
  let answer: Answer | null;
  try {
    answer = JSON.parse(responseText) as Answer | null;
  } catch {
    answer = null;
  }
  if (!answer) throw new Error(`${file.name} 응답 파싱 실패`);
  if (!answer.success) throw new Error(`${file.name} 업로드 실패: ${reasonText(answer.message) || reasonText(answer.error) || UNKNOWN}`);
  return answer.attachment?.storage_key ? uploadedOf(answer.attachment, file) : null;
}

/** 서버를 거쳐 올린다. 얼마나 올라갔는지는 `fetch` 로 알 수 없어 XMLHttpRequest 를 쓴다. */
function uploadThroughServer(orderId: number, file: File, note: string, tell: Tell): Promise<Uploaded | null> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    const fail = (why: string) => (): void => reject(new Error(`${file.name} ${why}`));
    request.timeout = TIMEOUT;
    request.upload.addEventListener('progress', ({ lengthComputable, loaded, total }) => {
      if (lengthComputable) tell((loaded / total) * 100);
    });
    request.addEventListener('load', () => {
      try {
        resolve(readUpload(request, file));
      } catch (error) {
        reject(error as Error);
      }
    });
    request.addEventListener('error', fail('업로드 중 네트워크 오류'));
    request.addEventListener('timeout', fail('업로드 시간 초과(5분)'));
    request.open('POST', `/api/orders/${orderId}/attachments`);
    request.send(formOf(file, note));
  });
}

/** 저장소에 바로 올릴 자리를 얻는다. 자리는 도면 폴더여야 한다. 다른 폴더의 파일은 전달할 때 도면으로 치지 않는다. */
async function askSession(orderId: number, file: File): Promise<Session | null> {
  let response: Response;
  try {
    response = await postJson('/api/upload/session', {
      filename: file.name, size: file.size, folder: `orders/${orderId}/drawing`, category: 'drawing', ...TRANSFER_MARKS,
    });
  } catch {
    return null;
  }
  const session = await response.json() as Session;
  return response.ok && session.success && session.upload_url ? session : null;
}

/** 저장소에 바로 올리고 주문에 적는다. 바로 올릴 수 없으면 null 이다. */
async function uploadDirectly(orderId: number, file: File, tell: Tell): Promise<Uploaded | null> {
  const session = await askSession(orderId, file);
  if (!session?.upload_url || !await putFile(session.upload_url, file)) return null;
  tell(90);
  const response = await postJson(`/api/orders/${orderId}/attachments/complete`, {
    key: session.key, filename: file.name, category: 'drawing', size: file.size, ...TRANSFER_MARKS,
  });
  const answer = await response.json() as Answer;
  if (!answer.success || !answer.attachment) throw new Error(`${file.name} 등록 실패: ${reasonText(answer.message) || UNKNOWN}`);
  tell(100);
  return uploadedOf(answer.attachment, file);
}

/** 모두 올린다. 하나라도 올리지 못하면 멈추고 까닭을 던진다. */
export async function uploadDrawings({ orderId, canUploadDirectly }: Detail, files: ArrayLike<File>, note: string): Promise<Uploaded[]> {
  const progress = new ProgressBar('dw-transfer-progress');
  progress.open();
  const prepared = await prepare(Array.from(files), (percent, { done, total }) => progress.set(Math.round(percent), `최적화 ${done}/${total}`));
  const uploadOne = async ({ file }: Prepared, index: number): Promise<Uploaded | null> => {
    const tell: Tell = (percent) => progress.set(Math.round(((index + percent / 100) / prepared.length) * 100));
    const uploaded = canUploadDirectly ? await uploadDirectly(orderId, file, tell) : null;
    return uploaded ?? uploadThroughServer(orderId, file, note, tell);
  };
  const results = await uploadInTurns(prepared, uploadOne);
  progress.close();
  return results.filter((each): each is Uploaded => Boolean(each));
}
