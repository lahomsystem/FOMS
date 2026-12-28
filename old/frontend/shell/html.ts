/** HTML 조각 만들기. 값은 저절로 글자로만 들어가므로(escape) 화면 파일에서 따로 챙기지 않는다. */

/** 값을 이미 글자로 바꿔 둬서 그대로 넣어도 되는 조각. */
export class Html {
  constructor(readonly text: string) {}
}

type Value = Html | readonly Html[] | string | number | null | undefined;

export const NOTHING = new Html('');

function escapeHtml(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function isPieces(value: Value): value is readonly Html[] {
  return Array.isArray(value) && value.every((part) => part instanceof Html);
}

/** 글이어야 할 칸에 묶음이나 목록이 들어 있어도 멈추지 않는다. 한 주문 때문에 목록이 통째로 안 그려지면 안 된다. */
function render(value: Value): string {
  if (value == null) return '';
  if (value instanceof Html) return value.text;
  if (isPieces(value)) return value.map((part) => part.text).join('');
  return escapeHtml(String(value));
}

/** 보기 좋으라고 나눈 줄을 다시 잇는다. 태그 사이 빈칸이 화면에 틈으로 보이지 않게 한다. */
function joinLines(source: string): string {
  return source.replace(/\s*\n\s*(?=<|$)/g, '').replace(/\s*\n\s*/g, ' ');
}

/** html`<b>${값}</b>` 꼴로 쓴다. 속성 안에서 줄을 바꾸면 빈칸 하나가 된다. */
export function html(strings: TemplateStringsArray, ...values: Value[]): Html {
  const text = strings.reduce(
    (made, source, i) => made + joinLines(source) + (i < values.length ? render(values[i]) : ''),
    '',
  );
  return new Html(text);
}

export function setHtml(element: Element, content: Html): void {
  element.innerHTML = content.text;
}
