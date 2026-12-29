/** 주문과 파일을 서버로 보내고, 보내는 동안의 상태를 글로 보인다. 위조 요청을 막는 표시는 화면 틀이 `fetch` 에 붙여 준다. */
import { reasonText } from '../../shell/api';
import { shrinkFile } from './shrink';

type Refusal = { success?: false; error?: unknown; data?: unknown };
type Answer<T> = { success: true; data: T } | Refusal;

type Kind = 'photo' | 'draft';
/** 제품에 딸리지 않은 파일과 그 종류. */
export type CommonJob = [file: File, kind: Kind];
/** 제품 하나의 실측 사진. `index` 는 저장한 주문에서 그 제품이 놓인 차례다. */
export interface ItemJob { index: number; files: File[] }

/** 서버가 거절하며 적은 까닭. 적힌 것이 없으면 빈 글이다. */
export function errorText(answer: { error?: unknown } | null | undefined): string {
  return reasonText(answer?.error);
}

export function setStatus(text: string, isError = false): void {
  const box = document.getElementById('ppStatus');
  if (!box) return;
  box.textContent = text;
  box.classList.toggle('pp-status--error', isError);
}

/** 화면을 그릴 때는 주문 번호를 몰라 주소에 0 을 적어 둔다. 그 자리를 저장한 주문의 번호로 바꾼다. */
export function withOrderId(templateUrl: string | null, orderId: number): string {
  return (templateUrl ?? '').replace(/\/0(\/files)?$/, `/${orderId}$1`);
}

/** 메서드를 적지 않으면 POST 다. JSON 이 아닌 답(점검 화면 따위)은 거절로 본다. */
export async function post<T>(url: string, options: RequestInit, refusal: (reason: string, answer: Refusal | null) => string): Promise<T> {
  const response = await fetch(url, { method: 'POST', credentials: 'same-origin', ...options });
  const answer = await response.json().catch(() => null) as Answer<T> | null;
  if (!answer?.success) throw new Error(refusal(errorText(answer), answer));
  return answer.data;
}

export function jsonBody(body: object): RequestInit {
  return { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
}

export function postJson<T>(url: string, body: object): Promise<T> {
  return post<T>(url, jsonBody(body), (reason) => reason || '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
}

export async function uploadOne(url: string, original: File, kind: Kind, itemIndex: number | null): Promise<void> {
  const file = await shrinkFile(original, { photo: kind === 'photo' });
  const body = new FormData();
  body.append('file', file);
  body.append('kind', kind);
  if (itemIndex !== null) body.append('item_index', String(itemIndex));
  try {
    await post(url, { body }, (reason) => `${file.name}: ${reason || '올리지 못했습니다.'}`);
  } catch (error) {
    // 답을 받지 못하고 끊기면 브라우저가 영어로 적은 TypeError 를 던진다.
    throw error instanceof TypeError ? new Error(`${file.name}: 전송이 중간에 끊겼습니다.`) : error;
  }
}

/** 폼에 파일을 바로 고르는 칸이 있으면 그 파일도 공통 파일로 본다. */
function filesInForm(form: HTMLFormElement, name: string, kind: Kind): CommonJob[] {
  const input = form.querySelector<HTMLInputElement>(`input[name="${name}"]`);
  return Array.from(input?.files ?? [], (file) => [file, kind]);
}

/** 공통 파일을 먼저, 제품 사진을 나중에 하나씩 올린다. 하나가 실패해도 나머지는 마저 올리고, 실패한 까닭을 모아 돌려준다. */
export async function uploadFiles(
  form: HTMLFormElement, url: string, itemJobs: readonly ItemJob[] = [], commonJobs: readonly CommonJob[] = [],
): Promise<string[]> {
  const common = [...filesInForm(form, 'photos', 'photo'), ...filesInForm(form, 'drafts', 'draft'), ...commonJobs];
  const jobs = [
    ...common.map(([file, kind]) => ({ file, kind, index: null })),
    ...itemJobs.flatMap(({ index, files }) => files.map((file) => ({ file, kind: 'photo' as const, index }))),
  ];
  const failed: string[] = [];
  for (const [i, { file, kind, index }] of jobs.entries()) {
    setStatus(`파일 올리는 중 ${i + 1} / ${jobs.length}`);
    try {
      await uploadOne(url, file, kind, index);
    } catch (error) {
      failed.push((error as Error).message);
    }
  }
  return failed;
}
