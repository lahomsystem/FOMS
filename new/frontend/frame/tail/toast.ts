/** 화면 아래에 잠깐 떴다 사라지는 안내 글. */

import { offer } from '../../shell/hub';

interface ToastStore {
  message: string;
  visible: boolean;
  _timer: number | null;
  show(message: unknown): void;
}

export interface Alpine {
  store(name: string): ToastStore | undefined;
  store(name: string, value: ToastStore): void;
  data(name: string, make: () => object): void;
}

const FLASH_KEY = 'foms_flash_toast';
const FLASH_LIFE_MS = 15000;

export const alpine = (): Alpine | undefined => (window as Window & { Alpine?: Alpine }).Alpine;

const trimmed = (message: unknown): string => String(message || '').trim();

export const toastStore: ToastStore = {
  message: '',
  visible: false,
  _timer: null,
  show(message) {
    const text = trimmed(message);
    if (!text) return;
    this.message = text;
    this.visible = true;
    if (this._timer) clearTimeout(this._timer);
    this._timer = window.setTimeout(() => { this.visible = false; }, 2200);
  },
};

function toastBox(): HTMLElement {
  const found = document.getElementById('foms-kv-copy-toast');
  if (found) return found;
  const box = document.createElement('div');
  box.id = 'foms-kv-copy-toast';
  box.className = 'foms-inline-toast';
  document.body.appendChild(box);
  return box;
}

function fomsShowToast(message: string): void {
  const store = alpine()?.store('fomsToast');
  if (store) {
    store.show(message);
    return;
  }
  const box = toastBox();
  box.textContent = message;
  box.classList.add('is-visible');
  setTimeout(() => { box.classList.remove('is-visible'); }, 1800);
}

/** 화면을 새로 읽으면 안내 글이 지워지므로, 적어 두었다가 새 화면에서 보여 준다. */
function fomsFlashToast(message: string): void {
  const text = trimmed(message);
  if (!text) return;
  try {
    sessionStorage.setItem(FLASH_KEY, JSON.stringify({ m: text, t: Date.now() }));
  } catch (error) {
    console.debug('새 화면에서 보여 줄 안내를 적어 두지 못했습니다.', error);
  }
}

function takeFlash(): { m?: string; t?: number } | null {
  try {
    const raw = sessionStorage.getItem(FLASH_KEY);
    if (!raw) return null;
    sessionStorage.removeItem(FLASH_KEY);
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

/** 한참 뒤에 다시 연 탭에서는 지난 안내를 보여 주지 않는다. */
export function fomsConsumeFlashToast(): void {
  const flash = takeFlash();
  const text = flash?.m;
  if (!text || Date.now() - (flash.t || 0) > FLASH_LIFE_MS) return;
  setTimeout(() => { window.fomsShowToast?.(text); }, 150);
}

offer('fomsShowToast', fomsShowToast, { forOldScripts: true });
offer('fomsFlashToast', fomsFlashToast, { forOldScripts: true });
