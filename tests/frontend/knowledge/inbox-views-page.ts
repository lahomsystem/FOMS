/** 승인 대기의 다른 보기(다시 확인 · 바뀐 기록 · 배운 것) 시험이 함께 쓰는 화면 · 가짜 서버. */
import { vi } from 'vitest';

export type View = 'recheck' | 'releases' | 'learned';

export interface Answer {
  data?: unknown;
  error?: string;
}

export interface Sent {
  method: string;
  url: string;
  body: unknown;
}

const DISPLAY = { types: { lesson: { label: '배운 점' } }, layers: { rules: '합성 규칙' }, ops: { update: '고침', link_add: '연결 더함' },
  links: { applies_to: { out: '적용 대상', label: '적용' } } };
const ACTIONS = [{ name: 'recheck', label: '아직 맞음' }];

const PARTS: Record<View, string> = {
  recheck: '<span data-ds-recheck-line></span><p class="fb-status" data-ds-recheck-status></p><ol data-ds-recheck></ol>',
  releases: '<p class="fb-status" data-ds-releases-status></p><ol data-ds-releases></ol>'
    + '<button data-ds-releases-prev disabled>이전</button><span data-ds-releases-text></span><button data-ds-releases-next disabled>다음</button>',
  learned: '<span data-ds-learned-line></span><p class="fb-status" data-ds-learned-status></p><ol data-ds-learned></ol>',
};

const quote = (value: unknown): string => JSON.stringify(value).replace(/&/g, '&amp;').replace(/"/g, '&quot;');

/** 그 보기의 화면 — 뿌리 값과 자리. */
export function draw(view: View, isAdmin = true): HTMLElement {
  document.body.innerHTML = '<span data-ds-count="recheck">0</span><span data-ds-count="learned">0</span>'
    + `<div data-ds-inbox data-ds-inbox-view="${view}" data-is-admin="${isAdmin ? '1' : '0'}" data-page-url="/brain" data-item-base="/brain/items/"`
    + ` data-display="${quote(DISPLAY)}" data-actions="${quote(ACTIONS)}" data-recheck-url="/api/brain/recheck"`
    + ' data-recheck-confirm-url="/api/brain/recheck/confirm" data-recheck-link-url="/api/brain/recheck/link"'
    + ` data-releases-url="/api/brain/releases" data-learned-url="/api/brain/learned">${PARTS[view]}</div>`;
  return document.querySelector<HTMLElement>('[data-ds-inbox]')!;
}

/** 주소마다 차례로 답한다. 마지막 답은 되풀이한다. 보낸 요청은 받아 적는다. */
export function serve(replies: Record<string, Answer[]>): Sent[] {
  const sent: Sent[] = [];
  const left = new Map(Object.entries(replies).map(([key, list]) => [key, [...list]]));
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const method = init?.method || 'GET';
    sent.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : null });
    const list = left.get(method + ' ' + url);
    const answer = (list && list.length > 1 ? list.shift() : list?.[0]) || { error: '답 없음' };
    const body = answer.error ? { success: false, error: answer.error, data: answer.data } : { success: true, data: answer.data };
    return { status: answer.error ? 409 : 200, json: async () => body };
  });
  return sent;
}

/** 지금 화면에서 눈에 보이는 것 모두. */
export function seen(sent: Sent[]): unknown {
  const active = document.activeElement;
  return { html: document.body.innerHTML,
    typed: [...document.querySelectorAll('textarea')].map((area) => area.value),
    focus: active && active !== document.body ? active.outerHTML : null, sent: JSON.parse(JSON.stringify(sent)) };
}
