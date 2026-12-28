/** 떠 있는 창에서 Tab 을 누르면 초점이 창 안에서만 돌게 한다. */
export function loopFocus(event: KeyboardEvent, stops: HTMLElement[]): void {
  if (!stops.length) return;
  event.preventDefault();
  const now = stops.findIndex((node) => node === document.activeElement);
  stops[(now + (event.shiftKey ? -1 : 1) + stops.length) % stops.length]?.focus();
}
