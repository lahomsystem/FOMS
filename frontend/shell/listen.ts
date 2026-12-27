type EventOf<Name extends string> = Name extends keyof WindowEventMap ? WindowEventMap[Name] : Event;

/** 화면을 떠나 `leaving` 이 울리면 저절로 떼어지는 듣기를 단다. */
export function listen<Name extends string>(
  leaving: AbortSignal, target: EventTarget | null | undefined, type: Name, handler: (event: EventOf<Name>) => void, options: AddEventListenerOptions = {},
): void {
  if (!target || leaving.aborted) return;
  const heard = handler as EventListener;
  target.addEventListener(type, heard, options);
  // addEventListener 에 leaving 을 바로 넘기면 크롬 88 · 사파리 15 앞 판에서는 듣기가 떨어지지 않아, 화면을 오갈 때마다 쌓인다.
  leaving.addEventListener('abort', () => target.removeEventListener(type, heard, options), { once: true });
}
