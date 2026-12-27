/** 완결 · 미결을 저장하고 완료 사진을 올린다. */
import { postData, reasonOf, reasonText, Refused } from '../shell/api';
import type { Envelope } from '../shell/api';
import { uploadPhotos } from '../shell/bridges/photos';
import { ask, offer } from '../shell/hub';

const OFFLINE = '인터넷 연결을 확인해 주세요.';
const SAVE_FAILED = '저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';

export type Kind = 'ok' | 'ng';

/** 창을 한 번 열어 하는 일. */
export interface Job {
  kind: Kind;
  orderId: string;
  round: number;
  files: File[];
  /** `files` 의 미리보기 주소. 영상은 빈 글이다. */
  urls: string[];
  busy: boolean;
  key: string;
  /** `key` 를 만들 때의 판정과 글. */
  keyText: string;
  logId: number | string;
  /** 판정은 저장했다. 사진만 남았을 수 있다. */
  saved: boolean;
}

/** 화면을 나갔다 와도 이어지는 값. 스크립트는 화면마다 처음부터 다시 돌아 모듈 변수에 두면 끊긴다. */
interface Live {
  job: Job | null;
  /** 지금까지 만든 요청 열쇠의 수. */
  keys: number;
}

const LIVE = 'asInstallerVerdict';

export function live(): Live {
  const kept = ask<Live>(LIVE);
  if (kept) return kept;
  const made: Live = { job: null, keys: 0 };
  offer(LIVE, made);
  return made;
}

export function verdictOf(kind: Kind): 'resolved' | 'unresolved' {
  return kind === 'ok' ? 'resolved' : 'unresolved';
}

/** 같은 판정과 글을 다시 보낼 때는 같은 열쇠를 쓴다. 그래야 서버가 두 번 저장하지 않고 처음 결과를 돌려준다. */
function keyFor(job: Job, text: string): string {
  const said = `${verdictOf(job.kind)}|${text}`;
  if (!job.key || job.keyText !== said) {
    const shared = live();
    shared.keys += 1;
    job.key = `asv-${job.orderId}-${Date.now()}-${shared.keys}`;
    job.keyText = said;
  }
  return job.key;
}

function refusalText(_response: Response, body: Envelope<unknown> | null): string {
  if (typeof body?.success !== 'boolean') return SAVE_FAILED;
  return reasonText(body.error) || reasonText(body.message) || SAVE_FAILED;
}

/** 저장하지 못했으면 직원에게 보일 글과 상태 번호를, 저장했으면 null 을 돌려준다. */
export async function sendVerdict(job: Job, text: string): Promise<{ message: string; status: number } | null> {
  const url = `/api/orders/${encodeURIComponent(job.orderId)}/as/installer-verdict`;
  const payload = { verdict: verdictOf(job.kind), text, round: job.round, idempotency_key: keyFor(job, text) };
  try {
    const saved = await postData<{ log_id?: number }>(url, payload, refusalText);
    job.saved = true;
    job.logId = saved?.log_id || '';
    return null;
  } catch (error) {
    return { message: reasonOf(error, OFFLINE), status: error instanceof Refused ? error.status : 0 };
  }
}

/** 파일 하나를 마칠 때마다 올리는 스크립트가 알려 주는 것. */
interface FileDone {
  /** 끝난 장수. */
  done: number;
  result?: { success?: boolean } | null;
  entry?: { originalFile?: File; file?: File };
}

/** 완료 사진을 올리고, 올리지 못한 파일을 돌려준다. */
export async function uploadLeft({ orderId, logId, files }: Job): Promise<File[]> {
  if (!files.length) return [];
  if (!logId) return files.slice();
  const sent: (File | undefined)[] = [];
  const onFileDone = ({ result, entry }: FileDone): void => {
    if (result?.success && entry) sent.push(entry.originalFile || entry.file);
  };
  try {
    await uploadPhotos({
      orderId, files, folder: `orders/${orderId}/attachments`, category: 'as', asLogId: logId,
      sortOrders: files.map((_file, i) => i), useDirectUpload: true, onFileDone,
    });
  } catch (error) {
    console.error('AS 완료 사진을 올리다 멈췄습니다.', error);
  }
  return files.filter((file) => sent.indexOf(file) < 0);
}
