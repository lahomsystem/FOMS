/** 템플릿에 반드시 있는 자리를 찾는다. 없으면 템플릿이 잘못된 것이므로 무엇이 없는지 알리고 멈춘다. */
export function need<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T {
  const found = root.querySelector<T>(selector);
  if (!found) throw new Error(`화면에 ${selector} 자리가 없습니다.`);
  return found;
}
