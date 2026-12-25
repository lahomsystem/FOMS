/** 누른 자리에 맞는 일을 표에서 찾아 한다. */

export type ClickTable = [selector: string, act: (hit: HTMLElement) => void][];

/** 위에서부터 찾아 처음 맞는 것 하나만 한다. */
export function actOnFirst(event: Event, table: ClickTable): void {
  const target = event.target as Element;
  for (const [selector, act] of table) {
    const hit = target.closest<HTMLElement>(selector);
    if (hit) {
      event.preventDefault();
      act(hit);
      return;
    }
  }
}
