import type { Stop } from '../lib/watch';

const RESIZE_WAIT_MS = 150;

/** 폭이 달라지면 잠깐 기다렸다가 한 번 알린다. 숨어서 폭이 0 일 때는 알리지 않는다. */
export function watchWidth(node: HTMLElement | null, onChange: () => void): Stop {
  if (!node || typeof ResizeObserver !== 'function') return () => undefined;
  let last = 0;
  let timer = 0;
  const observer = new ResizeObserver(() => {
    const width = node.clientWidth;
    if (!width || width === last) return;
    last = width;
    window.clearTimeout(timer);
    timer = window.setTimeout(onChange, RESIZE_WAIT_MS);
  });
  observer.observe(node);
  return () => {
    observer.disconnect();
    window.clearTimeout(timer);
  };
}
