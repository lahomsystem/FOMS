/**
 * document 와 window 에 다는 이벤트를 화면과 함께 거둔다.
 * 셸은 화면을 바꿀 때 뿌리를 갈아 끼우고 스크립트를 다시 돌린다. 떠난 화면의 이벤트를 스스로 떼지 않으면 겹쳐 쌓인다.
 */
const CHANGED = 'foms:list-changed';
const SWAPPED = 'foms:main-content-swapped';

/** 듣는 화면이 '다시 받는 중'을 여기에 넣어 돌려준다. */
type ChangedEvent = CustomEvent<Promise<void>[]>;

interface ScreenListeners {
  /** 브라우저의 뒤로 가기. */
  onBack: () => void;
  onResize: () => void;
  /** 저장이 끝나 목록이 바뀌었다. 목록을 다 받으면 끝난다. */
  onChanged: () => Promise<void>;
  /** 셸이 화면을 갈아 끼웠다. */
  onSwapped: () => void;
}

export function listenWhileShown(root: HTMLElement, { onBack, onResize, onChanged, onSwapped }: ScreenListeners): void {
  const handleChanged = (event: Event) => (event as ChangedEvent).detail.push(onChanged());
  const handleSwap = () => {
    onSwapped();
    if (root.isConnected) return;
    window.removeEventListener('popstate', onBack);
    window.removeEventListener('resize', onResize);
    document.removeEventListener(CHANGED, handleChanged);
    document.removeEventListener(SWAPPED, handleSwap);
  };
  window.addEventListener('popstate', onBack);
  window.addEventListener('resize', onResize);
  document.addEventListener(CHANGED, handleChanged);
  document.addEventListener(SWAPPED, handleSwap);
}

/**
 * 저장이 끝난 뒤 지금 열린 화면이 목록을 다시 받게 하고, 다 받을 때까지 기다린다. 그사이 화면을 나갔다 왔어도 새 화면이 듣는다.
 * 저장은 이미 끝났으므로 목록을 못 받아도 던지지 않는다. 던지면 부른 쪽이 저장에 실패한 줄 안다.
 */
export async function announceChange(): Promise<void> {
  const reloads: Promise<void>[] = [];
  document.dispatchEvent(new CustomEvent(CHANGED, { detail: reloads }));
  await Promise.all(reloads.map((reload) => reload.catch((error: unknown) => console.error('저장한 뒤 목록을 다시 받지 못했습니다.', error))));
}

/** 다른 화면으로 옮겨 이 화면이 사라지면 알리는 신호. */
const SWAP_EVENTS = ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped'];

/** 지켜보기를 그만두는 함수. */
export type Stop = () => void;

/** 화면이 다른 화면으로 바뀌어 `root` 가 떨어져 나가면 지켜보던 것과 기다리던 것을 모두 그만둔다. */
export function stopWhenRemoved(root: HTMLElement, stops: readonly Stop[]): void {
  const swapped = (): void => {
    if (root.isConnected) return;
    for (const stop of stops) stop();
    for (const name of SWAP_EVENTS) document.removeEventListener(name, swapped);
  };
  for (const name of SWAP_EVENTS) document.addEventListener(name, swapped);
}
