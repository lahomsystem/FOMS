/** 확인 창 시험이 함께 쓰는 가짜 창과 옛 스크립트 돌리기. */
import { readFileSync } from 'node:fs';

export type Note = (what: string, detail?: unknown) => void;

/** 옛 스크립트를 돌린다. 돌려주는 함수는 그때 문서에 단 것을 뗀다(옛 스크립트는 스스로 떼지 않는다). */
export function runOld(path: string): () => void {
  const added: Parameters<Document['addEventListener']>[] = [];
  const before = document.addEventListener;
  document.addEventListener = (...args: Parameters<Document['addEventListener']>): void => {
    added.push(args);
    before.apply(document, args);
  };
  try {
    new Function(readFileSync(path, 'utf8').replace(/\r\n/g, '\n'))();
  } finally {
    document.addEventListener = before;
  }
  return () => added.forEach((args) => document.removeEventListener(...args));
}

/** 닫으면 `hidden.bs.modal` 까지 알리는 가짜 창. 알림은 열린 것만 적는다. */
export function fakeModals(note: Note): object {
  const made = new Map<Element, object>();
  class Modal {
    static getInstance(element: Element): object | null { return made.get(element) ?? null; }
    static getOrCreateInstance(element: Element): object { return made.get(element) ?? new Modal(element); }
    constructor(private readonly element: Element) { made.set(element, this); }
    show(): void {
      this.element.classList.add('show');
      note('창', this.element.id);
    }
    hide(): void {
      note('창 닫기', this.element.id);
      this.element.classList.remove('show');
      this.element.dispatchEvent(new Event('hidden.bs.modal', { bubbles: true }));
    }
  }
  class Toast {
    show(): void { note('알림'); }
  }
  return { Modal, Toast };
}
