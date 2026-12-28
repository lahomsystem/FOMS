/** 문서를 다 읽었으면 바로, 아직이면 다 읽은 뒤에 부른다. */
export function whenRead(start: () => void): void {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
}
