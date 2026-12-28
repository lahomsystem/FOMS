/** 화면 글을 영어 계정이면 영어로 바꾼다. */

import { words } from './links';

export type Values = Record<string, string | number | null | undefined>;

export function T(text: string, values?: Values): string {
  const table = words();
  if (table?.t) return table.t(text, values);
  return text.replace(/\{(\w+)\}/g, (whole, key: string) => (values?.[key] != null ? String(values[key]) : whole));
}

/** 사람 이름처럼 사람이 적은 글은 번역하지 않게 표시한다. */
export function raw<E extends Element>(node: E): E {
  words()?.raw?.(node);
  return node;
}
