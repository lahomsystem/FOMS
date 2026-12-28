/** 태블릿 화면의 여러 자리가 함께 쓰는 작은 것. 태블릿 칸은 숨긴 원래 칸의 거울이고, 값의 주인은 늘 원래 칸이다. */
import { html, setHtml } from '../../shell/html';

export type Field = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

/** 틀 안에서 때마다 바뀌는 자리. */
export function slot(name: string): HTMLElement {
  return document.querySelector<HTMLElement>(`.wdcalculator-shell [data-slot="${name}"]`)!;
}

export function textOf(node: Element | null): string {
  return (node?.textContent ?? '').trim();
}

export function make<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  if (text) node.textContent = text;
  return node;
}

export function button(className: string, text: string, press: () => void): HTMLButtonElement {
  const made = make('button', className, text);
  made.type = 'button';
  made.addEventListener('click', press);
  return made;
}

/** 누르면 고르는 창이 뜨는 단추. */
export function dropButton(className: string, part: string, text: string, press: () => void): HTMLButtonElement {
  const made = button(className, '', press);
  setHtml(made, html`<span class="${className}__${part}">${text}</span><span class="wdc2-caret">▾</span>`);
  return made;
}

export function removeButton(className: string, label: string, press: () => void): HTMLButtonElement {
  const made = button(className, '✕', press);
  made.setAttribute('aria-label', label);
  return made;
}

/** 원래 단추를 대신 누른다. */
export function pressIn(scope: ParentNode, selector: string): void {
  scope.querySelector<HTMLElement>(selector)?.click();
}

/** 원래 칸에 값을 넣고, 사람이 적은 것처럼 알린다. */
export function tell(source: Field | null, value: string, name: 'input' | 'change'): void {
  if (!source) return;
  source.value = value;
  source.dispatchEvent(new Event(name, { bubbles: true }));
}

/** 적는 대로 원래 칸에 옮겨 적히는 칸. */
export function mirrorInput(className: string, placeholder: string, source: Field | null, after?: () => void): HTMLInputElement {
  const input = make('input', className);
  input.type = 'text';
  input.placeholder = placeholder;
  input.value = source?.value ?? '';
  input.addEventListener('input', () => {
    tell(source, input.value, 'input');
    after?.();
  });
  return input;
}

export function mirrorAmount(className: string, placeholder: string, source: Field | null, after?: () => void): HTMLInputElement {
  const input = mirrorInput(className, placeholder, source, after);
  input.setAttribute('inputmode', 'numeric');
  return input;
}

/** 고른 것의 글자. 고르지 않았으면 빈 글이다. */
export function chosenText(select: HTMLSelectElement | null): string {
  return select?.value ? textOf(select.options[select.selectedIndex] ?? null) : '';
}
