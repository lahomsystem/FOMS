/** 이미 있는 줄은 그대로 두고 새 줄만 덧붙인다. */
import { type Html, setHtml } from '../../shell/html';

export function appendHtml(parent: Element, content: Html): void {
  const holder = document.createElement('template');
  setHtml(holder, content);
  parent.append(holder.content);
}
