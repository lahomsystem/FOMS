/** 보류하기 · 더 기다리기 · 보류 풀기 창이 저마다 채우는 것. */
import type { Html } from '../../shell/html';
import type { OrderHold } from '../lib/types';

export interface Sheet {
  title: () => string;
  about: (order: OrderHold) => string;
  body: (order: OrderHold) => Html;
  foot: () => Html;
  /** 칸의 값에 맞춰 안내 글과 단추를 고친다. */
  check: (box: Element, order: OrderHold) => void;
  onInput?: (box: Element, order: OrderHold, target: Element) => void;
  /** 서버에 보낼 값과, 저장한 뒤에 띄울 글. */
  read: (box: Element, order: OrderHold) => { body: Record<string, unknown>; words: string };
}
