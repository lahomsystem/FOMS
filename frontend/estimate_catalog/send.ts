/** 저장 · 지우기 요청과 그 결과 알림. */
import { html, setHtml } from '../shell/html';
import type { CatalogCategory, Id } from './page-data';
import { showToast } from './toast';

export const SERVER_ERROR = '서버 통신 중 오류가 발생했습니다';

export interface Answer {
  success?: boolean;
  message: string;
  category?: CatalogCategory;
  categories?: CatalogCategory[];
}

export function postJson(url: string, body: unknown): Promise<Response> {
  return fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

/** 실패한 상태이면 서버가 적어 준 까닭을 오류로 던진다. */
export async function readOkAnswer(response: Response): Promise<Answer> {
  if (response.ok) return response.json();
  const refused = await response.json();
  throw new Error(refused.message || `HTTP ${response.status}: ${response.statusText}`);
}

export function errorText(error: unknown): string {
  return (error as Error).message;
}

/** 알림을 읽을 틈을 두고 새로 고친다. */
export function reloadSoon(): void {
  setTimeout(() => location.reload(), 1000);
}

export async function saveThenReload(url: string, body: unknown): Promise<void> {
  try {
    const answer: Answer = await (await postJson(url, body)).json();
    showToast(answer.message, Boolean(answer.success));
    if (answer.success) reloadSoon();
  } catch (error) {
    console.error('저장하지 못했습니다', error);
    showToast(`${SERVER_ERROR}.`, false);
  }
}

/** 분류 이름만 바꾼다. 들어 있던 옵션은 서버가 그대로 둔다. 실패하면 알리고 `null`. */
export async function renameCategory(url: string, id: number, name: string): Promise<Answer | null> {
  try {
    const answer = await readOkAnswer(await postJson(url, { id, name }));
    if (answer.success) return answer;
    showToast(answer.message, false);
  } catch (error) {
    console.error('카테고리 이름을 고치지 못했습니다', error);
    showToast(`카테고리 수정 중 오류가 발생했습니다: ${errorText(error)}`, false);
  }
  return null;
}

/** 단추를 '삭제 중'으로 바꾸고, 되돌리는 일을 돌려준다. */
function markDeleting(button: HTMLButtonElement | null): () => void {
  if (!button) return () => undefined;
  const before = Array.from(button.childNodes);
  button.disabled = true;
  setHtml(button, html`<i class="fas fa-spinner fa-spin"></i> 삭제 중...`);
  return () => {
    button.disabled = false;
    button.textContent = '';
    button.append(...before);
  };
}

export interface Deletion {
  url: string;
  button: HTMLButtonElement | null;
  /** 서버가 글을 주지 않을 때 띄울 글. */
  done: string;
  failed: string;
  after: () => void;
}

export async function sendDelete({ url, button, done, failed, after }: Deletion): Promise<void> {
  const restore = markDeleting(button);
  try {
    const answer: Answer = await (await fetch(url, { method: 'DELETE' })).json();
    showToast(answer.message || (answer.success ? done : failed), Boolean(answer.success));
    if (answer.success) after();
    else restore();
  } catch (error) {
    console.error('지우지 못했습니다', error);
    showToast(`${SERVER_ERROR}.`, false);
    restore();
  }
}

/** 고치는 중인 옵션. 둘 다 있어야 고치기이고, 아니면 새로 더한다. */
export interface Editing {
  categoryId: number | null;
  optionId: Id;
}
