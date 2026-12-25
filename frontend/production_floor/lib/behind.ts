/** 창이 떠 있는 동안 뒤 화면을 누르지 못하게 막고, 막은 것을 돌려준다. 이미 막혀 있던 것은 창을 닫을 때 풀지 않도록 뺀다. */
export function blockBehind(box: HTMLElement): HTMLElement[] {
  const siblings = Array.from((box.parentNode as HTMLElement).children) as HTMLElement[];
  const behind = siblings.filter((node) => node !== box && !node.inert);
  for (const node of behind) node.inert = true;
  return behind;
}
