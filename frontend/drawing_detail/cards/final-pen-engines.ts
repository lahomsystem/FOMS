/** 확정 도면 펜이 빌려 쓰는 생산 펜 스크립트. 생산이 주인이라 옛 이름으로 부르고, 펜 단추를 처음 누를 때 받는다. */
import { ask } from '../../shell/hub';

/** 펜으로 쓴 것 하나. 안의 내용은 생산 펜만 안다. */
export type Stroke = Record<string, unknown>;

export interface Note {
  objects: Stroke[];
  base_w?: number;
  base_h?: number;
}

/** 도면 한 장에 쓰는 판. */
export interface Ink {
  get(name: string): unknown;
  set(name: string, value: string | number | null): void;
  canUndo(): boolean;
  canRedo(): boolean;
  undo(): void;
  redo(): void;
  commitText(): void;
  dropText(): void;
  objects(): Stroke[];
  /** 좌표의 기준이 되는 그림 크기. */
  base(): { w: number; h: number };
  dirty(): boolean;
  inking(): boolean;
  enable(isOn: boolean): void;
  fit(): void;
  mount(objects: Stroke[], note: Note): Promise<boolean>;
  toPng(): Promise<Blob | null>;
  destroy(): void;
}

interface InkOptions {
  stage: Element | null;
  img: HTMLImageElement;
  text: Element | null;
  onChange: () => void;
  onLimit: () => void;
}

interface PenInk {
  create(options: InkOptions): Ink;
}

interface PenErase {
  sync(viewer: Element, tool: unknown, eraser: unknown, whiteMode: unknown): void;
  width(viewer: Element, ink: Ink): void;
}

/** 받는 차례. 뒤의 것이 앞의 것을 부른다. */
const SCRIPTS = ['live', 'erase', 'white', 'ink', 'touch', 'mag', 'mag-fwd', 'native'].map((name) => `data-js-${name}`);

let loading: Promise<void> | null = null;

export const penInk = (): PenInk | null => ask<PenInk>('FomsPenInk');
export const penErase = (): PenErase | null => ask<PenErase>('FomsPenErase');

function addCss(href: string | null): void {
  if (!href || document.querySelector(`link[href="${href}"]`)) return;
  const link = document.createElement('link');
  link.rel = 'stylesheet';
  link.href = href;
  document.head.append(link);
}

function addScript(src: string | null): Promise<void> {
  return new Promise((resolve, reject) => {
    if (!src || document.querySelector(`script[src="${src}"]`)) {
      resolve();
      return;
    }
    const script = document.createElement('script');
    script.src = src;
    script.addEventListener('load', () => resolve());
    script.addEventListener('error', reject);
    document.head.append(script);
  });
}

async function addScripts(host: Element): Promise<void> {
  for (const name of SCRIPTS) await addScript(host.getAttribute(name));
}

export function loadStyles(host: Element): void {
  addCss(host.getAttribute('data-css-parts'));
  addCss(host.getAttribute('data-css-pen'));
}

/** 생산 펜 스크립트를 차례로 받는다. 받지 못했으면 다음에 누를 때 다시 받는다. */
export async function loadScripts(host: Element): Promise<void> {
  if (penInk() && penErase()) return;
  loading ??= addScripts(host);
  try {
    await loading;
  } catch (error) {
    loading = null;
    throw error;
  }
}
