/** 목록 위쪽의 알림 글. */
import { part } from '../lib/dom';

export function status(root: HTMLElement, text: string): void { part(root, '[data-ps-status]').textContent = text || ''; }
