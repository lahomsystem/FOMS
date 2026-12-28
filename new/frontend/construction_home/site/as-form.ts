/** AS 처리 칸이 들고 있는 값과 다시 그리기. 처리 완료와 추가AS 접수가 함께 쓴다. */
import type { Answer } from '../lib/plain-save';

export const SERVER_ERR = '저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';

export interface Photo {
  id: number;
  file: File;
  isVideo: boolean;
  /** 화면에 보일 임시 주소. 영상이면 비어 있다. */
  url: string;
  /** 추가AS 접수에서 이미 올라간 사진의 번호. */
  savedId?: unknown;
}

interface FormState {
  files: Photo[];
  /** 지우기로 한, 이미 올라가 있던 사진. */
  removed: string[];
  busy: boolean;
  /** 같은 글로 다시 누르면 같은 열쇠를 보낸다. 서버가 두 번 처리하지 않게 한다. */
  key?: string;
  keyNote?: string;
  /** 추가AS 접수가 어디까지 끝났는지. 다시 누르면 남은 단계만 한다. */
  logId?: string | number;
  doneKey?: string;
  doneNote?: string;
  restKey?: string;
  restNote?: string;
}

const states = new WeakMap<Element, FormState>();

export function stateOf(form: Element): FormState {
  const kept = states.get(form);
  if (kept) return kept;
  const fresh: FormState = { files: [], removed: [], busy: false };
  states.set(form, fresh);
  return fresh;
}

export function detailOf(element: Element): HTMLElement | null {
  return element.closest<HTMLElement>('[data-fld-detail]');
}

export function orderIdOf(detail: Element): string {
  return detail.querySelector('[data-asdone]')?.getAttribute('data-order-id') ?? '';
}

export function textBoxOf(form: Element): HTMLTextAreaElement | null {
  return form.querySelector<HTMLTextAreaElement>('[data-asdone-text]');
}

export function writtenIn(form: Element): string {
  return textBoxOf(form)?.value.trim() ?? '';
}

export function showMsg(detail: Element, text: string): void {
  const box = detail.querySelector<HTMLElement>('[data-asdone-msg]');
  if (!box) return;
  box.textContent = text;
  box.hidden = !text;
}

export function errText(answer: Answer): string {
  return answer.error || answer.message || SERVER_ERR;
}

/** 이 칸을 보내는 단추. '남은 AS' 칸의 단추는 추가AS 접수가 따로 맡는다. */
function sendButtonOf(form: Element): HTMLButtonElement | null {
  const kind = form.getAttribute('data-asdone-form');
  if (kind !== 'edit' && kind !== 'new') return null;
  const act = kind === 'edit' ? 'save' : 'submit';
  return detailOf(form)?.querySelector<HTMLButtonElement>(`[data-asdone-act="${act}"]`) ?? null;
}

/** 사진 장수 · 안내 글 · 보내기 단추를 지금 적힌 것에 맞춘다. */
export function refresh(form: Element): void {
  const ready = Boolean(writtenIn(form));
  const count = form.querySelector('[data-asdone-count]');
  if (count) count.textContent = `${form.querySelectorAll('.fld-asdone__photo').length}장`;
  const hint = form.querySelector('[data-asdone-hint]');
  if (hint) {
    hint.textContent = ready ? form.getAttribute('data-asdone-hint-ready') : '처리 내용을 적으면 완료할 수 있습니다.';
    hint.classList.toggle('fld-asdone__hint--ok', ready);
  }
  const button = sendButtonOf(form);
  if (button) button.disabled = !ready || stateOf(form).busy;
}
