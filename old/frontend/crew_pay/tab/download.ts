/** 만든 파일을 사용자의 기기에 내려받는다. */

import { make } from './dom';

/** 브라우저가 파일을 다 읽을 때까지 주소를 남겨 두는 시간. */
const KEEP_MS = 4000;

export function saveFile(file: Blob, name: string): void {
  const link = make('a');
  link.href = URL.createObjectURL(file);
  link.download = name;
  link.hidden = true;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => { URL.revokeObjectURL(link.href); }, KEEP_MS);
}
