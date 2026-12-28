/** 카드 글을 영어 계정이면 영어로 바꾼다. 영어 표는 생산 화면이 함께 싣는다. */

type Values = Record<string, string | number>;
type WithWords = Window & { FomsProdLang?: { t?: (text: string, values?: Values) => string } };

export function T(text: string, values: Values = {}): string {
  const translate = (window as WithWords).FomsProdLang?.t;
  return translate ? translate(text, values) : text.replace(/\{(\w+)\}/g, (whole, name: string) => String(values[name] ?? whole));
}
