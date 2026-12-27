/** 도면과 참고 파일을 올릴 때 함께 쓰는 것. 줄이기와 줄 세우기는 공용 스크립트(upload-progress.js)가 한다. */
import { ask } from '../../shell/hub';
import { byId } from './page';

/** 올릴 파일. 사진은 줄인 것이 `file` 에 들어 있다. */
export interface Prepared {
  clientId: string;
  file: File;
}

/** 저장소에 바로 올릴 수 있게 서버가 내준 주소. */
export interface Session {
  success?: boolean;
  client_id?: string;
  upload_url?: string;
  key?: string;
}

interface Progress {
  done: number;
  total: number;
}

type Prepare = (files: File[], options: { onPrepareProgress: (progress: Progress) => void }) => Promise<Prepared[]>;
type Queue = <T>(files: Prepared[], atOnce: number, upload: (file: Prepared, index: number) => Promise<T>) => Promise<T[]>;

/** 막대에서 사진을 줄이는 동안이 차지하는 몫(%). */
const PREPARE_SHARE = 20;
const AT_ONCE = 3;

/** 창 아래쪽의 진행 막대. */
export class ProgressBar {
  private readonly wrap: HTMLElement | null;
  private readonly bar: HTMLElement | null;

  constructor(id: string) {
    this.wrap = byId(id);
    this.bar = byId(`${id}-bar`);
  }

  open(): void {
    this.wrap?.classList.remove('d-none');
  }

  set(percent: number, text = `${Math.round(percent)}%`): void {
    if (!this.bar) return;
    this.bar.style.width = `${percent}%`;
    this.bar.textContent = text;
  }

  close(): void {
    this.wrap?.classList.add('d-none');
    this.set(0);
  }
}

/** 사진을 줄인다. `tell` 에는 막대의 자리(%)와 지금까지 한 장수를 알린다. */
export async function prepare(files: File[], tell: (percent: number, progress: Progress) => void): Promise<Prepared[]> {
  const shrink = ask<Prepare>('fomsPrepareUploadFiles');
  if (!shrink) return files.map((file, index) => ({ clientId: String(index), file }));
  return shrink(files, { onPrepareProgress: (progress) => tell((progress.done / Math.max(1, progress.total)) * PREPARE_SHARE, progress) });
}

/** 몇 개씩 나란히 올린다. 줄 세우는 스크립트가 실리지 않았으면 하나도 올리지 않는다. */
export async function uploadInTurns<T>(files: Prepared[], upload: (file: Prepared, index: number) => Promise<T>): Promise<T[]> {
  const policy = ask<() => { uploadConcurrency: number }>('fomsGetUploadQueuePolicy');
  const atOnce = policy ? policy().uploadConcurrency : AT_ONCE;
  return ask<Queue>('fomsRunLimitedQueue')?.(files, atOnce, upload) ?? [];
}

export function postJson(url: string, body: object): Promise<Response> {
  return fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
}

/** 저장소에 바로 올린다. 연결이 끊겼거나 저장소가 거절하면 거짓이다. */
export async function putFile(url: string, file: File): Promise<boolean> {
  try {
    const headers = { 'Content-Type': file.type || 'application/octet-stream' };
    return (await fetch(url, { method: 'PUT', headers, body: file })).ok;
  } catch {
    return false;
  }
}
