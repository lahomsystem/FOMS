/** 관리자 공지 화면들이 함께 쓰는 조각. */

export type Answer =
  | { ok: true; data: unknown }
  | { ok: false; error: string };

interface Body {
  success?: unknown;
  data?: unknown;
  error?: unknown;
}

/** 꼭 있어야 하는 자리를 찾는다. */
export function need<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T {
  const place = root.querySelector<T>(selector);
  if (!place) throw new Error(`화면에 ${selector} 자리가 없습니다.`);
  return place;
}

/** 요소를 만든다. 직원이 쓴 글이 태그로 읽히지 않게 글자로만 넣는다. */
export function el<K extends keyof HTMLElementTagNameMap>(tag: K, className = '', text?: unknown): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = String(text);
  return node;
}

/** 화면 위쪽에 알리는 글을 띄운다. */
export function showMessage(root: ParentNode, kind: 'success' | 'warning' | 'danger', text: string): void {
  const box = root.querySelector('[data-notice-message]');
  if (!box) return;
  box.className = `alert foms-notice-admin__message alert-${kind}`;
  box.textContent = text;
}

/** 서버를 부른다. 실패해도 던지지 않는다. `refused` 는 서버가 까닭 없이 거절했을 때 보일 글이다. */
export async function ask(url: string, method: 'GET' | 'DELETE' | 'POST' | 'PUT', refused: string, content?: object): Promise<Answer> {
  const init: RequestInit = { method, credentials: 'same-origin', headers: { Accept: 'application/json' } };
  if (content) {
    init.headers = { Accept: 'application/json', 'Content-Type': 'application/json' };
    init.body = JSON.stringify(content);
  }
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    return { ok: false, error: '서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.' };
  }
  const body = await response.json().catch(() => null) as Body | null;
  if (!body || typeof body !== 'object') return { ok: false, error: `응답을 읽지 못했습니다(${response.status}).` };
  if (!response.ok || !body.success) return { ok: false, error: String(body.error || `${refused}(${response.status}).`) };
  return { ok: true, data: body.data };
}

/** 'YYYY-MM-DDTHH:MM' 이나 'YYYY-MM-DD HH:MM:SS' 를 'MM-DD HH:MM' 으로 줄인다. 모르는 꼴이면 그대로 둔다. */
export function shortTime(value: unknown): string {
  const text = String(value || '').replace('T', ' ');
  const match = text.match(/^\d{4}-(\d{2}-\d{2}) (\d{2}:\d{2})/);
  return match ? `${match[1]} ${match[2]}` : text;
}
