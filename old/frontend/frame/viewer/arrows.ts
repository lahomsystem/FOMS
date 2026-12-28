/** 이전 · 다음 화살표와 몇 번째인지 보여 주는 표시. */
import { parts, shown } from './state';

export function placeArrows(): void {
  const { root, prev, next } = parts();
  if (root.classList.contains('single-file')) return;
  Object.assign(prev.style, { left: '24px', right: 'auto', top: '50%' });
  Object.assign(next.style, { left: 'auto', right: '24px', top: '50%' });
}

export function markPlace(): void {
  const { root, prev, next, counter } = parts();
  const { index, files } = shown;
  counter.textContent = files.length > 1 ? `${index + 1} / ${files.length}` : '';
  prev.classList.toggle('at-edge', index <= 0);
  next.classList.toggle('at-edge', index >= files.length - 1);
  root.classList.toggle('single-file', files.length <= 1);
}
