/** 급한 알림 창이 떠 있는 동안 키를 창 안에 가둔다. 뒤 화면의 단축키는 먹지 않고, Tab 은 창 안의 단추만 돈다. */

export interface TrapButtons { btn: HTMLButtonElement; open: HTMLButtonElement; sound: HTMLButtonElement }

export type TrapState = { overlay: HTMLElement; refs: TrapButtons } | { overlay: null; refs: null };

const KEY_EVENTS = ['keydown', 'keypress', 'keyup'] as const;

function focusNext({ btn, open, sound }: TrapButtons, from: EventTarget | null): void {
  const ring = open.hidden ? [btn, sound] : [btn, open, sound];
  ring[(ring.indexOf(from as HTMLButtonElement) + 1) % ring.length]!.focus();
}

/** 켜고 끄는 함수를 돌려준다. 지금 떠 있는 창은 키가 눌릴 때마다 `getState` 로 묻는다. */
export function create(getState: () => TrapState): (isOn: boolean) => void {
  function onKey(event: KeyboardEvent): void {
    const { overlay, refs } = getState();
    if (!overlay) return;
    const isOnButton = [refs.btn, refs.sound, refs.open].includes(event.target as HTMLButtonElement);
    event.stopImmediatePropagation();
    // 단추 위에서 누른 Enter 와 빈칸은 브라우저가 클릭으로 바꾸게 둔다.
    if (isOnButton && ['Enter', ' ', 'Spacebar'].includes(event.key)) return;
    event.preventDefault();
    if (event.type !== 'keydown') return;
    if (event.key === 'Tab') focusNext(refs, event.target);
    else if (!refs.btn.disabled) refs.btn.focus();
  }

  function onFocusIn(event: FocusEvent): void {
    const { overlay, refs } = getState();
    if (overlay && !overlay.contains(event.target as Node)) refs.btn.focus();
  }

  return (isOn) => {
    const change = isOn ? 'addEventListener' : 'removeEventListener';
    KEY_EVENTS.forEach((type) => window[change](type, onKey as EventListener, true));
    document[change]('focusin', onFocusIn as EventListener, true);
  };
}
