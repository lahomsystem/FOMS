/** 사진을 붙여 넣고 끌어다 놓고 고르는 이벤트를 만든다. */

const bubbling = (name: string, extra: object): Event =>
  Object.defineProperties(new Event(name, { bubbles: true, cancelable: true }),
    Object.fromEntries(Object.entries(extra).map(([key, value]) => [key, { value }])));

/** 그림이나 글을 붙여 넣는다. */
export function paste(...pasted: (File | string)[]): Event {
  const items = pasted.map((one) => (typeof one === 'string'
    ? { kind: 'string', type: 'text/plain', getAsFile: () => null }
    : { kind: 'file', type: one.type, getAsFile: () => one }));
  return bubbling('paste', { clipboardData: { items } });
}

/** 파일을 끌어와 `name` 이벤트를 보낸다. */
export const fileDrag = (name: string, ...files: File[]): Event => bubbling(name, { dataTransfer: { types: ['Files'], files, dropEffect: '' } });

/** 화면 안의 사진을 끄는 이벤트. */
export const photoDrag = (name: string): Event => bubbling(name, { dataTransfer: { types: ['text/plain'], files: [], effectAllowed: '' } });

/** 파일 칸에서 파일을 골랐다. */
export function choose(selector: string, ...files: File[]): Event {
  const input = document.querySelector<HTMLInputElement>(selector);
  if (!input) throw new Error(`화면에 없는 자리입니다: ${selector}`);
  Object.defineProperty(input, 'files', { configurable: true, value: files });
  return new Event('change', { bubbles: true });
}
