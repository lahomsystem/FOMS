/** 화면 글을 영어 계정이면 영어로 바꾼다. 표는 생산 화면이 함께 싣는 옛 스크립트가 들고 있다. */

type Values = Record<string, string | number | null | undefined>;

interface ProductionWords {
  t?: (text: string, values?: Values) => string;
  raw?: (node: Element) => void;
}

const words = (): ProductionWords | undefined => (window as Window & { FomsProdLang?: ProductionWords }).FomsProdLang;

export function T(text: string, values?: Values): string {
  const table = words();
  if (table?.t) return table.t(text, values);
  return text.replace(/\{(\w+)\}/g, (whole, key: string) => (values?.[key] != null ? String(values[key]) : whole));
}

/** 자재 이름 · 고객 이름처럼 사람이 적은 글은 번역하지 않게 표시한다. */
export function raw<E extends Element>(node: E): E {
  words()?.raw?.(node);
  return node;
}
