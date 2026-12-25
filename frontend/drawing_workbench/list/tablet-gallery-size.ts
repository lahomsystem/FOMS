/** 카드 크기를 작게 · 보통 · 크게로 바꾸고, 고른 크기를 이 기기에 기억한다. */
import { gallery } from './tablet-gallery-screen';

const SIZE_KEY = 'foms:drawing-gallery-size';
const SIZES = ['sm', 'md', 'lg'];
const SIZE_NAME = 'data-foms-gallery-size';

export const SIZE_BUTTON = `[${SIZE_NAME}]`;

/** 모르는 크기는 보통으로 본다. */
function knownSize(size: string | null): string {
  return size !== null && SIZES.includes(size) ? size : 'md';
}

function readSize(): string {
  try {
    return knownSize(window.localStorage.getItem(SIZE_KEY));
  } catch {
    return knownSize(null);
  }
}

/** 저장소를 막아 둔 브라우저에서는 기억하지 못하고 지금 화면에만 쓴다. */
function writeSize(size: string): void {
  try {
    window.localStorage.setItem(SIZE_KEY, size);
  } catch { /* 크기를 못 기억해도 일에는 지장이 없다 */ }
}

function applySize(size: string): void {
  const cards = gallery();
  SIZES.forEach((name) => { cards?.classList.toggle(`is-size-${name}`, name === size); });
  document.querySelectorAll(SIZE_BUTTON).forEach((button) => {
    const isOn = button.getAttribute(SIZE_NAME) === size;
    button.classList.toggle('is-active', isOn);
    button.setAttribute('aria-pressed', String(isOn));
  });
}

/** 기억해 둔 크기를 지금 화면에 입힌다. */
export function syncSize(): void {
  applySize(readSize());
}

export function chooseSize(button: Element): void {
  const size = knownSize(button.getAttribute(SIZE_NAME));
  writeSize(size);
  applySize(size);
}
