/** 도면 알림 · 접목 칸 · 촬영 · 단추 시험이 함께 쓰는 치우기. pieces_pair 의 것에 이 묶음의 전역 이름과 지켜보기를 더한다. */
import { vi } from 'vitest';
import { put, win } from './pieces_pair';

const NAMES = ['FOMSDrawingAlert', '__FOMS_GRAFT_CELLS_BOUND', 'FOMS_GRAFT_CELLS', 'FOMSPhotoCapture', '__FOMS_AS_KIND_BOUND',
  'fomsAsKindValue', '__FOMS_PARTNER_FILTER_BOUND', 'FOMSNotificationWrite', 'FOMSNotificationBadge', 'erpAppendAsReceiveFiles', 'bootstrap'];

let observers: MutationObserver[] = [];

/** 앞서 실은 쪽이 남긴 이름 · 표시 · 지켜보기를 거둔다. prepare 맨 앞에서 부른다. */
export function fresh(): void {
  observers.forEach((observer) => { observer.disconnect(); });
  observers = [];
  NAMES.forEach((name) => { delete win[name]; });
  delete (document as unknown as Record<string, unknown>)['_fomsPhotoCaptureObserver'];
  document.documentElement.className = '';
  const Real = MutationObserver;
  put(window, 'MutationObserver', class extends Real {
    constructor(callback: MutationCallback) { super(callback); observers.push(this); }
  });
}

/** 정한 답을 돌려주며 부른 것을 적는 fetch. */
export function fakeFetch(log: unknown[], answer: (url: string) => unknown): void {
  put(window, 'fetch', vi.fn(async (url: string, init?: RequestInit) => {
    log.push([url, init]);
    const body = answer(url);
    if (body instanceof Error) throw body;
    return { status: 200, json: async () => { if (body === 'broken') throw new Error('broken'); return body; } };
  }));
}

/** 속성 적힌 차례는 보이는 것과 상관없어 이름 차례로 맞춰 적는다. */
export function page(): string {
  const copy = document.body.cloneNode(true) as Element;
  copy.querySelectorAll('*').forEach((node) => {
    const attributes = [...node.attributes].map((attribute) => [attribute.name, attribute.value] as const);
    attributes.forEach(([name]) => { node.removeAttribute(name); });
    attributes.sort(([a], [b]) => a.localeCompare(b)).forEach(([name, value]) => { node.setAttribute(name, value); });
  });
  return `${document.documentElement.className}|${copy.innerHTML}`;
}
