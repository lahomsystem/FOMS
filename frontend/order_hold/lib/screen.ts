/** 고른 것 가운데 지금 보이는 것. PC 용과 휴대폰용이 한 문서에 함께 있고 하나는 숨어 있다. 모두 숨었으면 맨 앞의 것이다. */
export function onScreen(selector: string): HTMLElement | null {
  const found = [...document.querySelectorAll<HTMLElement>(selector)];
  return found.find((element) => element.getClientRects().length > 0) ?? found[0] ?? null;
}
