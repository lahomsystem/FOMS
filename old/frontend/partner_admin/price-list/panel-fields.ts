/** 오른쪽 칸에 넣는 입력 칸을 만든다. */
import { el } from '../lib/dom';

export function field(label: string, control: HTMLElement, help?: string): HTMLLabelElement {
  const wrap = el('label', 'foms-pl-f');
  wrap.appendChild(el('span', 'foms-pl-f__label', label));
  wrap.appendChild(control);
  if (help) wrap.appendChild(el('span', 'foms-pl-f__help', help));
  return wrap;
}

/** options 는 [값, 화면 글] 목록이다. */
export function select(options: readonly (readonly string[])[], value: string | undefined): HTMLSelectElement {
  const node = el('select', 'form-select form-select-sm');
  options.forEach(function (opt) {
    const o = el('option', null, opt[1]);
    o.value = opt[0]!;
    if (String(opt[0]) === String(value)) o.selected = true;
    node.appendChild(o);
  });
  return node;
}

export function input(value: string | number | undefined, type?: string): HTMLInputElement {
  const node = el('input', 'form-control form-control-sm');
  node.type = type || 'text';
  node.value = value == null ? '' : String(value);
  return node;
}

export function lines(values: string[] | undefined): HTMLTextAreaElement {
  const node = el('textarea', 'form-control form-control-sm');
  node.rows = 3;
  node.value = (values || []).join('\n');
  return node;
}

/** 줄이나 쉼표로 나눈 이름들. 같은 이름은 한 번만 남긴다. */
export function splitLines(text: string): string[] {
  const out: string[] = [];
  String(text || '').split(/\n|,/).forEach(function (part) {
    const name = part.trim();
    if (name && out.indexOf(name) < 0) out.push(name);
  });
  return out;
}
